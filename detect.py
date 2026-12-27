"""Rule-based fraud detection with experimental risk scoring.

Run generate_data.py first.
Uses only Python's standard library.
"""

import csv
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median


# ---------- detection rule settings ----------
LARGE_MULTIPLE = 5
LARGE_FLOOR = 20_000
MIN_HISTORY = 5

BURST_COUNT = 3
BURST_MINUTES = 5

NIGHT_HOURS = range(0, 5)
NIGHT_LIMIT = 100_000

FAILED_COUNT = 3
FAILED_MINUTES = 30


# ---------- risk scoring settings ----------
RISK_POINTS = {
    "huge": 3,
    "burst": 3,
    "night": 2,
    "failed_logins": 4,
}

REVIEW_THRESHOLD = 3   # a person should check it
BLOCK_THRESHOLD = 5    # strong evidence


def risk_level(score):
    if score >= BLOCK_THRESHOLD:
        return "high"
    if score >= REVIEW_THRESHOLD:
        return "review"
    return "low"


# ---------- load input data ----------
def load(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


transactions = load("transactions.csv")

for transaction in transactions:
    transaction["time"] = datetime.fromisoformat(transaction["timestamp"])
    transaction["amount"] = float(transaction["amount"])

failed_logins = defaultdict(list)

for row in load("logins.csv"):
    if row["success"] == "0":
        failed_logins[row["account"]].append(
            datetime.fromisoformat(row["timestamp"])
        )

by_account = defaultdict(list)

for transaction in transactions:
    by_account[transaction["account"]].append(transaction)


# ---------- risk scoring storage ----------
detected_rules = defaultdict(set)
risk_scores = defaultdict(int)


def flag(transaction, rule):
    """Record a rule once and add its risk points once."""
    tx_id = transaction["tx_id"]

    if rule not in detected_rules[tx_id]:
        detected_rules[tx_id].add(rule)
        risk_scores[tx_id] += RISK_POINTS[rule]


# ---------- apply the four detection rules ----------
for account, account_transactions in by_account.items():
    account_transactions.sort(key=lambda item: item["time"])

    for index, transaction in enumerate(account_transactions):
        # Rule 1: much bigger than this account's usual transaction amount.
        earlier_amounts = [
            item["amount"] for item in account_transactions[:index]
        ]

        if len(earlier_amounts) >= MIN_HISTORY:
            usual_amount = median(earlier_amounts)

            if (
                transaction["amount"] > LARGE_MULTIPLE * usual_amount
                and transaction["amount"] >= LARGE_FLOOR
            ):
                flag(transaction, "huge")

        # Rule 2: several transfers within a short period.
        window_start = transaction["time"] - timedelta(
            minutes=BURST_MINUTES
        )

        recent_transfers = [
            item
            for item in account_transactions[: index + 1]
            if item["time"] >= window_start
            and item["kind"] == "transfer"
        ]

        if (
            transaction["kind"] == "transfer"
            and len(recent_transfers) >= BURST_COUNT
        ):
            flag(transaction, "burst")

        # Rule 3: large money leaving the account during the night.
        if (
            transaction["kind"] != "deposit"
            and transaction["time"].hour in NIGHT_HOURS
            and transaction["amount"] >= NIGHT_LIMIT
        ):
            flag(transaction, "night")

        # Rule 4: repeated failed logins shortly before money leaves.
        if transaction["kind"] != "deposit":
            window_start = transaction["time"] - timedelta(
                minutes=FAILED_MINUTES
            )

            failures = [
                login_time
                for login_time in failed_logins[account]
                if window_start <= login_time <= transaction["time"]
            ]

            if len(failures) >= FAILED_COUNT:
                flag(transaction, "failed_logins")


# ---------- apply the risk levels ----------
# A transaction is flagged when its level is "review" or "high".
flags = defaultdict(set)

for tx_id, rules in detected_rules.items():
    if risk_level(risk_scores[tx_id]) != "low":
        flags[tx_id] = set(rules)


# ---------- save flagged transactions ----------
flagged_transactions = [
    transaction
    for transaction in transactions
    if transaction["tx_id"] in flags
]

with open("flagged.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(
        ["tx_id", "timestamp", "account", "kind", "amount", "risk_score", "level", "reasons"]
    )

    for transaction in flagged_transactions:
        tx_id = transaction["tx_id"]
        writer.writerow(
            [
                tx_id,
                transaction["timestamp"],
                transaction["account"],
                transaction["kind"],
                transaction["amount"],
                risk_scores[tx_id],
                risk_level(risk_scores[tx_id]),
                "+".join(sorted(flags[tx_id])),
            ]
        )


# ---------- evaluate against the planted fraud ----------
truth = {
    row["tx_id"]: row["pattern"]
    for row in load("truth.csv")
}

flagged_ids = set(flags)
truth_ids = set(truth)
caught = flagged_ids & truth_ids

recall = len(caught) / len(truth_ids) if truth_ids else 0
precision = len(caught) / len(flagged_ids) if flagged_ids else 0

print(f"Transactions checked: {len(transactions)}")
print(f"Flagged: {len(flagged_ids)}   Planted fraud: {len(truth_ids)}")
print(f"Caught: {len(caught)}  -> recall {recall:.0%}")
print(
    f"False alarms: {len(flagged_ids - truth_ids)}  -> "
    f"precision {precision:.0%}"
)

print("\nRecall by fraud pattern (what share of each pattern was caught):")
for pattern in ["huge", "burst", "night", "after_failed_logins"]:
    pattern_ids = {
        tx_id for tx_id, fraud_pattern in truth.items()
        if fraud_pattern == pattern
    }
    pattern_recall = (
        len(pattern_ids & flagged_ids) / len(pattern_ids)
        if pattern_ids else 0
    )
    print(
        f"  {pattern:<20} "
        f"{len(pattern_ids & flagged_ids)}/{len(pattern_ids)} "
        f"= {pattern_recall:.0%}"
    )

print("\nPrecision by rule (among flagged transactions containing each rule):")
for rule in ["huge", "burst", "night", "failed_logins"]:
    rule_ids = {
        tx_id for tx_id, rules in flags.items()
        if rule in rules
    }
    rule_hits = len(rule_ids & truth_ids)
    rule_precision = rule_hits / len(rule_ids) if rule_ids else 0
    display_precision = f"{rule_precision:.0%}" if rule_ids else "n/a"
    print(
        f"  {rule:<20} "
        f"{rule_hits}/{len(rule_ids)} = {display_precision}"
    )

print("\nRisk score summary:")
print(f"  Review at {REVIEW_THRESHOLD}+, high at {BLOCK_THRESHOLD}+")
print(f"  Transactions with any detected rule: {len(detected_rules)}")
for level in ["high", "review"]:
    level_ids = {
        tx_id for tx_id in flagged_ids
        if risk_level(risk_scores[tx_id]) == level
    }
    print(
        f"  {level:<8} {len(level_ids)} flagged, "
        f"{len(level_ids & truth_ids)} real fraud"
    )
print("  Saved flagged transactions to flagged.csv")

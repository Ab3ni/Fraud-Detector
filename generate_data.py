"""Creates fake bank data: transactions.csv, logins.csv and truth.csv.

transactions.csv and logins.csv look like data a bank would have.
truth.csv says which transactions were planted as fraud (and which pattern),
so detect.py can be scored honestly. Real banks don't get this file.
Only Python's standard library is used, so nothing needs installing.
"""
import csv
import random
from datetime import datetime, timedelta

random.seed(42)  # same data every run, so results can be compared

START = datetime(2026, 11, 1)
DAYS = 30
N_CUSTOMERS = 60

accounts = [str(1000000001 + i) for i in range(N_CUSTOMERS)]
base = {a: random.choice([3000, 5000, 8000, 12000, 20000, 30000]) for a in accounts}

transactions = []
logins = []


def other_account(account):
    return random.choice([a for a in accounts if a != account])


def add_tx(when, account, kind, amount, fraud_pattern=""):
    transactions.append({
        "timestamp": when,
        "account": account,
        "kind": kind,
        "amount": amount,
        "to_account": other_account(account) if kind == "transfer" else "",
        "pattern": fraud_pattern,
    })


def random_time(hour_low=7, hour_high=21):
    day = random.randint(0, DAYS - 1)
    return START + timedelta(
        days=day,
        hours=random.randint(hour_low, hour_high),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )


# ---------- normal behaviour ----------
for account in accounts:
    for _ in range(random.randint(25, 55)):
        kind = random.choices(["deposit", "withdrawal", "transfer"], [25, 35, 40])[0]
        amount = max(500, round(base[account] * random.lognormvariate(0, 0.5) / 50) * 50)
        add_tx(random_time(), account, kind, amount)
    for _ in range(random.randint(0, 2)):  # the odd mistyped PIN
        logins.append({"timestamp": random_time(), "account": account, "success": 0})
    for _ in range(random.randint(10, 20)):
        logins.append({"timestamp": random_time(), "account": account, "success": 1})

# ---------- planted fraud: 6 accounts for each of 4 patterns ----------
victims = random.sample(accounts, 24)
huge, burst, night, after_failed = (victims[i:i + 6] for i in range(0, 24, 6))

for account in huge:  # one transfer far bigger than usual
    when = random_time(10, 16)
    add_tx(when, account, "transfer", base[account] * random.randint(20, 40), "huge")

for account in burst:  # many transfers within minutes
    start = random_time(12, 17)
    for i in range(6):
        add_tx(start + timedelta(minutes=i * 1.5), account, "transfer",
               random.randrange(20000, 60000, 500), "burst")

for account in night:  # large transfer in the small hours
    day = random.randint(0, DAYS - 1)
    when = START + timedelta(days=day, hours=random.randint(1, 4),
                             minutes=random.randint(0, 59))
    add_tx(when, account, "transfer", random.randrange(150000, 400000, 1000), "night")

for account in after_failed:  # failed logins, then a large transfer
    start = random_time(9, 18)
    for i in range(4):
        logins.append({"timestamp": start + timedelta(minutes=i * 2),
                       "account": account, "success": 0})
    add_tx(start + timedelta(minutes=10), account, "transfer",
           max(80000, base[account] * 10), "after_failed_logins")

# ---------- write the files ----------
transactions.sort(key=lambda t: t["timestamp"])
logins.sort(key=lambda l: l["timestamp"])

with open("transactions.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["tx_id", "timestamp", "account", "kind", "amount", "to_account"])
    for i, t in enumerate(transactions, start=1):
        t["tx_id"] = i
        writer.writerow([i, t["timestamp"].isoformat(timespec="seconds"),
                         t["account"], t["kind"], t["amount"], t["to_account"]])

with open("logins.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["timestamp", "account", "success"])
    for l in logins:
        writer.writerow([l["timestamp"].isoformat(timespec="seconds"),
                         l["account"], l["success"]])

with open("truth.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["tx_id", "pattern"])
    for t in transactions:
        if t["pattern"]:
            writer.writerow([t["tx_id"], t["pattern"]])

fraud_count = sum(1 for t in transactions if t["pattern"])
print(f"{len(transactions)} transactions, {len(logins)} login events, "
      f"{fraud_count} planted fraud transactions")

"""Builds dashboard.html from flagged.csv and truth.csv.

Run generate_data.py and detect.py first. Standard library only.
"""
import csv
from html import escape


def load(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


flagged = load("flagged.csv")
truth = {row["tx_id"]: row["pattern"] for row in load("truth.csv")}

REASONS = {"huge": "Unusually large", "burst": "Rapid transfers",
           "night": "Large night-time amount", "failed_logins": "Failed logins first"}


def stats(rows):
    hits = sum(r["tx_id"] in truth for r in rows)
    precision = f"{hits / len(rows):.0%}" if rows else "n/a"
    recall = f"{hits / len(truth):.0%}" if truth else "n/a"
    return len(rows), precision, recall


levels = [("All flags", flagged),
          ("High only", [r for r in flagged if r["level"] == "high"]),
          ("Review only", [r for r in flagged if r["level"] == "review"])]
summary = "".join(
    "<tr><th>{}</th><td>{}</td><td>{}</td><td>{}</td></tr>".format(name, *stats(rows))
    for name, rows in levels)

flagged_ids = {r["tx_id"] for r in flagged}
bars = ""
for pattern in sorted(set(truth.values())):
    ids = {tx for tx, p in truth.items() if p == pattern}
    caught = len(ids & flagged_ids)
    bars += (f"<p>{escape(pattern.replace('_', ' '))}: {caught} of {len(ids)}"
             f"<meter max='{len(ids)}' value='{caught}'></meter></p>")

rows = ""
for r in sorted(flagged, key=lambda r: (-int(r["risk_score"]), r["timestamp"])):
    why = ", ".join(REASONS.get(x, x) for x in r["reasons"].split("+"))
    rows += (f"<tr data-level='{escape(r['level'])}'>"
             f"<td><b class='{escape(r['level'])}'>{escape(r['level'])}</b></td>"
             f"<td class='n'>₦{float(r['amount']):,.0f}</td><td>{escape(why)}</td>"
             f"<td>{escape(r['account'])}</td>"
             f"<td>{escape(r['timestamp'].replace('T', ' '))}</td></tr>")

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fraud detection dashboard</title>
<style>
:root {{ color-scheme: light dark; --bg:#f5f7f6; --ink:#14241f; --line:#c9d3cf;
  --high:#b3261e; --review:#8a5a00; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#101c19; --ink:#e4ece9;
  --line:#33453f; --high:#ff9a90; --review:#f0c063; }} }}
body {{ font:16px/1.5 system-ui,sans-serif; background:var(--bg); color:var(--ink);
  max-width:56rem; margin:auto; padding:1rem; }}
.scroll {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; }}
th,td {{ text-align:left; padding:.45rem .6rem; border-bottom:1px solid var(--line); white-space:nowrap; }}
.n {{ text-align:right; font-variant-numeric:tabular-nums; }}
.high {{ color:var(--high); }} .review {{ color:var(--review); }}
meter {{ display:block; width:100%; }}
select {{ font:inherit; padding:.3rem; }}
</style></head><body>
<h1>Fraud detection dashboard</h1>
<p>Synthetic data. Scores show how well the rules find planted fraud.</p>
<div class="scroll"><table>
<tr><th></th><th>Flagged</th><th>Precision</th><th>Recall</th></tr>{summary}</table></div>
<h2>Caught by fraud pattern</h2>{bars}
<h2>Flagged transactions</h2>
<label>Show <select id="pick"><option value="">all levels</option>
<option value="high">high</option><option value="review">review</option></select></label>
<div class="scroll"><table>
<tr><th>Level</th><th class="n">Amount</th><th>Why</th><th>Account</th><th>Time</th></tr>{rows}</table></div>
<script>
pick.onchange = () => document.querySelectorAll("tr[data-level]").forEach(
  r => r.hidden = pick.value !== "" && r.dataset.level !== pick.value);
</script>
</body></html>"""

with open("dashboard.html", "w", encoding="utf-8") as file:
    file.write(page)
print("Saved dashboard.html")

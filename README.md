# Fraud Detector

A rule-based bank fraud detector with risk scoring and a simple dashboard, written in Python with the standard library only.

![Dashboard](screenshot.png)

## Rules

| Rule | Triggers when | Points |
|---|---|---|
| Failed logins | 3+ failed logins in the 30 minutes before money leaves | 4 |
| Unusually large | Over 5× the account's usual (median) amount and at least ₦20,000 | 3 |
| Rapid transfers | 3rd or later transfer within 5 minutes | 3 |
| Night-time | ₦100,000+ leaving between midnight and 5 a.m. | 2 |

A score of 3–4 is marked **review**; 5 or more is **high**.

## Run it

```
python generate_data.py
python detect.py
python dashboard.py
```

Then open `dashboard.html`.

## Results

| | Flagged | Precision | Recall |
|---|---|---|---|
| All flags | 44 | 95% | 78% |
| High only | 15 | 100% | 28% |

## Limitations

- The data is synthetic, and the planted fraud resembles the rules, so real-world results would likely be worse.
- The thresholds were chosen and measured on the same data.
- The first two transfers in a burst can't be caught by the burst rule.
- A very large transfer with no other warning sign is only marked for review.

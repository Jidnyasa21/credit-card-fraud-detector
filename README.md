# CardWatch | Credit Card Fraud Detector

See how an imbalanced fraud model behaves at different human-review budgets. CardWatch trains a logistic regression model on an entirely **synthetic** card-transaction stream and serves an interactive dashboard. It never accepts card numbers, credentials, or payment requests.

## Run

**Windows with Python 3.10+ installed:** Unzip and double-click **start-windows.bat**. Or run `py app.py` in the project folder.

**macOS/Linux:** Run `python3 app.py`.

The browser opens at **http://127.0.0.1:8051**. If it doesn't, open that address. Stop it with Ctrl+C. There is nothing to install from pip. This is a local Python app, not a static Vercel site.

## What to try

1. Change the maximum share that can be flagged on validation. Watch test-set precision, recall, and review workload change.
2. Compare the model, amount-only ranking, and the prevalence reference on the precision-recall chart.
3. Play the held-out transaction replay, switch to **Flagged only**, and select a transaction ID to inspect its synthetic features.

## Approach

```text
Seeded event generator ──► chronological split
                            ├─ train ──► log transforms, fit scaler and model
                            ├─ validation ──► choose thresholds under queue caps
                            └─ test ──► compare rankings and measure queue outcomes
                                                └─► local JSON API + dashboard
```

- 5,600 events, split into **3,360 train**, **840 validation**, and **1,400 test** transactions. Days never cross splits.
- Six input features: amount, recent activity count, account age, distance from the prior purchase, channel, and new-device indicator. No event ID, date, or label is passed to the model.
- Logistic regression uses standardization fitted on train and L2 regularization. Amount-only ranks by amount on the same test examples.
- Thresholds maximize validation recall subject to a specified alert cap; ties favor higher precision. Test data never selects thresholds.
- The precision-recall calculation groups equal scores. Average precision is the sum of precision weighted by recall increases, not interpolated trapezoidal area.

## Reproducible result (seed 23711)

| Held-out measure | Result |
| --- | ---: |
| Fraud prevalence | 3.71% (52/1,400) |
| Average precision, logistic model | 0.168 |
| Average precision, amount only | 0.067 |
| Default review policy | 10% validation alert cap |
| Actual test alert rate | 11.36% (159/1,400) |
| Test precision / recall at that policy | 18.24% / 55.77% |
| True alerts / false alerts / missed fraud | 29 / 130 / 23 |

This is an educational result, not evidence of production fraud-detection performance. The generator builds in statistical relationships and simulates a later distribution shift. A test-set review rate above the validation cap is intentional and demonstrates why a deployment needs monitoring. Scores are uncalibrated and do not automatically authorize, decline, or label real transactions. The replay is a seeded sample of 100 test rows; dashboard metrics use the full test split.

## Verify

`py -m unittest discover -v` on Windows or `python3 -m unittest discover -v` elsewhere. Run `py model.py` to print the reproducible figures without starting the browser.

Python standard library · HTML · CSS · vanilla JavaScript · SVG

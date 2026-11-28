# Model card: production forecasting and prediction models

| Item | Demand forecast | Cash-out forecast | Arrival dates and ageing risk |
|---|---|---|---|
| Model | Structural Monte Carlo of four demand drivers | Process Monte Carlo (stage-by-stage) | Log-normal AFT survival model (approved POs); process Monte Carlo before approval |
| Target | Requisition lines per section and week, 1 to 12 weeks ahead | Weekly payments (downpayments and final payments) | Days from PO approval to delivery; probability of exceeding 150 days since requisition |
| Training data | 2022 to the forecast origin, last 26 weeks for levels | Stage durations of the last 12 months | All approved PO lines, open ones censored |
| Evaluation | Rolling origins: 11 in 2024 (selection), 10 in 2025 (test) | Same protocol at company level | Time split (train to 2024, test 2025) and validation against outcomes after the extraction date |
| Test results | MASE 0.875, WAPE 34.6%, 80% coverage 0.80 | MASE 0.70, WAPE 13.2% | C-index 0.88, MAE 21.4 days (naive 26.8), P90 met by 95.5%, ageing AUC 0.92 |
| Explanations | Driver decomposition; LightGBM with SHAP as explainable fallback | Stage contributions through scenarios | Time ratios (foreign x1.71, downpayment x1.43, FX crisis x1.12) |
| Known weaknesses | Under-forecasts step changes (new contracts) until they enter the 26-week level | Intervals slightly narrow in volatile weeks | Ageing risk slightly cautious (up to 12 points high) |
| Refresh | Weekly | Weekly | Weekly; refit monthly |
| Owner | Planning Department | Planning with Finance | Planning with Procurement |

**Intended use:** planning support for buyers, maintenance planners, finance and management. Not intended for automatic ordering or
supplier penalties without human review.

**Data:** fictional, simulated (see notebook 01). Results on real data will differ.

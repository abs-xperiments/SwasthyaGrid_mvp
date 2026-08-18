# 06 — ML Forecasting

## Purpose
Predict near-term operational pressure, not clinical outcomes.

## Targets
- emergency arrivals;
- admissions;
- discharges/releases;
- projected occupancy;
- projected effective capacity;
- resource pressure.

## Horizons
6h, 12h, 24h, 48h where data supports it.

## Prototype approach
Start with a transparent baseline such as rolling averages or seasonal-naive forecasting. Add scikit-learn models only when they beat the baseline on held-out synthetic validation.

Candidate features:
- hour of day;
- day of week;
- recent arrivals;
- recent discharges;
- current occupancy;
- ward/specialty;
- surge multiplier;
- historical lag features.

## Validation
Use time-ordered train/validation split. Report MAE/RMSE and prediction interval or uncertainty proxy where practical.

## UI rule
Never present a prediction as certain. Display forecast, horizon and uncertainty/quality indicator.

## Demo fallback
The demo must remain deterministic. A fixed seed and documented synthetic generator should produce the same scenario when required.

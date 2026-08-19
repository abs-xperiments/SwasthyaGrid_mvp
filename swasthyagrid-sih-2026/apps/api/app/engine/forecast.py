"""Near-term operational demand forecasting.

Forecasts operational pressure, never clinical outcomes. The baseline is a
transparent seasonal-naive model (same weekday, same hour, averaged over recent
weeks); a gradient-boosted model is fitted alongside it and is only used when it
beats the baseline on a time-ordered holdout. Which model won, and by how much,
is returned with every forecast -- an operator should never be asked to trust an
unexplained number.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DemandHistory, Encounter, Resource, Ward

HORIZONS = [6, 12, 24, 48]
MIN_HISTORY_HOURS = 14 * 24  # below this the learned model is not offered at all
_LAGS = [1, 2, 3, 24, 25, 48, 168]


@dataclass
class HourlyPoint:
    timestamp: datetime
    arrivals: float
    admissions: float
    is_actual: bool


@dataclass
class ModelQuality:
    selected_model: str
    baseline_mae: float
    learned_mae: float | None
    validation_hours: int
    history_hours: int
    quality: str  # HIGH | MEDIUM | LOW
    note: str


@dataclass
class HorizonForecast:
    horizon_hours: int
    expected_arrivals: int
    expected_admissions: int
    expected_releases: int
    expected_usable_releases: int
    projected_effective_capacity: int
    projected_shortfall: int
    # How long the projected capacity would absorb demand at the forecast rate.
    hours_of_headroom: float
    risk: str  # LOW | MODERATE | HIGH | CRITICAL


@dataclass
class ForecastResult:
    hospital_id: str
    generated_at: datetime
    surge_multiplier: float
    history: list[HourlyPoint]
    projection: list[HourlyPoint]
    horizons: list[HorizonForecast]
    quality: ModelQuality
    releases_by_ward: dict[str, int] = field(default_factory=dict)


# --------------------------------------------------------------------------
# Feature construction
# --------------------------------------------------------------------------
def _features(timestamps: np.ndarray, series: np.ndarray, start: int) -> np.ndarray:
    """Calendar + lag features for every index from `start` onwards."""
    rows = []
    for i in range(start, len(series)):
        ts = timestamps[i]
        hour, dow = ts.hour, ts.weekday()
        row = [
            np.sin(2 * np.pi * hour / 24),
            np.cos(2 * np.pi * hour / 24),
            np.sin(2 * np.pi * dow / 7),
            np.cos(2 * np.pi * dow / 7),
            float(dow >= 5),
        ]
        row += [float(series[i - lag]) for lag in _LAGS]
        row.append(float(series[i - 24 : i].mean()))
        rows.append(row)
    return np.asarray(rows, dtype=float)


def _seasonal_naive(
    timestamps: np.ndarray, series: np.ndarray, index: int, weeks: int = 4
) -> float:
    """Average of the same weekday-and-hour slot over the preceding `weeks` weeks."""
    samples = [series[index - 168 * w] for w in range(1, weeks + 1) if index - 168 * w >= 0]
    if not samples:
        samples = [series[max(0, index - 24)]]
    return float(np.mean(samples))


# --------------------------------------------------------------------------
# Model selection
# --------------------------------------------------------------------------
def _fit_and_select(
    timestamps: np.ndarray, series: np.ndarray
) -> tuple[HistGradientBoostingRegressor | None, ModelQuality]:
    """Fit the learned model, score it against the baseline on a time-ordered holdout."""
    n = len(series)
    start = max(_LAGS) + 1

    if n < MIN_HISTORY_HOURS:
        return None, ModelQuality(
            selected_model="SEASONAL_NAIVE",
            baseline_mae=float("nan"),
            learned_mae=None,
            validation_hours=0,
            history_hours=n,
            quality="LOW",
            note=(
                f"Only {n}h of history available (need {MIN_HISTORY_HOURS}h to validate a "
                "learned model). Using the seasonal baseline; treat as indicative only."
            ),
        )

    x = _features(timestamps, series, start)
    y = series[start:]
    split = int(len(y) * 0.8)
    x_train, x_val = x[:split], x[split:]
    y_train, y_val = y[:split], y[split:]

    baseline_pred = np.array(
        [_seasonal_naive(timestamps, series, i) for i in range(start + split, n)]
    )
    baseline_mae = float(np.mean(np.abs(baseline_pred - y_val)))

    model = HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.08, max_depth=5, random_state=42
    )
    model.fit(x_train, y_train)
    learned_mae = float(np.mean(np.abs(model.predict(x_val) - y_val)))

    # Only adopt the learned model when it is meaningfully better. A 2% win is noise.
    use_learned = learned_mae < baseline_mae * 0.98
    mean_actual = float(np.mean(y_val)) or 1.0
    best_mae = learned_mae if use_learned else baseline_mae
    relative = best_mae / mean_actual

    quality = "HIGH" if relative < 0.30 else ("MEDIUM" if relative < 0.55 else "LOW")
    if use_learned:
        note = (
            f"Gradient-boosted model selected: validation MAE {learned_mae:.2f} vs "
            f"{baseline_mae:.2f} for the seasonal baseline over {len(y_val)}h of held-out data."
        )
    else:
        note = (
            f"Seasonal baseline retained: the learned model did not beat it "
            f"({learned_mae:.2f} vs {baseline_mae:.2f} MAE on {len(y_val)}h held out)."
        )

    return (
        model if use_learned else None,
        ModelQuality(
            selected_model="GRADIENT_BOOSTING" if use_learned else "SEASONAL_NAIVE",
            baseline_mae=round(baseline_mae, 3),
            learned_mae=round(learned_mae, 3),
            validation_hours=len(y_val),
            history_hours=n,
            quality=quality,
            note=note,
        ),
    )


def _project(
    timestamps: np.ndarray,
    series: np.ndarray,
    model: HistGradientBoostingRegressor | None,
    hours: int,
) -> tuple[list[datetime], np.ndarray]:
    """Roll the chosen model forward `hours` steps, feeding predictions back in."""
    working = list(series.astype(float))
    working_ts = list(timestamps)
    out_ts: list[datetime] = []
    out_val: list[float] = []

    for _ in range(hours):
        next_ts = working_ts[-1] + timedelta(hours=1)
        working_ts.append(next_ts)
        working.append(0.0)  # placeholder so index arithmetic lines up
        idx = len(working) - 1
        arr = np.asarray(working)
        if model is not None:
            feats = _features(np.asarray(working_ts), arr, idx)
            pred = float(model.predict(feats)[0])
        else:
            pred = _seasonal_naive(np.asarray(working_ts), arr, idx)
        pred = max(0.0, pred)
        working[idx] = pred
        out_ts.append(next_ts)
        out_val.append(pred)

    return out_ts, np.asarray(out_val)


def _expected_releases(
    db: Session, hospital_id: str, now: datetime, horizon_hours: int
) -> tuple[int, dict[str, int]]:
    """Beds whose current occupant is expected to be discharged inside the horizon."""
    cutoff = now + timedelta(hours=horizon_hours)
    rows = db.execute(
        select(Encounter.ward_id, Ward.name)
        .join(Ward, Ward.id == Encounter.ward_id)
        .where(
            Ward.hospital_id == hospital_id,
            Encounter.expected_discharge_time > now,
            Encounter.expected_discharge_time <= cutoff,
        )
    ).all()
    by_ward: dict[str, int] = {}
    for _, ward_name in rows:
        by_ward[ward_name] = by_ward.get(ward_name, 0) + 1
    return len(rows), by_ward


def _cleaning_throughput(db: Session, hospital_id: str) -> float:
    """Beds per hour housekeeping can turn around, from the actual team roster.

    One team completes roughly one terminal clean per hour. This is what decides
    how much of a forecast discharge wave actually becomes usable capacity.
    """
    teams = db.scalar(
        select(Resource.available_qty).where(
            Resource.hospital_id == hospital_id, Resource.type == "CLEANING_TEAM"
        )
    )
    return float(teams or 0) * 1.0


def expected_releases_by_ward(
    db: Session, hospital_id: str, horizon_hours: int, now: datetime | None = None
) -> dict[str, int]:
    """Beds expected to free up per ward inside the horizon, keyed by ward id."""
    now = (now or datetime.now(UTC)).replace(minute=0, second=0, microsecond=0)
    cutoff = now + timedelta(hours=horizon_hours)
    rows = db.execute(
        select(Encounter.ward_id)
        .join(Ward, Ward.id == Encounter.ward_id)
        .where(
            Ward.hospital_id == hospital_id,
            Encounter.expected_discharge_time > now,
            Encounter.expected_discharge_time <= cutoff,
        )
    ).all()
    by_ward: dict[str, int] = {}
    for (ward_id,) in rows:
        by_ward[ward_id] = by_ward.get(ward_id, 0) + 1
    return by_ward


def scale_to_total(counts: dict[str, int], total: int) -> dict[str, int]:
    """Scale per-ward counts down to `total`, preserving the exact integer sum.

    Used to spread the cleaning-limited number of usable releases across the wards
    that are actually discharging, via largest-remainder apportionment.
    """
    current = sum(counts.values())
    if current <= total or current == 0:
        return dict(counts)

    exact = {k: v * total / current for k, v in counts.items()}
    out = {k: int(v) for k, v in exact.items()}
    remainder = total - sum(out.values())
    for k, _ in sorted(exact.items(), key=lambda kv: kv[1] - int(kv[1]), reverse=True):
        if remainder <= 0:
            break
        out[k] += 1
        remainder -= 1
    return out


def run_forecast(
    db: Session,
    hospital_id: str,
    current_effective_capacity: int,
    surge_multiplier: float = 1.0,
    cleaning_throughput_per_hour: float | None = None,
    now: datetime | None = None,
) -> ForecastResult:
    """Produce arrival/admission projections and the resulting capacity outlook.

    `cleaning_throughput_per_hour` is what stops this being naive: a discharged bed
    does not become usable capacity the moment it empties -- it enters the Capacity
    Shadow as a cleaning blocker until housekeeping turns it around.
    """
    now = (now or datetime.now(UTC)).replace(minute=0, second=0, microsecond=0)
    if cleaning_throughput_per_hour is None:
        cleaning_throughput_per_hour = _cleaning_throughput(db, hospital_id)

    rows = list(
        db.scalars(
            select(DemandHistory)
            .where(DemandHistory.hospital_id == hospital_id)
            .order_by(DemandHistory.timestamp)
        )
    )
    if not rows:
        raise LookupError(f"No demand history for hospital {hospital_id}")

    timestamps = np.array([r.timestamp for r in rows])
    arrivals = np.array([float(r.arrivals) for r in rows])
    admit_rate = (
        float(np.sum([r.admissions for r in rows]) / max(1.0, np.sum(arrivals)))
        if arrivals.sum()
        else 0.3
    )

    model, quality = _fit_and_select(timestamps, arrivals)
    max_h = max(HORIZONS)
    proj_ts, proj_arrivals = _project(timestamps, arrivals, model, max_h)
    proj_arrivals = proj_arrivals * surge_multiplier

    history = [
        HourlyPoint(
            timestamp=r.timestamp,
            arrivals=float(r.arrivals),
            admissions=float(r.admissions),
            is_actual=True,
        )
        for r in rows[-72:]
    ]
    projection = [
        HourlyPoint(
            timestamp=ts,
            arrivals=round(float(v), 2),
            admissions=round(float(v) * admit_rate, 2),
            is_actual=False,
        )
        for ts, v in zip(proj_ts, proj_arrivals, strict=True)
    ]

    horizons: list[HorizonForecast] = []
    releases_by_ward: dict[str, int] = {}
    for h in HORIZONS:
        window = proj_arrivals[:h]
        expected_arrivals = int(round(float(window.sum())))
        expected_admissions = int(round(float(window.sum()) * admit_rate))
        releases, by_ward = _expected_releases(db, hospital_id, now, h)
        if h == 12:
            releases_by_ward = by_ward
        # Housekeeping is the bottleneck on turning discharges back into capacity.
        usable_releases = int(min(releases, cleaning_throughput_per_hour * h))
        projected = current_effective_capacity + usable_releases - expected_admissions
        shortfall = max(0, -projected)
        projected = max(0, projected)

        # Risk is expressed as hours of headroom rather than a bed count, so the
        # same thresholds mean the same thing at a 500-bed DHQ and a 60-bed CHC.
        admissions_per_hour = expected_admissions / h if h else 0.0
        headroom = round(projected / admissions_per_hour, 1) if admissions_per_hour else 999.0

        if shortfall > 0:
            risk = "CRITICAL"
        elif headroom < 2:
            risk = "CRITICAL"
        elif headroom < 6:
            risk = "HIGH"
        elif headroom < 12:
            risk = "MODERATE"
        else:
            risk = "LOW"

        horizons.append(
            HorizonForecast(
                horizon_hours=h,
                expected_arrivals=expected_arrivals,
                expected_admissions=expected_admissions,
                expected_releases=releases,
                expected_usable_releases=usable_releases,
                projected_effective_capacity=projected,
                projected_shortfall=shortfall,
                hours_of_headroom=headroom,
                risk=risk,
            )
        )

    return ForecastResult(
        hospital_id=hospital_id,
        generated_at=now,
        surge_multiplier=surge_multiplier,
        history=history,
        projection=projection,
        horizons=horizons,
        quality=quality,
        releases_by_ward=releases_by_ward,
    )

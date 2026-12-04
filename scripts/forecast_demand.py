"""Evaluate next-day unit demand on complete daily observations."""

import argparse
import csv
import json
from datetime import date, timedelta
from math import fsum
from pathlib import Path
from statistics import linear_regression


def read_daily(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        observations = [
            (date.fromisoformat(row["date"]), int(row["units_sold"]))
            for row in csv.DictReader(stream)
        ]
    observations.sort()
    for i, (day, units) in enumerate(observations):
        if units < 0 or i and day != observations[i - 1][0] + timedelta(days=1):
            raise ValueError(
                "Supply exactly one nonnegative observation per calendar day"
            )
    return observations


def evaluate(observations, horizon=14):
    cutoff = len(observations) - horizon
    if horizon < 1 or cutoff < 28:
        raise ValueError("Need at least 28 training days and one held-out day")
    values = [units for _, units in observations]
    # Fit only on data known before the evaluation period.
    last_week, target = values[: cutoff - 7], values[7:cutoff]
    if len(set(last_week)) > 1:
        slope, intercept = linear_regression(last_week, target)
    else:
        slope, intercept = 0, fsum(target) / len(target)
    rows = []
    for day in range(cutoff, len(values)):
        lag = values[day - 7]
        rows.append(
            {
                "date": observations[day][0].isoformat(),
                "actual": values[day],
                "seasonal_naive": lag,
                "model": max(0.0, slope * lag + intercept),
            }
        )
    mae = {
        method: fsum(abs(row[method] - row["actual"]) for row in rows) / horizon
        for method in ("seasonal_naive", "model")
    }
    return {
        "training_days": cutoff,
        "test_days": horizon,
        "strategy": "rolling one-day forecasts",
        "mean_absolute_error_units": mae,
        "predictions": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Complete daily date,units_sold CSV")
    parser.add_argument("--test-days", type=int, default=14)
    args = parser.parse_args()
    print(json.dumps(evaluate(read_daily(args.csv), args.test_days), indent=2))

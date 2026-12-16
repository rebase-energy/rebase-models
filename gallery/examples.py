"""What the gallery shows for each model: a made-up day of wind speeds with the problem it
catches, and the settings it is run with."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import polars as pl

START = datetime(2026, 1, 15, tzinfo=UTC)
Values = list[float | None]


def calm_day() -> Values:
    """Every ten minutes for a day: a breeze that turns into a storm in the afternoon."""
    noise = random.Random(4)
    drift, values = 0.0, []
    for n in range(144):
        hour = n / 6
        drift = 0.8 * drift + noise.gauss(0, 0.35)
        storm = 17 * math.exp(-(((hour - 16.5) / 1.9) ** 2))
        values.append(round(max(0.3, 8 + 2.2 * math.sin((hour - 3) / 24 * 2 * math.pi) + storm + drift), 1))
    return values


def out_of_range(values: Values) -> None:
    values[20], values[21], values[62] = -1.0, -1.0, 95.4


def stuck(values: Values) -> None:
    values[45:54] = [values[45]] * 9


def spikes(values: Values) -> None:
    values[28], values[75], values[126] = 26.3, 24.8, 0.1


def missing(values: Values) -> None:
    values[36:41] = [None] * 5
    values[112] = None


def as_series(values: Values) -> pl.DataFrame:
    return pl.DataFrame(
        {"valid_time": [START + timedelta(minutes=10 * n) for n in range(len(values))], "value": values},
        schema={"valid_time": pl.Datetime("us", "UTC"), "value": pl.Float64},
    )


def day_with(*problems: Callable[[Values], None]) -> pl.DataFrame:
    values = calm_day()
    for problem in problems:
        problem(values)
    return as_series(values)


@dataclass(frozen=True)
class Example:
    problem: str
    series: pl.DataFrame
    settings: dict[str, float] = field(default_factory=dict)


EXAMPLES: dict[str, Example] = {
    "validate-values-between": Example("Range", day_with(out_of_range)),
    "validate-no-spikes": Example("Range", day_with(spikes), {"max_jump": 6}),
    "validate-no-flat-line": Example("Stuck sensor", day_with(stuck), {"minutes": 30}),
    "validate-no-gaps": Example("Completeness", day_with(missing)),
}

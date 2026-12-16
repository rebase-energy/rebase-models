"""Validate that a series does not stand still."""

from __future__ import annotations

import polars as pl
import rebase as rb


class ValidateNoFlatLine(rb.Validator):
    """Removes a value that has not changed for too long, and flags it.

    The first value of a flat line is kept: it was measured before the sensor got stuck. A
    missing value ends a flat line.
    """

    id = "no_flat_line"
    title = "Validate no flat line"
    description = "Removes the values of a sensor that is stuck."

    minutes: float = rb.setting(
        "Minutes", "How long a value may stay exactly the same before it counts as stuck.", default=30, minimum=1
    )

    def validate(self, series: pl.DataFrame, context: rb.SeriesContext) -> rb.CleaningResult:
        if not series["valid_time"].is_sorted():
            raise ValueError("the series is not in time order")
        value, time = pl.col("value"), pl.col("valid_time")
        line = value.rle_id()
        lasted = (time.last() - time.first()).over(line)
        stuck = value.is_not_null() & value.is_not_nan() & (lasted >= pl.duration(seconds=round(self.minutes * 60)))

        marked = series.with_columns(_stuck=stuck & (time > time.first().over(line)), _since=time.first().over(line))
        flags = marked.filter("_stuck").select(
            "valid_time",
            flag=pl.lit("flat-line"),
            reason=pl.format("{} unchanged since {}", value.round(2), pl.col("_since").dt.strftime("%H:%M")),
        )
        cleaned = marked.select("valid_time", value=pl.when("_stuck").then(None).otherwise(value))
        return rb.CleaningResult(cleaned=cleaned, flags=flags)

"""Validate that no values are missing."""

from __future__ import annotations

import polars as pl
import rebase as rb


class ValidateNoGaps(rb.Validator):
    """Flags where values are missing, once per gap, and leaves the series as it is.

    A value is missing when its timestamp is not there, or is there without a value. What is
    missing before the first timestamp or after the last cannot be known.
    """

    id = "no_gaps"
    title = "Validate no gaps"
    description = "Flags where values are missing. Removes nothing."

    minutes: float | None = rb.setting(
        "Minutes", "The time between two values. Not set: the most common one in the series.", minimum=0.01
    )

    def validate(self, series: pl.DataFrame, context: rb.SeriesContext) -> rb.CleaningResult:
        if series.height < 2:
            return rb.CleaningResult(cleaned=series, flags=rb.empty_flags())
        times = series["valid_time"]
        if not times.is_sorted():
            raise ValueError("the series is not in time order")
        step = round(self.minutes * 60_000_000) if self.minutes is not None else self._usual_step(times)

        expected = pl.DataFrame(
            {"valid_time": pl.datetime_range(times[0], times[-1], interval=f"{step}us", time_unit="us", eager=True)}
        )
        there = series.filter(pl.col("value").is_not_null() & pl.col("value").is_not_nan()).select("valid_time")
        marked = expected.join(there.with_columns(_there=True), on="valid_time", how="left", maintain_order="left")
        gaps = (
            marked.with_columns(_gap=pl.col("_there").is_null(), _run=pl.col("_there").is_null().rle_id())
            .filter("_gap")
            .group_by("_run", maintain_order=True)
            .agg(pl.col("valid_time").first(), _last=pl.col("valid_time").last(), _count=pl.len())
        )
        last = pl.col("_last").dt.strftime("%H:%M")
        flags = gaps.select(
            "valid_time",
            flag=pl.lit("gap"),
            reason=pl.when(pl.col("_count") == 1)
            .then(pl.lit("1 value missing"))
            .otherwise(pl.format("{} values missing, the last at {}", "_count", last)),
        )
        return rb.CleaningResult(cleaned=series, flags=flags)

    @staticmethod
    def _usual_step(times: pl.Series) -> int:
        steps = times.diff().drop_nulls().dt.total_microseconds()
        usual = steps.filter(steps > 0).mode().min()
        if usual is None:
            raise ValueError("every value has the same timestamp")
        return int(usual)  # ty: ignore[invalid-argument-type]

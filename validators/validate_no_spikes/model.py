"""Validate that a series has no single values far from their neighbours."""

from __future__ import annotations

import polars as pl
import rebase as rb


class ValidateNoSpikes(rb.Validator):
    """Removes a value that jumps away from the one before and back again, and flags it.

    Both jumps must be larger than ``max_jump`` and go in opposite directions, so a real
    change of level is left alone. Missing values and spikes already found are passed over: the
    neighbours are the closest values that are kept. The first and the last are not judged.
    """

    id = "no_spikes"
    title = "Validate no spikes"
    description = "Removes single values that jump away from both their neighbours."

    max_jump: float | None = rb.setting(
        "Largest jump",
        "How far a value may be from both its neighbours. Has to be given.",
        minimum=0,
        in_quantity_unit=True,
    )

    def validate(self, series: pl.DataFrame, context: rb.SeriesContext) -> rb.CleaningResult:
        if self.max_jump is None:
            raise ValueError('"max_jump" has to be given: what counts as a spike depends on the series')
        if not series["valid_time"].is_sorted():
            raise ValueError("the series is not in time order")

        # In time order, against the last value that was kept: a value right after a spike must
        # not be judged by the spike.
        present = series.with_row_index("_row").filter(pl.col("value").is_not_null() & pl.col("value").is_not_nan())
        rows, values = present["_row"].to_list(), present["value"].to_list()
        spikes: list[int] = []
        reasons: list[str] = []
        before = values[0] if values else None
        for row, value, after in zip(rows[1:], values[1:], values[2:], strict=False):
            up, down = value - before, value - after
            if min(abs(up), abs(down)) > self.max_jump and (up > 0) == (down > 0):
                spikes.append(row)
                reasons.append(f"{value:.2f} between {before:.2f} and {after:.2f}")
            else:
                before = value

        flags = series[spikes].select("valid_time", flag=pl.lit("spike"), reason=pl.Series(reasons, dtype=pl.String))
        removed = pl.int_range(pl.len()).is_in(spikes)
        cleaned = series.with_columns(value=pl.when(removed).then(None).otherwise(pl.col("value")))
        return rb.CleaningResult(cleaned=cleaned, flags=flags)

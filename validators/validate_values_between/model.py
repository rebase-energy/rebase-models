"""Validate that values lie between a minimum and a maximum."""

from __future__ import annotations

import polars as pl
import rebase as rb


class ValidateValuesBetween(rb.Validator):
    """Removes values outside the limits (both inclusive) and flags them.

    A limit that is not given is the quantity's own physical limit. A side without either is
    not checked. Missing values are left alone: they are not outside the limits.
    """

    id = "bounds"
    title = "Validate values between"
    description = "Removes values below a minimum or above a maximum."

    min_value: float | None = rb.setting(
        "Minimum", "Values below it are removed. Not set: the quantity's own minimum.", in_quantity_unit=True
    )
    max_value: float | None = rb.setting(
        "Maximum", "Values above it are removed. Not set: the quantity's own maximum.", in_quantity_unit=True
    )

    def validate(self, series: pl.DataFrame, context: rb.SeriesContext) -> rb.CleaningResult:
        quantity = context.quantity
        low = self.min_value if self.min_value is not None else quantity.minimum
        high = self.max_value if self.max_value is not None else quantity.maximum
        if low is not None and high is not None and low > high:
            raise ValueError(f"the minimum {low} is above the maximum {high}, so no value could pass")

        value = pl.col("value")
        present = value.is_not_null() & value.is_not_nan()
        too_low = present & (value < low) if low is not None else pl.lit(False)
        too_high = present & (value > high) if high is not None else pl.lit(False)
        unit = f" {quantity.unit}" if quantity.unit else ""
        reason = (
            pl.when(too_low)
            .then(pl.format("{} is below the minimum {}", value.round(2), pl.lit(f"{low}{unit}")))
            .otherwise(pl.format("{} is above the maximum {}", value.round(2), pl.lit(f"{high}{unit}")))
        )

        outside = too_low | too_high
        flags = series.filter(outside).select("valid_time", flag=pl.lit("out-of-bounds"), reason=reason)
        cleaned = series.with_columns(value=pl.when(outside).then(None).otherwise(value))
        return rb.CleaningResult(cleaned=cleaned, flags=flags)

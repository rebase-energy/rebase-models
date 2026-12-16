from __future__ import annotations

from datetime import UTC, datetime, timedelta

import polars as pl
import rebase as rb

from .model import ValidateNoGaps

START = datetime(2026, 1, 1, tzinfo=UTC)


def make_series(values: list[float | None], minutes: list[int] | None = None) -> pl.DataFrame:
    minutes = minutes if minutes is not None else [10 * n for n in range(len(values))]
    return pl.DataFrame(
        {"valid_time": [START + timedelta(minutes=n) for n in minutes], "value": values},
        schema={"valid_time": pl.Datetime("us", "UTC"), "value": pl.Float64},
    )


def run(model: rb.Validator, series: pl.DataFrame) -> rb.StepOutcome:
    return rb.ModelChain([model]).run(series)[0]


def cleaned(outcome: rb.StepOutcome) -> list[float | None]:
    assert outcome.result is not None, outcome.reason
    return outcome.result.cleaned["value"].to_list()


def found(outcome: rb.StepOutcome) -> list[tuple[str, str]]:
    assert outcome.result is not None, outcome.reason
    flags = outcome.result.flags
    return list(zip(flags["valid_time"].dt.strftime("%H:%M"), flags["reason"], strict=True))


def test_the_readme_example() -> None:
    series = make_series([8.1, 8.3, None, 8.0, None, 7.9], [0, 10, 40, 50, 60, 70])
    outcome = run(ValidateNoGaps(), series)
    assert found(outcome) == [("00:20", "3 values missing, the last at 00:40"), ("01:00", "1 value missing")]
    assert outcome.result is not None
    assert outcome.result.cleaned.equals(series)


def test_a_full_series_has_no_flags() -> None:
    assert run(ValidateNoGaps(), make_series([1, 2, 3])).flagged == 0


def test_the_time_between_values_can_be_given() -> None:
    hourly = make_series([1, 2, 3], [0, 60, 120])
    assert run(ValidateNoGaps(), hourly).flagged == 0
    assert found(run(ValidateNoGaps(minutes=30), hourly)) == [
        ("00:30", "1 value missing"),
        ("01:30", "1 value missing"),
    ]


def test_a_value_that_is_not_a_number_is_missing() -> None:
    assert run(ValidateNoGaps(), make_series([1, float("nan"), 3])).flagged == 1


def test_too_little_to_judge() -> None:
    assert run(ValidateNoGaps(), make_series([])).flagged == 0
    assert run(ValidateNoGaps(), make_series([1])).flagged == 0


def test_a_series_out_of_order_fails_the_step() -> None:
    assert run(ValidateNoGaps(), make_series([1, 2], [10, 0])).status == "failed"

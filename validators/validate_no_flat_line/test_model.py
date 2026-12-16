from __future__ import annotations

from datetime import UTC, datetime, timedelta

import polars as pl
import rebase as rb

from .model import ValidateNoFlatLine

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
    outcome = run(ValidateNoFlatLine(minutes=30), make_series([7.1, 7.4, 7.4, 7.4, 7.4, 7.9]))
    assert cleaned(outcome) == [7.1, 7.4, None, None, None, 7.9]
    assert found(outcome) == [
        ("00:20", "7.4 unchanged since 00:10"),
        ("00:30", "7.4 unchanged since 00:10"),
        ("00:40", "7.4 unchanged since 00:10"),
    ]


def test_a_shorter_one_is_left_alone() -> None:
    assert run(ValidateNoFlatLine(minutes=30), make_series([7.4, 7.4, 7.4, 7.9])).flagged == 0


def test_the_same_value_at_another_time_is_not_part_of_it() -> None:
    outcome = run(ValidateNoFlatLine(minutes=10), make_series([5, 5, 6, 5, 6, 6]))
    assert cleaned(outcome) == [5, None, 6, 5, 6, None]


def test_a_missing_value_ends_a_flat_line() -> None:
    assert run(ValidateNoFlatLine(minutes=30), make_series([5, 5, None, 5, 5])).flagged == 0
    assert run(ValidateNoFlatLine(minutes=10), make_series([None, None, None])).flagged == 0


def test_it_goes_by_time_and_not_by_the_number_of_values() -> None:
    assert cleaned(run(ValidateNoFlatLine(minutes=60), make_series([5, 5], [0, 60]))) == [5, None]


def test_a_series_out_of_order_fails_the_step() -> None:
    outcome = run(ValidateNoFlatLine(), make_series([1, 2], [10, 0]))
    assert (outcome.status, outcome.reason) == ("failed", "ValueError: the series is not in time order")


def test_an_empty_series() -> None:
    assert run(ValidateNoFlatLine(), make_series([])).status == "ran"

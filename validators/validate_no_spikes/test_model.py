from __future__ import annotations

from datetime import UTC, datetime, timedelta

import polars as pl
import rebase as rb

from .model import ValidateNoSpikes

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
    outcome = run(ValidateNoSpikes(max_jump=8), make_series([8.1, 24, 8.4, 18, 19]))
    assert cleaned(outcome) == [8.1, None, 8.4, 18, 19]
    assert found(outcome) == [("00:10", "24.00 between 8.10 and 8.40")]


def test_a_dip_counts_as_well() -> None:
    assert cleaned(run(ValidateNoSpikes(max_jump=5), make_series([10, 0, 11]))) == [10, None, 11]


def test_a_steady_climb_is_not_a_spike() -> None:
    assert run(ValidateNoSpikes(max_jump=5), make_series([0, 10, 20, 30])).flagged == 0


def test_the_neighbours_are_the_closest_values_there_are() -> None:
    assert cleaned(run(ValidateNoSpikes(max_jump=5), make_series([1, None, 20, float("nan"), 2])))[2] is None


def test_the_first_and_the_last_value_are_not_judged() -> None:
    assert run(ValidateNoSpikes(max_jump=5), make_series([50, 1, 50])).flagged == 1
    assert run(ValidateNoSpikes(max_jump=5), make_series([50, 1])).flagged == 0


def test_the_largest_jump_has_to_be_given() -> None:
    outcome = run(ValidateNoSpikes(), make_series([1, 2]))
    assert outcome.status == "failed"
    assert '"max_jump" has to be given' in str(outcome.reason)


def test_two_spikes_with_one_good_value_between() -> None:
    assert cleaned(run(ValidateNoSpikes(max_jump=5), make_series([8, 30, 8, 30, 8]))) == [8, None, 8, None, 8]


def test_nothing_to_judge() -> None:
    assert run(ValidateNoSpikes(max_jump=5), make_series([])).status == "ran"
    assert run(ValidateNoSpikes(max_jump=5), make_series([None, None])).flagged == 0

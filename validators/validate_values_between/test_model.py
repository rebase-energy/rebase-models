from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import polars as pl
import pytest
import rebase as rb

from .model import ValidateValuesBetween


def make_series(values: list[float | None]) -> pl.DataFrame:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return pl.DataFrame(
        {"valid_time": [start + timedelta(minutes=10 * n) for n in range(len(values))], "value": values},
        schema={"valid_time": pl.Datetime("us", "UTC"), "value": pl.Float64},
    )


def run(values: list[float | None], quantity: rb.Quantity | str | None = None, **limits: Any) -> rb.StepOutcome:
    return rb.ModelChain([ValidateValuesBetween(**limits)], quantity=quantity).run(make_series(values))[0]


def test_the_readme_example() -> None:
    outcome = run([8.1, -1.0, 95.4, None], "wind-speed")
    assert outcome.result is not None
    assert outcome.result.cleaned["value"].to_list() == [8.1, None, None, None]
    assert outcome.result.flags["flag"].to_list() == ["out-of-bounds", "out-of-bounds"]
    assert outcome.result.flags["reason"].to_list() == [
        "-1.0 is below the minimum 0.0 m/s",
        "95.4 is above the maximum 70.0 m/s",
    ]


def test_limits_are_inclusive_and_go_before_the_quantitys_own() -> None:
    outcome = run([2, 1.9, 30, 30.1], "wind-speed", min_value=2, max_value=30)
    assert outcome.result is not None
    assert outcome.result.cleaned["value"].to_list() == [2, None, 30, None]


def test_one_limit_alone() -> None:
    outcome = run([-500, 5, 11], max_value=10)
    assert outcome.result is not None
    assert outcome.result.cleaned["value"].to_list() == [-500, 5, None]
    assert outcome.result.flags["reason"].to_list() == ["11.0 is above the maximum 10.0"]


def test_without_any_limit_nothing_is_removed() -> None:
    outcome = run([-500, 5000])
    assert (outcome.status, outcome.flagged) == ("ran", 0)


def test_missing_values_are_not_flagged() -> None:
    assert run([None, float("nan")], "wind-speed").flagged == 0
    assert run([], "wind-speed").flagged == 0


def test_a_minimum_above_the_maximum_fails_the_step() -> None:
    outcome = run([1], min_value=5, max_value=2)
    assert outcome.status == "failed"
    assert "no value could pass" in str(outcome.reason)


@pytest.mark.parametrize("limits", [{"min_value": "low"}, {"maximum": 3}])
def test_a_setting_that_does_not_fit_is_refused(limits: dict) -> None:
    with pytest.raises(ValueError):
        ValidateValuesBetween(**limits)

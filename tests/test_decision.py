"""The decision about a friction point must agree with the loss it was found with."""
from types import SimpleNamespace

import pytest

from agent import core, decide, decision


@pytest.fixture(scope="module")
def findings():
    return core.run(core.generate(7))["findings"]


def test_closing_the_whole_gap_wins_back_exactly_the_reported_loss(findings):
    for f in findings:
        d = decision.build(f, 4)
        at = SimpleNamespace(gap=f["others"] - f["pass_rate"], closed=1.0, quick=1.0, profit=core.ORDER_VALUE)
        ship = next(c for c in d.choices if c.key == "ship")
        horizon = max(12, f["test_weeks"] + 8)
        assert ship.value(at) == pytest.approx(f["lost_revenue_per_week"] * (horizon - 2) - decision.SHIP_COST)


def test_an_untested_redesign_is_never_suggested(findings):
    for f in findings:
        x = decide.solve(decision.build(f, 4))
        assert x.best.choice.key != "ship" and next(r for r in x.rows if r.choice.key == "ship").choice.breaks


def test_a_failed_test_costs_less_than_a_failed_launch(findings):
    choices = {c.key: c for c in decision.build(findings[0], 4).choices}
    bad = SimpleNamespace(gap=0.2, closed=-0.4, quick=0.0, profit=40.0)
    assert choices["ship"].value(bad) < choices["test"].value(bad) < 0

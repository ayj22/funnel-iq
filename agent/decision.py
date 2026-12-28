"""What to do about one friction point, sized from the sessions that reached it."""
from __future__ import annotations

import math

import numpy as np

from agent import core
from agent.decide import EDGE, Choice, Decision, Input, Test

TEST_COST, SHIP_COST, QUICK_COST = 7_500.0, 6_000.0, 1_500.0      # assumed cost of each piece of work


def build(finding: dict, weeks: float) -> Decision:
    n1, n0, p1, p0 = finding["visitors"], finding["other_visitors"], finding["pass_rate"], finding["others"]
    gap = p0 - p1
    noise = EDGE * math.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    length = finding["test_weeks"]
    horizon = max(12, length + 8)
    weekly = lambda d: n1 / weeks * d.gap * finding["onward"] * d.profit       # profit a week if the whole gap were closed
    # half the visitors see the redesign during the test; afterwards everyone does, but only if it helped
    after_test = lambda d: weekly(d) * d.closed * (0.5 * length + np.where(np.asarray(d.closed) > 0, horizon - length, 0)) - TEST_COST
    where, step = " ".join(finding["filters"].values()) + " shoppers", finding["step"]
    before, after = step.split(" to ")
    return Decision(
        f"funnel {where} {step}", f"What should we do about {where} lost between {before} and {after}?", "Head of Digital", "At the next release",
        f"over {horizon} weeks", "Win back lost orders without making the step worse for anyone",
        [Input("gap", "How far this group falls behind", max(0.0, gap - noise), gap, gap + noise, "share", f"{n1 + n0:,} sessions that reached this step", 3, ceiling=1.0),
         Input("closed", "Share of the gap a redesign closes", 0.10, 0.45, 0.80, "share", floor=-0.5, ceiling=1.0),
         Input("quick", "Share of the gap quick fixes close", 0.03, 0.15, 0.35, "share", ceiling=1.0),
         Input("profit", "Profit per order", 0.38 * core.ORDER_VALUE, 0.45 * core.ORDER_VALUE, 0.52 * core.ORDER_VALUE, "money")],
        [Choice("keep", "Leave it", lambda d: 0.0),
         Choice("quick", "Fix known faults only: errors, speed, wording", lambda d: weekly(d) * d.quick * (horizon - 2) - QUICK_COST, QUICK_COST, 14, "Within a day"),
         Choice("test", f"Test a redesign on half of this group for {length} weeks", after_test, TEST_COST, 7 * length, "Within an hour"),
         Choice("ship", "Give everyone the redesign now", lambda d: weekly(d) * d.closed * (horizon - 2) - SHIP_COST, SHIP_COST, 28, "Within a day",
                "Changes must be tested first")],
        [Test("closed", "Watch 8 shoppers from this group use the new design", 1_200, 5), Test("quick", "Read the error log and page speed for this group", 200, 2)],
        [("The redesign makes it worse", {"closed": -2.4}), ("The gap is smaller than it looks", {"gap": -2.5}), ("Quick fixes do most of the work", {"quick": 2, "closed": -1}),
         ("Orders are worth more this season", {"profit": 2})],
        ["Quick fixes", "Redesign", "Who sees it"], ["Shoppers who pass this step", "Completed orders"], "Profit won back",
        ["Phone updates", "payment provider faults", "traffic mix"],
        ["A redesign is tested before everyone gets it", f"A test needs {finding['test_visitors_per_group']:,} visitors in each group", "Stop at once if other groups fall"],
        ["A test delays the full benefit until it ends.", "A gap shows where to look, not why it happens."],
        [f"Share of {where} going from {step}", "Errors at this step, every day"])

"""Journey friction: find the segment and step that lose the most orders, and size the test that would prove a fix."""
from __future__ import annotations

import math
from itertools import combinations

import numpy as np
import pandas as pd

from agent.common import DataError, require

NAME = "Funnel IQ"
STEPS = ("view", "cart", "checkout", "payment", "order")
DIMENSIONS = {"device": ("mobile", "desktop"), "channel": ("email", "search", "social"),
              "fulfilment": ("ship", "pickup")}
COLUMNS = ("session_id", *DIMENSIONS, "furthest_step")
PASS = (0.35, 0.60, 0.70, 0.85)
ORDER_VALUE = 90.0


def planted(seed: int) -> list[tuple[dict, int]]:
    """Two friction points, different for each seed."""
    rng = np.random.default_rng(seed + 10_000)
    out = []
    for step in rng.choice(3, 2, replace=False):
        a, b = sorted(rng.choice(len(DIMENSIONS), 2, replace=False))
        names = list(DIMENSIONS)
        out.append(({names[i]: str(rng.choice(DIMENSIONS[names[i]])) for i in (a, b)}, int(step) + 1))
    return out


def generate(seed: int = 7, n: int = 120_000, friction: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    f = pd.DataFrame({"session_id": np.arange(n),
                      **{d: rng.choice(v, n) for d, v in DIMENSIONS.items()}})
    reached = np.zeros(n, dtype=int)
    alive = np.ones(n, dtype=bool)
    for step, rate in enumerate(PASS):
        p = np.full(n, rate)
        for segment, at in planted(seed) if friction else []:
            if at == step:
                mask = np.logical_and.reduce([(f[d] == v).to_numpy() for d, v in segment.items()])
                p[mask] *= 0.75
        alive &= rng.random(n) < p
        reached[alive] = step + 1
    f["furthest_step"] = [STEPS[i] for i in reached]
    return f


def _segments():
    for size in (1, 2):
        for dims in combinations(DIMENSIONS, size):
            grid = [{}]
            for d in dims:
                grid = [{**g, d: v} for g in grid for v in DIMENSIONS[d]]
            yield from grid


def _sample_size(base: float, target: float) -> int:
    """Per group, 5% two-sided significance and 80% power."""
    pooled = (base + target) / 2
    top = 1.96 * math.sqrt(2 * pooled * (1 - pooled)) + 0.8416 * math.sqrt(base * (1 - base) + target * (1 - target))
    return math.ceil((top / (target - base)) ** 2)


def run(frame: pd.DataFrame, weeks: float = 4, min_gap: float = 0.08) -> dict:
    f = require(frame, COLUMNS, at_least=5_000)
    if not f["furthest_step"].isin(STEPS).all():
        raise DataError("furthest_step must be one of " + ", ".join(STEPS))
    for d, allowed in DIMENSIONS.items():
        if not f[d].isin(allowed).all():
            raise DataError(f"{d} must be one of " + ", ".join(allowed))
    if not weeks > 0:
        raise DataError("The data must cover more than 0 weeks.")
    reached = f["furthest_step"].map({s: i for i, s in enumerate(STEPS)}).to_numpy()
    masks = [(s, np.logical_and.reduce([(f[d] == v).to_numpy() for d, v in s.items()])) for s in _segments()]
    used = [np.zeros(len(f), dtype=bool) for _ in PASS]  # sessions already explained, per step
    tests = len(masks) * len(PASS)
    findings = []
    while len(findings) < 5:
        best = None
        for step in range(len(PASS)):
            pool = (reached >= step) & ~used[step]
            for segment, mask in masks:
                inside, outside = pool & mask, pool & ~mask
                n1, n0 = int(inside.sum()), int(outside.sum())
                if min(n1, n0) < 200:
                    continue
                p1 = float((reached[inside] > step).mean())
                p0 = float((reached[outside] > step).mean())
                if p0 <= 0 or p0 >= 1 or (p0 - p1) / p0 < min_gap:
                    continue
                pooled = (p1 * n1 + p0 * n0) / (n1 + n0)
                z = (p0 - p1) / math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n0))
                if 0.5 * math.erfc(z / math.sqrt(2)) * tests > 0.01:  # corrected for every segment looked at
                    continue
                onward = np.prod([(reached[reached >= s] > s).mean() for s in range(step + 1, len(PASS))]) \
                    if step + 1 < len(PASS) else 1.0
                lost = n1 * (p0 - p1) * onward
                # strongest evidence first: ranking by orders lost ties a narrow segment with the broader ones containing it
                if best is None or z > best[0]:
                    best = (z, lost, step, segment, mask, p1, p0, n1)
        if best is None:
            break
        _, lost, step, segment, mask, p1, p0, n1 = best
        used[step] |= mask
        per_group = _sample_size(p1, p1 + (p0 - p1) / 2)
        findings.append({"segment": ", ".join(f"{k}={v}" for k, v in segment.items()),
                         "step": f"{STEPS[step]} to {STEPS[step + 1]}", "step_index": step, "filters": segment,
                         "pass_rate": p1, "others": p0, "lost_revenue_per_week": lost * ORDER_VALUE / weeks,
                         "test_visitors_per_group": per_group,
                         "test_weeks": max(2, math.ceil(2 * per_group / (n1 / weeks)))})  # never under two full weeks
    findings.sort(key=lambda x: -x["lost_revenue_per_week"])
    table = pd.DataFrame(findings)
    facts = [f"{len(findings)} friction points in {len(f):,} sessions"]
    facts += [f"{x['segment']} at {x['step']}: {x['pass_rate']:.0%} continue against {x['others']:.0%} of others, about "
              f"${x['lost_revenue_per_week']:,.0f} of orders a week; test needs {x['test_weeks']} weeks" for x in findings]
    item = (f"Test a fix for {findings[0]['segment']} at {findings[0]['step']}" if findings else "No test proposed")
    return {"table": table, "findings": findings, "facts": facts, "item": item}


def _matches(finding: dict, truth) -> bool:
    segment, step = truth
    return finding["step_index"] == step and finding["filters"] == segment


def evaluate(seeds) -> list[tuple[str, str]]:
    hit = total = extra = quiet = 0
    seeds = list(seeds)
    for seed in seeds:
        found = run(generate(seed))["findings"]
        for truth in planted(seed):
            total += 1
            hit += any(_matches(x, truth) for x in found)
        extra += sum(not any(_matches(x, t) for t in planted(seed)) for x in found)
        quiet += not run(generate(seed, friction=False))["findings"]
    return [("Planted friction found, exact segment and step", f"{hit} of {total}"),
            ("Other findings reported", f"{extra} across {len(seeds)} runs"),
            ("Runs with no friction that stayed quiet", f"{quiet} of {len(seeds)}")]

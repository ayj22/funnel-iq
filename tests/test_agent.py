import pytest

from agent import common, core
from agent.common import DataError


def test_planted_friction_is_found():
    found = core.run(core.generate(100))["findings"]
    assert all(any(f["filters"] == s and f["step_index"] == step for f in found) for s, step in core.planted(100))


def test_clean_data_gives_no_findings():
    r = core.run(core.generate(7, friction=False))
    assert not r["findings"] and r["item"] == "No test proposed"


def test_unknown_values_are_refused():
    f = core.generate(7, n=6_000)
    for bad in (f.assign(device="tablet"), f.assign(furthest_step="done"), f.head(10)):
        with pytest.raises(DataError):
            core.run(bad)


class Fake:
    def __init__(self, headline):
        self.headline = headline

    def ask_json(self, *_):
        return {"headline": self.headline, "points": []}


def test_brief_rejects_invented_figures():
    assert common.brief(Fake("Sales rose 999%"), ["Sales were 5"])["source"] == "template"
    assert common.brief(Fake("Sales were 5"), ["Sales were 5"])["source"] == "model"


def test_a_decision_needs_a_name_and_a_reason_to_reject(tmp_path):
    log = tmp_path / "log.jsonl"
    for decision, who in (("approved", " "), ("rejected", "Sam")):
        with pytest.raises(ValueError):
            common.record("a", "item", decision, who, "", log)
    common.record("a", "item", "approved", "Sam", "", log)
    assert len(common.history("a", log)) == 1

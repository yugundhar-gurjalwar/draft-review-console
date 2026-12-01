import pytest

from app.llm import LLMError, MockLLM, parse_meta

ITEM = {"title": "t", "body": "b", "priority": "normal"}
POLICY = {"policy_id": "POL-REG-2026-001", "body": "x", "status": "current", "effective_date": "2026-01-01"}


class Flaky(MockLLM):
    """Returns bad output first, then a valid object, to exercise the retry path."""

    def __init__(self, bad):
        super().__init__(delay=0)
        self.bad = list(bad)
        self.calls = 0

    def raw_meta(self, item, policy, answer):
        self.calls += 1
        if self.bad:
            return self.bad.pop(0)
        return super().raw_meta(item, policy, answer)


def test_retries_on_invalid_json_then_succeeds():
    llm = Flaky(["not json at all", '{"cited_policy_id": "bad", "confidence": 2, "needs_escalation": false}'])
    meta = parse_meta(llm, ITEM, POLICY, "answer")
    assert llm.calls == 3
    assert meta.cited_policy_id == "POL-REG-2026-001"


def test_gives_up_after_max_attempts():
    llm = Flaky(["{}", "{}", "{}", "{}"])
    with pytest.raises(LLMError):
        parse_meta(llm, ITEM, POLICY, "answer")
    assert llm.calls == 3


def test_confidence_must_be_between_0_and_1():
    llm = Flaky(['{"cited_policy_id": "POL-REG-2026-001", "confidence": 1.5, "needs_escalation": false}'])
    assert parse_meta(llm, ITEM, POLICY, "a").confidence == 0.91

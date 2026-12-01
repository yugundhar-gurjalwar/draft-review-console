import json


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = block.split("\n")
        events.append((lines[0].removeprefix("event: "), json.loads(lines[1].removeprefix("data: "))))
    return events


def stream(client, item_id):
    resp = client.post(f"/api/items/{item_id}/draft/stream")
    assert resp.status_code == 200
    return parse_sse(resp.text)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_items_seeded_and_urgent_first(client):
    items = client.get("/api/items").json()
    assert len(items) == 8
    assert items[0]["priority"] == "urgent"
    assert all(i["status"] == "pending" for i in items)


def test_stream_produces_tokens_then_final(client):
    events = stream(client, 3)
    kinds = [k for k, _ in events]
    assert kinds[-1] == "final"
    assert kinds.count("token") > 5
    final = events[-1][1]
    assert final["cited_policy_id"] == "POL-REG-2026-001"
    assert final["needs_escalation"] is False
    assert client.get("/api/items/3").json()["item"]["status"] == "drafted"


def test_expired_policy_is_flagged_and_escalated(client):
    final = stream(client, 2)[-1][1]  # item 2 is linked to the expired 2025 policy
    assert final["cited_policy_id"] == "POL-FIN-2025-001"
    assert final["needs_escalation"] is True
    assert any("expired" in w for w in final["warnings"])
    assert any("Low confidence" in w for w in final["warnings"])  # mock gives 0.42 for expired policies
    assert len(final["warnings"]) == 2


def test_approve_flow_and_history(client):
    stream(client, 3)
    r = client.post("/api/items/3/decision", json={"action": "approve", "reviewer": "asha"})
    assert r.status_code == 200
    detail = client.get("/api/items/3").json()
    assert detail["item"]["status"] == "approved"
    assert len(detail["decisions"]) == 1
    assert detail["decisions"][0]["final_text"] == detail["draft"]["answer"]


def test_edit_requires_text_and_reject_requires_reason(client):
    stream(client, 3)
    assert client.post("/api/items/3/decision", json={"action": "edit"}).status_code == 422
    assert client.post("/api/items/3/decision", json={"action": "reject"}).status_code == 422
    r = client.post("/api/items/3/decision", json={"action": "edit", "final_text": "Better text."})
    assert r.status_code == 200
    assert client.get("/api/items/3").json()["item"]["status"] == "edited"


def test_cannot_decide_before_draft_or_twice(client):
    assert client.post("/api/items/3/decision", json={"action": "approve"}).status_code == 409
    stream(client, 3)
    client.post("/api/items/3/decision", json={"action": "approve"})
    assert client.post("/api/items/3/decision", json={"action": "approve"}).status_code == 409


def test_reject_then_regenerate_creates_new_version(client):
    stream(client, 3)
    client.post("/api/items/3/decision", json={"action": "reject", "reason": "Too long"})
    assert client.get("/api/items/3").json()["item"]["status"] == "rejected"
    stream(client, 3)
    detail = client.get("/api/items/3").json()
    assert detail["draft"]["version"] == 2
    assert len(detail["decisions"]) == 1  # history preserved


def test_finalized_item_cannot_be_redrafted(client):
    stream(client, 3)
    client.post("/api/items/3/decision", json={"action": "approve"})
    assert client.post("/api/items/3/draft/stream").status_code == 409


def test_unknown_item_404(client):
    assert client.get("/api/items/999").status_code == 404


def test_stats(client):
    stream(client, 3)
    client.post("/api/items/3/decision", json={"action": "approve"})
    stream(client, 4)
    client.post("/api/items/4/decision", json={"action": "edit", "final_text": "x"})
    s = client.get("/api/stats").json()
    assert s["approval_rate"] == 0.5 and s["edit_rate"] == 0.5


def test_confident_draft_has_no_warnings(client):
    final = stream(client, 3)[-1][1]
    assert final["warnings"] == []


def _force_confidence(monkeypatch, value):
    import json

    from app.llm import MockLLM

    monkeypatch.setattr(
        MockLLM,
        "raw_meta",
        lambda self, item, policy, answer: json.dumps(
            {"cited_policy_id": policy["policy_id"], "confidence": value, "needs_escalation": False}
        ),
    )


def test_confidence_exactly_at_threshold_is_not_flagged(client, monkeypatch):
    _force_confidence(monkeypatch, 0.5)
    final = stream(client, 3)[-1][1]
    assert final["warnings"] == [] and final["needs_escalation"] is False


def test_confidence_just_below_threshold_forces_escalation(client, monkeypatch):
    _force_confidence(monkeypatch, 0.49)
    final = stream(client, 3)[-1][1]
    assert final["needs_escalation"] is True
    assert final["warnings"] == ["Low confidence (49%)"]

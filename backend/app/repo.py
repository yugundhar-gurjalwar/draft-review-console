"""All SQL lives here so the routes stay thin."""
import json
from typing import Optional


def row(r) -> Optional[dict]:
    return dict(r) if r is not None else None


def list_items(conn, status: Optional[str] = None) -> list[dict]:
    sql = (
        "SELECT i.*, p.status AS policy_status FROM items i "
        "JOIN policies p ON p.policy_id = i.policy_id"
    )
    params: tuple = ()
    if status:
        sql += " WHERE i.status = ?"
        params = (status,)
    sql += " ORDER BY CASE i.priority WHEN 'urgent' THEN 0 ELSE 1 END, i.item_id"
    return [dict(r) for r in conn.execute(sql, params)]


def get_item(conn, item_id: int) -> Optional[dict]:
    return row(
        conn.execute(
            "SELECT i.*, p.status AS policy_status FROM items i "
            "JOIN policies p ON p.policy_id = i.policy_id WHERE i.item_id = ?",
            (item_id,),
        ).fetchone()
    )


def get_policy(conn, policy_id: str) -> Optional[dict]:
    return row(conn.execute("SELECT * FROM policies WHERE policy_id = ?", (policy_id,)).fetchone())


def latest_draft(conn, item_id: int) -> Optional[dict]:
    d = row(conn.execute("SELECT * FROM drafts WHERE item_id = ? ORDER BY version DESC LIMIT 1", (item_id,)).fetchone())
    if d:
        d["warnings"] = json.loads(d["warnings"])
        d["needs_escalation"] = bool(d["needs_escalation"])
    return d


def decisions_for(conn, item_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM decisions WHERE item_id = ? ORDER BY decision_id", (item_id,))]


def save_draft(conn, item_id: int, answer: str, meta, warnings: list[str], model: str) -> dict:
    version = conn.execute("SELECT COALESCE(MAX(version), 0) + 1 FROM drafts WHERE item_id = ?", (item_id,)).fetchone()[0]
    cur = conn.execute(
        "INSERT INTO drafts (item_id, version, answer, cited_policy_id, confidence, needs_escalation, warnings, model) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (item_id, version, answer, meta["cited_policy_id"], meta["confidence"], int(meta["needs_escalation"]), json.dumps(warnings), model),
    )
    conn.execute("UPDATE items SET status = 'drafted' WHERE item_id = ?", (item_id,))
    return latest_draft(conn, item_id) | {"draft_id": cur.lastrowid}


def save_decision(conn, item_id: int, draft_id: int, action: str, final_text, reason, reviewer: str) -> dict:
    new_status = {"approve": "approved", "edit": "edited", "reject": "rejected"}[action]
    cur = conn.execute(
        "INSERT INTO decisions (item_id, draft_id, action, final_text, reason, reviewer) VALUES (?,?,?,?,?,?)",
        (item_id, draft_id, action, final_text, reason, reviewer),
    )
    conn.execute("UPDATE items SET status = ? WHERE item_id = ?", (new_status, item_id))
    return row(conn.execute("SELECT * FROM decisions WHERE decision_id = ?", (cur.lastrowid,)).fetchone())


def stats(conn) -> dict:
    counts = {r["status"]: r["n"] for r in conn.execute("SELECT status, COUNT(*) AS n FROM items GROUP BY status")}
    actions = {r["action"]: r["n"] for r in conn.execute("SELECT action, COUNT(*) AS n FROM decisions GROUP BY action")}
    total_decisions = sum(actions.values())
    return {
        "items_by_status": counts,
        "decisions_by_action": actions,
        "approval_rate": round(actions.get("approve", 0) / total_decisions, 3) if total_decisions else None,
        "edit_rate": round(actions.get("edit", 0) / total_decisions, 3) if total_decisions else None,
    }

import json
from contextlib import asynccontextmanager
from typing import Iterator, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from . import repo
from .db import get_conn, init_db
from .llm import LLMError, get_llm, parse_meta
from .schemas import DecisionIn

# Drafts the model itself is unsure about are always escalated to a human.
LOW_CONFIDENCE_THRESHOLD = 0.5


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Draft Review Console", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/items")
def list_items(status: Optional[str] = None):
    with get_conn() as conn:
        return repo.list_items(conn, status)


@app.get("/api/items/{item_id}")
def get_item(item_id: int):
    with get_conn() as conn:
        item = repo.get_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Item not found")
        return {
            "item": item,
            "policy": repo.get_policy(conn, item["policy_id"]),
            "draft": repo.latest_draft(conn, item_id),
            "decisions": repo.decisions_for(conn, item_id),
        }


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.post("/api/items/{item_id}/draft/stream")
def stream_draft(item_id: int):
    with get_conn() as conn:
        item = repo.get_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Item not found")
        if item["status"] in ("approved", "edited"):
            raise HTTPException(409, "Item is already finalized")
        policy = repo.get_policy(conn, item["policy_id"])

    try:
        llm = get_llm()
    except LLMError as exc:
        raise HTTPException(503, str(exc))

    def events() -> Iterator[str]:
        parts: list[str] = []
        try:
            for token in llm.stream_answer(item, policy):
                parts.append(token)
                yield sse("token", {"text": token})
            answer = "".join(parts).strip()
            meta = parse_meta(llm, item, policy, answer)

            # Server-side guardrails: never trust the model's own claims about its citation.
            warnings: list[str] = []
            cited = None
            with get_conn() as conn:
                cited = repo.get_policy(conn, meta.cited_policy_id)
            data = meta.model_dump()
            if cited is None:
                warnings.append(f"Cited policy {meta.cited_policy_id} does not exist")
                data["needs_escalation"] = True
            elif cited["status"] == "expired":
                warnings.append(f"Cited policy {cited['policy_id']} is expired")
                data["needs_escalation"] = True

            if data["confidence"] < LOW_CONFIDENCE_THRESHOLD:
                warnings.append(f"Low confidence ({data['confidence']:.0%})")
                data["needs_escalation"] = True

            with get_conn() as conn:
                draft = repo.save_draft(conn, item_id, answer, data, warnings, llm.name)
            yield sse("final", draft)
        except (LLMError, Exception) as exc:  # surface errors to the UI instead of a dropped stream
            yield sse("error", {"message": str(exc)})

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@app.post("/api/items/{item_id}/decision")
def decide(item_id: int, body: DecisionIn):
    with get_conn() as conn:
        item = repo.get_item(conn, item_id)
        if not item:
            raise HTTPException(404, "Item not found")
        if item["status"] != "drafted":
            raise HTTPException(409, f"Cannot decide on an item in status '{item['status']}'")
        draft = repo.latest_draft(conn, item_id)
        final_text = body.final_text if body.action == "edit" else draft["answer"] if body.action == "approve" else None
        return repo.save_decision(conn, item_id, draft["draft_id"], body.action, final_text, body.reason, body.reviewer)


@app.get("/api/stats")
def stats():
    with get_conn() as conn:
        return repo.stats(conn)

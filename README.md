# Draft Review Console

A human-in-the-loop (HITL) tool. An LLM drafts a reply to a support request, **streaming** it to the browser;
a reviewer then **approves, edits or rejects** it. Every decision is stored as an append-only record.

The demo data is a small, invented university-support set (financial aid, registration, IT, accessibility),
each request linked to a versioned policy. One policy is deliberately expired to show a guardrail.

## What it demonstrates

| Area | Where |
|---|---|
| FastAPI REST API + SSE streaming | `backend/app/main.py` |
| LLM integration (prompts, streaming, structured output + retry) | `backend/app/llm.py`, `prompts.py`, `schemas.py` |
| Relational design (FKs, CHECK constraints, append-only history) | `backend/app/db.py` |
| Server-side guardrails on model output | `stream_draft` in `main.py` |
| React + TypeScript review UI, reducer-based state | `frontend/src/components/ReviewPanel.tsx` |
| Tests | `backend/tests` (pytest), `frontend/src/*.test.*` (Vitest) |
| Docker and CI | `docker-compose.yml`, `.github/workflows/ci.yml` |

## Run locally

Backend (Python 3.10+):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload     # http://127.0.0.1:8000/docs
```

Frontend (Node 18+), in a second terminal:

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

By default the LLM is a deterministic **mock**, so no API key is needed. To use a real model:

```bash
export LLM_PROVIDER=openai OPENAI_API_KEY=sk-...   # optional: OPENAI_BASE_URL, LLM_MODEL
```

Any OpenAI-compatible endpoint works through `OPENAI_BASE_URL`.

Tests: `cd backend && pytest` and `cd frontend && npm test`.

With Docker: `docker compose up --build`, then open http://localhost:8080.

## How a draft is produced

1. `POST /api/items/{id}/draft/stream` looks up the request and its linked policy.
2. The model's reply is streamed as `token` events (Server-Sent Events).
3. A second call asks for **structured output** (`cited_policy_id`, `confidence`, `needs_escalation`).
   It is validated with Pydantic and retried up to 3 times on malformed JSON.
4. The server does not trust the model's citation: if the cited policy does not exist or is expired,
   it adds a warning and forces `needs_escalation = true`.
5. The draft is saved, and a `final` event carries it to the UI.

## Review rules

- A reviewer can decide only on an item in `drafted` status (otherwise HTTP 409).
- `edit` requires the new text, `reject` requires a reason (HTTP 422 otherwise).
- Rejected items can be regenerated (new draft version); earlier decisions are kept.
- Approved or edited items are final.

## Decisions and limitations

- SQLite keeps setup simple; the SQL is plain, so moving to PostgreSQL is a connection change plus minor syntax.
- There is no login: the reviewer name is fixed to `reviewer`. A real system needs authentication.
- The mock model is for development and tests; quality of real drafts depends on the model you configure.
- No pagination or filtering in the UI yet (8 seeded items).

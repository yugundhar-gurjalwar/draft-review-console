import { useCallback, useEffect, useReducer, useRef } from 'react'
import { fetchItem, streamDraft, submitDecision } from '../api'
import type { Draft, ItemDetail } from '../types'

interface State {
  detail: ItemDetail | null
  phase: 'loading' | 'idle' | 'streaming' | 'ready' | 'error'
  streamed: string
  editedText: string
  rejecting: boolean
  reason: string
  error: string | null
  busy: boolean
}

type Action =
  | { type: 'loaded'; detail: ItemDetail }
  | { type: 'stream_start' }
  | { type: 'token'; text: string }
  | { type: 'final'; draft: Draft }
  | { type: 'edit'; text: string }
  | { type: 'toggle_reject'; on: boolean }
  | { type: 'reason'; text: string }
  | { type: 'error'; message: string }
  | { type: 'busy'; on: boolean }

const initial: State = {
  detail: null, phase: 'loading', streamed: '', editedText: '',
  rejecting: false, reason: '', error: null, busy: false,
}

export function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'loaded': {
      const d = action.detail
      const draft = d.draft
      const active = d.item.status === 'drafted' && draft
      return {
        ...initial,
        detail: d,
        phase: active ? 'ready' : 'idle',
        streamed: draft?.answer ?? '',
        editedText: draft?.answer ?? '',
      }
    }
    case 'stream_start':
      return { ...state, phase: 'streaming', streamed: '', editedText: '', error: null, rejecting: false }
    case 'token':
      return { ...state, streamed: state.streamed + action.text }
    case 'final':
      return {
        ...state,
        phase: 'ready',
        streamed: action.draft.answer,
        editedText: action.draft.answer,
        detail: state.detail && { ...state.detail, draft: action.draft, item: { ...state.detail.item, status: 'drafted' } },
      }
    case 'edit':
      return { ...state, editedText: action.text }
    case 'toggle_reject':
      return { ...state, rejecting: action.on, reason: '' }
    case 'reason':
      return { ...state, reason: action.text }
    case 'error':
      return { ...state, phase: state.detail?.draft ? 'ready' : 'error', error: action.message, busy: false }
    case 'busy':
      return { ...state, busy: action.on }
  }
}

interface Props {
  itemId: number
  reviewer: string
  onChanged: () => void
}

export default function ReviewPanel({ itemId, reviewer, onChanged }: Props) {
  const [s, dispatch] = useReducer(reducer, initial)
  const abortRef = useRef<AbortController | null>(null)

  const load = useCallback(async () => {
    try {
      dispatch({ type: 'loaded', detail: await fetchItem(itemId) })
    } catch (e) {
      dispatch({ type: 'error', message: (e as Error).message })
    }
  }, [itemId])

  useEffect(() => {
    load()
    return () => abortRef.current?.abort()
  }, [load])

  async function generate() {
    abortRef.current?.abort()
    abortRef.current = new AbortController()
    dispatch({ type: 'stream_start' })
    try {
      await streamDraft(
        itemId,
        {
          onToken: (text) => dispatch({ type: 'token', text }),
          onFinal: (draft) => { dispatch({ type: 'final', draft }); onChanged() },
          onError: (message) => dispatch({ type: 'error', message }),
        },
        abortRef.current.signal,
      )
    } catch (e) {
      if ((e as Error).name !== 'AbortError') dispatch({ type: 'error', message: (e as Error).message })
    }
  }

  async function decide(body: { action: 'approve' | 'edit' | 'reject'; final_text?: string; reason?: string }) {
    dispatch({ type: 'busy', on: true })
    try {
      await submitDecision(itemId, { ...body, reviewer })
      await load()
      onChanged()
    } catch (e) {
      dispatch({ type: 'error', message: (e as Error).message })
    }
  }

  if (!s.detail) return <p className="muted">{s.error ?? 'Loading…'}</p>

  const { item, policy, draft, decisions } = s.detail
  const finalized = item.status === 'approved' || item.status === 'edited'
  const changed = draft ? s.editedText.trim() !== draft.answer.trim() : false

  return (
    <div className="review">
      <section className="card">
        <h2>{item.title}</h2>
        <p>{item.body}</p>
        <h3>
          Source policy <span className="mono">{policy.policy_id}</span>{' '}
          <span className={`badge ${policy.status === 'expired' ? 'danger' : 'ok'}`}>{policy.status}</span>
        </h3>
        <p className="policy">{policy.body}</p>
        <p className="muted small">Effective {policy.effective_date}</p>
      </section>

      <section className="card">
        <h3>AI draft {draft && <span className="muted small">v{draft.version} · {draft.model}</span>}</h3>

        {s.error && <p role="alert" className="error">{s.error}</p>}

        {s.phase === 'streaming' && <p className="draft streaming" aria-live="polite">{s.streamed}▍</p>}

        {s.phase === 'ready' && draft && (
          <>
            <div className="meta">
              <span className="badge">cites {draft.cited_policy_id}</span>
              <span className="badge">confidence {(draft.confidence * 100).toFixed(0)}%</span>
              {draft.needs_escalation && <span className="badge danger">needs escalation</span>}
            </div>
            {draft.warnings.map((w) => (
              <p key={w} className="warning">⚠ {w}</p>
            ))}
            <label htmlFor="edit" className="sr-only">Edit draft</label>
            <textarea
              id="edit"
              rows={8}
              value={s.editedText}
              onChange={(e) => dispatch({ type: 'edit', text: e.target.value })}
              disabled={s.busy}
            />
            <div className="actions">
              <button className="primary" disabled={s.busy || changed} onClick={() => decide({ action: 'approve' })}>
                Approve
              </button>
              <button disabled={s.busy || !changed} onClick={() => decide({ action: 'edit', final_text: s.editedText })}>
                Save my edit
              </button>
              <button className="danger-btn" disabled={s.busy} onClick={() => dispatch({ type: 'toggle_reject', on: !s.rejecting })}>
                Reject
              </button>
            </div>
            {s.rejecting && (
              <div className="reject-box">
                <label htmlFor="reason">Reason for rejecting (required)</label>
                <input id="reason" value={s.reason} onChange={(e) => dispatch({ type: 'reason', text: e.target.value })} />
                <button
                  className="danger-btn"
                  disabled={s.busy || !s.reason.trim()}
                  onClick={() => decide({ action: 'reject', reason: s.reason })}
                >
                  Confirm reject
                </button>
              </div>
            )}
          </>
        )}

        {finalized && (
          <p className="draft final">{decisions[decisions.length - 1]?.final_text}</p>
        )}

        {!finalized && s.phase !== 'streaming' && (
          <button className="primary" onClick={generate} disabled={s.busy}>
            {draft ? 'Regenerate draft' : 'Generate draft'}
          </button>
        )}
      </section>

      {decisions.length > 0 && (
        <section className="card">
          <h3>Decision history</h3>
          <ul className="history">
            {decisions.map((d) => (
              <li key={d.decision_id}>
                <strong>{d.action}</strong> by {d.reviewer} · {d.created_at}
                {d.reason && <span> — {d.reason}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

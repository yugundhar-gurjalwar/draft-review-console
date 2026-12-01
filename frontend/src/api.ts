import { parseSSE } from './sse'
import type { Draft, Item, ItemDetail, Stats } from './types'

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const fetchItems = () => fetch('/api/items').then((r) => json<Item[]>(r))
export const fetchItem = (id: number) => fetch(`/api/items/${id}`).then((r) => json<ItemDetail>(r))
export const fetchStats = () => fetch('/api/stats').then((r) => json<Stats>(r))

export function submitDecision(
  id: number,
  body: { action: 'approve' | 'edit' | 'reject'; final_text?: string; reason?: string; reviewer: string },
) {
  return fetch(`/api/items/${id}/decision`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).then((r) => json<unknown>(r))
}

export interface StreamHandlers {
  onToken: (text: string) => void
  onFinal: (draft: Draft) => void
  onError: (message: string) => void
}

/** POSTs to the streaming endpoint and reads the response body incrementally. */
export async function streamDraft(id: number, handlers: StreamHandlers, signal?: AbortSignal) {
  const res = await fetch(`/api/items/${id}/draft/stream`, { method: 'POST', signal })
  if (!res.ok || !res.body) {
    const body = await res.json().catch(() => ({}))
    handlers.onError(typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`)
    return
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parsed = parseSSE(buffer)
    buffer = parsed.rest
    for (const e of parsed.events) {
      if (e.event === 'token') handlers.onToken((e.data as { text: string }).text)
      else if (e.event === 'final') handlers.onFinal(e.data as Draft)
      else if (e.event === 'error') handlers.onError((e.data as { message: string }).message)
    }
  }
}

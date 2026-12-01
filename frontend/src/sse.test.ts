import { describe, expect, it } from 'vitest'
import { parseSSE } from './sse'

describe('parseSSE', () => {
  it('parses complete events', () => {
    const { events, rest } = parseSSE('event: token\ndata: {"text":"Hi "}\n\nevent: final\ndata: {"id":1}\n\n')
    expect(events).toEqual([
      { event: 'token', data: { text: 'Hi ' } },
      { event: 'final', data: { id: 1 } },
    ])
    expect(rest).toBe('')
  })

  it('keeps an unfinished event in the remainder until the rest arrives', () => {
    const first = parseSSE('event: token\ndata: {"text":"a"}\n\nevent: token\ndata: {"te')
    expect(first.events).toHaveLength(1)
    const second = parseSSE(first.rest + 'xt":"b"}\n\n')
    expect(second.events).toEqual([{ event: 'token', data: { text: 'b' } }])
  })
})

export interface SSEEvent {
  event: string
  data: unknown
}

/**
 * Incremental Server-Sent Events parser. Feed it the text received so far;
 * it returns complete events plus the unfinished remainder to carry into the next call.
 */
export function parseSSE(buffer: string): { events: SSEEvent[]; rest: string } {
  const blocks = buffer.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events: SSEEvent[] = []
  for (const block of blocks) {
    let event = 'message'
    let data = ''
    for (const line of block.split('\n')) {
      if (line.startsWith('event: ')) event = line.slice(7)
      else if (line.startsWith('data: ')) data += line.slice(6)
    }
    if (data) events.push({ event, data: JSON.parse(data) })
  }
  return { events, rest }
}

import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ReviewPanel from './components/ReviewPanel'
import type { ItemDetail } from './types'

const detail: ItemDetail = {
  item: { item_id: 1, title: 'Drop a course', body: 'Can I drop?', category: 'registration', priority: 'normal', policy_id: 'POL-REG-2026-001', status: 'drafted', policy_status: 'current' },
  policy: { policy_id: 'POL-REG-2026-001', title: 'Add/drop', body: 'Until week 2.', effective_date: '2026-01-01', status: 'current' },
  draft: { draft_id: 1, item_id: 1, version: 1, answer: 'You can drop until week 2.', cited_policy_id: 'POL-REG-2026-001', confidence: 0.91, needs_escalation: false, warnings: [], model: 'mock' },
  decisions: [],
}

afterEach(() => vi.restoreAllMocks())

function mockFetch() {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) => {
    if (String(url).endsWith('/api/items/1')) return new Response(JSON.stringify(detail))
    return new Response(JSON.stringify({ ok: true }))
  })
}

describe('ReviewPanel', () => {
  it('approve is available for an untouched draft and save-edit is not', async () => {
    mockFetch()
    render(<ReviewPanel itemId={1} reviewer="r" onChanged={() => {}} />)
    expect(await screen.findByRole('button', { name: 'Approve' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Save my edit' })).toBeDisabled()
  })

  it('editing the text switches approve off and save-edit on', async () => {
    mockFetch()
    render(<ReviewPanel itemId={1} reviewer="r" onChanged={() => {}} />)
    await userEvent.type(await screen.findByLabelText('Edit draft'), ' Thanks!')
    expect(screen.getByRole('button', { name: 'Approve' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save my edit' })).toBeEnabled()
  })

  it('rejecting requires a reason before the confirm button works', async () => {
    mockFetch()
    render(<ReviewPanel itemId={1} reviewer="r" onChanged={() => {}} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Reject' }))
    const confirm = screen.getByRole('button', { name: 'Confirm reject' })
    expect(confirm).toBeDisabled()
    await userEvent.type(screen.getByLabelText(/Reason for rejecting/), 'Too vague')
    await waitFor(() => expect(confirm).toBeEnabled())
  })
})

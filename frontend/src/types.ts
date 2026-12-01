export type ItemStatus = 'pending' | 'drafted' | 'approved' | 'edited' | 'rejected'

export interface Item {
  item_id: number
  title: string
  body: string
  category: string
  priority: 'normal' | 'urgent'
  policy_id: string
  status: ItemStatus
  policy_status: 'current' | 'expired'
}

export interface Policy {
  policy_id: string
  title: string
  body: string
  effective_date: string
  status: 'current' | 'expired'
}

export interface Draft {
  draft_id: number
  item_id: number
  version: number
  answer: string
  cited_policy_id: string
  confidence: number
  needs_escalation: boolean
  warnings: string[]
  model: string
}

export interface Decision {
  decision_id: number
  action: 'approve' | 'edit' | 'reject'
  final_text: string | null
  reason: string | null
  reviewer: string
  created_at: string
}

export interface ItemDetail {
  item: Item
  policy: Policy
  draft: Draft | null
  decisions: Decision[]
}

export interface Stats {
  items_by_status: Record<string, number>
  decisions_by_action: Record<string, number>
  approval_rate: number | null
  edit_rate: number | null
}

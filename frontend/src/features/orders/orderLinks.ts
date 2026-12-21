import type { OrderRequest } from '../../types/api'

/** Where a click on an order should go, based on how far it got. */
export function orderPath(r: OrderRequest): string | null {
  if (r.status === 'transcript_review') return `/requests/${r.id}`
  if (!r.draft_id) return null
  return r.status === 'confirmed' ? `/drafts/${r.draft_id}/receipt` : `/drafts/${r.draft_id}`
}

export function orderTitle(r: OrderRequest): string {
  return r.customer_name || r.raw_text || (r.input_type === 'voice' ? 'Voice note' : r.input_type === 'image' ? 'Order photo' : 'Text order')
}

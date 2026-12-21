import type { IconName } from './Icon'

/** Status of an order request, shared by the sidebar, home page and orders page. */
export const ORDER_STATUS: Record<string, { text: string; cls: string }> = {
  confirmed: { text: 'Confirmed', cls: 'bg-brand-50 text-brand-700 ring-1 ring-brand-100' },
  review_required: { text: 'Needs review', cls: 'bg-amber-50 text-amber-700 ring-1 ring-amber-100' },
  transcript_review: { text: 'Check text', cls: 'bg-sky-50 text-sky-700 ring-1 ring-sky-100' },
  failed: { text: 'Failed', cls: 'bg-rose-50 text-rose-700 ring-1 ring-rose-100' },
}
export const statusOf = (s: string) => ORDER_STATUS[s] ?? ORDER_STATUS.review_required

export const INPUT_ICON: Record<string, { icon: IconName; cls: string; label: string }> = {
  text: { icon: 'type', cls: 'bg-violet-50 text-violet-600', label: 'Text' },
  voice: { icon: 'mic', cls: 'bg-rose-50 text-rose-600', label: 'Voice' },
  image: { icon: 'camera', cls: 'bg-sky-50 text-sky-600', label: 'Photo' },
}

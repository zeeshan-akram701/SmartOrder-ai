// TypeScript copies of the backend's JSON shapes (backend/app/schemas/order.py).

export interface Product {
  id: string
  sku: string
  name: string
  name_urdu: string | null
  category: string
  default_unit: string
}

export interface Unit {
  code: string
  label: string
  label_ur: string
}

export interface Candidate {
  product_id: string
  name: string
  name_urdu: string | null
  score: number
  reason: string
}

export interface DraftWarning {
  code: string
  message: string
  blocking: boolean
}

export type MatchStatus = 'matched' | 'ambiguous' | 'unmatched' | 'user_selected'

export interface DraftItem {
  id: string
  position: number
  source: 'ai' | 'user'
  raw_phrase: string | null
  product_phrase: string | null
  product_id: string | null
  product: Product | null
  match_status: MatchStatus
  confidence: number | null
  candidates: Candidate[]
  quantity_original: number | null
  unit_original: string | null
  unit_raw: string | null
  quantity_normalized: number | null
  unit_normalized: string | null
  rate: number | null
  amount: number | null
  note: string | null
  warnings: DraftWarning[]
}

export interface Draft {
  id: string
  request_id: string
  order_number: string
  version: number
  status: 'draft' | 'confirmed'
  customer_name: string | null
  note: string | null
  source_text: string | null
  input_type: InputType
  ignored_phrases: string[]
  items: DraftItem[]
  can_confirm: boolean
  blocking_issue_count: number
  total_amount: number | null
  created_at: string
  updated_at: string
  confirmed_at: string | null
  integration: { target: string; status: string; message: string | null } | null
}

export interface OrderRequest {
  id: string
  input_type: InputType
  status: string
  raw_text: string | null
  created_at: string
  draft_id: string | null
  order_number: string | null
  item_count: number
  customer_name: string | null
  error_code: string | null
}

export type InputType = 'text' | 'voice' | 'image'

export interface Transcript {
  id: string
  source_type: 'speech' | 'ocr'
  raw_text: string
  suggested_text: string
  provider: string
  model: string | null
  language: string | null
  confidence: number | null
  duration_seconds: number | null
  created_at: string
}

export interface IntakeResult {
  request: OrderRequest
  transcript: Transcript | null
  draft_id: string | null
}

export interface DraftItemInput {
  id?: string | null
  product_id: string | null
  quantity_original: number | null
  unit_original: string | null
  rate: number | null
  note: string | null
}

export interface DraftUpdate {
  version: number
  customer_name: string | null
  note: string | null
  items: DraftItemInput[]
}

export interface ApiErrorBody {
  error: {
    code: string
    message: string
    details: { field: string; reason: string }[]
    request_id: string | null
  }
}

// Small typed wrapper around fetch. Every backend call goes through here.
import type {
  ApiErrorBody,
  Draft,
  DraftUpdate,
  OrderRequest,
  Product,
  Unit,
} from '../types/api'

const BASE = '/api/v1'

export class ApiError extends Error {
  code: string
  details: ApiErrorBody['error']['details']
  status: number

  constructor(status: number, body: Partial<ApiErrorBody> | null) {
    super(body?.error?.message ?? `Request failed (${status})`)
    this.status = status
    this.code = body?.error?.code ?? 'HTTP_ERROR'
    this.details = body?.error?.details ?? []
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError(0, {
      error: {
        code: 'NETWORK',
        message: 'Cannot reach the SmartOrder server. Is the backend running?',
        details: [],
        request_id: null,
      },
    })
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(res.status, body)
  }
  return res.json() as Promise<T>
}

export const api = {
  createTextOrder: (text: string) =>
    request<{ request: OrderRequest; draft: Draft }>('/order-requests', {
      method: 'POST',
      body: JSON.stringify({ input_type: 'text', text }),
    }),
  recentOrders: (limit = 8) => request<OrderRequest[]>(`/order-requests?limit=${limit}`),
  getDraft: (id: string) => request<Draft>(`/drafts/${id}`),
  updateDraft: (id: string, body: DraftUpdate) =>
    request<Draft>(`/drafts/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  confirmDraft: (id: string) =>
    request<Draft>(`/drafts/${id}/confirm`, {
      method: 'POST',
      body: JSON.stringify({ confirmed: true, idempotency_key: `draft-${id}` }),
    }),
  products: (q = '') =>
    request<Product[]>(`/catalogue/products?limit=200${q ? `&q=${encodeURIComponent(q)}` : ''}`),
  units: () => request<Unit[]>('/units'),
}

// Small typed wrapper around fetch. Every backend call goes through here.
import type {
  ApiErrorBody,
  Draft,
  DraftUpdate,
  IntakeResult,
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
  const isForm = init?.body instanceof FormData
  try {
    res = await fetch(BASE + path, {
      ...init,
      // For file uploads the browser sets the multipart Content-Type itself.
      headers: isForm ? init?.headers : { 'Content-Type': 'application/json', ...init?.headers },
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
  if (res.status === 204) return undefined as T // e.g. after a delete: nothing to read
  return res.json() as Promise<T>
}

export const api = {
  createTextOrder: (text: string) =>
    request<{ request: OrderRequest; draft: Draft }>('/order-requests', {
      method: 'POST',
      body: JSON.stringify({ input_type: 'text', text }),
    }),
  uploadOrder: (kind: 'voice' | 'image', file: Blob, filename: string, languageHint?: string) => {
    const form = new FormData()
    form.append('input_type', kind)
    form.append('file', file, filename)
    if (languageHint) form.append('language_hint', languageHint)
    return request<IntakeResult>('/order-requests/upload', { method: 'POST', body: form })
  },
  getIntake: (requestId: string) => request<IntakeResult>(`/order-requests/${requestId}/transcript`),
  processTranscript: (requestId: string, text: string) =>
    request<{ request: OrderRequest; draft: Draft }>(`/order-requests/${requestId}/process`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),
  assetUrl: (requestId: string) => `${BASE}/order-requests/${requestId}/asset`,
  deleteOrder: (requestId: string) => request<void>(`/order-requests/${requestId}`, { method: 'DELETE' }),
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

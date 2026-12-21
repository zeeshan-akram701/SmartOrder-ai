import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DeleteOrderDialog } from '../features/orders/DeleteOrderDialog'
import { api } from '../services/api'

const order = { requestId: 'r1', orderNumber: 'SO-261221-ABC123', confirmed: true }

describe('DeleteOrderDialog', () => {
  afterEach(() => vi.restoreAllMocks())

  it('is hidden until an order is chosen', () => {
    render(<DeleteOrderDialog order={null} onClose={() => {}} onDeleted={() => {}} />)
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
  })

  it('deletes only after the user presses Delete', async () => {
    const del = vi.spyOn(api, 'deleteOrder').mockResolvedValue(undefined)
    const onDeleted = vi.fn()
    render(<DeleteOrderDialog order={order} onClose={() => {}} onDeleted={onDeleted} />)
    expect(screen.getByText('Delete this confirmed order?')).toBeInTheDocument()
    expect(screen.getByText('SO-261221-ABC123')).toBeInTheDocument()
    expect(del).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: /delete order/i }))
    expect(del).toHaveBeenCalledWith('r1')
    expect(onDeleted).toHaveBeenCalledWith('r1')
  })

  it('Cancel closes without deleting', async () => {
    const del = vi.spyOn(api, 'deleteOrder')
    const onClose = vi.fn()
    render(<DeleteOrderDialog order={{ ...order, confirmed: false }} onClose={onClose} onDeleted={() => {}} />)
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onClose).toHaveBeenCalled()
    expect(del).not.toHaveBeenCalled()
  })

  it('shows the server error and keeps the dialog open', async () => {
    vi.spyOn(api, 'deleteOrder').mockRejectedValue(new Error('This order was already sent to MaalHub and cannot be deleted here.'))
    const onDeleted = vi.fn()
    render(<DeleteOrderDialog order={order} onClose={() => {}} onDeleted={onDeleted} />)
    await userEvent.click(screen.getByRole('button', { name: /delete order/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent('already sent to MaalHub')
    expect(onDeleted).not.toHaveBeenCalled()
  })
})

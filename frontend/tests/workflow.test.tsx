import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Workflow } from '@/components/workflow'
import type { Rendered, Review } from '@/lib/api.gen'

const viewer = vi.hoisted(() => ({ show: vi.fn(async () => {}), clear: vi.fn() }))
vi.mock('@/lib/bpmn-viewer', () => ({ createBpmnViewer: () => viewer }))

const review: Review = {
  text: 'The clerk checks the request.',
  entities: {
    start: 'Request received',
    activities: [{ name: 'Check request', precondition: null }],
    ends: ['Request checked'],
  },
  problems: ['The description with integrated names was empty'],
}
const rendered: Rendered = {
  status: 'partial',
  diagram: 'process.partial.bpmn',
  xml: '<definitions />',
  problems: ['A gateway is missing'],
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Workflow', () => {
  it('reformulates, generates and shows a partial diagram', async () => {
    const fetch = vi.fn<typeof globalThis.fetch>(async (path) =>
      Response.json(path === '/reformulate' ? review : rendered),
    )
    vi.stubGlobal('fetch', fetch)
    const user = userEvent.setup()
    render(
      <QueryClientProvider client={new QueryClient()}>
        <Workflow />
      </QueryClientProvider>,
    )

    await user.type(screen.getByLabelText('Process description'), 'Check requests.')
    await user.click(screen.getByRole('button', { name: 'Reformulate' }))
    const reviewed = await screen.findByLabelText('Review and edit the reformulation')
    expect(reviewed).toHaveProperty('value', review.text)
    expect(screen.getByRole('status').textContent).toBe(review.problems[0])

    await user.type(reviewed, ' Then it ends.')
    await user.click(screen.getByRole('button', { name: 'Generate BPMN' }))
    await screen.findByRole('button', { name: 'Download partial BPMN' })

    expect(JSON.parse(String(fetch.mock.calls[1]?.[1]?.body))).toEqual({
      review,
      text: `${review.text} Then it ends.`,
    })
    expect(viewer.show).toHaveBeenCalledWith(expect.any(HTMLDivElement), '<definitions />')
    expect(screen.getByRole('status').textContent).toBe(
      'Generation failed. Showing a partial diagram.\nA gateway is missing',
    )
  })
})

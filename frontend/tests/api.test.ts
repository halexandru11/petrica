import { afterEach, describe, expect, it, vi } from 'vitest'
import { generate } from '@/lib/api'

const request = {
  text: '',
  review: { text: '', entities: { start: '', activities: [], ends: [] } },
}

function answer(status: number, body: string) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(body, { status })),
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('API client', () => {
  it('reports the problems of an error response', async () => {
    answer(400, JSON.stringify({ problems: ['text: Field required', 'review: Field required'] }))
    await expect(generate(request)).rejects.toThrow('text: Field required\nreview: Field required')
  })

  it('reports the status when the error is not from Petrica', async () => {
    answer(502, '')
    await expect(generate(request)).rejects.toThrow('The server answered 502')
  })

  it('rejects a response that does not match the schema', async () => {
    answer(200, JSON.stringify({ status: 'done' }))
    await expect(generate(request)).rejects.toThrow()
  })
})

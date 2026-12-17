import type { z } from 'zod'
import {
  ProblemsSchema,
  RenderedSchema,
  ReviewSchema,
  type GenerateRequest,
  type ReformulateRequest,
} from '@/lib/api.gen'

async function post<T>(path: string, body: unknown, schema: z.ZodType<T>): Promise<T> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const problems = ProblemsSchema.safeParse(data)
    throw new Error(
      problems.success
        ? problems.data.problems.join('\n')
        : `The server answered ${response.status} ${response.statusText}`,
    )
  }
  return schema.parse(data)
}

export function reformulate(request: ReformulateRequest) {
  return post('/reformulate', request, ReviewSchema)
}

export function generate(request: GenerateRequest) {
  return post('/generate', request, RenderedSchema)
}

import { describe, expect, it } from 'vitest'
import { GenerateRequestSchema, ReviewSchema } from '@/lib/api.gen'

const review = {
  text: 'A clerk checks the request.',
  entities: {
    start: 'Request received',
    activities: [{ name: 'Check request', precondition: null }],
    ends: ['Request checked'],
  },
  problems: [],
}

describe('generated API schemas', () => {
  it('accepts a review from the backend', () => {
    expect(ReviewSchema.parse(review)).toEqual(review)
  })

  it('validates the nested entities instead of accepting anything', () => {
    const activity = { name: 'Check request' }
    const result = ReviewSchema.safeParse({
      ...review,
      entities: { ...review.entities, activities: [activity] },
    })
    expect(result.success).toBe(false)
    expect(result.error?.issues[0]?.path).toEqual(['entities', 'activities', 0, 'precondition'])
  })

  it('rejects fields the Pydantic models forbid', () => {
    expect(ReviewSchema.safeParse({ ...review, extra: true }).success).toBe(false)
  })

  it('lets a generate request omit the review problems, as Pydantic does', () => {
    const withoutProblems = { text: review.text, entities: review.entities }
    expect(GenerateRequestSchema.safeParse({ text: '', review: withoutProblems }).success).toBe(
      true,
    )
  })
})

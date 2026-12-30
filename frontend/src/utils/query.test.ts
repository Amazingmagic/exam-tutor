import { QueryClient } from '@tanstack/react-query'
import { expect, it, vi } from 'vitest'
import { invalidateReviewData, invalidateStudentLearningData, invalidateTrainingData } from './query'

function client() {
  const qc = new QueryClient()
  const invalidate = vi.spyOn(qc, 'invalidateQueries').mockResolvedValue(undefined)
  return { qc, invalidate }
}

it('invalidates mistakes and overview after review actions', async () => {
  const { qc, invalidate } = client()
  await invalidateReviewData(qc)
  expect(invalidate.mock.calls.map(([filter]) => filter?.queryKey)).toEqual([['mistakes'], ['overview']])
})

it('invalidates training related data after submitting', async () => {
  const { qc, invalidate } = client()
  await invalidateTrainingData(qc)
  expect(invalidate.mock.calls.map(([filter]) => filter?.queryKey)).toEqual([
    ['training'], ['mistakes'], ['overview'],
  ])
})

it('invalidates learning data affected by a student rename', async () => {
  const { qc, invalidate } = client()
  await invalidateStudentLearningData(qc)
  expect(invalidate.mock.calls.map(([filter]) => filter?.queryKey)).toEqual([
    ['students'], ['mistakes'], ['overview'],
  ])
})

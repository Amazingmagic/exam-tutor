import type { QueryClient } from '@tanstack/react-query'

export function invalidateLearningData(qc: QueryClient) {
  return Promise.all(
    ['mistakes', 'overview', 'training', 'students'].map((queryKey) =>
      qc.invalidateQueries({ queryKey: [queryKey] }),
    ),
  )
}

export function invalidateReviewData(qc: QueryClient) {
  return Promise.all(
    ['mistakes', 'overview'].map((queryKey) => qc.invalidateQueries({ queryKey: [queryKey] })),
  )
}

export function invalidateTrainingData(qc: QueryClient) {
  return Promise.all(
    ['training', 'mistakes', 'overview'].map((queryKey) =>
      qc.invalidateQueries({ queryKey: [queryKey] }),
    ),
  )
}

export function invalidateStudentLearningData(qc: QueryClient) {
  return Promise.all(
    ['students', 'mistakes', 'overview'].map((queryKey) =>
      qc.invalidateQueries({ queryKey: [queryKey] }),
    ),
  )
}

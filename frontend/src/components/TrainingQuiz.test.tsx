import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { TrainingSession } from '../types'
import { TrainingQuiz } from './TrainingQuiz'

function session(overrides: Partial<TrainingSession> = {}): TrainingSession {
  return {
    id: 's1', kind: 'daily', day: '2026-12-30', status: 'ready',
    created_at: 1, updated_at: 1, answers: {}, result: null,
    questions: [
      {
        id: 'q1', index: 0, knowledge_point_id: 1, knowledge_point: '排队问题',
        stem: '排队题', options: { A: '5', B: '6', C: '7', D: '8' },
        figure_description: '', figure_svg: '', material_used: false,
      },
    ],
    ...overrides,
  }
}

it('requires all questions answered before submit and hides answers before submit', () => {
  const onSubmit = vi.fn()
  const { rerender } = render(
    <TrainingQuiz session={session()} answers={{}} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  expect(screen.queryByText(/解析/)).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: '提交并判卷' })).toBeDisabled()
  fireEvent.click(screen.getByRole('button', { name: /B.*6/ }))
  rerender(
    <TrainingQuiz session={session()} answers={{ q1: 'B' }} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  const submit = screen.getByRole('button', { name: '提交并判卷' })
  expect(submit).toBeEnabled()
  fireEvent.click(submit)
  expect(onSubmit).toHaveBeenCalledTimes(1)
})

it('shows score, correct option and analysis after submission', () => {
  const base = session().questions[0]
  const submitted = session({
    status: 'submitted',
    result: {
      total: 1, correct_count: 0, wrong_count: 1, score_percent: 0,
      questions: [{ id: 'q1', selected_option: 'B', correct_option: 'A', is_correct: false, archived_mistake_id: 9 }],
    },
    questions: [{
      ...base, selected_option: 'B', correct_option: 'A', analysis: '前面人数+后面人数+自己',
      is_correct: false, archived_mistake_id: 9,
    }],
  })
  render(<TrainingQuiz session={submitted} answers={{ q1: 'B' }} onSelect={() => {}} onSubmit={() => {}} />)
  expect(screen.getByText((_, element) => element?.textContent === '0分')).toBeInTheDocument()
  expect(screen.getByText('前面人数+后面人数+自己')).toBeInTheDocument()
  expect(screen.getByText('正确答案')).toBeInTheDocument()
  expect(screen.getAllByText(/已自动加入错题本/).length).toBeGreaterThan(0)
})

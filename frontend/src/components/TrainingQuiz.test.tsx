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

it('requires every diagram blank and grades blanks after submission', () => {
  const diagramQuestion = {
    id: 'q2', index: 0, knowledge_point_id: 1, knowledge_point: '图形填数',
    question_type: 'diagram_fill' as const, stem: '在图中填数',
    options: {}, figure_description: '', figure_svg: '', material_used: false,
    diagram: {
      svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"></svg>',
      blanks: [
        { id: 'b1', label: '①', x: 40, y: 80, width: 60, height: 40 },
        { id: 'b2', label: '②', x: 130, y: 80, width: 60, height: 40 },
      ],
    },
  }
  const base = session({ questions: [diagramQuestion] })
  const onSubmit = vi.fn()
  const { rerender } = render(
    <TrainingQuiz session={base} answers={{}} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  expect(screen.getByRole('button', { name: '提交并判卷' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('空格 ①'), { target: { value: '3' } })
  rerender(
    <TrainingQuiz session={base} answers={{ q2: { b1: '3' } }} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  expect(screen.getByRole('button', { name: '提交并判卷' })).toBeDisabled()
  rerender(
    <TrainingQuiz session={base} answers={{ q2: { b1: '3', b2: '5' } }} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  const submit = screen.getByRole('button', { name: '提交并判卷' })
  expect(submit).toBeEnabled()
  fireEvent.click(submit)
  expect(onSubmit).toHaveBeenCalledTimes(1)

  const submitted = session({
    status: 'submitted',
    questions: [{
      ...diagramQuestion,
      selected_answers: { b1: '3', b2: '4' },
      blank_results: [
        { id: 'b1', label: '①', user_answer: '3', correct_answer: '3', is_correct: true },
        { id: 'b2', label: '②', user_answer: '4', correct_answer: '5', is_correct: false },
      ],
      analysis: '①=3，②=5', is_correct: false,
    }],
    result: {
      total: 1, correct_count: 0, wrong_count: 1, score_percent: 0,
      questions: [{ id: 'q2', question_type: 'diagram_fill', selected_answers: { b1: '3', b2: '4' }, is_correct: false }],
    },
  })
  render(<TrainingQuiz session={submitted} answers={{}} onSelect={() => {}} onSubmit={() => {}} />)
  expect(screen.getByText('①：3 ✓')).toBeInTheDocument()
  expect(screen.getByText('②：4 → 正确 5')).toBeInTheDocument()
  expect(screen.getByText('①=3，②=5')).toBeInTheDocument()
})

it('renders inline fill blank inputs and grades each blank', () => {
  const fillQuestion = {
    id: 'q3', index: 0, knowledge_point_id: 1, knowledge_point: '加减法',
    question_type: 'fill_blank' as const, stem: '12 + ___ = 20',
    options: {}, figure_description: '', figure_svg: '', material_used: false,
    blanks: [{ id: 'b1', label: '①' }],
  }
  const base = session({ questions: [fillQuestion] })
  const onSubmit = vi.fn()
  const { rerender } = render(
    <TrainingQuiz session={base} answers={{}} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  expect(screen.getByRole('button', { name: '提交并判卷' })).toBeDisabled()
  fireEvent.change(screen.getByLabelText('空格 ①'), { target: { value: '8' } })
  rerender(
    <TrainingQuiz session={base} answers={{ q3: { b1: '8' } }} onSelect={() => {}} onSubmit={onSubmit} />,
  )
  const submit = screen.getByRole('button', { name: '提交并判卷' })
  expect(submit).toBeEnabled()
  fireEvent.click(submit)
  expect(onSubmit).toHaveBeenCalledTimes(1)

  const submitted = session({
    status: 'submitted',
    questions: [{
      ...fillQuestion,
      selected_answers: { b1: '9' },
      blank_results: [{ id: 'b1', label: '①', user_answer: '9', correct_answer: '8', is_correct: false }],
      analysis: '20 - 12 = 8', is_correct: false,
    }],
    result: {
      total: 1, correct_count: 0, wrong_count: 1, score_percent: 0,
      questions: [{ id: 'q3', question_type: 'fill_blank', selected_answers: { b1: '9' }, is_correct: false }],
    },
  })
  render(<TrainingQuiz session={submitted} answers={{}} onSelect={() => {}} onSubmit={() => {}} />)
  expect(screen.getByText('①：9 → 正确 8')).toBeInTheDocument()
  expect(screen.getByText('20 - 12 = 8')).toBeInTheDocument()
})

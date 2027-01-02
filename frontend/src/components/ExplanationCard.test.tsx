import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { Explanation, ExplainState } from '../types'

interface Question {
  explanation: Explanation | null
  explain_state: ExplainState
}
import { ExplanationCard } from './ExplanationCard'

function question(overrides: Partial<Question> = {}): Question {
  return { explanation: null, explain_state: 'done', ...overrides }
}

it('renders structured example stem, answer and reasoning for parent view', () => {
  render(
    <ExplanationCard
      question={question({
        explanation: {
          knowledge_point: '加法',
          answer_analysis: '解析',
          examples: [{ stem: '小明有 3 个苹果，又买了 2 个，共几个？', answer: '5 个', reasoning: '3+2=5' }],
        },
      })}
      onRequestExplain={() => {}}
    />,
  )
  expect(screen.getByText('小明有 3 个苹果，又买了 2 个，共几个？')).toBeInTheDocument()
  expect(screen.getByText('5 个')).toBeInTheDocument()
  expect(screen.getByText('3+2=5')).toBeInTheDocument()
})

it('renders only the stem when answer fields were stripped for student view', () => {
  render(
    <ExplanationCard
      question={question({
        explanation: {
          knowledge_point: '加法',
          examples: [{ stem: '只有题干的应用题' }],
        },
      })}
      onRequestExplain={() => {}}
    />,
  )
  expect(screen.getByText('只有题干的应用题')).toBeInTheDocument()
  expect(screen.queryByText(/答案：/)).not.toBeInTheDocument()
  expect(screen.queryByText(/思路：/)).not.toBeInTheDocument()
})

it('supports legacy string examples and regenerating a batch', () => {
  const onRegenerate = vi.fn()
  render(
    <ExplanationCard
      question={question({
        explanation: { examples: [{ stem: '旧例子' }] },
      })}
      onRequestExplain={() => {}}
      onRegenerateExamples={onRegenerate}
    />,
  )
  fireEvent.click(screen.getByRole('button', { name: '换一批' }))
  expect(onRegenerate).toHaveBeenCalledTimes(1)
  expect(screen.getByText('旧例子')).toBeInTheDocument()
})

it('normalizes legacy string payloads from older API responses', () => {
  const legacy = { examples: ['旧字符串例子'] } as unknown as Question['explanation']
  render(
    <ExplanationCard
      question={question({ explanation: legacy })}
      onRequestExplain={() => {}}
    />,
  )
  expect(screen.getByText('旧字符串例子')).toBeInTheDocument()
})

it('renders generated svg figure for an example', () => {
  render(
    <ExplanationCard
      question={question({
        explanation: {
          examples: [{
            stem: '看图列式',
            answer: '5',
            reasoning: '加法',
            figure_svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"></svg>',
          }],
        },
      })}
      onRequestExplain={() => {}}
    />,
  )
  const image = screen.getByRole('img', { name: '应用题配图' })
  expect(image.getAttribute('src')?.startsWith('data:image/svg+xml;charset=utf-8,')).toBe(true)
})

it('offers a manual regenerate button when explanation exists', () => {
  const onRegenerate = vi.fn()
  render(
    <ExplanationCard
      question={question({ explanation: { answer_analysis: '旧讲解' }, explain_state: 'done' })}
      onRequestExplain={() => {}}
      onRegenerateExplain={onRegenerate}
    />,
  )
  fireEvent.click(screen.getByRole('button', { name: '重新生成讲解' }))
  expect(onRegenerate).toHaveBeenCalledTimes(1)
})

it('hides the manual regenerate button for students', () => {
  render(
    <ExplanationCard
      question={question({ explanation: { answer_analysis: '旧讲解' }, explain_state: 'done' })}
      onRequestExplain={() => {}}
    />,
  )
  expect(screen.queryByRole('button', { name: '重新生成讲解' })).not.toBeInTheDocument()
})

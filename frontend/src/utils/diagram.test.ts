import { expect, it } from 'vitest'
import { answerMatches, diagramAnswersComplete, formatCorrectAnswers, formatDiagramAnswers, normalizeAnswer } from './diagram'
import type { DiagramData } from '../types'

const diagram: DiagramData = {
  svg: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 320"></svg>',
  blanks: [
    { id: 'b1', label: '①', x: 40, y: 80, width: 60, height: 40, answer: '3' },
    { id: 'b2', label: '②', x: 130, y: 80, width: 60, height: 40, answer: '5|五' },
  ],
}

it('normalizes and matches diagram fill answers', () => {
  expect(normalizeAnswer(' ３ ')).toBe('3')
  expect(answerMatches('3', '3')).toBe(true)
  expect(answerMatches(' 五 ', '5|五')).toBe(true)
  expect(answerMatches('6', '5|五')).toBe(false)
  expect(answerMatches('', '3')).toBe(false)
})

it('formats diagram answers and checks completeness', () => {
  expect(formatDiagramAnswers(diagram, { b1: '3', b2: '5' })).toBe('①=3，②=5')
  expect(formatCorrectAnswers(diagram)).toBe('①=3，②=5|五')
  expect(diagramAnswersComplete(diagram, { b1: '3' })).toBe(false)
  expect(diagramAnswersComplete(diagram, { b1: '3', b2: '5' })).toBe(true)
})

import type { DiagramData } from '../types'

export function normalizeAnswer(value: unknown): string {
  return String(value ?? '').normalize('NFKC').replace(/\s+/g, '').toLowerCase()
}

export function answerMatches(value: unknown, answer: unknown): boolean {
  const normalized = normalizeAnswer(value)
  if (!normalized) return false
  return String(answer ?? '')
    .split(/[|｜]/)
    .map((part) => normalizeAnswer(part))
    .some((part) => part.length > 0 && part === normalized)
}

export function formatDiagramAnswers(diagram: DiagramData, values: Record<string, string>): string {
  return diagram.blanks
    .map((blank) => `${blank.label || blank.id}=${(values[blank.id] ?? '').trim()}`)
    .join('，')
}

export function formatCorrectAnswers(diagram: DiagramData): string {
  return diagram.blanks
    .map((blank) => `${blank.label || blank.id}=${(blank.answer ?? '').trim()}`)
    .join('，')
}

export function diagramAnswersComplete(diagram: DiagramData, values: Record<string, string>): boolean {
  return diagram.blanks.length > 0 && diagram.blanks.every((blank) => (values[blank.id] ?? '').trim().length > 0)
}

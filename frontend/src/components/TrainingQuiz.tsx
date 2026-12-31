import type { TrainingAnswerValue, TrainingQuestion, TrainingSession } from '../types'
import { Icon } from './Icon'
import { FillBlankQuestion } from './FillBlankQuestion'
import { InteractiveDiagram } from './InteractiveDiagram'

function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

const OPTION_KEYS = ['A', 'B', 'C', 'D']

function isDiagramQuestion(question: TrainingQuestion): boolean {
  return question.question_type === 'diagram_fill' || !!question.diagram
}

function isFillBlankQuestion(question: TrainingQuestion): boolean {
  return question.question_type === 'fill_blank'
}

function isBlankQuestion(question: TrainingQuestion): boolean {
  return isDiagramQuestion(question) || isFillBlankQuestion(question)
}

function blanksForQuestion(question: TrainingQuestion): { id: string; label: string }[] {
  if (isDiagramQuestion(question)) return question.diagram?.blanks ?? []
  if (isFillBlankQuestion(question)) return question.blanks ?? []
  return []
}

function blankValuesComplete(question: TrainingQuestion, value: unknown): boolean {
  if (!value || typeof value !== 'object') return false
  const blanks = blanksForQuestion(question)
  const values = value as Record<string, unknown>
  return blanks.length > 0 && blanks.every((blank) => String(values[blank.id] ?? '').trim().length > 0)
}

function QuestionCard({
  question,
  index,
  answerValue,
  submitted,
  onAnswer,
}: {
  question: TrainingQuestion
  index: number
  answerValue?: TrainingAnswerValue
  submitted: boolean
  onAnswer?: (value: TrainingAnswerValue) => void
}) {
  const diagram = isDiagramQuestion(question) ? question.diagram : null
  const fillBlank = isFillBlankQuestion(question)
  const blanks = fillBlank ? question.blanks ?? [] : []
  const correct = question.correct_option
  const selected = typeof answerValue === 'string' ? answerValue : undefined
  const blankValues = answerValue && typeof answerValue === 'object' ? answerValue : {}
  const blankResults = Object.fromEntries((question.blank_results ?? []).map((item) => [item.id, item.is_correct]))
  return (
    <article className="card p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-serif text-base font-bold">第 {index + 1} 题</span>
        <span className="badge bg-surface-2 text-ink2">{question.knowledge_point}</span>
        {diagram && <span className="badge bg-primary-50 text-primary-700 dark:bg-primary-950/35 dark:text-primary-300">图形填空</span>}
        {fillBlank && <span className="badge bg-primary-50 text-primary-700 dark:bg-primary-950/35 dark:text-primary-300">填空题</span>}
        {submitted && (
          <span className={`badge ml-auto ${question.is_correct ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/35 dark:text-emerald-200' : 'bg-rose-50 text-rose-700 dark:bg-rose-950/35 dark:text-rose-200'}`}>
            {question.is_correct ? '答对' : '答错'}
          </span>
        )}
      </div>
      {!fillBlank && <p className="mt-3 text-[15px] leading-7 whitespace-pre-wrap">{question.stem}</p>}
      {diagram ? (
        <div className="mt-3 space-y-2">
          <InteractiveDiagram
            diagram={diagram}
            values={submitted ? question.selected_answers ?? blankValues : blankValues}
            results={submitted ? blankResults : null}
            readOnly={submitted}
            onChange={(blankId, value) => onAnswer?.({ ...blankValues, [blankId]: value })}
          />
          <p className="text-center text-xs text-dim">在图中的空格里直接填写答案，填完所有空后提交判卷。</p>
        </div>
      ) : fillBlank ? (
        <div className="space-y-2">
          <FillBlankQuestion
            stem={question.stem}
            blanks={blanks}
            values={submitted ? question.selected_answers ?? blankValues : blankValues}
            results={submitted ? blankResults : null}
            readOnly={submitted}
            onChange={(blankId, value) => onAnswer?.({ ...blankValues, [blankId]: value })}
          />
          <p className="text-center text-xs text-dim">在横线处填写答案，填完所有空后提交判卷。</p>
        </div>
      ) : (
        <>
          {question.figure_svg && (
            <div className="mt-3 overflow-hidden rounded-xl border border-line/60 bg-white p-2">
              <img src={svgDataUrl(question.figure_svg)} alt="题目配图" className="mx-auto max-h-64 w-auto" />
            </div>
          )}
          <div className="mt-3 grid gap-2">
            {OPTION_KEYS.map((key) => {
              const text = question.options?.[key]
              if (!text) return null
              const isSelected = selected === key
              const isCorrect = submitted && correct === key
              const isWrongSelected = submitted && isSelected && !isCorrect
              const className = submitted
                ? `flex items-start gap-2.5 rounded-xl border px-3 py-2.5 text-left text-sm ${
                    isCorrect
                      ? 'border-emerald-300 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/25'
                      : isWrongSelected
                        ? 'border-rose-300 bg-rose-50 dark:border-rose-800 dark:bg-rose-950/25'
                        : 'border-line bg-surface'
                  }`
                : `flex min-h-11 w-full items-start gap-2.5 rounded-xl border px-3 py-2.5 text-left text-sm transition-colors ${
                    isSelected
                      ? 'border-primary-400 bg-primary-50 dark:border-primary-700 dark:bg-primary-950/30'
                      : 'border-line bg-surface hover:border-primary-300 dark:hover:border-primary-700'
                  }`
              const content = (
                <>
                  <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                    submitted && isCorrect
                      ? 'bg-emerald-600 text-white'
                      : isWrongSelected
                        ? 'bg-rose-600 text-white'
                        : isSelected
                          ? 'bg-primary-600 text-white'
                          : 'bg-surface-2 text-ink2'
                  }`}>{key}</span>
                  <span className="flex-1 whitespace-pre-wrap">{text}</span>
                  {submitted && isCorrect && <span className="shrink-0 text-xs font-medium text-emerald-700 dark:text-emerald-300">正确答案</span>}
                  {submitted && isWrongSelected && <span className="shrink-0 text-xs font-medium text-rose-700 dark:text-rose-300">你的选择</span>}
                </>
              )
              return submitted ? (
                <div key={key} className={className}>{content}</div>
              ) : (
                <button key={key} type="button" onClick={() => onAnswer?.(key)} aria-pressed={isSelected} className={className}>
                  {content}
                </button>
              )
            })}
          </div>
        </>
      )}
      {submitted && isBlankQuestion(question) && question.blank_results && question.blank_results.length > 0 && (
        <ul className="mt-3 flex flex-wrap justify-center gap-1.5 text-xs">
          {question.blank_results.map((item) => (
            <li
              key={item.id}
              className={`rounded-lg px-2 py-1 ${
                item.is_correct
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/30 dark:text-emerald-200'
                  : 'bg-rose-50 text-rose-700 dark:bg-rose-950/30 dark:text-rose-200'
              }`}
            >
              {item.label}：{item.is_correct ? `${item.user_answer} ✓` : `${item.user_answer || '未填'} → 正确 ${item.correct_answer}`}
            </li>
          ))}
        </ul>
      )}
      {submitted && (
        <div className="mt-3 space-y-2">
          {question.analysis && (
            <div className="rounded-xl bg-surface-2/70 p-3 text-sm leading-6">
              <span className="font-semibold text-ink2">解析：</span>
              <span className="whitespace-pre-wrap">{question.analysis}</span>
            </div>
          )}
          {!question.is_correct && (
            <p className="flex items-center gap-1.5 text-xs text-rose-700 dark:text-rose-300">
              <Icon name="bookmark" size={13} />
              {question.archived_merged ? '已合并到错题本中同知识点的已有错题' : '已自动加入错题本'}
            </p>
          )}
        </div>
      )}
    </article>
  )
}

export function TrainingQuiz({
  session,
  answers,
  onSelect,
  onSubmit,
  submitting = false,
  submitLabel = '提交并判卷',
}: {
  session: TrainingSession
  answers: Record<string, TrainingAnswerValue>
  onSelect: (qid: string, value: TrainingAnswerValue) => void
  onSubmit: () => void
  submitting?: boolean
  submitLabel?: string
}) {
  const submitted = session.status === 'submitted'
  const answered = session.questions.filter((q) => {
    const value = answers[q.id]
    if (isBlankQuestion(q)) return blankValuesComplete(q, value)
    return typeof value === 'string' && value.length > 0
  }).length
  const total = session.questions.length
  const result = session.result

  return (
    <div className="space-y-4">
      {submitted && result && (
        <div className="card flex flex-wrap items-center gap-4 p-4">
          <div className="min-w-24 text-center">
            <p className="font-serif text-4xl font-bold text-primary-700 dark:text-primary-300">{result.score_percent}<span className="text-lg">分</span></p>
            <p className="mt-1 text-xs text-dim">正确率</p>
          </div>
          <div className="flex-1 text-sm text-ink2">
            <p>共 {result.total} 题，答对 <b className="text-emerald-700 dark:text-emerald-300">{result.correct_count}</b> 题，答错 <b className="text-rose-700 dark:text-rose-300">{result.wrong_count}</b> 题。</p>
            {session.kind === 'daily' && <p className="mt-1 text-xs text-dim">错题已自动加入错题本；各知识点的下一次复习时间已按本次结果更新。</p>}
            {session.kind === 'comprehensive' && <p className="mt-1 text-xs text-dim">本次综合突击仅作模拟测试，不写入错题库、不更新知识点到期，也不计入统计。</p>}
          </div>
        </div>
      )}
      {session.questions.map((question, index) => {
        const current = submitted
          ? isBlankQuestion(question) ? question.selected_answers ?? {} : question.selected_option ?? undefined
          : answers[question.id]
        return (
          <QuestionCard
            key={question.id}
            question={question}
            index={index}
            answerValue={current}
            submitted={submitted}
            onAnswer={(value) => onSelect(question.id, value)}
          />
        )
      })}
      {!submitted && (
        <div className="card sticky bottom-20 z-10 flex flex-wrap items-center gap-3 p-4 lg:bottom-4">
          <p className="flex-1 text-sm text-ink2">已作答 <b className="text-ink">{answered}</b> / {total} 题</p>
          <button
            type="button"
            disabled={answered < total || submitting}
            onClick={onSubmit}
            className="btn-primary min-w-36 px-5"
          >
            {submitting ? '正在判卷…' : submitLabel}
          </button>
        </div>
      )}
    </div>
  )
}

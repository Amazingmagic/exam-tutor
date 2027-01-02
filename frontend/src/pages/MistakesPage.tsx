import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useOutletContext, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { ChatPanel } from '../components/ChatPanel'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Dialog } from '../components/Dialog'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { ExplanationCard } from '../components/ExplanationCard'
import { Icon } from '../components/Icon'
import { InteractiveDiagram } from '../components/InteractiveDiagram'
import { PageHeader } from '../components/PageHeader'
import { Pagination } from '../components/Pagination'
import { SingleMistakeDialog } from '../components/SingleMistakeDialog'
import { useToast } from '../components/Toast'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import type { Mistake, User } from '../types'
import { answerMatches, diagramAnswersComplete, formatCorrectAnswers, formatDiagramAnswers } from '../utils/diagram'
import { emptyPageTarget } from '../utils/pagination'
import { invalidateLearningData, invalidateReviewData } from '../utils/query'

const PAGE_SIZE = 20

type ReviewFilter = 'all' | 'pending' | 'mastered'
type ReviewBody = { action: 'attempt' | 'mastered' | 'reopen'; answer?: string; result?: 'correct' | 'wrong' }

function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

function formatTime(timestamp?: number | null) {
  return timestamp ? new Date(timestamp * 1000).toLocaleString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '暂无记录'
}

function attemptLabel(item: { action?: string; result?: string }) {
  if (item.action === 'mastered' || item.result === 'mastered') return '标记掌握'
  if (item.action === 'reopen' || item.result === 'reopened') return '恢复复习'
  if (item.action === 'training_wrong') return '今日强化答错'
  return item.result === 'correct' ? '答对' : '答错'
}

function MistakeCard({
  question,
  user,
  onEdit,
  onDelete,
}: {
  question: Mistake
  user: User
  onEdit?: () => void
  onDelete?: () => void
}) {
  const qc = useQueryClient()
  const toast = useToast()
  const [answer, setAnswer] = useState('')
  const [showAnswer, setShowAnswer] = useState(false)
  const [reviewing, setReviewing] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)
  const [figureSvg, setFigureSvg] = useState(question.figure_svg ?? '')
  const [generatingFigure, setGeneratingFigure] = useState(false)
  const [diagramValues, setDiagramValues] = useState<Record<string, string>>({})
  const [diagramResults, setDiagramResults] = useState<Record<string, boolean> | null>(null)
  const [explanation, setExplanation] = useState(question.explanation)
  const [explainState, setExplainState] = useState(question.explain_state)
  const [regeneratingExamples, setRegeneratingExamples] = useState(false)
  const [regeneratingExplain, setRegeneratingExplain] = useState(false)
  const review = question.review
  const mastered = review?.mastered ?? false
  const attempts = question.review_attempts ?? []
  const canEdit = user.role !== 'student'

  const mutation = useMutation({
    mutationFn: (body: ReviewBody) => api.reviewMistake(question.id, body),
    onSuccess: async (_, body) => {
      toast(body.action === 'mastered' ? '已标记为掌握' : body.action === 'reopen' ? '已恢复到待复习' : body.result === 'correct' ? '已记录答对' : '已记录答错')
      if (body.action === 'attempt') {
        setAnswer('')
        setReviewing(false)
      }
      await invalidateReviewData(qc)
      await qc.invalidateQueries({ queryKey: ['mistakes'] })
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '复习操作失败，请重试', 'error'),
  })

  useEffect(() => {
    if (question.figure_svg) setFigureSvg(question.figure_svg)
  }, [question.figure_svg])

  const diagramKey = question.diagram
    ? question.diagram.blanks.map((blank) => `${blank.id}:${blank.answer ?? ''}:${blank.x}:${blank.y}`).join('|')
    : ''
  useEffect(() => {
    setDiagramValues({})
    setDiagramResults(null)
  }, [diagramKey])

  useEffect(() => {
    setExplanation(question.explanation)
    setExplainState(question.explain_state)
  }, [question.explanation, question.explain_state])

  // 讲解排队/生成中时轮询单题状态
  useEffect(() => {
    if (explainState !== 'queued' && explainState !== 'generating') return
    const timer = window.setInterval(async () => {
      try {
        const { mistake } = await api.getMistake(question.id)
        setExplanation(mistake.explanation)
        setExplainState(mistake.explain_state)
        if (mistake.figure_svg) setFigureSvg(mistake.figure_svg)
      } catch {
        // 轮询失败下个周期再试
      }
    }, 2500)
    return () => window.clearInterval(timer)
  }, [question.id, explainState])

  async function generateFigure(force = false) {
    setGeneratingFigure(true)
    try {
      const { svg } = await api.generateMistakeFigure(question.id, force)
      setFigureSvg(svg)
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '配图生成失败，请重试', 'error')
    } finally {
      setGeneratingFigure(false)
    }
  }

  async function regenerateExamples() {
    setRegeneratingExamples(true)
    try {
      const { mistake: updated } = await api.regenerateExamples(question.id)
      setExplanation(updated.explanation)
      toast('已换一批应用题')
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '换题失败，请重试', 'error')
    } finally {
      setRegeneratingExamples(false)
    }
  }

  async function requestExplain() {
    try {
      await api.requestExplain(question.id)
      setExplainState('queued')
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '无法生成讲解，请重试', 'error')
    }
  }

  async function regenerateExplanation() {
    setRegeneratingExplain(true)
    try {
      const result = await api.regenerateExplanation(question.id)
      setExplanation(null)
      setExplainState(result.explain_state === 'generating' ? 'generating' : 'queued')
      toast('AI 正在按当前题目和知识点重新生成讲解')
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '重新生成讲解失败，请重试', 'error')
    } finally {
      setRegeneratingExplain(false)
    }
  }

  function attempt(result: 'correct' | 'wrong') {
    if (!answer.trim()) {
      toast('请先输入这次重新作答的答案', 'error')
      return
    }
    mutation.mutate({ action: 'attempt', answer: answer.trim(), result })
  }

  const diagramWrongCount = diagramResults && question.diagram
    ? question.diagram.blanks.filter((blank) => !diagramResults[blank.id]).length
    : 0
  const diagramAllCorrect = !!diagramResults && !!question.diagram
    && question.diagram.blanks.length > 0 && diagramWrongCount === 0
  const diagramLocked = mastered && user.role !== 'admin'
  const correctAnswerText = question.correct_answer?.trim()
    || (question.diagram ? formatCorrectAnswers(question.diagram) : '')

  function updateDiagramValue(blankId: string, value: string) {
    setDiagramValues((current) => ({ ...current, [blankId]: value }))
    setDiagramResults(null)
  }

  function checkDiagram() {
    if (!question.diagram) return
    if (diagramLocked) {
      toast('已掌握错题仅管理员可重新作答', 'error')
      return
    }
    if (!diagramAnswersComplete(question.diagram, diagramValues)) {
      toast('请先填写图中的所有空格', 'error')
      return
    }
    const results: Record<string, boolean> = {}
    for (const blank of question.diagram.blanks) {
      results[blank.id] = answerMatches(diagramValues[blank.id], blank.answer)
    }
    setDiagramResults(results)
    const allCorrect = question.diagram.blanks.every((blank) => results[blank.id])
    mutation.mutate({
      action: 'attempt',
      answer: formatDiagramAnswers(question.diagram, diagramValues),
      result: allCorrect ? 'correct' : 'wrong',
    })
  }

  return (
    <article id={`mistake-${question.id}`} className="mistake-card card p-4 break-inside-avoid sm:p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-xs text-ink2">
            {question.knowledge_point || '未分类'}
            {question.source === 'daily_training' && <span className="ml-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] text-amber-800 dark:bg-amber-950/35 dark:text-amber-200">来自今日强化</span>}
          </p>
          <p className="mt-1 text-xs text-dim">录入于 {formatTime(question.created_at)}{(question.wrong_count ?? 1) > 1 ? ` · 累计答错 ${question.wrong_count} 次` : ''}</p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {canEdit && onEdit && <button type="button" onClick={onEdit} title="编辑错题" aria-label="编辑错题" className="icon-btn h-9 w-9"><Icon name="edit" size={15} /></button>}
          {user.role === 'admin' && onDelete && <button type="button" onClick={onDelete} title="删除错题" aria-label="删除错题" className="icon-btn h-9 w-9 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-900/30"><Icon name="trash" size={15} /></button>}
          <span className={`badge shrink-0 ${mastered ? 'bg-emerald-50 text-emerald-800 dark:bg-emerald-950/35 dark:text-emerald-200' : 'bg-amber-50 text-amber-800 dark:bg-amber-950/35 dark:text-amber-200'}`}>{mastered ? '已掌握' : '待复习'}</span>
        </div>
      </div>

      <div className="mt-3 space-y-3 text-sm">
        <p className="text-[15px] leading-7 whitespace-pre-wrap">{question.stem}</p>
        {question.diagram ? (
          <div className="space-y-2">
            <InteractiveDiagram
              diagram={question.diagram}
              values={diagramValues}
              onChange={updateDiagramValue}
              results={diagramResults}
              readOnly={diagramLocked}
            />
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={mutation.isPending || diagramLocked}
                onClick={checkDiagram}
                className="btn-primary px-3.5 py-1.5 text-xs"
              >
                {mutation.isPending ? '正在检查…' : '检查答案'}
              </button>
              <button
                type="button"
                disabled={mutation.isPending || diagramLocked}
                onClick={() => { setDiagramValues({}); setDiagramResults(null) }}
                className="btn-outline px-3 py-1.5 text-xs"
              >
                清空重填
              </button>
              <span className="text-xs text-dim">在图中的空格里直接填写，再点「检查答案」自动判分</span>
            </div>
            {diagramLocked && <p className="text-xs text-dim">已掌握错题仅管理员可重新作答。</p>}
            {diagramResults && (
              <p
                role="status"
                className={`rounded-lg px-2.5 py-2 text-xs font-medium ${
                  diagramAllCorrect
                    ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/30 dark:text-emerald-200'
                    : 'bg-rose-50 text-rose-700 dark:bg-rose-950/30 dark:text-rose-200'
                }`}
              >
                {diagramAllCorrect
                  ? '全部正确！已记录本次复习结果。'
                  : `还有 ${diagramWrongCount} 个空不正确，可以修改后再检查。`}
              </p>
            )}
          </div>
        ) : figureSvg ? (
          <div className="space-y-1">
            <div className="overflow-hidden rounded-xl border border-line/60 bg-white p-2">
              <img src={svgDataUrl(figureSvg)} alt="错题配图" className="mx-auto max-h-64 w-auto" />
            </div>
            <button type="button" disabled={generatingFigure} onClick={() => void generateFigure(true)} className="text-xs text-primary-700 underline underline-offset-4 disabled:opacity-60 dark:text-primary-300">
              {generatingFigure ? '正在重新生成配图…' : '重新生成配图'}
            </button>
          </div>
        ) : question.figure_description ? (
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" disabled={generatingFigure} onClick={() => void generateFigure()} className="btn-outline px-3 py-1.5 text-xs">
              {generatingFigure ? '正在生成配图…' : '生成配图'}
            </button>
            <span className="text-xs text-dim">根据配图描述当场生成</span>
          </div>
        ) : null}
        {question.options && <ul className="grid gap-1.5 sm:grid-cols-2">{Object.entries(question.options).map(([key, value]) => <li key={key} className="rounded-xl bg-surface-2/65 px-3 py-2 leading-6"><b className="mr-1">{key}.</b>{value}</li>)}</ul>}
        <div className="rounded-xl border border-rose-100 bg-rose-50/60 p-3 dark:border-rose-900/40 dark:bg-rose-950/20"><p className="text-xs text-dim">上次作答</p><p className="mt-1 whitespace-pre-wrap text-rose-900 dark:text-rose-100">{question.student_answer?.trim() || '未作答 / 未识别'}</p></div>
        {showAnswer && <div className="fade-up rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/25 dark:text-emerald-100"><p className="text-xs font-medium">标准答案</p><p className="mt-1 whitespace-pre-wrap">{correctAnswerText || '未提供'}</p></div>}
      </div>

      <div className="mt-4 grid grid-cols-3 divide-x divide-line/60 rounded-xl bg-surface-2/55 py-2.5 text-center text-xs text-ink2">
        <span>复习 {review?.review_count ?? 0} 次</span><span>连对 {review?.streak ?? 0} 次</span><span className="px-1">最近 {formatTime(review?.last_reviewed_at)}</span>
      </div>

      <div className="review-actions mt-4 flex flex-wrap gap-2">
        {!question.diagram && <button onClick={() => setReviewing((value) => !value)} aria-expanded={reviewing} className="btn-primary px-3.5 text-sm"><Icon name="pen" size={14} />{reviewing ? '收起作答' : '重新作答'}</button>}
        <button onClick={() => setShowAnswer((value) => !value)} aria-expanded={showAnswer} className="btn-outline px-3.5 text-sm"><Icon name={showAnswer ? 'eye-off' : 'eye'} size={14} />{showAnswer ? '隐藏答案' : '显示答案'}</button>
        <button onClick={() => setChatOpen(true)} className="btn-outline px-3.5 text-sm"><Icon name="chat" size={14} />问这道题</button>
      </div>

      {reviewing && !question.diagram && <div className="review-actions fade-up mt-3 rounded-2xl border border-line/70 bg-surface-2/55 p-3.5">
        <label htmlFor={`review-answer-${question.id}`} className="text-sm font-semibold text-ink">这次你的答案是什么？</label>
        <textarea id={`review-answer-${question.id}`} value={answer} onChange={(event) => setAnswer(event.target.value)} rows={3} className="input mt-2 bg-surface" placeholder="写下答案，再按实际情况记录结果" autoFocus />
        <div className="mt-3 flex gap-2"><button disabled={mutation.isPending || !answer.trim()} onClick={() => attempt('correct')} className="btn-primary flex-1 px-3 text-sm"><Icon name="check" size={15} />这次答对了</button><button disabled={mutation.isPending || !answer.trim()} onClick={() => attempt('wrong')} className="btn-outline flex-1 px-3 text-sm">这次仍答错</button></div>
        <p className="mt-2.5 text-xs leading-5 text-dim">手动复习只记录熟练度，不影响知识点到期；知识点到期由今日强化统一更新。</p>
      </div>}

      {user.role === 'admin' && (
        <div className="mt-3 text-right">
          <button
            disabled={mutation.isPending}
            onClick={() => mutation.mutate({ action: mastered ? 'reopen' : 'mastered' })}
            className="text-[11px] text-dim underline decoration-line underline-offset-4 hover:text-ink2 disabled:opacity-60"
          >
            {mastered ? '恢复待复习（管理员）' : '标记已掌握（管理员）'}
          </button>
        </div>
      )}

      {mutation.isPending && <p className="mt-2 text-sm text-ink2" role="status">正在保存复习结果…</p>}

      <div className="mt-4">
        <ExplanationCard
          question={{ explanation, explain_state: explainState }}
          onRequestExplain={() => void requestExplain()}
          onRegenerateExplain={user.role !== 'student' ? () => void regenerateExplanation() : undefined}
          onRegenerateExamples={() => void regenerateExamples()}
          regenerating={regeneratingExamples}
          regeneratingExplain={regeneratingExplain}
          pending={mutation.isPending}
        />
      </div>

      <details className="review-history mt-3 rounded-xl border border-line/70 px-3 text-sm">
        <summary className="flex min-h-11 cursor-pointer items-center font-medium text-ink2">复习记录{review?.last_reviewed_at ? ` · 最近 ${formatTime(review.last_reviewed_at)}` : ''}</summary>
        {attempts.length > 0 ? <ul className="divide-y divide-line/60 pb-2">{attempts.map((item, index) => <li key={item.id ?? `${item.created_at}-${index}`} className="py-2"><div className="flex flex-wrap justify-between gap-2 text-xs text-ink2"><span>{formatTime(item.created_at)}</span><span className={item.result === 'correct' || item.result === 'mastered' ? 'text-emerald-700 dark:text-emerald-300' : 'text-rose-700 dark:text-rose-300'}>{attemptLabel(item)}</span></div><p className="mt-1 whitespace-pre-wrap">作答：{item.answer || '未填写'}</p></li>)}</ul> : <p className="pb-3 text-xs leading-5 text-ink2">暂无逐次作答明细；汇总：复习 {review?.review_count ?? 0} 次。</p>}
      </details>

      {chatOpen && (
        <Dialog title="问这道题" onClose={() => setChatOpen(false)} className="max-w-lg">
          <div className="h-[60vh] min-h-80">
            <ChatPanel mistakeId={question.id} />
          </div>
        </Dialog>
      )}
    </article>
  )
}

function csvCell(value: unknown) {
  let text = value == null ? '' : String(value)
  if (/^[=+\-@]/.test(text)) text = `'${text}`
  return `"${text.replace(/"/g, '""')}"`
}

export function MistakesPage() {
  const user = useOutletContext<User>()
  const [params, setParams] = useSearchParams()
  const toast = useToast()
  const qc = useQueryClient()
  const [exporting, setExporting] = useState(false)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<Mistake | null>(null)
  const [deleting, setDeleting] = useState<Mistake | null>(null)

  const remove = useMutation({
    mutationFn: (mistake: Mistake) => api.deleteMistake(mistake.id),
    onSuccess: async () => {
      toast('错题已删除')
      setDeleting(null)
      await invalidateLearningData(qc)
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '删除失败，请重试', 'error'),
  })

  const reviewParam = params.get('review')
  const review: ReviewFilter = user.role === 'admin' && reviewParam === 'mastered' ? 'mastered' : reviewParam === 'pending' ? 'pending' : 'all'
  const keyword = params.get('q') ?? ''
  const debouncedKeyword = useDebouncedValue(keyword)
  const page = Math.max(0, Number(params.get('page')) || 0)

  const query = useQuery({
    queryKey: ['mistakes', { review, q: debouncedKeyword, page }],
    queryFn: ({ signal }) => api.mistakes({ review, q: debouncedKeyword, limit: PAGE_SIZE, offset: page * PAGE_SIZE }, { signal }),
  })
  const groups = query.data?.groups ?? []
  const rows = groups.flatMap((group) => group.questions)
  const total = query.data?.total ?? 0
  const filtered = review !== 'all' || !!keyword

  useEffect(() => {
    const target = emptyPageTarget(page, total, PAGE_SIZE, rows.length)
    if (target === null) return
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set('page', String(target))
      return next
    })
  }, [page, total, rows.length, setParams])

  function update(key: string, value: string, replace = false) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (value) next.set(key, value)
      else next.delete(key)
      next.delete('page')
      return next
    }, { replace })
  }

  async function exportCsv() {
    if (exporting || total === 0) return
    setExporting(true)
    try {
      const result = await api.mistakes({ review, q: debouncedKeyword, limit: 0, offset: 0 })
      const exportRows = result.groups.flatMap((group) => group.questions)
      const header = ['知识点', '题干', '上次作答', '标准答案', '复习状态', '复习次数', '连续答对', '来源', '最近复习', '添加时间']
      const data = exportRows.map((question) => [
        question.knowledge_point ?? '未分类', question.stem ?? '',
        question.student_answer ?? '', question.correct_answer ?? '',
        question.review?.mastered ? '已掌握' : '待复习', question.review?.review_count ?? 0,
        question.review?.streak ?? 0, question.source === 'daily_training' ? '今日强化' : '手动录入',
        formatTime(question.review?.last_reviewed_at), formatTime(question.created_at),
      ])
      const csv = '﻿' + [header, ...data].map((row) => row.map(csvCell).join(',')).join('\r\n')
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `错题本-${new Date().toISOString().slice(0, 10)}.csv`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      toast(`已导出当前筛选的 ${exportRows.length} 道错题`)
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '导出失败，请重试', 'error')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="mistakes-page space-y-5">
      <PageHeader
        title="错题复习"
        description="浏览错题、重做并查看讲解；AI 会自动归纳知识点，今日强化会按知识点安排训练。"
        helpAnchor="mistakes"
        actions={<><button onClick={() => setAdding(true)} className="btn-primary flex-1 px-3 sm:flex-none"><Icon name="plus" size={15} />添加错题</button><button disabled={total === 0 || exporting} onClick={() => void exportCsv()} className="btn-outline flex-1 px-3 sm:flex-none"><Icon name="download" size={15} />{exporting ? '导出中…' : '导出 CSV'}</button></>}
      />

      <section className="filter-panel card space-y-3 p-3.5" aria-label="错题筛选">
        <div className="no-scrollbar flex items-center gap-2 overflow-x-auto pb-1" role="group" aria-label="复习状态">
          {([{ key: 'all', label: '全部' }, { key: 'pending', label: '待复习' }] as const).map((item) => <button key={item.key} aria-pressed={review === item.key} onClick={() => update('review', item.key === 'all' ? '' : item.key)} className={`chip shrink-0 ${review === item.key ? 'chip-active' : ''}`}>{item.label}</button>)}
          {user.role === 'admin' && (
            <button aria-pressed={review === 'mastered'} onClick={() => update('review', review === 'mastered' ? '' : 'mastered')} className={`ml-auto shrink-0 text-[11px] text-dim underline underline-offset-4 ${review === 'mastered' ? 'text-ink2' : ''}`}>已掌握</button>
          )}
        </div>
        <div className="border-t border-line/60 pt-3">
          <label><span className="mb-1.5 block text-xs font-medium text-ink2">关键词</span><input value={keyword} onChange={(event) => update('q', event.target.value, true)} className="input" placeholder="题干、答案或知识点" /></label>
        </div>
      </section>

      <div className="flex items-center justify-between gap-3"><p className="text-sm text-ink2" aria-live="polite">共 <b className="font-serif text-lg text-ink">{total}</b> 道错题</p>{filtered && <button onClick={() => setParams({})} className="btn-ghost min-h-9 px-2 text-xs">清空筛选<Icon name="x" size={13} /></button>}</div>
      {query.isPending ? <div className="space-y-3">{[0, 1, 2].map((item) => <div key={item} className="skeleton h-44" />)}</div> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : rows.length === 0 ? (
        <EmptyState icon={filtered ? 'target' : 'bookmark'} title={filtered ? '没有符合筛选条件的错题' : '错题本是空的'} description={filtered ? '可清空筛选查看全部错题。' : '点「添加错题」拍照或手动录入，AI 会自动归纳知识点。'} action={filtered ? <button onClick={() => setParams({})} className="btn-outline px-4">清空筛选</button> : <button onClick={() => setAdding(true)} className="btn-primary px-4">添加错题</button>} />
      ) : (
        <div data-tour="mistake-list" className="space-y-6">
          {groups.map((group) => <section key={group.knowledge_point} className="mistake-group space-y-3"><h2 className="flex items-center gap-2.5 font-serif text-xl font-bold"><span className="h-4 w-1 rounded-full bg-primary-500" />{group.knowledge_point}<span className="badge bg-rose-50 text-rose-700 dark:bg-rose-950/35 dark:text-rose-300">{group.questions.length} 题</span></h2><div className="grid gap-4 xl:grid-cols-2">{group.questions.map((question) => <MistakeCard key={question.id} question={question} user={user} onEdit={user.role !== 'student' ? () => setEditing(question) : undefined} onDelete={user.role === 'admin' ? () => setDeleting(question) : undefined} />)}</div></section>)}
        </div>
      )}
      <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={(value) => setParams((old) => { const next = new URLSearchParams(old); next.set('page', String(value)); return next })} />
      {adding && <SingleMistakeDialog isAdmin={user.role === 'admin'} onClose={() => setAdding(false)} />}
      {editing && <SingleMistakeDialog initial={{ mistake: editing }} isAdmin={user.role === 'admin'} onClose={() => setEditing(null)} />}
      {deleting && (
        <ConfirmDialog
          title="删除错题"
          description={`确定删除这道错题「${(deleting.stem || '未命名').slice(0, 30)}」吗？相关讲解、聊天和复习记录也会一并删除。`}
          pending={remove.isPending}
          onClose={() => !remove.isPending && setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}
    </div>
  )
}

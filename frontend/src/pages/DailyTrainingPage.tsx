import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { api, ApiError } from '../api'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { useToast } from '../components/Toast'
import { TrainingQuiz } from '../components/TrainingQuiz'
import type { DailyTrainingState, TrainingAnswerValue, TrainingSession, User } from '../types'
import { invalidateTrainingData } from '../utils/query'

export function DailyTrainingPage() {
  const user = useOutletContext<User>()
  const qc = useQueryClient()
  const toast = useToast()
  const [answers, setAnswers] = useState<Record<string, TrainingAnswerValue>>({})
  const [confirmRegenerate, setConfirmRegenerate] = useState(false)

  const query = useQuery({
    queryKey: ['training', 'daily'],
    queryFn: ({ signal }) => api.getDailyTraining({ signal }),
    refetchInterval: (result) => result.state.data?.session?.status === 'generating' ? 2000 : false,
  })
  const session = query.data?.session ?? null

  useEffect(() => {
    setAnswers(session?.answers ?? {})
  }, [session?.id, session?.status])

  function updateSession(updated: TrainingSession) {
    qc.setQueryData<DailyTrainingState>(['training', 'daily'], (old) => old ? { ...old, session: updated } : old)
  }

  const start = useMutation({
    mutationFn: api.startDailyTraining,
    onSuccess: ({ session: created }) => updateSession(created),
    onError: (error) => toast(error instanceof ApiError ? error.message : '开始失败，请重试', 'error'),
  })

  const saveDraft = useMutation({
    mutationFn: (next: Record<string, TrainingAnswerValue>) => api.saveDailyAnswers(next),
    onError: (error) => toast(error instanceof ApiError ? error.message : '作答进度保存失败，请检查网络', 'error'),
  })

  const submit = useMutation({
    mutationFn: (finalAnswers: Record<string, TrainingAnswerValue>) => api.submitDailyTraining(finalAnswers),
    onSuccess: async ({ session: updated }) => {
      updateSession(updated)
      await invalidateTrainingData(qc)
      toast('已判卷，错题已按规则更新到错题本')
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '提交失败，请重试', 'error'),
  })

  const regenerate = useMutation({
    mutationFn: api.regenerateDailyTraining,
    onSuccess: async ({ session: created }) => {
      updateSession(created)
      setConfirmRegenerate(false)
      await invalidateTrainingData(qc)
      toast('已重新生成今日一套')
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '重新生成失败，请重试', 'error'),
  })

  function select(qid: string, value: TrainingAnswerValue) {
    if (!session || session.status !== 'ready') return
    const next = { ...answers, [qid]: value }
    setAnswers(next)
    saveDraft.mutate(next)
  }

  const regenerateLink = user.role === 'admin' && (
    <button type="button" onClick={() => setConfirmRegenerate(true)} className="text-xs text-dim underline underline-offset-4 hover:text-ink2">
      管理员选项：重新生成今日一套
    </button>
  )

  return (
    <div className="space-y-5">
      <PageHeader
        title="今日强化"
        description="系统按知识点到期状态和错题数量自动挑选内容，每天生成 10 道题：5 道选择题、3 道填空题、2 道图形填空题；提交前可修改，提交后只判卷一次。"
        helpAnchor="daily"
      />

      {query.isPending ? (
        <div className="card flex items-center gap-3 p-6 text-sm text-ink2"><Spinner /> 正在查看今日强化…</div>
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : !session ? (
        query.data?.can_start ? (
          <section className="card space-y-4 p-6">
            <div className="flex items-center gap-2 text-primary-700 dark:text-primary-300">
              <Icon name="sparkles" size={22} />
              <h2 className="font-serif text-xl font-bold text-ink">今天的强化还没开始</h2>
            </div>
            <p className="text-sm leading-6 text-ink2">
              将根据当前到期状态和错题数量，自动选出最多 5 个知识点，共生成 10 道题：5 道选择题、3 道填空题、2 道图形填空题。题目基于素材库背景，需要配图的题目会自动配图。
            </p>
            <button type="button" disabled={start.isPending} onClick={() => start.mutate()} className="btn-primary px-6">
              {start.isPending ? '正在开始…' : '开始今日强化'}
            </button>
          </section>
        ) : (
          <EmptyState
            icon="bookmark"
            title="暂无待复习错题"
            description="先添加错题，系统会自动归纳知识点；有错题后就可以开始今日强化。"
            action={<Link to="/mistakes" className="btn-primary px-4">去错题复习</Link>}
          />
        )
      ) : session.status === 'generating' ? (
        <section className="card flex items-start gap-3 p-6" role="status">
          <Spinner className="mt-1 h-5 w-5" />
          <div>
            <p className="text-sm font-semibold">AI 正在出题…</p>
            <p className="mt-1 text-xs leading-5 text-ink2">正在按知识点生成 5 道选择题、3 道填空题、2 道图形填空题并按需绘制配图，通常需要几十秒，请稍候，本页会自动刷新。</p>
          </div>
        </section>
      ) : session.status === 'failed' ? (
        <section className="card space-y-3 p-6">
          <p className="text-sm font-semibold text-rose-700 dark:text-rose-300">今日强化生成失败</p>
          <p className="text-xs text-ink2">{session.error || 'AI 暂时没有返回完整题目，请重试。'}</p>
          <button type="button" disabled={start.isPending} onClick={() => start.mutate()} className="btn-primary px-5">
            {start.isPending ? '正在重新生成…' : '重试'}
          </button>
        </section>
      ) : (
        <TrainingQuiz
          session={session}
          answers={answers}
          onSelect={select}
          onSubmit={() => submit.mutate(answers)}
          submitting={submit.isPending}
          submitLabel="提交并判卷"
        />
      )}

      {regenerateLink && <div className="pt-2 text-center">{regenerateLink}</div>}
      {confirmRegenerate && (
        <ConfirmDialog
          title="重新生成今日一套"
          description="当前这套题和作答结果会被替换，且无法恢复。确定重新生成吗？"
          pending={regenerate.isPending}
          onClose={() => !regenerate.isPending && setConfirmRegenerate(false)}
          onConfirm={() => regenerate.mutate()}
        />
      )}
    </div>
  )
}

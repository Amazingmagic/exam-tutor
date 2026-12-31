import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../api'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { Spinner } from '../components/Spinner'
import { useToast } from '../components/Toast'
import { TrainingQuiz } from '../components/TrainingQuiz'
import type { ComprehensiveState, TrainingAnswerValue, TrainingSession } from '../types'

export function ComprehensivePage() {
  const qc = useQueryClient()
  const toast = useToast()
  const [answers, setAnswers] = useState<Record<string, TrainingAnswerValue>>({})

  const query = useQuery({
    queryKey: ['training', 'comprehensive'],
    queryFn: ({ signal }) => api.getComprehensiveTraining({ signal }),
    refetchInterval: (result) => result.state.data?.session?.status === 'generating' ? 2000 : false,
  })
  const session = query.data?.session ?? null

  useEffect(() => {
    setAnswers(session?.answers ?? {})
  }, [session?.id, session?.status])

  function updateSession(updated: TrainingSession) {
    qc.setQueryData<ComprehensiveState>(['training', 'comprehensive'], (old) => old ? { ...old, session: updated } : old)
  }

  const start = useMutation({
    mutationFn: api.startComprehensiveTraining,
    onSuccess: async ({ session: created }) => {
      updateSession(created)
      await qc.invalidateQueries({ queryKey: ['training', 'comprehensive'] })
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '开始失败，请重试', 'error'),
  })

  const saveDraft = useMutation({
    mutationFn: (next: Record<string, TrainingAnswerValue>) => api.saveComprehensiveAnswers(next),
    onError: (error) => toast(error instanceof ApiError ? error.message : '作答进度保存失败，请检查网络', 'error'),
  })

  const submit = useMutation({
    mutationFn: (finalAnswers: Record<string, TrainingAnswerValue>) => api.submitComprehensiveTraining(finalAnswers),
    onSuccess: ({ session: updated }) => {
      updateSession(updated)
      toast('综合突击已判卷')
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '提交失败，请重试', 'error'),
  })

  function select(qid: string, value: TrainingAnswerValue) {
    if (!session || session.status !== 'ready') return
    const next = { ...answers, [qid]: value }
    setAnswers(next)
    saveDraft.mutate(next)
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="综合突击"
        description="考前模拟测试：覆盖所有有待复习错题的知识点，每个知识点 1 道题（选择题、填空题或图形填空）。只判卷，不写入错题库、不改变知识点到期，也不计入统计。"
        helpAnchor="comprehensive"
      />

      {query.isPending ? (
        <div className="card flex items-center gap-3 p-6 text-sm text-ink2"><Spinner /> 正在查看综合突击…</div>
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : !session ? (
        query.data?.can_start ? (
          <section className="card space-y-4 p-6">
            <div className="flex items-center gap-2 text-primary-700 dark:text-primary-300">
              <Icon name="target" size={22} />
              <h2 className="font-serif text-xl font-bold text-ink">开始一套考前模拟</h2>
            </div>
            <p className="text-sm leading-6 text-ink2">
              将覆盖当前 {query.data?.knowledge_point_count ?? 0} 个有待复习错题的知识点，每个知识点出 1 道题（选择题、填空题或图形填空），共 {query.data?.knowledge_point_count ?? 0} 题。
              开始后需完成并提交，不能中途放弃或重开。
            </p>
            <button type="button" disabled={start.isPending} onClick={() => start.mutate()} className="btn-primary px-6">
              {start.isPending ? '正在开始…' : '开始综合突击'}
            </button>
          </section>
        ) : (
          <EmptyState
            icon="target"
            title="暂无待复习错题"
            description="综合突击会针对错题本中所有待复习知识点出题，先添加错题后再来模拟。"
            action={<Link to="/mistakes" className="btn-primary px-4">去错题复习</Link>}
          />
        )
      ) : session.status === 'generating' ? (
        <section className="card flex items-start gap-3 p-6" role="status">
          <Spinner className="mt-1 h-5 w-5" />
          <div>
            <p className="text-sm font-semibold">AI 正在生成综合突击试卷…</p>
            <p className="mt-1 text-xs leading-5 text-ink2">每个待复习知识点生成 1 道题并按需绘制配图，题目较多时需要稍等，本页会自动刷新。</p>
          </div>
        </section>
      ) : session.status === 'failed' ? (
        <section className="card space-y-3 p-6">
          <p className="text-sm font-semibold text-rose-700 dark:text-rose-300">综合突击生成失败</p>
          <p className="text-xs text-ink2">{session.error || 'AI 暂时没有返回完整题目，请重试。'}</p>
          <button type="button" disabled={start.isPending} onClick={() => start.mutate()} className="btn-primary px-5">
            {start.isPending ? '正在重新生成…' : '重试'}
          </button>
        </section>
      ) : (
        <>
          <TrainingQuiz
            session={session}
            answers={answers}
            onSelect={select}
            onSubmit={() => submit.mutate(answers)}
            submitting={submit.isPending}
            submitLabel="提交试卷"
          />
          {session.status === 'submitted' && (
            <div className="flex justify-center">
              <button
                type="button"
                disabled={start.isPending || !query.data?.can_start}
                onClick={() => start.mutate()}
                className="btn-primary px-6"
              >
                {start.isPending ? '正在生成新一套…' : '开始新一套综合突击'}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}

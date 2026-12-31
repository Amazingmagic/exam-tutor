import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import { api } from '../api'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { SingleMistakeDialog } from '../components/SingleMistakeDialog'
import { Spinner } from '../components/Spinner'
import type { User } from '../types'

export function DashboardPage() {
  const user = useOutletContext<User>()
  const [adding, setAdding] = useState(false)

  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: ({ signal }) => api.overview({ signal }),
  })
  const daily = useQuery({
    queryKey: ['training', 'daily'],
    queryFn: ({ signal }) => api.getDailyTraining({ signal }),
    refetchInterval: (result) => result.state.data?.session?.status === 'generating' ? 2000 : false,
  })
  const students = useQuery({
    queryKey: ['students'],
    queryFn: ({ signal }) => api.listStudents({ signal }),
  })
  const child = students.data?.students[0]

  const session = daily.data?.session
  const answered = session ? session.questions.filter((q) => {
    const value = session.answers?.[q.id]
    const isBlank = q.question_type === 'diagram_fill' || q.question_type === 'fill_blank' || !!q.diagram
    if (isBlank) {
      const blanks = q.question_type === 'fill_blank' ? q.blanks ?? [] : q.diagram?.blanks ?? []
      return !!value && typeof value === 'object' && blanks.length > 0
        && blanks.every((blank) => String(value[blank.id] ?? '').trim().length > 0)
    }
    return typeof value === 'string' && value.length > 0
  }).length : 0
  const dailyStatus = !session
    ? daily.data?.can_start
      ? '今日 10 道题等你开始'
      : '暂无待复习错题'
    : session.status === 'generating'
      ? 'AI 正在出题，请稍候…'
      : session.status === 'ready'
        ? `进行中 · 已答 ${answered}/${session.questions.length}`
        : session.status === 'submitted'
          ? `今日已完成 · ${session.result?.score_percent ?? 0} 分`
          : '生成失败，点击重试'

  return (
    <div className="space-y-5">
      <PageHeader
        title={child ? `${child.name}的今日强化` : '今日强化'}
        description="先看今日强化，再随时把新错题加进错题本。"
        helpAnchor="home"
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <Link
          to="/daily"
          className="card group flex min-h-44 flex-col justify-between border-primary-200/80 bg-gradient-to-br from-primary-50 to-surface p-5 transition-colors hover:border-primary-400 dark:border-primary-900/60 dark:from-primary-950/35"
        >
          <div>
            <div className="flex items-center gap-2 text-primary-700 dark:text-primary-300">
              <Icon name="sparkles" size={24} />
              <h2 className="font-serif text-2xl font-bold">今日强化</h2>
            </div>
            <p className="mt-2 text-sm leading-6 text-ink2">每天 10 道题：5 道选择题、3 道填空题、2 道图形填空题；提交后判卷，错题自动入库。</p>
          </div>
          <div className="mt-4 flex items-center justify-between gap-2">
            <span className="text-sm font-medium text-primary-800 dark:text-primary-200">{dailyStatus}</span>
            <span className="btn-primary px-4">{session?.status === 'ready' ? '继续作答' : session?.status === 'submitted' ? '查看结果' : '进入今日强化'}</span>
          </div>
        </Link>

        <button
          type="button"
          onClick={() => setAdding(true)}
          className="card group flex min-h-44 flex-col justify-between border-emerald-200/80 bg-gradient-to-br from-emerald-50 to-surface p-5 text-left transition-colors hover:border-emerald-400 dark:border-emerald-900/60 dark:from-emerald-950/25"
        >
          <div>
            <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300">
              <Icon name="plus" size={24} />
              <h2 className="font-serif text-2xl font-bold">添加错题</h2>
            </div>
            <p className="mt-2 text-sm leading-6 text-ink2">拍照识别或手动填写，AI 会结合题干和答案自动归纳知识点，并生成讲解与举一反三。</p>
          </div>
          <div className="mt-4 flex items-center justify-between gap-2">
            <span className="text-sm font-medium text-emerald-800 dark:text-emerald-200">拍一道题或手动录入</span>
            <span className="btn-primary bg-emerald-700 px-4 hover:bg-emerald-800">添加错题</span>
          </div>
        </button>
      </div>

      <section className="grid grid-cols-3 gap-3" aria-label="错题概览">
        {overview.isPending ? (
          <div className="col-span-3 flex items-center gap-2 rounded-2xl bg-surface-2/60 p-4 text-sm text-ink2"><Spinner /> 正在加载概览…</div>
        ) : overview.isError ? (
          <div className="col-span-3 rounded-2xl bg-rose-50 p-4 text-sm text-rose-700 dark:bg-rose-950/25 dark:text-rose-200">概览加载失败，稍后重试。</div>
        ) : (
          <>
            <Link to="/mistakes?review=pending" className="rounded-2xl border border-line bg-surface p-3.5 text-center transition-colors hover:border-primary-300">
              <p className="font-serif text-3xl font-bold text-ink">{overview.data.pending_mistakes}</p>
              <p className="mt-1 text-xs text-ink2">待复习错题</p>
            </Link>
            <Link to="/mistakes" className="rounded-2xl border border-line bg-surface p-3.5 text-center transition-colors hover:border-primary-300">
              <p className="font-serif text-3xl font-bold text-ink">{overview.data.pending_knowledge_points}</p>
              <p className="mt-1 text-xs text-ink2">待复习知识点</p>
            </Link>
            <div className="rounded-2xl border border-line bg-surface p-3.5 text-center">
              <p className="font-serif text-3xl font-bold text-amber-700 dark:text-amber-300">{overview.data.due_knowledge_points}</p>
              <p className="mt-1 text-xs text-ink2">已到期知识点</p>
            </div>
          </>
        )}
      </section>

      {students.isSuccess && students.data.students.length === 0 && (
        <p className="rounded-2xl bg-amber-50 p-4 text-sm text-amber-800 dark:bg-amber-950/25 dark:text-amber-200">
          还没有孩子档案，建议先到 <Link to="/students" className="font-semibold underline">孩子档案</Link> 创建，方便学生账号关联错题。
        </p>
      )}

      {adding && (
        <SingleMistakeDialog
          isAdmin={user.role === 'admin'}
          onClose={() => setAdding(false)}
        />
      )}
    </div>
  )
}

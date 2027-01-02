import { Icon, type IconName } from './Icon'
import { Markdown } from './Markdown'
import { Spinner } from './Spinner'
import type { ExplanationExample, Mistake } from '../types'

const SECTIONS: { key: 'knowledge_point' | 'answer_analysis' | 'why_wrong' | 'tips'; label: string; icon: IconName }[] = [
  { key: 'knowledge_point', label: '考点', icon: 'target' },
  { key: 'answer_analysis', label: '答案解析', icon: 'lightbulb' },
  { key: 'why_wrong', label: '易错点', icon: 'alert' },
  { key: 'tips', label: '记忆技巧', icon: 'sparkles' },
]

function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

function normalizeExamples(value: unknown): ExplanationExample[] {
  const items = Array.isArray(value) ? value : typeof value === 'string' && value.trim() ? [value] : []
  const out: ExplanationExample[] = []
  for (const item of items) {
    if (typeof item === 'string') {
      out.push({ stem: item })
    } else if (item && typeof item === 'object') {
      const source = item as Record<string, unknown>
      const example: ExplanationExample = {
        stem: typeof source.stem === 'string' ? source.stem : '',
        answer: typeof source.answer === 'string' ? source.answer : '',
        reasoning: typeof source.reasoning === 'string' ? source.reasoning : '',
        figure_description: typeof source.figure_description === 'string' ? source.figure_description : '',
        figure_svg: typeof source.figure_svg === 'string' ? source.figure_svg : '',
      }
      if (example.stem || example.answer || example.reasoning) out.push(example)
    }
  }
  return out
}

export function ExplanationExamples({
  examples: rawExamples,
  onRegenerate,
  regenerating = false,
  pending = false,
}: {
  examples: unknown
  onRegenerate?: () => void
  regenerating?: boolean
  pending?: boolean
}) {
  const examples = normalizeExamples(rawExamples)
  return (
    <div>
      <div className="mb-1 flex items-center gap-1 text-xs font-semibold text-dim">
        <Icon name="book-open" size={13} /> 举一反三
        {onRegenerate && (
          <button
            type="button"
            onClick={onRegenerate}
            disabled={regenerating || pending}
            className="ml-auto rounded-lg px-2 py-1 text-xs font-medium text-primary-700 transition-colors hover:bg-primary-50 disabled:opacity-60 dark:text-primary-300 dark:hover:bg-primary-950/40"
          >
            {regenerating ? '正在换题…' : '换一批'}
          </button>
        )}
      </div>
      {examples.length === 0 ? (
        <p className="text-sm text-dim">暂无应用题</p>
      ) : (
        <div className="space-y-2">
          {examples.map((example, index) => (
            <div key={index} className="rounded-xl border border-primary-200/60 bg-surface p-3 text-sm dark:border-primary-900/40">
              <div className="whitespace-pre-wrap leading-relaxed">{example.stem}</div>
              {example.figure_svg && (
                <div className="mt-2 overflow-hidden rounded-lg border border-line/50 bg-white p-2">
                  <img src={svgDataUrl(example.figure_svg)} alt="应用题配图" className="mx-auto max-h-64 w-auto" />
                </div>
              )}
              {example.answer && (
                <div className="mt-2 border-t border-line/60 pt-2">
                  <span className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">答案：</span>
                  <span className="whitespace-pre-wrap text-ink2">{example.answer}</span>
                </div>
              )}
              {example.reasoning && (
                <div className="mt-1.5">
                  <span className="text-xs font-semibold text-ink2">思路：</span>
                  <span className="whitespace-pre-wrap text-ink2">{example.reasoning}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function ExplanationCard({
  question,
  onRequestExplain,
  onRegenerateExplain,
  onRegenerateExamples,
  regenerating = false,
  regeneratingExplain = false,
  pending = false,
}: {
  question: Pick<Mistake, 'explanation' | 'explain_state'>
  onRequestExplain: () => void
  onRegenerateExplain?: () => void
  onRegenerateExamples?: () => void
  regenerating?: boolean
  regeneratingExplain?: boolean
  pending?: boolean
}) {
  const { explanation, explain_state } = question

  if (explanation) {
    return (
      <div className="fade-up space-y-3.5 rounded-2xl border border-primary-200/70 bg-primary-50/40 p-4 dark:border-primary-900/50 dark:bg-primary-900/10">
        <div className="flex flex-wrap items-center gap-2">
          <h4 className="flex items-center gap-1.5 text-sm font-bold text-primary-700 dark:text-primary-300">
            <Icon name="sparkles" size={15} /> AI 讲解
          </h4>
          {onRegenerateExplain && (
            <button
              type="button"
              onClick={onRegenerateExplain}
              disabled={regeneratingExplain || pending}
              title="让 AI 根据当前题目和知识点重新生成讲解（会替换现有讲解）"
              className="ml-auto rounded-lg px-2 py-1 text-xs font-medium text-primary-700 transition-colors hover:bg-primary-50 disabled:opacity-60 dark:text-primary-300 dark:hover:bg-primary-950/40"
            >
              {regeneratingExplain ? '正在提交…' : '重新生成讲解'}
            </button>
          )}
        </div>
        {SECTIONS.map(({ key, label, icon }) => {
          const text = explanation[key]
          if (!text) return null
          return (
            <div key={key}>
              <div className="mb-0.5 flex items-center gap-1 text-xs font-semibold text-dim">
                <Icon name={icon} size={13} /> {label}
              </div>
              <Markdown text={String(text)} />
            </div>
          )
        })}
        <ExplanationExamples
          examples={explanation.examples}
          onRegenerate={onRegenerateExamples}
          regenerating={regenerating}
          pending={pending}
        />
      </div>
    )
  }

  if (explain_state === 'queued' || explain_state === 'generating') {
    return (
      <div className="card flex items-center gap-3 p-4">
        <Spinner className="h-5 w-5" />
        <div className="flex-1">
          <p className="text-sm font-medium">
            {explain_state === 'generating' ? 'AI 正在撰写讲解…' : '讲解排队中…'}
          </p>
          <div className="mt-2 space-y-1.5">
            <div className="skeleton h-2 w-4/5" />
            <div className="skeleton h-2 w-3/5" />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="rounded-2xl border border-dashed border-line-strong p-5 text-center">
      <Icon name="sparkles" size={22} className="mx-auto text-dim" />
      <p className="mt-2 text-sm text-dim">
        {explain_state === 'failed' ? '讲解生成失败' : '这道题还没有讲解'}
      </p>
      <button disabled={pending} onClick={onRequestExplain} className="btn-primary mt-3 px-4 py-1.5 text-sm">
        {pending ? '正在提交…' : explain_state === 'failed' ? '重新生成' : '生成讲解'}
      </button>
    </div>
  )
}

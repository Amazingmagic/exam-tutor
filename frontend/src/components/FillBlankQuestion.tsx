import type { TextBlank } from '../types'

const PLACEHOLDER_RE = /(_{3,}|＿{3,}|（\s*）|\(\s*\))/g

function BlankField({
  blank,
  value,
  onChange,
  readOnly,
  status,
  inline = false,
}: {
  blank: TextBlank
  value: string
  onChange?: (value: string) => void
  readOnly: boolean
  status?: boolean
  inline?: boolean
}) {
  const label = blank.label || blank.id
  const tone = status === true
    ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
    : status === false
      ? 'border-rose-500 bg-rose-50 text-rose-800'
      : 'border-primary-300 bg-white text-slate-900'
  const size = inline ? 'h-9 w-20 align-middle' : 'h-10 w-28 sm:w-32'
  if (readOnly) {
    return (
      <span
        aria-label={`空格 ${label}：${value || '未填'}`}
        className={`${inline ? 'mx-1 inline-flex' : 'inline-flex'} ${size} items-center justify-center rounded-lg border-2 px-1 text-center text-[15px] font-bold shadow-sm ${tone}`}
      >
        <span className="max-w-full truncate">{value || '—'}</span>
      </span>
    )
  }
  return (
    <input
      aria-label={`空格 ${label}`}
      value={value}
      onChange={(event) => onChange?.(event.target.value)}
      maxLength={20}
      autoComplete="off"
      autoCorrect="off"
      autoCapitalize="off"
      spellCheck={false}
      placeholder={label}
      className={`${inline ? 'mx-1 inline-block' : 'inline-block'} ${size} rounded-lg border-2 px-1 text-center text-[15px] font-bold shadow-sm outline-none transition-colors focus:border-primary-500 focus:ring-2 focus:ring-primary-200 ${tone}`}
    />
  )
}

export function FillBlankQuestion({
  stem,
  blanks,
  values,
  onChange,
  results,
  readOnly = false,
}: {
  stem: string
  blanks: TextBlank[]
  values: Record<string, string>
  onChange?: (blankId: string, value: string) => void
  results?: Record<string, boolean> | null
  readOnly?: boolean
}) {
  const statusFor = (blankId: string) => (results ? results[blankId] : undefined)
  const parts = stem.split(PLACEHOLDER_RE)
  const placeholderCount = parts.filter((_, index) => index % 2 === 1).length
  if (blanks.length > 0 && placeholderCount === blanks.length) {
    let blankIndex = 0
    return (
      <div className="mt-3 text-[15px] leading-9 whitespace-pre-wrap" role="group" aria-label="填空题">
        {parts.map((part, index) => {
          if (index % 2 === 1) {
            const blank = blanks[blankIndex]
            blankIndex += 1
            return (
              <BlankField
                key={blank.id}
                blank={blank}
                value={values[blank.id] ?? ''}
                onChange={(value) => onChange?.(blank.id, value)}
                readOnly={readOnly}
                status={statusFor(blank.id)}
                inline
              />
            )
          }
          return <span key={index}>{part}</span>
        })}
      </div>
    )
  }
  return (
    <div className="mt-3 space-y-3" role="group" aria-label="填空题">
      <p className="text-[15px] leading-7 whitespace-pre-wrap">{stem}</p>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-line/60 bg-surface-2/40 p-2.5">
        {blanks.map((blank) => (
          <label key={blank.id} className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink2">
            <span>{blank.label || blank.id}</span>
            <BlankField
              blank={blank}
              value={values[blank.id] ?? ''}
              onChange={(value) => onChange?.(blank.id, value)}
              readOnly={readOnly}
              status={statusFor(blank.id)}
            />
          </label>
        ))}
      </div>
    </div>
  )
}

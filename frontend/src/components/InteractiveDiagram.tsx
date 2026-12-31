import type { DiagramData } from '../types'

function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

function parseViewBox(svg: string): { minX: number; minY: number; width: number; height: number } {
  const match = /viewBox\s*=\s*["']\s*([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)[,\s]+([-\d.]+)\s*["']/i.exec(svg)
  if (!match) return { minX: 0, minY: 0, width: 480, height: 320 }
  const [minX, minY, width, height] = match.slice(1).map(Number)
  if (!(width > 0) || !(height > 0)) return { minX: 0, minY: 0, width: 480, height: 320 }
  return { minX, minY, width, height }
}

export function InteractiveDiagram({
  diagram,
  values,
  onChange,
  results,
  readOnly = false,
  className = '',
}: {
  diagram: DiagramData
  values: Record<string, string>
  onChange?: (blankId: string, value: string) => void
  results?: Record<string, boolean> | null
  readOnly?: boolean
  className?: string
}) {
  const box = parseViewBox(diagram.svg)
  const wide = box.width > 480
  const displayMaxWidth = wide
    ? Math.min(720, Math.max(480, Math.round(box.width)))
    : 480
  const displayMinWidth = wide
    ? Math.min(displayMaxWidth, Math.max(480, Math.round(box.width * 0.85)))
    : undefined
  const dense = diagram.blanks.length > 8
  const textSize = dense ? 'text-[11px]' : 'text-[clamp(11px,3.2vw,16px)]'
  return (
    <div className={`w-full overflow-x-auto ${className}`}>
      <div
        role="group"
        aria-label="图形填空题"
        className="relative mx-auto overflow-hidden rounded-xl border border-line/60 bg-white"
        style={{
          width: '100%',
          maxWidth: `${displayMaxWidth}px`,
          minWidth: displayMinWidth ? `${displayMinWidth}px` : undefined,
          aspectRatio: `${box.width} / ${box.height}`,
        }}
      >
        <img
          src={svgDataUrl(diagram.svg)}
          alt="图形填空题配图"
          className="pointer-events-none absolute inset-0 h-full w-full select-none"
          draggable={false}
        />
        {diagram.blanks.map((blank) => {
          const left = ((blank.x - box.minX) / box.width) * 100
          const top = ((blank.y - box.minY) / box.height) * 100
          const width = (blank.width / box.width) * 100
          const height = (blank.height / box.height) * 100
          const style = {
            left: `${left}%`,
            top: `${top}%`,
            width: `${width}%`,
            height: `${height}%`,
          }
          const value = values[blank.id] ?? ''
          const status = results ? results[blank.id] : undefined
          const tone = status === true
            ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
            : status === false
              ? 'border-rose-500 bg-rose-50 text-rose-800'
              : 'border-primary-300 bg-white text-slate-900'
          const label = blank.label || blank.id
          if (readOnly) {
            return (
              <div
                key={blank.id}
                aria-label={`空格 ${label}：${value || '未填'}`}
                style={style}
                className={`absolute z-10 flex items-center justify-center rounded-lg border-2 px-0.5 text-center font-bold shadow-sm ${textSize} ${tone}`}
              >
                <span className="max-w-full truncate">{value || '—'}</span>
              </div>
            )
          }
          return (
            <input
              key={blank.id}
              aria-label={`空格 ${label}`}
              value={value}
              onChange={(event) => onChange?.(blank.id, event.target.value)}
              maxLength={20}
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="off"
              spellCheck={false}
              placeholder={label}
              style={style}
              className={`absolute z-10 rounded-lg border-2 px-0.5 text-center font-bold shadow-sm outline-none transition-colors focus:border-primary-500 focus:ring-2 focus:ring-primary-200 ${textSize} ${tone}`}
            />
          )
        })}
      </div>
    </div>
  )
}

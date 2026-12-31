import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { api, ApiError } from '../api'
import type { DiagramData, Mistake, SingleMistakeInput } from '../types'
import { invalidateLearningData } from '../utils/query'
import { formatCorrectAnswers } from '../utils/diagram'
import { optionsText, parseOptions } from '../utils/paperOptions'
import { Dialog } from './Dialog'
import { Icon } from './Icon'
import { InteractiveDiagram } from './InteractiveDiagram'
import { Spinner } from './Spinner'
import { useToast } from './Toast'

function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

function diagramSignature(description: string, answers: string[]): string {
  return `${description.trim()}\n${answers.map((item) => item.trim()).join("\n")}`
}

function parseBlankAnswers(text: string): string[] {
  return text.split(/\r?\n/).map((item) => item.trim()).filter(Boolean)
}

export function SingleMistakeDialog({
  initial,
  isAdmin = false,
  onClose,
}: {
  initial?: { mistake: Mistake }
  isAdmin?: boolean
  onClose: () => void
}) {
  const qc = useQueryClient()
  const toast = useToast()
  const cameraRef = useRef<HTMLInputElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const editing = !!initial
  const [file, setFile] = useState<File | null>(null)
  const [extracting, setExtracting] = useState(false)
  const [extractHint, setExtractHint] = useState('')
  const [stem, setStem] = useState(initial?.mistake.stem ?? '')
  const [qtype, setQtype] = useState(initial?.mistake.type ?? '')
  const [options, setOptions] = useState(optionsText(initial?.mistake.options ?? null))
  const [optionsError, setOptionsError] = useState<string | null>(null)
  const [studentAnswer, setStudentAnswer] = useState(initial?.mistake.student_answer ?? '')
  const [correctAnswer, setCorrectAnswer] = useState(initial?.mistake.correct_answer ?? '')
  const [knowledgePoint, setKnowledgePoint] = useState(initial?.mistake.knowledge_point ?? '')
  const [knowledgePointId, setKnowledgePointId] = useState<number | null>(initial?.mistake.knowledge_point_id ?? null)
  const [figureDescription, setFigureDescription] = useState(initial?.mistake.figure_description ?? '')
  const [figureSvg, setFigureSvg] = useState(initial?.mistake.figure_svg ?? '')
  const [figureSvgFor, setFigureSvgFor] = useState(initial?.mistake.figure_description ?? '')
  const [generatingFigure, setGeneratingFigure] = useState(false)
  const [diagram, setDiagram] = useState<DiagramData | null>(initial?.mistake.diagram ?? null)
  const [blankAnswers, setBlankAnswers] = useState(
    (initial?.mistake.diagram?.blanks ?? []).map((blank) => blank.answer ?? '').join('\n'),
  )
  const [diagramGeneratedFor, setDiagramGeneratedFor] = useState(
    initial?.mistake.diagram
      ? diagramSignature(
          initial.mistake.figure_description ?? '',
          (initial.mistake.diagram.blanks ?? []).map((blank) => blank.answer ?? ''),
        )
      : '',
  )
  const [previewDiagramValues, setPreviewDiagramValues] = useState<Record<string, string>>({})
  const [generatingDiagram, setGeneratingDiagram] = useState(false)

  const knowledge = useQuery({
    queryKey: ['knowledge-points-admin'],
    queryFn: () => api.listKnowledgePoints(),
    enabled: editing && isAdmin,
  })

  async function generateFigure(descriptionOverride?: string, stemOverride?: string) {
    const description = (descriptionOverride ?? figureDescription).trim()
    if (!description) return
    setGeneratingFigure(true)
    try {
      const { svg } = await api.previewMistakeFigure(description, stemOverride ?? stem)
      setFigureSvg(svg)
      setFigureSvgFor(description)
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '配图生成失败，请稍后重试', 'error')
    } finally {
      setGeneratingFigure(false)
    }
  }

  async function generateDiagram() {
    const description = figureDescription.trim()
    const answers = parseBlankAnswers(blankAnswers)
    if (!description) {
      toast('请先填写题目配图描述', 'error')
      return
    }
    if (answers.length === 0) {
      toast('请填写每个空的答案，每行一个', 'error')
      return
    }
    setGeneratingDiagram(true)
    try {
      const { diagram: generated } = await api.previewDiagram(description, stem, answers)
      setDiagram(generated)
      setPreviewDiagramValues({})
      setDiagramGeneratedFor(diagramSignature(description, answers))
      setCorrectAnswer(formatCorrectAnswers(generated))
      // 题目配图与可交互图形复用同一张 SVG，避免两套布局不一致
      setFigureSvg(generated.svg)
      setFigureSvgFor(description)
      toast('已生成可交互图形，可在预览中直接试填')
    } catch (error) {
      toast(error instanceof ApiError ? error.message : '图形生成失败，请稍后重试', 'error')
    } finally {
      setGeneratingDiagram(false)
    }
  }

  function removeDiagram() {
    setDiagram(null)
    setPreviewDiagramValues({})
    setDiagramGeneratedFor('')
  }

  async function recognize(picked: File | null) {
    if (!picked) return
    if (!picked.type.startsWith('image/')) {
      toast('请选择图片文件', 'error')
      return
    }
    setFile(picked)
    setExtracting(true)
    setExtractHint('')
    setFigureSvg('')
    setFigureSvgFor('')
    setDiagram(null)
    setPreviewDiagramValues({})
    setDiagramGeneratedFor('')
    try {
      const { draft } = await api.extractMistake(picked)
      if (draft.stem) setStem(draft.stem)
      if (draft.type) setQtype(draft.type)
      setOptions(optionsText(draft.options ?? null))
      setOptionsError(null)
      setStudentAnswer(draft.student_answer ?? '')
      setCorrectAnswer(draft.correct_answer ?? '')
      setKnowledgePoint(draft.knowledge_point ?? '')
      setKnowledgePointId(draft.knowledge_point_id ?? null)
      setFigureDescription(draft.figure_description ?? '')
      const hints: string[] = []
      if (draft.confidence === 'low') hints.push('识别置信度较低，请仔细核对')
      if (draft.notes) hints.push(draft.notes)
      setExtractHint(hints.join('；'))
      if (draft.figure_description) {
        void generateFigure(draft.figure_description, draft.stem ?? '')
      }
    } catch (error) {
      toast(error instanceof ApiError ? error.message : 'AI 识别失败，请手动填写', 'error')
      setFile(null)
    } finally {
      setExtracting(false)
    }
  }

  const save = useMutation<unknown, Error, SingleMistakeInput>({
    mutationFn: (input: SingleMistakeInput) => initial
      ? api.updateMistake(initial.mistake.id, input)
      : api.createMistake(input),
    onSuccess: async () => {
      toast(editing ? '错题已更新，AI 会重新归纳知识点并生成讲解' : '错题已添加，AI 正在归纳知识点和生成讲解')
      await invalidateLearningData(qc)
      onClose()
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '保存失败，请重试', 'error'),
  })

  const currentDiagramSignature = diagramSignature(figureDescription, parseBlankAnswers(blankAnswers))
  const diagramStale = !!diagram && diagramGeneratedFor !== currentDiagramSignature

  function submit() {
    const parsed = parseOptions(options)
    setOptionsError(parsed.error)
    if (parsed.error) return
    if (diagram && diagramStale) {
      toast('图形描述或空格答案已修改，请重新生成可交互图形后再保存', 'error')
      return
    }
    const input: SingleMistakeInput = {
      stem: stem.trim(),
      type: qtype.trim() || (diagram ? '图形填空' : null),
      options: parsed.options,
      student_answer: studentAnswer.trim() || null,
      correct_answer: diagram ? formatCorrectAnswers(diagram) : (correctAnswer.trim() || null),
      knowledge_point: knowledgePoint.trim() || null,
      figure_description: figureDescription.trim() || null,
    }
    if (diagram) input.diagram = diagram
    else if (editing && initial?.mistake.diagram) input.diagram = null
    if (editing && isAdmin && knowledgePointId && knowledgePointId !== initial?.mistake.knowledge_point_id) {
      input.knowledge_point_id = knowledgePointId
    }
    save.mutate(input)
  }

  const busy = save.isPending || extracting || generatingDiagram
  const canSubmit = !!stem.trim() && !busy

  return (
    <Dialog
      title={editing ? '编辑错题' : '添加错题'}
      onClose={() => !save.isPending && onClose()}
      hideClose={save.isPending}
      preventClose={save.isPending}
      className="max-w-2xl"
    >
      <form onSubmit={(event) => { event.preventDefault(); if (canSubmit) submit() }} className="space-y-4">
        {!editing && (
          <div className="rounded-xl border border-primary-200/70 bg-primary-50/40 p-3 dark:border-primary-900/50 dark:bg-primary-900/10">
            <p className="text-sm font-semibold text-primary-700 dark:text-primary-300">拍照识别（可选）</p>
            <p className="mt-0.5 text-xs text-ink2">拍一道错题交给 AI 识别，识别结果会填入下方表单，可继续手动修改；也可以不拍照直接手动填写。</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button type="button" disabled={extracting} onClick={() => cameraRef.current?.click()} className="btn-outline px-3 py-2 text-sm">
                <Icon name="camera" size={15} /> 拍照识别
              </button>
              <button type="button" disabled={extracting} onClick={() => fileRef.current?.click()} className="btn-outline px-3 py-2 text-sm">
                <Icon name="image" size={15} /> 从相册选择
              </button>
              {extracting && <span className="flex items-center gap-1.5 text-sm text-ink2"><Spinner className="h-4 w-4" /> AI 正在识别…</span>}
              {file && !extracting && <span className="self-center text-xs text-dim">已选图片：{file.name}（仅用于本次识别，不会保存）</span>}
            </div>
            <input ref={cameraRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={(event) => { void recognize(event.target.files?.[0] ?? null); event.target.value = '' }} />
            <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={(event) => { void recognize(event.target.files?.[0] ?? null); event.target.value = '' }} />
            {extractHint && <p className="mt-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-800 dark:bg-amber-900/30 dark:text-amber-200">{extractHint}</p>}
          </div>
        )}

        <label className="block text-sm font-medium text-ink2">题干（必填）
          <textarea value={stem} onChange={(event) => setStem(event.target.value)} rows={4} maxLength={10000} required className="input mt-1" placeholder="输入或拍照识别题目内容" />
        </label>
        <label className="block text-sm font-medium text-ink2">题型
          <input value={qtype} onChange={(event) => setQtype(event.target.value)} maxLength={30} className="input mt-1" placeholder="如：选择题、填空题、解答题" />
        </label>
        <label className="block text-sm font-medium text-ink2">选项<span className="ml-1 text-xs font-normal text-dim">每行一个，如 A. 选项内容；续行请缩进，无选项可留空</span>
          <textarea value={options} onChange={(event) => { setOptions(event.target.value); setOptionsError(null) }} rows={3} aria-invalid={!!optionsError} aria-describedby={optionsError ? 'single-options-error' : undefined} className="input mt-1 font-mono" />
        </label>
        {optionsError && <p id="single-options-error" className="text-sm text-rose-700 dark:text-rose-300" role="alert">{optionsError}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-medium text-ink2">孩子作答
            <textarea value={studentAnswer} onChange={(event) => setStudentAnswer(event.target.value)} rows={2} maxLength={2000} className="input mt-1" placeholder="孩子当时写的答案（选填）" />
          </label>
          <label className="text-sm font-medium text-ink2">正确答案
            <textarea value={correctAnswer} onChange={(event) => setCorrectAnswer(event.target.value)} rows={2} maxLength={500} className="input mt-1" placeholder="标准答案或参考答案（选填）" />
          </label>
        </div>
        <div className="rounded-xl border border-line/70 p-3 text-sm">
          {editing && isAdmin ? (
            <label className="block font-medium text-ink2">知识点（仅管理员可修改）
              <select
                value={knowledgePointId ?? ''}
                onChange={(event) => setKnowledgePointId(event.target.value ? Number(event.target.value) : null)}
                className="input mt-1"
              >
                <option value="">由 AI 根据题干和答案自动归纳</option>
                {(knowledge.data?.knowledge_points ?? []).map((kp) => (
                  <option key={kp.id} value={kp.id}>{kp.name}</option>
                ))}
              </select>
            </label>
          ) : (
            <p className="text-ink2">
              <span className="font-medium">知识点：</span>
              {knowledgePoint ? knowledgePoint : '保存时由 AI 根据题干和答案自动归纳（按数学思想归类）'}
              <span className="ml-1 text-xs text-dim">由系统维护</span>
            </p>
          )}
        </div>
        <div className="space-y-2 rounded-xl border border-line/70 p-3">
          <label className="block text-sm font-medium text-ink2">题目配图描述
            <span className="ml-1 text-xs font-normal text-dim">拍照识别会自动提取；填写后会为题目和「举一反三」生成新配图</span>
            <textarea value={figureDescription} onChange={(event) => setFigureDescription(event.target.value)} rows={2} maxLength={2000} className="input mt-1" placeholder="如：树上有 3 只小鸟，地上有 2 只小鸟（选填）" />
          </label>
          {diagram ? (
            <p className="text-xs leading-5 text-dim">当前已使用下方可交互图形作为题目配图（同一张 SVG），避免普通配图与交互图形布局不一致；移除交互图形后可重新生成普通配图。</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={!figureDescription.trim() || generatingFigure}
                  onClick={() => void generateFigure()}
                  className="btn-outline px-3 py-1.5 text-xs"
                >
                  {generatingFigure ? '正在生成配图…' : figureSvg ? '重新生成配图' : '生成配图预览'}
                </button>
                {figureSvg && figureSvgFor !== figureDescription.trim() && (
                  <span className="text-xs text-amber-700 dark:text-amber-300">配图描述已修改，可点「重新生成配图」更新预览</span>
                )}
              </div>
              {figureSvg && (
                <div className="overflow-hidden rounded-lg border border-line/50 bg-white p-2">
                  <img src={svgDataUrl(figureSvg)} alt="配图预览" className="mx-auto max-h-56 w-auto" />
                </div>
              )}
            </>
          )}
        </div>
        <div className="space-y-3 rounded-xl border border-primary-200/70 bg-primary-50/40 p-3 dark:border-primary-900/50 dark:bg-primary-900/10">
          <div>
            <p className="text-sm font-semibold text-primary-700 dark:text-primary-300">可交互图形填空（可选）</p>
            <p className="mt-0.5 text-xs leading-5 text-ink2">
              适合“在图形中填数/填空”的题：先填写上面的配图描述，再按顺序每行填写一个空的答案，AI 会生成可在图中直接填写的空格；保存后错题本会自动检查。
            </p>
          </div>
          <label className="block text-sm font-medium text-ink2">各空答案（每行一个）
            <span className="ml-1 text-xs font-normal text-dim">按图中从左到右、从上到下顺序，每行一个</span>
            <textarea
              value={blankAnswers}
              onChange={(event) => setBlankAnswers(event.target.value)}
              rows={3}
              className="input mt-1 font-mono"
              placeholder={'例如：\n3\n5'}
            />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!figureDescription.trim() || !blankAnswers.trim() || generatingDiagram}
              onClick={() => void generateDiagram()}
              className="btn-primary px-3 py-1.5 text-xs"
            >
              {generatingDiagram ? '正在生成图形…' : diagram ? '重新生成可交互图形' : '生成可交互图形'}
            </button>
            {diagram && (
              <button type="button" disabled={generatingDiagram} onClick={removeDiagram} className="btn-ghost px-3 py-1.5 text-xs">
                移除交互图形
              </button>
            )}
            {diagram && diagramStale && (
              <span className="text-xs text-amber-700 dark:text-amber-300">描述或答案已修改，请重新生成后再保存</span>
            )}
          </div>
          {diagram && (
            <div className="space-y-2">
              <InteractiveDiagram
                diagram={diagram}
                values={previewDiagramValues}
                onChange={(blankId, value) => setPreviewDiagramValues((old) => ({ ...old, [blankId]: value }))}
              />
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-dim">预览：可以直接在空格里试填；保存后错题本会按这些空自动判分。</span>
                {Object.keys(previewDiagramValues).length > 0 && (
                  <button type="button" onClick={() => setPreviewDiagramValues({})} className="text-xs text-primary-700 underline underline-offset-4 dark:text-primary-300">
                    清空试填
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
        <p className="text-xs leading-relaxed text-ink2">保存后直接进入错题本：AI 自动归纳知识点、生成讲解和「举一反三」；知识点立即到期，参与今日强化选题。</p>
        {save.isError && <p className="text-sm text-rose-700 dark:text-rose-300" role="alert">{save.error instanceof ApiError ? save.error.message : '保存失败，请重试'}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" disabled={save.isPending} onClick={onClose} className="btn-ghost px-4">取消</button>
          <button type="submit" disabled={!canSubmit} className="btn-primary px-5">
            {save.isPending ? '保存中…' : editing ? '保存修改' : '保存错题'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

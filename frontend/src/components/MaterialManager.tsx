import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, ApiError } from '../api'
import type { MaterialPayload } from '../types'
import { Icon } from './Icon'
import { Spinner } from './Spinner'
import { useToast } from './Toast'

interface MaterialForm {
  theme: string
  category: string
  characters: string
  locations: string
  activities: string
  props: string
  raw_examples: string
}

function joinTerms(items: string[] | undefined): string {
  return (items ?? []).join('、')
}

function splitTerms(text: string): string[] {
  const out: string[] = []
  for (const part of text.split(/[,，、;；\n]+/)) {
    const value = part.trim()
    if (value && !out.includes(value)) out.push(value)
  }
  return out
}

function toPayload(form: MaterialForm): MaterialPayload {
  return {
    theme: form.theme.trim(),
    category: form.category.trim(),
    characters: splitTerms(form.characters),
    locations: splitTerms(form.locations),
    activities: splitTerms(form.activities),
    props: splitTerms(form.props),
    raw_examples: form.raw_examples,
  }
}

export function MaterialManager() {
  const toast = useToast()
  const qc = useQueryClient()
  const [rawText, setRawText] = useState('')
  const [form, setForm] = useState<MaterialForm | null>(null)
  const [warning, setWarning] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)

  const materials = useQuery({ queryKey: ['admin-materials'], queryFn: api.listMaterials })

  const extract = useMutation({
    mutationFn: () => api.extractMaterial(rawText),
    onSuccess: ({ draft }) => {
      setEditingId(null)
      setForm({
        theme: draft.theme || '',
        category: draft.category || '',
        characters: joinTerms(draft.characters),
        locations: joinTerms(draft.locations),
        activities: joinTerms(draft.activities),
        props: joinTerms(draft.props),
        raw_examples: rawText,
      })
      setWarning(draft.warning || (draft.mixed_backgrounds ? '例题疑似混有多个背景，建议拆分后再保存。' : ''))
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : 'AI 提取失败，请重试', 'error'),
  })

  const save = useMutation({
    mutationFn: (payload: MaterialPayload) => editingId != null
      ? api.updateMaterial(editingId, payload)
      : api.createMaterial(payload),
    onSuccess: () => {
      toast(editingId != null ? '素材已更新' : '素材已入库')
      qc.invalidateQueries({ queryKey: ['admin-materials'] })
      setForm(null)
      setWarning('')
      setEditingId(null)
      setRawText('')
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '保存失败', 'error'),
  })

  const remove = useMutation({
    mutationFn: api.deleteMaterial,
    onSuccess: () => {
      toast('素材已删除')
      qc.invalidateQueries({ queryKey: ['admin-materials'] })
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '删除失败', 'error'),
  })

  function startEdit(material: NonNullable<typeof materials.data>['materials'][number]) {
    setEditingId(material.id)
    setWarning('')
    setRawText('')
    setForm({
      theme: material.theme,
      category: material.category,
      characters: joinTerms(material.characters),
      locations: joinTerms(material.locations),
      activities: joinTerms(material.activities),
      props: joinTerms(material.props),
      raw_examples: material.raw_examples,
    })
  }

  function cancelForm() {
    setForm(null)
    setWarning('')
    setEditingId(null)
  }

  const updateField = (key: keyof MaterialForm, value: string) =>
    setForm((old) => old ? { ...old, [key]: value } : old)

  const payload = form ? toPayload(form) : null
  const saveDisabled = !payload || !payload.theme || !payload.category || !payload.raw_examples.trim() || save.isPending

  return (
    <div className="card p-5" data-tour="materials">
      <h3 className="section-title mb-3 flex items-center gap-2 text-base">
        <Icon name="book-open" size={17} className="text-primary-600 dark:text-primary-400" />
        应用题素材库
      </h3>
      <p className="mb-3 text-sm text-ink2">
        一次粘贴同一背景（同一部动画、游戏、运动或生活场景）的若干道例题，可带答案；AI 提取题材、品类、人物、地点、活动和道具等词条，核对修改后确认入库。今日强化和错题讲解的「举一反三」会按权重随机抽取背景卡生成应用题，素材越新权重越高；纯算术和图形题保持素题面。
      </p>

      <div className="space-y-2">
        <textarea
          aria-label="例题文本"
          value={rawText}
          onChange={(event) => setRawText(event.target.value)}
          rows={4}
          maxLength={30000}
          className="input"
          placeholder="粘贴例题文本（可带答案），一次提交对应一个背景"
        />
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!rawText.trim() || extract.isPending}
            onClick={() => extract.mutate()}
            className="btn-primary px-4 py-2 text-sm"
          >
            {extract.isPending ? 'AI 提取中…' : 'AI 提取背景卡'}
          </button>
          {editingId != null && (
            <button type="button" onClick={cancelForm} className="btn-ghost px-3 py-2 text-sm">取消编辑</button>
          )}
        </div>
      </div>

      {form && (
        <form
          onSubmit={(event) => { event.preventDefault(); if (payload && !saveDisabled) save.mutate(payload) }}
          className="mt-4 space-y-3 rounded-xl border border-primary-200/70 bg-primary-50/40 p-4 dark:border-primary-900/50 dark:bg-primary-900/10"
        >
          <p className="text-sm font-semibold text-primary-700 dark:text-primary-300">
            {editingId != null ? '编辑素材' : '核对背景卡后入库'}
          </p>
          {warning && (
            <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-700 dark:bg-amber-900/30 dark:text-amber-200">{warning}</p>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-ink2">题材
              <input aria-label="题材" value={form.theme} onChange={(e) => updateField('theme', e.target.value)} maxLength={60} required className="input mt-1" placeholder="如：动画、游戏、运动" />
            </label>
            <label className="text-sm font-medium text-ink2">品类
              <input aria-label="品类" value={form.category} onChange={(e) => updateField('category', e.target.value)} maxLength={80} required className="input mt-1" placeholder="如：熊出没、塞尔达传说、足球" />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-ink2">人物
              <input aria-label="人物" value={form.characters} onChange={(e) => updateField('characters', e.target.value)} className="input mt-1" placeholder="用顿号或逗号分隔" />
            </label>
            <label className="text-sm font-medium text-ink2">地点
              <input aria-label="地点" value={form.locations} onChange={(e) => updateField('locations', e.target.value)} className="input mt-1" placeholder="用顿号或逗号分隔" />
            </label>
            <label className="text-sm font-medium text-ink2">活动/事件
              <input aria-label="活动/事件" value={form.activities} onChange={(e) => updateField('activities', e.target.value)} className="input mt-1" placeholder="用顿号或逗号分隔" />
            </label>
            <label className="text-sm font-medium text-ink2">可用道具元素
              <input aria-label="可用道具元素" value={form.props} onChange={(e) => updateField('props', e.target.value)} className="input mt-1" placeholder="用顿号或逗号分隔" />
            </label>
          </div>
          <label className="block text-sm font-medium text-ink2">原始例题文本
            <textarea aria-label="原始例题文本" value={form.raw_examples} onChange={(e) => updateField('raw_examples', e.target.value)} rows={4} maxLength={30000} required className="input mt-1" />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={saveDisabled} className="btn-primary px-4 py-2 text-sm">
              {save.isPending ? '保存中…' : editingId != null ? '保存修改' : '确认入库'}
            </button>
            <button type="button" onClick={cancelForm} disabled={save.isPending} className="btn-ghost px-3 py-2 text-sm">取消</button>
          </div>
        </form>
      )}

      <div className="mt-5">
        {materials.isPending ? (
          <div className="flex justify-center py-6"><Spinner /></div>
        ) : materials.isError ? (
          <p className="py-4 text-center text-sm text-dim">素材列表加载失败</p>
        ) : materials.data.materials.length === 0 ? (
          <p className="py-4 text-center text-sm text-dim">还没有素材背景卡</p>
        ) : (
          <ul className="divide-y divide-line/60">
            {materials.data.materials.map((material) => (
              <li key={material.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="badge bg-primary-50 text-primary-700 dark:bg-primary-950/40 dark:text-primary-300">{material.theme}</span>
                  <span className="font-semibold">· {material.category}</span>
                  <span className="text-xs text-dim">{new Date(material.created_at * 1000).toLocaleDateString('zh-CN')} 录入</span>
                  <span className="flex-1" />
                  <button type="button" onClick={() => startEdit(material)} className="btn-outline px-2.5 py-1 text-xs"><Icon name="edit" size={13} /> 编辑</button>
                  <button
                    type="button"
                    onClick={() => { if (confirm(`删除素材「${material.theme} · ${material.category}」？已生成的讲解不受影响。`)) remove.mutate(material.id) }}
                    className="rounded-lg px-2 py-1 text-xs text-rose-500 transition-colors hover:bg-rose-50 dark:hover:bg-rose-900/30"
                  >
                    <Icon name="trash" size={13} /> 删除
                  </button>
                </div>
                <div className="mt-1.5 flex flex-wrap gap-1.5 text-xs">
                  {material.characters.map((item) => <span key={`c-${item}`} className="rounded bg-surface-2 px-1.5 py-0.5 text-ink2">人物：{item}</span>)}
                  {material.locations.map((item) => <span key={`l-${item}`} className="rounded bg-surface-2 px-1.5 py-0.5 text-ink2">地点：{item}</span>)}
                  {material.activities.map((item) => <span key={`a-${item}`} className="rounded bg-surface-2 px-1.5 py-0.5 text-ink2">活动：{item}</span>)}
                  {material.props.map((item) => <span key={`p-${item}`} className="rounded bg-surface-2 px-1.5 py-0.5 text-ink2">道具：{item}</span>)}
                </div>
                <details className="mt-1.5">
                  <summary className="cursor-pointer text-xs text-dim">原始例题（{material.raw_examples.length} 字）</summary>
                  <pre className="thin-scroll mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-surface-2 p-2 text-xs text-ink2">{material.raw_examples}</pre>
                </details>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

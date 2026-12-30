import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, ApiError } from '../api'
import type { KnowledgePoint } from '../types'
import { ConfirmDialog } from './ConfirmDialog'
import { Dialog } from './Dialog'
import { Icon } from './Icon'
import { Spinner } from './Spinner'
import { useToast } from './Toast'

interface Draft {
  name: string
  aliases: string
  definition: string
}

const EMPTY: Draft = { name: '', aliases: '', definition: '' }

function toPayload(draft: Draft) {
  return {
    name: draft.name.trim(),
    aliases: draft.aliases.split(/[，,\n]/).map((item) => item.trim()).filter(Boolean),
    definition: draft.definition.trim(),
  }
}

export function KnowledgeManager() {
  const qc = useQueryClient()
  const toast = useToast()
  const [editing, setEditing] = useState<KnowledgePoint | 'new' | null>(null)
  const [draft, setDraft] = useState<Draft>(EMPTY)
  const [deleting, setDeleting] = useState<KnowledgePoint | null>(null)
  const [mergeSource, setMergeSource] = useState<KnowledgePoint | null>(null)
  const [mergeTarget, setMergeTarget] = useState<number | ''>('')

  const query = useQuery({
    queryKey: ['knowledge-points-admin'],
    queryFn: () => api.listKnowledgePoints(),
  })

  const save = useMutation({
    mutationFn: async () => {
      const payload = toPayload(draft)
      if (editing === 'new') return api.createKnowledgePoint(payload)
      if (editing) return api.updateKnowledgePoint(editing.id, payload)
      throw new Error('no target')
    },
    onSuccess: async () => {
      toast(editing === 'new' ? '知识点已新增' : '知识点已更新')
      setEditing(null)
      await qc.invalidateQueries({ queryKey: ['knowledge-points-admin'] })
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '保存失败，请重试', 'error'),
  })

  const remove = useMutation({
    mutationFn: (kp: KnowledgePoint) => api.deleteKnowledgePoint(kp.id),
    onSuccess: async () => {
      toast('知识点已删除')
      setDeleting(null)
      await qc.invalidateQueries({ queryKey: ['knowledge-points-admin'] })
    },
    onError: (error) => {
      setDeleting(null)
      toast(error instanceof ApiError ? error.message : '删除失败', 'error')
    },
  })

  const merge = useMutation({
    mutationFn: () => api.mergeKnowledgePoints(mergeSource!.id, Number(mergeTarget)),
    onSuccess: async () => {
      toast('知识点已合并')
      setMergeSource(null)
      setMergeTarget('')
      await qc.invalidateQueries({ queryKey: ['knowledge-points-admin'] })
    },
    onError: (error) => toast(error instanceof ApiError ? error.message : '合并失败', 'error'),
  })

  function openEdit(kp: KnowledgePoint | 'new') {
    setEditing(kp)
    if (kp === 'new') {
      setDraft(EMPTY)
    } else {
      setDraft({ name: kp.name, aliases: (kp.aliases ?? []).join('，'), definition: kp.definition ?? '' })
    }
  }

  return (
    <div className="card p-5">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h3 className="section-title flex flex-1 items-center gap-2 text-base">
          <Icon name="target" size={17} className="text-primary-600 dark:text-primary-400" />
          知识点词典
        </h3>
        <button type="button" onClick={() => openEdit('new')} className="btn-primary px-3 py-1.5 text-xs"><Icon name="plus" size={14} />新增知识点</button>
      </div>
      <p className="mb-4 text-sm leading-6 text-ink2">
        录入错题时 AI 会按「数学思想/题型」自动归纳并优先复用词典；只有管理员可以手动新增、编辑、合并、删除。合并后错题归入目标知识点，连续掌握次数清零。
      </p>

      {query.isPending ? (
        <div className="flex justify-center py-6"><Spinner /></div>
      ) : query.isError ? (
        <p className="py-4 text-center text-sm text-dim">知识点加载失败</p>
      ) : query.data.knowledge_points.length === 0 ? (
        <p className="py-4 text-center text-sm text-dim">还没有知识点，添加错题后 AI 会自动归纳</p>
      ) : (
        <ul className="divide-y divide-line/60">
          {query.data.knowledge_points.map((kp) => (
            <li key={kp.id} className="space-y-1.5 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{kp.name}</span>
                <span className={`badge ${kp.due ? 'bg-amber-50 text-amber-800 dark:bg-amber-950/35 dark:text-amber-200' : 'bg-surface-2 text-ink2'}`}>{kp.due ? '已到期' : '未到期'}</span>
                <span className="text-xs text-dim">待复习 {kp.pending_count ?? 0} 题 · 连对 {kp.streak} 次</span>
                <span className="flex-1" />
                <button type="button" onClick={() => openEdit(kp)} className="btn-ghost min-h-8 px-2 text-xs">编辑</button>
                {(kp.pending_count ?? 0) > 0 && (
                  <button type="button" onClick={() => { setMergeSource(kp); setMergeTarget('') }} className="btn-ghost min-h-8 px-2 text-xs">合并</button>
                )}
                {(kp.total_count ?? 0) === 0 && (
                  <button type="button" onClick={() => setDeleting(kp)} className="btn-ghost min-h-8 px-2 text-xs text-rose-600 dark:text-rose-300">删除</button>
                )}
              </div>
              {kp.definition && <p className="text-xs leading-5 text-ink2">{kp.definition}</p>}
              {(kp.aliases ?? []).length > 0 && <p className="text-xs text-dim">别名：{kp.aliases.join('、')}</p>}
            </li>
          ))}
        </ul>
      )}

      {editing && (
        <Dialog title={editing === 'new' ? '新增知识点' : `编辑知识点：${editing.name}`} onClose={() => !save.isPending && setEditing(null)}>
          <form onSubmit={(event) => { event.preventDefault(); if (draft.name.trim()) save.mutate() }} className="space-y-3">
            <label className="block text-sm font-medium text-ink2">标准名称<input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} maxLength={60} required className="input mt-1" /></label>
            <label className="block text-sm font-medium text-ink2">别名<span className="ml-1 text-xs font-normal text-dim">用逗号分隔</span><input value={draft.aliases} onChange={(event) => setDraft({ ...draft, aliases: event.target.value })} className="input mt-1" /></label>
            <label className="block text-sm font-medium text-ink2">数学思想 / 判别标准<textarea value={draft.definition} onChange={(event) => setDraft({ ...draft, definition: event.target.value })} rows={3} maxLength={1000} className="input mt-1" /></label>
            <div className="flex justify-end gap-2">
              <button type="button" disabled={save.isPending} onClick={() => setEditing(null)} className="btn-ghost px-4">取消</button>
              <button type="submit" disabled={!draft.name.trim() || save.isPending} className="btn-primary px-5">{save.isPending ? '保存中…' : '保存'}</button>
            </div>
          </form>
        </Dialog>
      )}

      {deleting && (
        <ConfirmDialog
          title="删除知识点"
          description={`确定删除知识点「${deleting.name}」吗？只有没有错题引用的知识点可以删除。`}
          pending={remove.isPending}
          onClose={() => !remove.isPending && setDeleting(null)}
          onConfirm={() => remove.mutate(deleting)}
        />
      )}

      {mergeSource && (
        <Dialog title={`合并「${mergeSource.name}」到…`} onClose={() => !merge.isPending && setMergeSource(null)}>
          <div className="space-y-3">
            <p className="text-sm text-ink2">源知识点的所有错题和记录会迁到目标知识点，源知识点删除；目标知识点会立即到期并清零连续掌握次数。</p>
            <select value={mergeTarget} onChange={(event) => setMergeTarget(event.target.value ? Number(event.target.value) : '')} className="input">
              <option value="">请选择目标知识点</option>
              {(query.data?.knowledge_points ?? []).filter((kp) => kp.id !== mergeSource.id).map((kp) => (
                <option key={kp.id} value={kp.id}>{kp.name}</option>
              ))}
            </select>
            <div className="flex justify-end gap-2">
              <button type="button" disabled={merge.isPending} onClick={() => setMergeSource(null)} className="btn-ghost px-4">取消</button>
              <button type="button" disabled={!mergeTarget || merge.isPending} onClick={() => merge.mutate()} className="btn-primary px-5">{merge.isPending ? '合并中…' : '确认合并'}</button>
            </div>
          </div>
        </Dialog>
      )}
    </div>
  )
}

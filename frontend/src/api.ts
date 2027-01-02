import type {
  AdminUser,
  ChatMessage,
  ComprehensiveState,
  DailyTrainingState,
  DiagramData,
  Feedback,
  Invite,
  KnowledgePoint,
  Material,
  MaterialDraft,
  MaterialPayload,
  Mistake,
  OverviewStats,
  RegistrationOptions,
  Release,
  SingleMistakeDraft,
  SingleMistakeInput,
  Student,
  TrainingAnswerValue,
  TrainingSession,
  User,
} from './types'

export type ApiErrorCode = 'http' | 'network' | 'timeout' | 'abort'

export class ApiError extends Error {
  status: number
  code: ApiErrorCode

  constructor(status: number, detail: string, code: ApiErrorCode = 'http') {
    super(detail)
    this.status = status
    this.code = code
  }
}

export const UNAUTHORIZED_EVENT = 'exam-tutor:unauthorized'

function notifyUnauthorized(path: string) {
  if (path === '/api/auth/login' || path === '/api/auth/register' || path === '/api/releases') return
  window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT, { detail: { path } }))
}

function errorDetail(status: number, value: unknown) {
  if (value && typeof value === 'object' && 'detail' in value) {
    const detail = value.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) return detail.map((item) => item?.msg ?? '输入无效').join('；')
  }
  return `请求失败 (${status})`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  if (init?.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  let res: Response
  try {
    res = await fetch(path, { credentials: 'same-origin', ...init, headers })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, '请求已取消', 'abort')
    }
    throw new ApiError(0, '网络连接失败，请检查网络后重试', 'network')
  }
  let text: string
  try {
    text = await res.text()
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, '请求已取消', 'abort')
    }
    throw new ApiError(0, '网络连接中断，请检查网络后重试', 'network')
  }
  let data: unknown = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      if (res.ok) throw new ApiError(res.status, '服务器响应格式错误')
    }
  }
  if (!res.ok) {
    if (res.status === 401) notifyUnauthorized(path)
    throw new ApiError(res.status, errorDetail(res.status, data))
  }
  return data as T
}

export interface RequestOptions {
  signal?: AbortSignal
}

export interface UploadOptions {
  onProgress?: (pct: number) => void
  signal?: AbortSignal
  timeoutMs?: number
}

function upload<T>(path: string, fd: FormData, options: UploadOptions = {}): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const abort = () => xhr.abort()
    xhr.open('POST', path)
    xhr.timeout = options.timeoutMs ?? 180_000
    xhr.withCredentials = true
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) options.onProgress?.(Math.round((event.loaded / event.total) * 100))
    }
    xhr.onload = () => {
      options.signal?.removeEventListener('abort', abort)
      let data: unknown = null
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null
      } catch {
        reject(new ApiError(xhr.status, '服务器响应格式错误'))
        return
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data as T)
      } else {
        if (xhr.status === 401) notifyUnauthorized(path)
        reject(new ApiError(xhr.status, errorDetail(xhr.status, data)))
      }
    }
    xhr.onerror = () => {
      options.signal?.removeEventListener('abort', abort)
      reject(new ApiError(0, '网络连接中断，请检查网络后重试', 'network'))
    }
    xhr.ontimeout = () => {
      options.signal?.removeEventListener('abort', abort)
      reject(new ApiError(0, '已停止等待，请稍后重试', 'timeout'))
    }
    xhr.onabort = () => {
      options.signal?.removeEventListener('abort', abort)
      reject(new ApiError(0, '请求已取消', 'abort'))
    }
    options.signal?.addEventListener('abort', abort, { once: true })
    if (options.signal?.aborted) xhr.abort()
    else xhr.send(fd)
  })
}

export interface MistakeFilters {
  review?: 'all' | 'pending' | 'mastered'
  q?: string
  limit?: number
  offset?: number
}

export const api = {
  me: (options?: RequestOptions) => request<User>('/api/auth/me', { signal: options?.signal }),
  registrationOptions: (options?: RequestOptions) =>
    request<RegistrationOptions>('/api/auth/registration-options', { signal: options?.signal }),
  login: (username: string, password: string) =>
    request<User>('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  register: (username: string, password: string, invite_code: string | null) =>
    request<User>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, password, invite_code }),
    }),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  changePassword: (old_password: string, new_password: string) =>
    request<{ ok: boolean }>('/api/auth/password', {
      method: 'POST',
      body: JSON.stringify({ old_password, new_password }),
    }),
  createInvite: (max_uses: number, ttl_days: number | null) =>
    request<{ code: string }>('/api/admin/invites', {
      method: 'POST',
      body: JSON.stringify({ max_uses, ttl_days }),
    }),
  listInvites: (options?: RequestOptions) =>
    request<{ invites: Invite[] }>('/api/admin/invites', { signal: options?.signal }),
  revokeInvite: (code: string) =>
    request<{ ok: boolean }>(`/api/admin/invites/${encodeURIComponent(code)}`, { method: 'DELETE' }),
  listAdminUsers: (options?: RequestOptions) =>
    request<{ users: AdminUser[] }>('/api/admin/users', { signal: options?.signal }),
  resetAdminUserPassword: (id: number, password: string) =>
    request<{ ok: boolean }>(`/api/admin/users/${id}/password`, {
      method: 'POST',
      body: JSON.stringify({ password }),
    }),

  listStudents: (options?: RequestOptions) =>
    request<{ students: Student[] }>('/api/students', { signal: options?.signal }),
  createStudent: (name: string) =>
    request<Student>('/api/students', { method: 'POST', body: JSON.stringify({ name }) }),
  renameStudent: (id: number, name: string) =>
    request<Student>(`/api/students/${id}`, { method: 'PATCH', body: JSON.stringify({ name }) }),
  deleteStudent: (id: number) =>
    request<{ ok: boolean }>(`/api/students/${id}`, { method: 'DELETE' }),
  createStudentAccount: (id: number, username: string, password: string) =>
    request<{ id: number; username: string }>(`/api/students/${id}/account`, {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  resetStudentAccountPassword: (id: number, password: string) =>
    request<{ ok: boolean }>(`/api/students/${id}/account/password`, {
      method: 'POST',
      body: JSON.stringify({ password }),
    }),
  deleteStudentAccount: (id: number) =>
    request<{ ok: boolean }>(`/api/students/${id}/account`, { method: 'DELETE' }),

  overview: (options?: RequestOptions) =>
    request<OverviewStats>('/api/overview', { signal: options?.signal }),

  mistakes: (filters: MistakeFilters = {}, options?: RequestOptions) => {
    const search = new URLSearchParams()
    if (filters.review && filters.review !== 'all') search.set('review', filters.review)
    if (filters.q?.trim()) search.set('q', filters.q.trim())
    if (filters.limit != null) search.set('limit', String(filters.limit))
    if (filters.offset != null) search.set('offset', String(filters.offset))
    return request<{ groups: { knowledge_point: string; questions: Mistake[] }[]; total: number; limit: number; offset: number }>(
      `/api/mistakes${search.size ? `?${search}` : ''}`,
      { signal: options?.signal },
    )
  },
  getMistake: (id: number, options?: RequestOptions) =>
    request<{ mistake: Mistake }>(`/api/mistakes/${id}`, { signal: options?.signal }),
  extractMistake: (file: File, options?: UploadOptions) => {
    const fd = new FormData()
    fd.append('file', file)
    return upload<{ draft: SingleMistakeDraft }>('/api/mistakes/extract', fd, {
      timeoutMs: 120000,
      ...options,
    })
  },
  previewMistakeFigure: (description: string, stem?: string) =>
    request<{ svg: string }>('/api/mistakes/figure-preview', {
      method: 'POST',
      body: JSON.stringify({ description, stem: stem?.trim() || null }),
    }),
  previewDiagram: (description: string, stem: string | undefined, answers: string[]) =>
    request<{ diagram: DiagramData }>('/api/mistakes/diagram-preview', {
      method: 'POST',
      body: JSON.stringify({ description, stem: stem?.trim() || null, answers }),
    }),
  createMistake: (input: SingleMistakeInput) => {
    const fd = new FormData()
    fd.append('stem', input.stem)
    if (input.type?.trim()) fd.append('type', input.type.trim())
    if (input.options && Object.keys(input.options).length > 0) fd.append('options', JSON.stringify(input.options))
    if (input.student_answer?.trim()) fd.append('student_answer', input.student_answer.trim())
    if (input.correct_answer?.trim()) fd.append('correct_answer', input.correct_answer.trim())
    if (input.knowledge_point?.trim()) fd.append('knowledge_point', input.knowledge_point.trim())
    if (input.figure_description?.trim()) fd.append('figure_description', input.figure_description.trim())
    if (input.diagram) fd.append('diagram', JSON.stringify(input.diagram))
    return upload<{ mistake: Mistake }>('/api/mistakes', fd)
  },
  updateMistake: (id: number, input: Partial<SingleMistakeInput>) =>
    request<{ mistake: Mistake }>(`/api/mistakes/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(input),
    }),
  deleteMistake: (id: number) =>
    request<{ ok: boolean }>(`/api/mistakes/${id}`, { method: 'DELETE' }),
  requestExplain: (id: number) =>
    request<{ explain_state: string }>(`/api/mistakes/${id}/explain`, { method: 'POST', body: '{}' }),
  regenerateExplanation: (id: number) =>
    request<{ explain_state: string }>(`/api/mistakes/${id}/explain/regenerate`, { method: 'POST', body: '{}' }),
  regenerateExamples: (id: number) =>
    request<{ mistake: Mistake }>(`/api/mistakes/${id}/examples/regenerate`, {
      method: 'POST',
      body: '{}',
    }),
  generateMistakeFigure: (id: number, force = false) =>
    request<{ svg: string }>(`/api/mistakes/${id}/figure${force ? '?force=true' : ''}`, {
      method: 'POST',
      body: '{}',
    }),
  reviewMistake: (
    id: number,
    body: { action: 'attempt' | 'mastered' | 'reopen'; answer?: string; result?: 'correct' | 'wrong' },
  ) =>
    request<{ mistake: Mistake }>(`/api/mistakes/${id}/review`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  askMistake: (id: number, question: string) =>
    request<{ answer: string }>(`/api/mistakes/${id}/ask`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),
  getMistakeChat: (id: number, options?: RequestOptions & { limit?: number; beforeId?: number }) => {
    const search = new URLSearchParams()
    if (options?.limit != null) search.set('limit', String(options.limit))
    if (options?.beforeId != null) search.set('before_id', String(options.beforeId))
    return request<{ messages: ChatMessage[]; has_more: boolean }>(
      `/api/mistakes/${id}/chat${search.size ? `?${search}` : ''}`,
      { signal: options?.signal },
    )
  },

  listKnowledgePoints: (options?: RequestOptions) =>
    request<{ knowledge_points: KnowledgePoint[] }>('/api/admin/knowledge-points', { signal: options?.signal }),
  createKnowledgePoint: (payload: { name: string; aliases?: string[]; definition?: string }) =>
    request<{ knowledge_point: KnowledgePoint }>('/api/admin/knowledge-points', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateKnowledgePoint: (id: number, payload: { name?: string; aliases?: string[]; definition?: string }) =>
    request<{ knowledge_point: KnowledgePoint }>(`/api/admin/knowledge-points/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteKnowledgePoint: (id: number) =>
    request<{ ok: boolean }>(`/api/admin/knowledge-points/${id}`, { method: 'DELETE' }),
  mergeKnowledgePoints: (source_id: number, target_id: number) =>
    request<{ knowledge_point: KnowledgePoint }>('/api/admin/knowledge-points/merge', {
      method: 'POST',
      body: JSON.stringify({ source_id, target_id }),
    }),

  getDailyTraining: (options?: RequestOptions) =>
    request<DailyTrainingState>('/api/training/daily', { signal: options?.signal }),
  startDailyTraining: () =>
    request<{ session: TrainingSession }>('/api/training/daily/start', { method: 'POST', body: '{}' }),
  saveDailyAnswers: (answers: Record<string, TrainingAnswerValue>) =>
    request<{ session: TrainingSession }>('/api/training/daily/answers', {
      method: 'PUT',
      body: JSON.stringify({ answers }),
    }),
  submitDailyTraining: (answers: Record<string, TrainingAnswerValue>) =>
    request<{ session: TrainingSession }>('/api/training/daily/submit', {
      method: 'POST',
      body: JSON.stringify({ answers }),
    }),
  regenerateDailyTraining: () =>
    request<{ session: TrainingSession }>('/api/training/daily/regenerate', { method: 'POST', body: '{}' }),
  getComprehensiveTraining: (options?: RequestOptions) =>
    request<ComprehensiveState>('/api/training/comprehensive', { signal: options?.signal }),
  startComprehensiveTraining: () =>
    request<{ session: TrainingSession }>('/api/training/comprehensive/start', { method: 'POST', body: '{}' }),
  saveComprehensiveAnswers: (answers: Record<string, TrainingAnswerValue>) =>
    request<{ session: TrainingSession }>('/api/training/comprehensive/answers', {
      method: 'PUT',
      body: JSON.stringify({ answers }),
    }),
  submitComprehensiveTraining: (answers: Record<string, TrainingAnswerValue>) =>
    request<{ session: TrainingSession }>('/api/training/comprehensive/submit', {
      method: 'POST',
      body: JSON.stringify({ answers }),
    }),

  listMaterials: (options?: RequestOptions) =>
    request<{ materials: Material[] }>('/api/admin/materials', { signal: options?.signal }),
  extractMaterial: (examples_text: string) =>
    request<{ draft: MaterialDraft }>('/api/admin/materials/extract', {
      method: 'POST',
      body: JSON.stringify({ examples_text }),
    }),
  createMaterial: (payload: MaterialPayload) =>
    request<{ material: Material }>('/api/admin/materials', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateMaterial: (id: number, payload: Partial<MaterialPayload>) =>
    request<{ material: Material }>(`/api/admin/materials/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteMaterial: (id: number) =>
    request<{ ok: boolean }>(`/api/admin/materials/${id}`, { method: 'DELETE' }),

  sendFeedback: (message: string, page: string, diag: Record<string, unknown>) =>
    request<{ id: number }>('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({ message, page, diag }),
    }),
  listFeedback: (options?: RequestOptions) =>
    request<{ feedback: Feedback[] }>('/api/admin/feedback', { signal: options?.signal }),
  deleteFeedback: (id: number) =>
    request<{ ok: boolean }>(`/api/admin/feedback/${id}`, { method: 'DELETE' }),
  listReleases: (options?: RequestOptions) =>
    request<{ releases: Release[] }>('/api/releases', { signal: options?.signal }),
}

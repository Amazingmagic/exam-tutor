export type ExplainState = 'none' | 'queued' | 'generating' | 'done' | 'failed'

export interface User {
  id: number
  username: string
  role: 'admin' | 'user' | 'student'
}

export interface RegistrationOptions {
  bootstrap: boolean
  allow_open_register: boolean
}

export interface AdminUser {
  id: number
  username: string
  role: User['role']
  created_at?: number | null
  student_name?: string | null
}

export interface ExplanationExample {
  stem: string
  answer?: string
  reasoning?: string
  figure_description?: string
  figure_svg?: string
}

export interface Explanation {
  knowledge_point?: string
  answer_analysis?: string
  why_wrong?: string
  tips?: string
  examples?: ExplanationExample[]
}

export interface MaterialDraft {
  theme: string
  category: string
  characters: string[]
  locations: string[]
  activities: string[]
  props: string[]
  mixed_backgrounds?: boolean
  warning?: string
}

export interface Material {
  id: number
  theme: string
  category: string
  characters: string[]
  locations: string[]
  activities: string[]
  props: string[]
  raw_examples: string
  created_at: number
  updated_at: number
}

export interface MaterialPayload {
  theme: string
  category: string
  characters: string[]
  locations: string[]
  activities: string[]
  props: string[]
  raw_examples: string
}

export interface KnowledgePoint {
  id: number
  name: string
  aliases: string[]
  definition: string
  due_at: number
  streak: number
  created_at: number
  updated_at: number
  pending_count?: number
  total_count?: number
  last_mistake_at?: number | null
  due?: boolean
  weight?: number
}

export interface DiagramBlank {
  id: string
  label: string
  x: number
  y: number
  width: number
  height: number
  answer?: string
}

export interface DiagramData {
  svg: string
  blanks: DiagramBlank[]
}

export interface TextBlank {
  id: string
  label: string
  answer?: string
}

export interface DiagramBlankResult {
  id: string
  label: string
  user_answer: string
  correct_answer: string
  is_correct: boolean
}

export type TrainingAnswerValue = string | Record<string, string>

export interface ReviewAttempt {
  id?: number
  action?: 'attempt' | 'mastered' | 'reopen' | 'training_wrong' | string
  answer?: string | null
  result: 'correct' | 'wrong' | 'mastered' | 'reopened' | string
  created_at: number
}

export interface ReviewState {
  mastered: boolean
  review_count: number
  streak: number
  last_reviewed_at: number | null
}

export interface Mistake {
  id: number
  student_id?: number | null
  knowledge_point_id: number
  knowledge_point: string
  source: 'manual' | 'daily_training' | string
  stem: string
  type?: string | null
  options?: Record<string, string> | null
  student_answer?: string | null
  correct_answer?: string | null
  figure_description?: string | null
  figure_svg?: string | null
  diagram?: DiagramData | null
  explanation: Explanation | null
  explain_state: ExplainState
  review_status?: 'open' | 'mastered' | string
  review?: ReviewState | null
  review_attempts?: ReviewAttempt[]
  wrong_count?: number
  revision: number
  created_at: number
  updated_at: number
}

export interface SingleMistakeDraft {
  stem: string
  type?: string | null
  options?: Record<string, string> | null
  student_answer?: string | null
  correct_answer?: string | null
  knowledge_point?: string | null
  knowledge_point_id?: number | null
  figure_description?: string | null
  confidence?: 'high' | 'medium' | 'low' | null
  notes?: string
}

export interface SingleMistakeInput {
  stem: string
  type?: string | null
  options?: Record<string, string> | null
  student_answer?: string | null
  correct_answer?: string | null
  knowledge_point?: string | null
  knowledge_point_id?: number | null
  figure_description?: string | null
  diagram?: DiagramData | null
}

export interface Student {
  id: number
  name: string
  is_self: 0 | 1
  created_at: number
  mistake_count?: number
  pending_count?: number
  account_username?: string | null
  grade?: string | null
}

export interface ChatMessage {
  id?: number | string
  role: 'user' | 'assistant'
  content: string
}

export interface Release {
  tag: string
  name: string
  body: string
  published_at: string | null
  prerelease: boolean
  apk_size: number | null
  download_url?: string
}

export interface Feedback {
  id: number
  username: string | null
  message: string | null
  page: string | null
  created_at: number
  diag: Record<string, unknown> & { errors?: { at: string; msg: string }[] }
}

export interface Invite {
  code: string
  created_by_name: string | null
  max_uses: number
  used_count: number
  expires_at: number | null
  created_at: number | null
  status: 'active' | 'used_up' | 'expired'
}

export interface OverviewStats {
  total_mistakes: number
  pending_mistakes: number
  pending_knowledge_points: number
  due_knowledge_points: number
}

export interface TrainingQuestion {
  id: string
  index: number
  knowledge_point_id: number
  knowledge_point: string
  question_type?: 'single_choice' | 'fill_blank' | 'diagram_fill'
  stem: string
  options: Record<string, string>
  figure_description?: string
  figure_svg?: string
  diagram?: DiagramData | null
  blanks?: TextBlank[]
  material_used?: boolean
  needs_figure?: boolean
  selected_option?: string | null
  selected_answers?: Record<string, string>
  correct_option?: string
  blank_results?: DiagramBlankResult[]
  analysis?: string
  is_correct?: boolean
  archived_mistake_id?: number
  archived_merged?: boolean
}

export interface TrainingResultQuestion {
  id: string
  question_type?: 'single_choice' | 'fill_blank' | 'diagram_fill'
  selected_option?: string
  selected_answers?: Record<string, string>
  blank_results?: DiagramBlankResult[]
  correct_option?: string
  is_correct: boolean
  archived_mistake_id?: number
  merged?: boolean
}

export interface TrainingResult {
  total: number
  correct_count: number
  wrong_count: number
  score_percent: number
  questions: TrainingResultQuestion[]
}

export interface TrainingSession {
  id: string
  kind: 'daily' | 'comprehensive'
  day: string
  status: 'generating' | 'ready' | 'submitted' | 'failed'
  error?: string | null
  created_at: number
  updated_at: number
  submitted_at?: number | null
  questions: TrainingQuestion[]
  answers: Record<string, TrainingAnswerValue>
  result: TrainingResult | null
}

export interface DailyTrainingState {
  date: string
  session: TrainingSession | null
  can_start: boolean
  knowledge_point_count: number
}

export interface ComprehensiveState {
  session: TrainingSession | null
  can_start: boolean
  knowledge_point_count: number
}

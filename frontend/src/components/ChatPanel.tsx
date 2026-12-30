import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../api'
import type { ChatMessage } from '../types'
import { mergeChatMessages } from '../utils/chatHistory'
import { ErrorState } from './ErrorState'
import { Icon } from './Icon'
import { Markdown } from './Markdown'
import { Spinner } from './Spinner'
import { useToast } from './Toast'

const CHAT_PAGE_SIZE = 50

interface ChatCache {
  messages: ChatMessage[]
  hasMore: boolean
}

interface AskVariables {
  mistakeId: number
  text: string
  optimisticId: string
}

export function ChatPanel({
  mistakeId,
  title = '问这道题',
}: {
  mistakeId: number
  title?: string
}) {
  const qc = useQueryClient()
  const toast = useToast()
  const [input, setInput] = useState('')
  const [loadingOlder, setLoadingOlder] = useState(false)
  const listRef = useRef<HTMLDivElement>(null)
  const composing = useRef(false)
  const inFlight = useRef(false)
  const nextOptimisticId = useRef(0)
  const olderController = useRef<AbortController | null>(null)
  const preserveScroll = useRef(false)

  const chat = useQuery<ChatCache>({
    queryKey: ['chat', mistakeId],
    queryFn: async ({ signal }) => {
      const page = await api.getMistakeChat(mistakeId, { signal, limit: CHAT_PAGE_SIZE })
      return { messages: page.messages, hasMore: page.has_more }
    },
  })

  const ask = useMutation({
    mutationFn: (variables: AskVariables) => api.askMistake(variables.mistakeId, variables.text),
    onMutate: async (variables) => {
      const key = ['chat', variables.mistakeId]
      await qc.cancelQueries({ queryKey: key })
      qc.setQueryData<ChatCache>(key, (old) => ({
        messages: [...(old?.messages ?? []), { id: variables.optimisticId, role: 'user', content: variables.text }],
        hasMore: old?.hasMore ?? false,
      }))
    },
    onSuccess: ({ answer }, variables) => {
      qc.setQueryData<ChatCache>(['chat', variables.mistakeId], (old) => ({
        messages: [...(old?.messages ?? []), { id: `${variables.optimisticId}:answer`, role: 'assistant', content: answer }],
        hasMore: old?.hasMore ?? false,
      }))
    },
    onError: (error, variables) => {
      qc.setQueryData<ChatCache>(['chat', variables.mistakeId], (old) => old ? {
        ...old,
        messages: old.messages.filter((message) => message.id !== variables.optimisticId),
      } : old)
      setInput(variables.text)
      toast(error instanceof ApiError ? error.message : '提问失败，请检查网络后重试', 'error')
    },
    onSettled: () => {
      inFlight.current = false
    },
  })

  useEffect(() => {
    olderController.current?.abort()
    olderController.current = null
    setLoadingOlder(false)
  }, [mistakeId])
  useEffect(() => () => olderController.current?.abort(), [])

  useEffect(() => {
    if (preserveScroll.current) {
      preserveScroll.current = false
      return
    }
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: reduced ? 'auto' : 'smooth' })
  }, [chat.data?.messages.length, ask.isPending, mistakeId])

  function send(variables: AskVariables) {
    if (inFlight.current || ask.isPending) return
    inFlight.current = true
    ask.mutate(variables)
  }

  function submit() {
    const text = input.trim()
    if (!text || inFlight.current || ask.isPending || composing.current) return
    setInput('')
    nextOptimisticId.current += 1
    send({ mistakeId, text, optimisticId: `chat-temp-${Date.now()}-${nextOptimisticId.current}` })
  }

  const messages = chat.data?.messages ?? []
  const hasMore = chat.data?.hasMore ?? false
  const beforeId = messages.find((message) => typeof message.id === 'number')?.id as number | undefined

  async function loadOlder() {
    if (!hasMore || beforeId == null || olderController.current) return
    const controller = new AbortController()
    olderController.current = controller
    setLoadingOlder(true)
    try {
      const page = await api.getMistakeChat(mistakeId, { limit: CHAT_PAGE_SIZE, beforeId, signal: controller.signal })
      preserveScroll.current = true
      qc.setQueryData<ChatCache>(['chat', mistakeId], (old) => ({
        messages: mergeChatMessages(old?.messages ?? [], page.messages),
        hasMore: page.has_more ?? false,
      }))
    } catch (error) {
      if (!(error instanceof ApiError && error.code === 'abort')) {
        toast(error instanceof ApiError ? error.message : '加载更早消息失败，请重试', 'error')
      }
    } finally {
      olderController.current = null
      setLoadingOlder(false)
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex min-h-11 flex-wrap items-center gap-2 border-b border-line pb-2.5">
        <span className="flex items-center gap-1.5 text-sm font-bold">
          <Icon name="robot" size={17} className="text-primary-600 dark:text-primary-400" /> {title}
        </span>
        <span className="badge bg-surface-2 text-ink2">只针对这道错题</span>
      </div>

      <div ref={listRef} className="thin-scroll flex-1 space-y-3 overflow-y-auto py-3" aria-busy={chat.isPending || ask.isPending || loadingOlder}>
        {chat.isPending ? (
          <div className="flex h-full min-h-32 items-center justify-center gap-2 text-sm text-ink2">
            <Spinner /> 正在加载这段对话…
          </div>
        ) : chat.isError ? (
          <ErrorState error={chat.error} compact title="对话加载失败" onRetry={() => void chat.refetch()} />
        ) : (
          <>
            {hasMore && <div className="text-center"><button disabled={beforeId == null || loadingOlder} onClick={() => void loadOlder()} className="btn-outline px-3 py-1.5 text-xs">{loadingOlder ? '正在加载更早消息…' : '加载更早消息'}</button></div>}
            {messages.length === 0 && !ask.isPending && (
              <div className="space-y-3 py-6 text-center text-xs text-ink2">
                <Icon name="chat" size={26} className="mx-auto text-dim" />
                <p>问问这道题哪里不懂吧</p>
                <div className="flex flex-wrap justify-center gap-1.5">
                  {['这道题为什么选这个答案？', '有什么类似的题吗？'].map((suggestion) => (
                    <button key={suggestion} onClick={() => setInput(suggestion)} className="min-h-11 rounded-full border border-line px-3 py-1 text-ink2 hover:border-primary-300 hover:text-primary-700 dark:hover:text-primary-300">
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {messages.map((message, index) => (
              <div key={message.id ?? `${message.role}-${index}`} className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[88%] rounded-2xl px-3 py-2 ${message.role === 'user' ? 'rounded-br-sm bg-primary-700 text-white' : 'rounded-bl-sm bg-surface-2'}`}>
                  {message.role === 'user' ? <p className="text-sm whitespace-pre-wrap">{message.content}</p> : <Markdown text={message.content} />}
                </div>
              </div>
            ))}
          </>
        )}
        {ask.isPending && (
          <div className="flex items-center gap-2 text-xs text-ink2" role="status">
            <span className="flex gap-1" aria-hidden>
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-dim" />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-dim" />
              <span className="typing-dot h-1.5 w-1.5 rounded-full bg-dim" />
            </span>
            AI 家教思考中…
          </div>
        )}
        {ask.isError && (
          <div className="rounded-xl bg-rose-50 p-3 text-sm text-rose-800 dark:bg-rose-900/20 dark:text-rose-200" role="alert">
            <p>{ask.error instanceof ApiError ? ask.error.message : '提问失败，请重试'}</p>
            <button className="btn-outline mt-2 px-3" onClick={() => ask.variables && send(ask.variables)}>重试这次提问</button>
          </div>
        )}
      </div>

      <div className="flex items-end gap-2 border-t border-line pt-2.5">
        <label className="sr-only" htmlFor={`chat-input-${mistakeId}`}>输入答疑问题</label>
        <textarea
          id={`chat-input-${mistakeId}`}
          rows={2}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onCompositionStart={() => { composing.current = true }}
          onCompositionEnd={() => { composing.current = false }}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && !composing.current) {
              event.preventDefault()
              submit()
            }
          }}
          placeholder="针对这道错题提问…"
          className="input thin-scroll max-h-28 flex-1 resize-none"
        />
        <button onClick={submit} disabled={!input.trim() || ask.isPending} className="btn-primary h-11 w-11" aria-label="发送问题">
          <Icon name="send" size={16} />
        </button>
      </div>
    </div>
  )
}

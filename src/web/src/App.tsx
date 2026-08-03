import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent } from 'react'
import './App.css'

type ChatRole = 'user' | 'assistant'

type ChatSource = {
  title: string
  url: string
  snippet: string
}

type ChatMessage = {
  id: number
  role: ChatRole
  content: string
  sources?: ChatSource[]
  error?: string | null
}

type ChatSession = {
  id: number
  title: string
  messages: ChatMessage[]
  updatedAt: number
}

type ChatResponse = {
  answer: string
  sources: ChatSource[]
  error?: string | null
}

const quickPrompts = [
  'Tin tức mới nhất về AI agent?',
  'Tóm tắt xu hướng tìm kiếm web bằng AI',
  'Có gì mới về FastAPI gần đây?',
]

const starterMessage: ChatMessage = {
  id: 1,
  role: 'assistant',
  content:
    'Chào, mình là WebSearchAgent. Nhập một câu hỏi và mình sẽ tìm web rồi trả lời kèm nguồn.',
}

const createSession = (id: number, title: string, message: ChatMessage): ChatSession => ({
  id,
  title,
  messages: [message],
  updatedAt: Date.now(),
})

function App() {
  const [sessions, setSessions] = useState<ChatSession[]>([
    createSession(1, 'Cuộc trò chuyện mới', starterMessage),
  ])
  const [activeSessionId, setActiveSessionId] = useState(1)
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const nextMessageId = useRef(2)
  const nextSessionId = useRef(2)
  const endOfChatRef = useRef<HTMLDivElement | null>(null)

  const activeSession = useMemo(
    () => sessions.find((session) => session.id === activeSessionId) ?? sessions[0],
    [activeSessionId, sessions],
  )

  const messages = activeSession?.messages ?? []
  const sessionSummaries = useMemo(
    () =>
      [...sessions].sort((left, right) => right.updatedAt - left.updatedAt),
    [sessions],
  )

  const canSend = input.trim().length > 0 && !isLoading

  const statusLabel = useMemo(() => {
    if (isLoading) {
      return 'Đang tìm web...'
    }

    if (error) {
      return 'Có lỗi khi kết nối backend'
    }

    return 'Sẵn sàng'
  }, [error, isLoading])

  useEffect(() => {
    endOfChatRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages])

  useEffect(() => {
    if (!sessions.length) {
      const fallback = createSession(1, 'Cuộc trò chuyện mới', starterMessage)
      setSessions([fallback])
      setActiveSessionId(1)
    }
  }, [sessions])

  async function sendMessage(messageText: string) {
    const trimmed = messageText.trim()

    if (!trimmed || isLoading) {
      return
    }

    const sessionId = activeSessionId

    const userMessage: ChatMessage = {
      id: nextMessageId.current++,
      role: 'user',
      content: trimmed,
    }

    setSessions((current) =>
      current.map((session) =>
        session.id === sessionId
          ? {
              ...session,
              title: session.messages.length <= 1 ? trimmed.slice(0, 32) || 'Cuộc trò chuyện mới' : session.title,
              messages: [...session.messages, userMessage],
              updatedAt: Date.now(),
            }
          : session,
      ),
    )
    setInput('')
    setIsLoading(true)
    setError(null)

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ message: trimmed }),
      })

      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as { detail?: string } | null
        throw new Error(payload?.detail ?? `Request failed with status ${response.status}`)
      }

      const payload = (await response.json()) as ChatResponse

      setSessions((current) =>
        current.map((session) =>
          session.id === sessionId
            ? {
                ...session,
                messages: [
                  ...session.messages,
                  {
                    id: nextMessageId.current++,
                    role: 'assistant',
                    content: payload.answer,
                    sources: payload.sources,
                    error: payload.error ?? null,
                  },
                ],
                updatedAt: Date.now(),
              }
            : session,
        ),
      )
    } catch (caughtError) {
      const message = caughtError instanceof Error ? caughtError.message : 'Không thể gọi backend FastAPI.'
      setError(message)
      setSessions((current) =>
        current.map((session) =>
          session.id === sessionId
            ? {
                ...session,
                messages: [
                  ...session.messages,
                  {
                    id: nextMessageId.current++,
                    role: 'assistant',
                    content: `Backend chưa phản hồi được: ${message}`,
                    error: message,
                  },
                ],
                updatedAt: Date.now(),
              }
            : session,
        ),
      )
    } finally {
      setIsLoading(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void sendMessage(input)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void sendMessage(input)
    }
  }

  function clearChat() {
    setSessions((current) =>
      current.map((session) =>
        session.id === activeSessionId
          ? createSession(session.id, 'Cuộc trò chuyện mới', starterMessage)
          : session,
      ),
    )
    setError(null)
    setInput('')
  }

  function createNewSession() {
    const sessionId = nextSessionId.current++
    const newSession = createSession(sessionId, `Cuộc trò chuyện ${sessionId}`, starterMessage)
    setSessions((current) => [newSession, ...current])
    setActiveSessionId(sessionId)
    setError(null)
    setInput('')
  }

  return (
    <main className="shell">
      <section className="chat-column">
        <header className="hero-card">
          <div className="intro-copy">
            <span className="eyebrow">FastAPI chatbox</span>
            <h1>WebSearchAgent</h1>
            <p>
              Giao diện chat cho agent tìm web, bố cục kiểu trang tin nhắn với danh sách session ở
              cột bên phải.
            </p>
          </div>

          <div className="status-panel">
            <div>
              <p className="status-label">Trạng thái</p>
              <strong>{statusLabel}</strong>
            </div>
            <button type="button" className="ghost-button" onClick={clearChat}>
              Xóa hội thoại
            </button>
          </div>

          <div className="prompt-row">
            {quickPrompts.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="prompt-chip"
                onClick={() => void sendMessage(prompt)}
                disabled={isLoading}
              >
                {prompt}
              </button>
            ))}
          </div>
        </header>

        <section className="chat-card" aria-label="Chat interface">
          <div className="chat-log" aria-live="polite">
            {messages.map((message) => (
              <article key={message.id} className={`message ${message.role}`}>
                <div className="message-meta">
                  <span>{message.role === 'user' ? 'Bạn' : 'WebSearchAgent'}</span>
                  {message.error ? <span className="error-tag">Lỗi</span> : null}
                </div>

                <div className="message-bubble">
                  <p>{message.content}</p>
                </div>

                {message.sources?.length ? (
                  <div className="source-list">
                    {message.sources.map((source, index) => (
                      <a
                        key={`${source.url}-${index}`}
                        className="source-card"
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <strong>{source.title || `Nguồn ${index + 1}`}</strong>
                        <span>{source.snippet || source.url}</span>
                      </a>
                    ))}
                  </div>
                ) : null}
              </article>
            ))}
            <div ref={endOfChatRef} />
          </div>

          <form className="composer" onSubmit={handleSubmit}>
            <label className="sr-only" htmlFor="message-input">
              Nhập câu hỏi
            </label>
            <textarea
              id="message-input"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Hỏi gì đó về tin tức, tài liệu, sản phẩm, hoặc bất kỳ chủ đề nào..."
              rows={3}
              disabled={isLoading}
            />

            <div className="composer-footer">
              <p>Enter để gửi, Shift+Enter để xuống dòng.</p>
              <button type="submit" className="send-button" disabled={!canSend}>
                {isLoading ? 'Đang xử lý...' : 'Gửi câu hỏi'}
              </button>
            </div>
          </form>
        </section>
      </section>

      <aside className="session-sidebar" aria-label="Danh sách session">
        <div className="session-sidebar-header">
          <div>
            <p className="status-label">Sessions</p>
            <h2>Cuộc trò chuyện</h2>
          </div>
          <button type="button" className="new-session-button" onClick={createNewSession}>
            + Session mới
          </button>
        </div>

        <div className="session-list">
          {sessionSummaries.map((session) => {
            const preview = session.messages
              .slice(-1)[0]
              ?.content?.slice(0, 72)
              .replace(/\s+/g, ' ')

            return (
              <button
                key={session.id}
                type="button"
                className={`session-item ${session.id === activeSessionId ? 'active' : ''}`}
                onClick={() => setActiveSessionId(session.id)}
              >
                <strong>{session.title}</strong>
                <span>{preview || 'Chưa có nội dung'}</span>
              </button>
            )
          })}
        </div>
      </aside>
    </main>
  )
}

export default App

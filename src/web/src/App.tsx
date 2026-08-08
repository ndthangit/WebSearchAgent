import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent, MouseEvent, ReactNode } from 'react'
import './App.css'

type ChatSource = { title: string; url: string; snippet: string }
type ChatMessage = {
  id: number
  role: 'user' | 'assistant'
  content: string
  sources?: ChatSource[]
  error?: string | null
}
type ChatSession = { id: string; title: string; messages: ChatMessage[]; updatedAt: number }
type ChatResponse = { answer: string; sources: ChatSource[]; error?: string | null }

const quickPrompts = [
  ['Tin tức', 'Điểm tin công nghệ mới nhất hôm nay', 'Tóm tắt những tin tức công nghệ đáng chú ý nhất hôm nay và dẫn nguồn.'],
  ['Nghiên cứu', 'Xu hướng AI agent hiện tại', 'Tìm và phân tích các xu hướng AI agent nổi bật hiện nay.'],
  ['Lập trình', 'Có gì mới về FastAPI?', 'Có những cập nhật đáng chú ý nào về FastAPI gần đây?'],
  ['So sánh', 'So sánh sản phẩm từ nguồn web', 'Hướng dẫn tôi cách so sánh hai sản phẩm dựa trên thông tin mới nhất từ web.'],
]

async function requestNewSession(): Promise<ChatSession> {
  const response = await fetch('/api/sessions', { method: 'POST' })
  if (!response.ok) throw new Error('Không thể tạo session mới.')
  return response.json() as Promise<ChatSession>
}

function Icon({ children, size = 20 }: { children: ReactNode; size?: number }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{children}</svg>
}
const MenuIcon = () => <Icon><path d="M4 7h16M4 12h16M4 17h16" /></Icon>
const NewChatIcon = () => <Icon><path d="M12 20H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h8" /><path d="m16.5 3.5 4 4L12 16l-4.5 1 1-4.5Z" /></Icon>
const SearchIcon = () => <Icon><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></Icon>
const TrashIcon = () => <Icon size={17}><path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 4v5m4-5v5" /></Icon>
const SendIcon = () => <Icon size={19}><path d="m5 12 7-7 7 7M12 19V5" /></Icon>
const GlobeIcon = () => <Icon size={22}><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></Icon>
const CloseIcon = () => <Icon><path d="m6 6 12 12M18 6 6 18" /></Icon>
const ExternalIcon = () => <Icon size={15}><path d="M14 5h5v5M19 5l-8 8" /><path d="M19 13v5a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1h5" /></Icon>

function App() {
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [loadingSessionId, setLoadingSessionId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const nextMessageId = useRef(1)
  const endOfChatRef = useRef<HTMLDivElement | null>(null)

  const activeSession = useMemo(() => sessions.find((s) => s.id === activeSessionId) ?? sessions[0], [activeSessionId, sessions])
  const messages = useMemo(() => activeSession?.messages ?? [], [activeSession])
  const sessionSummaries = useMemo(() => [...sessions].sort((a, b) => b.updatedAt - a.updatedAt), [sessions])
  const isLoading = loadingSessionId !== null
  const currentSessionIsLoading = loadingSessionId === activeSessionId
  const canSend = input.trim().length > 0 && !isLoading

  useEffect(() => {
    void (async () => {
      try {
        const response = await fetch('/api/sessions')
        if (!response.ok) throw new Error('Không thể tải danh sách session.')
        let storedSessions = await response.json() as ChatSession[]
        if (storedSessions.length === 0) storedSessions = [await requestNewSession()]
        setSessions(storedSessions)
        setActiveSessionId(storedSessions[0].id)
        nextMessageId.current = Math.max(0, ...storedSessions.flatMap((s) => s.messages.map((m) => m.id))) + 1
      } catch (caughtError) {
        setError(caughtError instanceof Error ? caughtError.message : 'Không thể kết nối backend.')
      }
    })()
  }, [])

  useEffect(() => {
    endOfChatRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, currentSessionIsLoading])

  async function sendMessage(messageText: string) {
    const trimmed = messageText.trim()
    if (!trimmed || isLoading || !activeSession) return
    const sessionId = activeSession.id
    const userMessage: ChatMessage = { id: nextMessageId.current++, role: 'user', content: trimmed }
    setSessions((current) => current.map((session) => session.id === sessionId ? {
      ...session,
      title: session.messages.length === 0 ? trimmed.slice(0, 38) : session.title,
      messages: [...session.messages, userMessage],
      updatedAt: Date.now(),
    } : session))
    setInput('')
    setLoadingSessionId(sessionId)
    setError(null)

    try {
      const response = await fetch('/api/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ session_id: sessionId, message: trimmed }),
      })
      if (!response.ok) {
        const payload = (await response.json().catch(() => null)) as { detail?: string } | null
        throw new Error(payload?.detail ?? `Yêu cầu thất bại với mã ${response.status}`)
      }
      const payload = (await response.json()) as ChatResponse
      setSessions((current) => current.map((session) => session.id === sessionId ? {
        ...session,
        messages: [...session.messages, {
          id: nextMessageId.current++, role: 'assistant', content: payload.answer,
          sources: payload.sources, error: payload.error ?? null,
        }],
        updatedAt: Date.now(),
      } : session))
    } catch (caughtError) {
      const message = caughtError instanceof Error ? caughtError.message : 'Không thể kết nối backend FastAPI.'
      setError(message)
      setSessions((current) => current.map((session) => session.id === sessionId ? {
        ...session,
        messages: [...session.messages, {
          id: nextMessageId.current++, role: 'assistant',
          content: `Mình chưa thể hoàn thành yêu cầu này. ${message}`, error: message,
        }],
        updatedAt: Date.now(),
      } : session))
    } finally {
      setLoadingSessionId(null)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void sendMessage(input)
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      void sendMessage(input)
    }
  }

  async function createNewSession() {
    try {
      const session = await requestNewSession()
      setSessions((current) => [session, ...current])
      setActiveSessionId(session.id)
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : 'Không thể tạo session.')
    }
    setInput('')
    setError(null)
    setSidebarOpen(false)
  }

  async function clearCurrentSession() {
    if (!activeSession || currentSessionIsLoading) return
    const response = await fetch(`/api/sessions/${activeSession.id}/messages`, { method: 'DELETE' })
    if (!response.ok) return setError('Không thể xóa nội dung session.')
    setSessions((current) => current.map((session) => session.id === activeSession.id ? {
      ...session, title: 'Cuộc trò chuyện mới', messages: [], updatedAt: Date.now(),
    } : session))
    setInput('')
    setError(null)
  }

  async function deleteSession(event: MouseEvent<HTMLButtonElement>, sessionId: string) {
    event.stopPropagation()
    if (sessionId === loadingSessionId) return
    const response = await fetch(`/api/sessions/${sessionId}`, { method: 'DELETE' })
    if (!response.ok) return setError('Không thể xóa session.')
    let remaining = sessions.filter((session) => session.id !== sessionId)
    if (remaining.length === 0) remaining = [await requestNewSession()]
    setSessions(remaining)
    if (sessionId === activeSessionId) setActiveSessionId([...remaining].sort((a, b) => b.updatedAt - a.updatedAt)[0].id)
  }

  function selectSession(sessionId: string) {
    setActiveSessionId(sessionId)
    setError(null)
    setSidebarOpen(false)
  }

  return (
    <main className="app-shell">
      <button type="button" className={`sidebar-backdrop ${sidebarOpen ? 'visible' : ''}`} onClick={() => setSidebarOpen(false)} aria-label="Đóng danh sách cuộc trò chuyện" />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`} aria-label="Danh sách cuộc trò chuyện">
        <div className="sidebar-brand">
          <div className="brand-mark"><GlobeIcon /></div><span>WebSearchAgent</span>
          <button type="button" className="icon-button sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="Đóng thanh bên"><CloseIcon /></button>
        </div>
        <button type="button" className="new-chat-button" onClick={() => void createNewSession()}><NewChatIcon /><span>Cuộc trò chuyện mới</span></button>
        <div className="sidebar-search" aria-hidden="true"><SearchIcon /><span>Tìm kiếm cuộc trò chuyện</span><kbd>⌘ K</kbd></div>

        <div className="history">
          <p className="history-label">Gần đây</p>
          <div className="session-list">
            {sessionSummaries.map((session) => (
              <div className={`session-row ${session.id === activeSessionId ? 'active' : ''}`} key={session.id}>
                <button type="button" className="session-select" onClick={() => selectSession(session.id)}>
                  <span className="session-title">{session.title}</span>
                  <span className="session-preview">{session.messages.at(-1)?.content.replace(/\s+/g, ' ').slice(0, 48) || 'Chưa có nội dung'}</span>
                </button>
                <button type="button" className="session-delete" onClick={(event) => void deleteSession(event, session.id)} disabled={session.id === loadingSessionId} aria-label={`Xóa ${session.title}`} title="Xóa cuộc trò chuyện"><TrashIcon /></button>
              </div>
            ))}
          </div>
        </div>
        <div className="sidebar-footer">
          <div className={`connection-dot ${error ? 'error' : ''}`} />
          <div><strong>{error ? 'Mất kết nối' : 'Web search sẵn sàng'}</strong><span>{error ? 'Kiểm tra lại backend' : 'Tìm kiếm và tổng hợp nguồn'}</span></div>
        </div>
      </aside>

      <section className="chat-workspace">
        <header className="topbar">
          <button type="button" className="icon-button menu-button" onClick={() => setSidebarOpen(true)} aria-label="Mở danh sách cuộc trò chuyện"><MenuIcon /></button>
          <div className="chat-heading">
            <strong>{activeSession?.title ?? 'Cuộc trò chuyện mới'}</strong>
            <span>{currentSessionIsLoading ? 'Đang tìm kiếm trên web…' : isLoading ? 'Đang xử lý phiên khác…' : 'Tìm kiếm web được bật'}</span>
          </div>
          <button type="button" className="icon-button clear-button" onClick={() => void clearCurrentSession()} disabled={messages.length === 0 || currentSessionIsLoading} aria-label="Xóa nội dung cuộc trò chuyện" title="Xóa nội dung"><TrashIcon /></button>
        </header>

        <div className={`conversation ${messages.length === 0 ? 'empty' : ''}`}>
          {messages.length === 0 ? (
            <section className="welcome" aria-labelledby="welcome-title">
              <div className="welcome-mark"><GlobeIcon /></div>
              <p className="welcome-eyebrow">Tìm kiếm thông minh</p>
              <h1 id="welcome-title">Hôm nay bạn muốn tìm hiểu điều gì?</h1>
              <p className="welcome-copy">Đặt câu hỏi, mình sẽ tìm kiếm trên web, tổng hợp câu trả lời và đính kèm các nguồn để bạn kiểm chứng.</p>
              <div className="suggestion-grid">
                {quickPrompts.map(([eyebrow, label, prompt]) => (
                  <button key={label} type="button" className="suggestion-card" onClick={() => void sendMessage(prompt)} disabled={isLoading}>
                    <span>{eyebrow}</span><strong>{label}</strong><span className="suggestion-arrow">↗</span>
                  </button>
                ))}
              </div>
            </section>
          ) : (
            <div className="message-list" aria-live="polite">
              {messages.map((message) => (
                <article key={message.id} className={`message ${message.role}`}>
                  <div className={`avatar ${message.role}`}>{message.role === 'assistant' ? <GlobeIcon /> : 'B'}</div>
                  <div className="message-body">
                    <div className="message-meta"><strong>{message.role === 'user' ? 'Bạn' : 'WebSearchAgent'}</strong>{message.error ? <span className="error-tag">Có lỗi</span> : null}</div>
                    <div className="message-content">{message.content}</div>
                    {message.sources?.length ? (
                      <div className="sources">
                        <p>Nguồn tham khảo</p>
                        <div className="source-grid">
                          {message.sources.map((source, index) => (
                            <a key={`${source.url}-${index}`} className="source-card" href={source.url} target="_blank" rel="noreferrer">
                              <span className="source-index">{index + 1}</span>
                              <span className="source-copy"><strong>{source.title || `Nguồn ${index + 1}`}</strong><span>{source.snippet || source.url}</span></span>
                              <ExternalIcon />
                            </a>
                          ))}
                        </div>
                      </div>
                    ) : null}
                  </div>
                </article>
              ))}
              {currentSessionIsLoading ? (
                <article className="message assistant loading-message">
                  <div className="avatar assistant"><GlobeIcon /></div>
                  <div className="message-body"><div className="message-meta"><strong>WebSearchAgent</strong></div><div className="thinking"><span /><span /><span /></div></div>
                </article>
              ) : null}
              <div ref={endOfChatRef} />
            </div>
          )}
        </div>

        <div className="composer-area">
          <form className="composer" onSubmit={handleSubmit}>
            <label className="sr-only" htmlFor="message-input">Nhập câu hỏi</label>
            <textarea id="message-input" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={handleKeyDown} placeholder="Hỏi bất kỳ điều gì…" rows={1} disabled={isLoading} />
            <div className="composer-actions"><span className="web-badge"><GlobeIcon /> Web</span><button type="submit" className="send-button" disabled={!canSend} aria-label="Gửi câu hỏi"><SendIcon /></button></div>
          </form>
          <p className="composer-note">WebSearchAgent có thể mắc lỗi. Hãy kiểm tra lại thông tin quan trọng từ các nguồn.</p>
        </div>
      </section>
    </main>
  )
}

export default App

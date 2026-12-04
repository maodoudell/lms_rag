import { Send } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { askQuestion } from '../api/rag'
import type { ChatMessage } from '../api/types'
import ChatMessageComponent from './ChatMessage'

let msgCounter = 0
const uid = () => String(++msgCounter)

const SUGGESTED = [
  'How can students join a class?',
  'Can parents approve homework?',
  'What can teachers do in the LMS?',
  'How can teachers monitor student performance?',
  'How can students pay school fees?',
]

export default function ChatPanel() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [topK, setTopK] = useState(3)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = async (question: string) => {
    const q = question.trim()
    if (!q || loading) return

    const userMsg: ChatMessage = { id: uid(), role: 'user', text: q }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await askQuestion(q, topK)
      const assistantMsg: ChatMessage = {
        id: uid(),
        role: 'assistant',
        text: res.answer,
        sources: res.sources,
        retrieved_chunks: res.retrieved_chunks,
        elapsed_ms: res.elapsed_ms,
      }
      setMessages(prev => [...prev, assistantMsg])
    } catch (err: any) {
      const detail = err?.response?.data?.detail ?? 'Something went wrong. Is the backend running?'
      setMessages(prev => [
        ...prev,
        { id: uid(), role: 'assistant', text: detail, error: true },
      ])
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 50)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      send(input)
    }
  }

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full gap-6 text-center">
            <div>
              <h2 className="text-xl font-semibold text-gray-700">Ask your documents</h2>
              <p className="text-sm text-gray-400 mt-1">
                Upload documents in the sidebar, then ask questions here.
              </p>
            </div>
            <div className="flex flex-wrap gap-2 justify-center max-w-lg">
              {SUGGESTED.map(q => (
                <button
                  key={q}
                  onClick={() => send(q)}
                  className="px-3 py-1.5 text-xs rounded-full border border-blue-200 text-blue-600 hover:bg-blue-50 transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map(m => (
          <ChatMessageComponent key={m.id} message={m} />
        ))}

        {loading && (
          <div className="flex gap-3">
            <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center shrink-0">
              <span className="text-gray-500 text-xs">AI</span>
            </div>
            <div className="px-4 py-2.5 rounded-2xl rounded-tl-sm bg-white border border-gray-200 shadow-sm">
              <span className="flex gap-1 items-center h-5">
                <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce [animation-delay:0ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce [animation-delay:150ms]" />
                <span className="w-1.5 h-1.5 rounded-full bg-gray-400 animate-bounce [animation-delay:300ms]" />
              </span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input bar */}
      <div className="border-t border-gray-200 px-4 py-3 bg-white">
        <div className="flex gap-2 items-end">
          {/* Top-K selector */}
          <div className="flex flex-col items-center gap-0.5 shrink-0">
            <label className="text-xs text-gray-400">Top-K</label>
            <select
              value={topK}
              onChange={e => setTopK(Number(e.target.value))}
              className="text-xs border border-gray-200 rounded-lg px-1.5 py-1 text-gray-600 bg-gray-50"
            >
              {[1, 2, 3, 4, 5].map(k => (
                <option key={k} value={k}>{k}</option>
              ))}
            </select>
          </div>

          {/* Textarea */}
          <textarea
            ref={inputRef}
            rows={1}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question… (Enter to send, Shift+Enter for newline)"
            disabled={loading}
            className="flex-1 resize-none rounded-xl border border-gray-200 px-3 py-2 text-sm text-gray-800 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-300 focus:border-transparent disabled:opacity-50"
            style={{ maxHeight: '120px' }}
          />

          {/* Send */}
          <button
            onClick={() => send(input)}
            disabled={!input.trim() || loading}
            className="shrink-0 w-9 h-9 rounded-xl bg-blue-500 hover:bg-blue-600 disabled:bg-gray-200 disabled:text-gray-400 text-white flex items-center justify-center transition-colors"
          >
            <Send size={15} />
          </button>
        </div>
      </div>
    </div>
  )
}

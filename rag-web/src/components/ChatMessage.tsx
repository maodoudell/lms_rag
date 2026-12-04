import { Bot, User } from 'lucide-react'
import type { ChatMessage as ChatMessageType } from '../api/types'

interface Props {
  message: ChatMessageType
}

export default function ChatMessage({ message }: Props) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
      {/* Avatar */}
      <div className={`shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
        isUser ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-600'
      }`}>
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>

      {/* Bubble */}
      <div className={`flex flex-col gap-2 max-w-[80%] ${isUser ? 'items-end' : 'items-start'}`}>
        <div className={`px-4 py-2.5 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
          isUser
            ? 'bg-blue-500 text-white rounded-tr-sm'
            : message.error
              ? 'bg-red-50 text-red-700 border border-red-200 rounded-tl-sm'
              : 'bg-white text-gray-800 border border-gray-200 rounded-tl-sm shadow-sm'
        }`}>
          {message.text}
        </div>

        {/* Meta: chunks retrieved + elapsed */}
        {!isUser && !message.error && (message.retrieved_chunks !== undefined || message.elapsed_ms) && (
          <div className="flex gap-3 text-xs text-gray-400 px-1">
            {message.retrieved_chunks !== undefined && (
              <span>{message.retrieved_chunks} chunk{message.retrieved_chunks !== 1 ? 's' : ''} retrieved</span>
            )}
            {message.elapsed_ms != null && (
              <span>{(message.elapsed_ms / 1000).toFixed(1)}s</span>
            )}
          </div>
        )}
      </div>
    </div>
  )
}


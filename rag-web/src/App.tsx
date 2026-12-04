import { BookOpen, MessageSquare } from 'lucide-react'
import { useState } from 'react'
import ChatPanel from './components/ChatPanel'
import DocumentPanel from './components/DocumentPanel'
import HealthBadge from './components/HealthBadge'

type Tab = 'chat' | 'docs'

export default function App() {
  const [mobileTab, setMobileTab] = useState<Tab>('chat')

  return (
    <div className="flex flex-col h-screen bg-gray-100">
      {/* Top bar */}
      <header className="flex items-center justify-between px-4 py-3 bg-white border-b border-gray-200 shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg bg-blue-500 flex items-center justify-center">
            <MessageSquare size={14} className="text-white" />
          </div>
          <span className="font-semibold text-gray-800 text-sm">LMS RAG Chat</span>
        </div>
        <HealthBadge />
      </header>

      {/* Mobile tab switcher */}
      <div className="flex md:hidden border-b border-gray-200 bg-white shrink-0">
        <button
          onClick={() => setMobileTab('chat')}
          className={`flex-1 flex items-center justify-center gap-1.5 py-2 text-sm font-medium transition-colors ${
            mobileTab === 'chat'
              ? 'text-blue-600 border-b-2 border-blue-500'
              : 'text-gray-500'
          }`}
        >
          <MessageSquare size={14} /> Chat
        </button>
        <button
          onClick={() => setMobileTab('docs')}
          className={`flex-1 flex items-center justify-center gap-1.5 py-2 text-sm font-medium transition-colors ${
            mobileTab === 'docs'
              ? 'text-blue-600 border-b-2 border-blue-500'
              : 'text-gray-500'
          }`}
        >
          <BookOpen size={14} /> Documents
        </button>
      </div>

      {/* Main layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar — always visible on md+, tab-controlled on mobile */}
        <aside className={`${
          mobileTab === 'docs' ? 'flex' : 'hidden'
        } md:flex flex-col w-full md:w-72 lg:w-80 bg-white border-r border-gray-200 shrink-0`}>
          <DocumentPanel />
        </aside>

        {/* Chat — always visible on md+, tab-controlled on mobile */}
        <main className={`${
          mobileTab === 'chat' ? 'flex' : 'hidden'
        } md:flex flex-col flex-1 bg-gray-50 overflow-hidden`}>
          <ChatPanel />
        </main>
      </div>
    </div>
  )
}

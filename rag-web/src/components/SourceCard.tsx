import { ChevronDown, ChevronUp } from 'lucide-react'
import { useState } from 'react'
import type { Source } from '../api/types'

interface Props {
  source: Source
  index: number
}

export default function SourceCard({ source, index }: Props) {
  const [open, setOpen] = useState(false)
  const pct = Math.round(source.relevance_score * 100)

  return (
    <div className="border border-gray-200 rounded-lg overflow-hidden text-xs">
      <button
        className="w-full flex items-center justify-between px-3 py-2 bg-gray-50 hover:bg-gray-100 transition-colors text-left"
        onClick={() => setOpen(o => !o)}
      >
        <span className="flex items-center gap-2 min-w-0">
          <span className="shrink-0 w-5 h-5 rounded-full bg-blue-100 text-blue-600 flex items-center justify-center font-semibold">
            {index + 1}
          </span>
          <span className="truncate text-gray-600" title={source.document_name}>
            {source.document_name}
          </span>
          <span className="shrink-0 text-gray-400">· {source.chunk_id}</span>
        </span>
        <span className="flex items-center gap-2 shrink-0 ml-2">
          {/* relevance bar */}
          <span className="hidden sm:flex items-center gap-1">
            <span
              className="h-1.5 rounded-full bg-blue-400"
              style={{ width: `${pct * 0.4}px`, minWidth: '4px', maxWidth: '40px' }}
            />
            <span className="text-gray-500">{pct}%</span>
          </span>
          {open ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </span>
      </button>
      {open && (
        <div className="px-3 py-2 bg-white text-gray-600 leading-relaxed whitespace-pre-wrap border-t border-gray-100">
          {source.content}
        </div>
      )}
    </div>
  )
}

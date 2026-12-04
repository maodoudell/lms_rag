import { RefreshCw, Trash2, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { deleteDocument, listDocuments, reindexDocument, uploadDocument } from '../api/rag'
import type { DocumentSummary } from '../api/types'

export default function DocumentPanel() {
  const [docs, setDocs] = useState<DocumentSummary[]>([])
  const [loading, setLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [reindexingAll, setReindexingAll] = useState(false)
  const [reindexingId, setReindexingId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const refresh = () => {
    setLoading(true)
    setError(null)
    listDocuments()
      .then(setDocs)
      .catch(e => setError(e?.response?.data?.detail ?? 'Failed to load documents'))
      .finally(() => setLoading(false))
  }

  useEffect(() => { refresh() }, [])

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploading(true)
    setError(null)
    try {
      await uploadDocument(file)
      await refresh()
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Upload failed')
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const handleDelete = async (id: string) => {
    if (!confirm(`Delete "${id}" from the knowledge base?`)) return
    setError(null)
    try {
      await deleteDocument(id)
      setDocs(prev => prev.filter(d => d.document_id !== id))
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Delete failed')
    }
  }

  const handleReindex = async (id: string) => {
    setError(null)
    setReindexingId(id)
    try {
      await reindexDocument(id)
      await refresh()
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Reindex failed')
    } finally {
      setReindexingId(null)
    }
  }

  const handleReindexAll = async () => {
    if (!docs.length) return
    if (!confirm(`Reindex all ${docs.length} document(s)? This re-embeds every file.`)) return
    setReindexingAll(true)
    setError(null)
    const errors: string[] = []
    for (const doc of docs) {
      setReindexingId(doc.document_id)
      try {
        await reindexDocument(doc.document_id)
      } catch (err: any) {
        errors.push(`${doc.source_filename}: ${err?.response?.data?.detail ?? 'failed'}`)
      }
    }
    setReindexingId(null)
    setReindexingAll(false)
    if (errors.length) setError(errors.join(' · '))
    await refresh()
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-200">
        <span className="font-semibold text-gray-700 text-sm">Knowledge Base</span>
        <div className="flex items-center gap-2">
          {docs.length > 0 && (
            <button
              onClick={handleReindexAll}
              disabled={reindexingAll || !!reindexingId}
              className="flex items-center gap-1 text-xs px-2 py-1 rounded-lg bg-blue-50 text-blue-600 hover:bg-blue-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              title="Reindex all documents"
            >
              <RefreshCw size={11} className={reindexingAll ? 'animate-spin' : ''} />
              {reindexingAll ? 'Reindexing…' : 'Reindex All'}
            </button>
          )}
          <button
            onClick={refresh}
            className="text-gray-400 hover:text-gray-600 transition-colors"
            title="Refresh list"
          >
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {/* Upload */}
      <div className="px-4 py-3 border-b border-gray-100">
        <label className={`flex items-center gap-2 justify-center w-full py-2 px-3 rounded-lg border-2 border-dashed cursor-pointer text-sm transition-colors ${
          uploading
            ? 'border-blue-300 text-blue-400'
            : 'border-gray-300 text-gray-500 hover:border-blue-400 hover:text-blue-500'
        }`}>
          <Upload size={14} />
          {uploading ? 'Uploading…' : 'Upload document'}
          <input
            ref={fileRef}
            type="file"
            accept=".txt,.md,.pdf,.docx"
            className="hidden"
            onChange={handleUpload}
            disabled={uploading}
          />
        </label>
        <p className="text-xs text-gray-400 mt-1 text-center">txt · md · pdf · docx</p>
      </div>

      {/* Error */}
      {error && (
        <div className="mx-4 mt-2 px-3 py-2 bg-red-50 text-red-600 text-xs rounded-lg">
          {error}
        </div>
      )}

      {/* Document list */}
      <div className="flex-1 overflow-y-auto px-4 py-2 space-y-2">
        {loading && (
          <p className="text-xs text-gray-400 text-center py-4">Loading…</p>
        )}
        {!loading && docs.length === 0 && (
          <p className="text-xs text-gray-400 text-center py-4">
            No documents yet.<br />Upload one to get started.
          </p>
        )}
        {docs.map(doc => (
          <div
            key={doc.document_id}
            className="flex items-start justify-between gap-2 p-2 rounded-lg bg-gray-50 hover:bg-gray-100 transition-colors"
          >
            <div className="min-w-0">
              <p className="text-sm font-medium text-gray-700 truncate" title={doc.source_filename}>
                {doc.source_filename}
              </p>
              <p className="text-xs text-gray-400">{doc.num_chunks} chunk{doc.num_chunks !== 1 ? 's' : ''}</p>
            </div>
            <div className="flex gap-1 shrink-0">
              <button
                onClick={() => handleReindex(doc.document_id)}
                disabled={!!reindexingId || reindexingAll}
                className="p-1 text-gray-400 hover:text-blue-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                title="Reindex"
              >
                <RefreshCw
                  size={13}
                  className={reindexingId === doc.document_id ? 'animate-spin' : ''}
                />
              </button>
              <button
                onClick={() => handleDelete(doc.document_id)}
                disabled={!!reindexingId || reindexingAll}
                className="p-1 text-gray-400 hover:text-red-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                title="Delete"
              >
                <Trash2 size={13} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

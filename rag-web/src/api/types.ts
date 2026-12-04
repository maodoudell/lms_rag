// ---------- Health ----------

export interface ComponentStatus {
  status: 'ok' | 'error'
  detail: string
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  ollama: ComponentStatus
  models: ComponentStatus
  vector_db: ComponentStatus
}

// ---------- Documents ----------

export interface DocumentSummary {
  document_id: string
  source_filename: string
  num_chunks: number
}

export interface IngestionResult {
  document_id: string
  source_filename: string
  num_chunks: number
  status: 'success' | 'skipped' | 'failed'
  message: string
}

export interface DeleteResult {
  document_id: string
  removed_chunks: number
}

// ---------- Chat ----------

export interface Source {
  document_name: string
  chunk_id: string
  content: string
  relevance_score: number
}

export interface AnswerResponse {
  answer: string
  sources: Source[]
  retrieved_chunks: number
  elapsed_ms: number | null
}

// ---------- Internal UI ----------

export type MessageRole = 'user' | 'assistant'

export interface ChatMessage {
  id: string
  role: MessageRole
  text: string
  sources?: Source[]
  retrieved_chunks?: number
  elapsed_ms?: number | null
  error?: boolean
}

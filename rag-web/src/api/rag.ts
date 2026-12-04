import client from './client'
import type {
  AnswerResponse,
  DeleteResult,
  DocumentSummary,
  HealthResponse,
  IngestionResult,
} from './types'

export const getHealth = () =>
  client.get<HealthResponse>('/health').then(r => r.data)

export const listDocuments = () =>
  client.get<DocumentSummary[]>('/documents').then(r => r.data)

export const uploadDocument = (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return client
    .post<IngestionResult>('/documents/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    .then(r => r.data)
}

export const deleteDocument = (id: string) =>
  client.delete<DeleteResult>(`/documents/${id}`).then(r => r.data)

export const reindexDocument = (id: string) =>
  client.post<IngestionResult>(`/documents/${id}/reindex`).then(r => r.data)

export const askQuestion = (question: string, top_k?: number) =>
  client
    .post<AnswerResponse>('/chat/ask', { question, top_k })
    .then(r => r.data)

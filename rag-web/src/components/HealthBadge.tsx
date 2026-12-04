import { useEffect, useState } from 'react'
import { getHealth } from '../api/rag'
import type { HealthResponse } from '../api/types'

export default function HealthBadge() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [loading, setLoading] = useState(true)

  const check = () => {
    setLoading(true)
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null))
      .finally(() => setLoading(false))
  }

  useEffect(() => { check() }, [])

  if (loading) {
    return (
      <span className="text-xs px-2 py-1 rounded-full bg-gray-200 text-gray-500 animate-pulse">
        checking…
      </span>
    )
  }

  if (!health) {
    return (
      <span
        className="text-xs px-2 py-1 rounded-full bg-red-100 text-red-700 cursor-pointer"
        title="Cannot reach backend"
        onClick={check}
      >
        ● backend unreachable
      </span>
    )
  }

  const ok = health.status === 'ok'
  return (
    <span
      className={`text-xs px-2 py-1 rounded-full cursor-pointer select-none ${
        ok
          ? 'bg-green-100 text-green-700'
          : 'bg-yellow-100 text-yellow-700'
      }`}
      title={[
        `Ollama: ${health.ollama.detail}`,
        `Models: ${health.models.detail}`,
        `Vector DB: ${health.vector_db.detail}`,
      ].join('\n')}
      onClick={check}
    >
      ● {ok ? 'backend ok' : 'backend degraded'}
    </span>
  )
}

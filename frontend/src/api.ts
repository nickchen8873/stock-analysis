// Vite proxy forwards /api → http://localhost:8000 in dev.
import type { PresetSummary, ScreenerRequest, ScreenerResult } from './types'

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`${res.status} ${res.statusText}: ${text}`)
  }
  return res.json() as Promise<T>
}

export function getPresets(): Promise<PresetSummary[]> {
  return http<PresetSummary[]>('/api/presets')
}

export function runScreener(req: ScreenerRequest): Promise<ScreenerResult> {
  return http<ScreenerResult>('/api/screener/run', {
    method: 'POST',
    body: JSON.stringify(req),
  })
}

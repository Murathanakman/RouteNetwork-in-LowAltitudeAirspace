import type { CompareRequest } from './graph'

export type InterpretationMode = 'new' | 'refine'

export interface InterpretationRequest {
  text: string
  mode: InterpretationMode
  current_scenario?: CompareRequest
}

export interface InterpretationResult {
  status: 'ready' | 'needs_clarification' | 'unsupported'
  mode: InterpretationMode
  scenario: CompareRequest | null
  evidence: Record<keyof CompareRequest, string | null>
  message: string | null
  prompt_version: string
  model: string
}

export async function fetchInterpretation(request: InterpretationRequest, signal: AbortSignal): Promise<InterpretationResult> {
  const response = await fetch('/api/interpret', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
  })
  if (!response.ok) {
    const fallback = 'You can still compare routes with the manual form.'
    if (response.status === 429) throw new Error(`The model is at its request limit. ${fallback}`)
    if (response.status === 504) throw new Error(`The model took too long to respond. ${fallback}`)
    throw new Error(`Model interpretation is unavailable. ${fallback}`)
  }
  return response.json()
}

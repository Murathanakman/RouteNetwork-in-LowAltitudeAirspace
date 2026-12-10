export type Position = [number, number]

export interface GraphLocation {
  alias: string
  kind: 'vertiport' | 'delivery_site'
  node_id: number
  layer: number
  longitude: number
  latitude: number
}

export interface GraphSummary {
  version: string
  point_count: number
  active_point_count: number
  edge_count: number
  layer_count: number
  layer_altitudes_m: number[]
  locations: GraphLocation[]
}

export interface CompareRequest {
  origin: string
  destination: string
  max_extra_distance_pct: number
}

export interface ComparedRoute {
  distance_m: number
  noise_score: number
  edge_ids: number[]
  vertices: { node_id: number; layer: number; cumulative_distance_cm: number }[]
  geometry: { type: 'LineString'; coordinates: Position[] }
}

export interface CompareResult extends CompareRequest {
  status: 'alternative_found' | 'no_improving_alternative' | 'no_route'
  graph_version: string
  max_distance_cm: number | null
  shortest_route: ComparedRoute | null
  alternative_route: ComparedRoute | null
}

export async function fetchGraph(signal?: AbortSignal): Promise<GraphSummary> {
  const response = await fetch('/api/graph', { signal })
  if (!response.ok) {
    throw new Error(`Graph API returned HTTP ${response.status}`)
  }
  return response.json()
}

export async function fetchComparison(request: CompareRequest, signal?: AbortSignal): Promise<CompareResult> {
  const response = await fetch('/api/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
  })
  if (!response.ok) {
    throw new Error(`Compare API returned HTTP ${response.status}`)
  }
  return response.json()
}

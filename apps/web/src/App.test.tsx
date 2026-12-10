import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, expect, test, vi } from 'vitest'
import App, { RouteCard } from './App'
import { fetchComparison, fetchGraph, type GraphSummary } from './graph'

const graph = {
  version: 'fixture-v1',
  point_count: 114,
  active_point_count: 112,
  edge_count: 2018,
  layer_count: 5,
  layer_altitudes_m: [60.96, 67.056, 73.152, 79.248, 85.344],
  locations: [{ alias: 'V7', kind: 'vertiport', node_id: 6, layer: 0, longitude: 103.8, latitude: 1.4 }],
} satisfies GraphSummary

afterEach(() => vi.unstubAllGlobals())

test('shows a loading message before the graph response', () => {
  expect(renderToStaticMarkup(<App />)).toContain('Loading the graph from the API')
})

test('renders a route with its distance and modeled noise score', () => {
  const html = renderToStaticMarkup(<RouteCard variant="shortest" route={{
    distance_m: 7680.65,
    noise_score: 2.187,
    edge_ids: [],
    vertices: [],
    geometry: { type: 'LineString', coordinates: [] },
  }} />)
  expect(html).toContain('Shortest route')
  expect(html).toContain('7.68 km')
  expect(html).toContain('2.187')
})

test('requests the graph from the same-origin API', async () => {
  const request = vi.fn().mockResolvedValue(Response.json(graph))
  vi.stubGlobal('fetch', request)
  const signal = new AbortController().signal

  await expect(fetchGraph(signal)).resolves.toEqual(graph)
  expect(request).toHaveBeenCalledWith('/api/graph', { signal })
})

test('reports a failed graph response', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 503 })))
  await expect(fetchGraph()).rejects.toThrow('HTTP 503')
})

test('reports a failed comparison response', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 500 })))
  await expect(fetchComparison({ origin: 'V7', destination: 'D3', max_extra_distance_pct: 10 })).rejects.toThrow('HTTP 500')
})

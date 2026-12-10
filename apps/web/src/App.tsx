import { lazy, Suspense, useEffect, useState, type FormEvent } from 'react'
import { fetchComparison, fetchGraph, type ComparedRoute, type CompareRequest, type CompareResult, type GraphSummary } from './graph'
import AltitudeProfile, { type ProfileFocus } from './AltitudeProfile'
import InterpretationPanel from './InterpretationPanel'

const RouteMap = lazy(() => import('./RouteMap'))

type GraphState =
  | { status: 'loading' }
  | { status: 'loaded'; graph: GraphSummary }
  | { status: 'error' }

type ComparisonState =
  | { status: 'loading'; previous: CompareResult | null }
  | { status: 'loaded'; result: CompareResult }
  | { status: 'error' }

const distanceFormat = new Intl.NumberFormat('en-SG', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const noiseFormat = new Intl.NumberFormat('en-SG', { minimumFractionDigits: 3, maximumFractionDigits: 3 })
const percentFormat = new Intl.NumberFormat('en-SG', { maximumFractionDigits: 1 })

function kilometers(meters: number) {
  return `${distanceFormat.format(meters / 1000)} km`
}

function layerProfile(route: ComparedRoute) {
  const levels = route.vertices.map(({ layer }) => layer + 1)
  if (!levels.length) return null
  const profile = [levels[0], Math.max(...levels), levels[levels.length - 1]]
    .filter((layer, index, all) => index === 0 || layer !== all[index - 1])
  return profile.map((layer) => `L${layer}`).join(' → ')
}

export function RouteCard({ route, variant }: { route: ComparedRoute; variant: 'shortest' | 'alternative' }) {
  const profile = layerProfile(route)
  return (
    <article className={`route-card ${variant}`} data-testid="route-result">
      <h3><span className={`route-swatch ${variant}`} aria-hidden="true" />{variant === 'shortest' ? 'Shortest route' : 'Lower-noise route'}</h3>
      <dl>
        <div>
          <dt>Distance</dt>
          <dd title={`${route.distance_m} m`}>{kilometers(route.distance_m)}</dd>
        </div>
        <div>
          <dt>Noise score</dt>
          <dd>{noiseFormat.format(route.noise_score)}</dd>
        </div>
      </dl>
      {profile && <p className="route-profile" title="Departure, peak, and arrival layers"><span>Layer profile</span><strong>{profile}</strong></p>}
    </article>
  )
}

function RouteResults({ state, limit }: { state: ComparisonState; limit: number }) {
  const result = state.status === 'loaded' ? state.result : null
  const shortest = result?.shortest_route
  const alternative = result?.alternative_route

  return (
    <section className="results-panel" aria-labelledby="results-heading" aria-live="polite" aria-busy={state.status === 'loading'}>
      <div className="section-heading results-heading">
        <h2 id="results-heading">Route comparison</h2>
        {result?.max_distance_cm != null && (
          <span className="result-budget">Limit <strong>{kilometers(result.max_distance_cm / 100)}</strong></span>
        )}
      </div>

      {state.status === 'loading' && <p className="inline-status" role="status">Calculating routes…</p>}
      {state.status === 'error' && <p className="inline-status error" role="alert">Routes could not be calculated. Try the comparison again.</p>}
      {result?.status === 'no_route' && <p className="inline-status" role="status">No route connects these locations in this snapshot.</p>}
      {shortest && (
        <div className="route-cards">
          <RouteCard route={shortest} variant="shortest" />
          {alternative && <RouteCard route={alternative} variant="alternative" />}
        </div>
      )}
      {shortest && alternative && (
        <p className="route-delta">
          <strong>{percentFormat.format(100 * (1 - alternative.noise_score / shortest.noise_score))}% lower noise score</strong>
          {' for '}{percentFormat.format(100 * (alternative.distance_m / shortest.distance_m - 1))}% more distance.
        </p>
      )}
      {result?.status === 'no_improving_alternative' && (
        <p className="inline-status" role="status">No lower-noise route fits the {limit}% limit. The shortest route is shown.</p>
      )}
      {shortest && <p className="model-note">Noise is a normalized model score.</p>}
    </section>
  )
}

function RouteWorkspace({ graph }: { graph: GraphSummary }) {
  const departures = graph.locations.filter((location) => location.kind === 'vertiport')
  const destinations = graph.locations.filter((location) => location.kind === 'delivery_site')
  const [request, setRequest] = useState<CompareRequest>(() => ({
    origin: departures.find(({ alias }) => alias === 'V7')?.alias ?? departures[0]?.alias ?? '',
    destination: destinations.find(({ alias }) => alias === 'D3')?.alias ?? destinations[0]?.alias ?? '',
    max_extra_distance_pct: 10,
  }))
  const [origin, setOrigin] = useState(request.origin)
  const [destination, setDestination] = useState(request.destination)
  const [limit, setLimit] = useState(String(request.max_extra_distance_pct))
  const [state, setState] = useState<ComparisonState>({ status: 'loading', previous: null })
  const [profileFocus, setProfileFocus] = useState<ProfileFocus | null>(null)

  useEffect(() => {
    if (!request.origin || !request.destination) return
    const controller = new AbortController()
    void fetchComparison(request, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setState({ status: 'loaded', result })
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ status: 'error' })
      })
    return () => controller.abort()
  }, [request])

  if (!departures.length || !destinations.length) {
    return <p className="inline-status error" role="alert">This graph needs a departure and destination before a comparison can run.</p>
  }

  function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const maxExtraDistance = Number(limit)
    if (!limit || !Number.isFinite(maxExtraDistance) || maxExtraDistance < 0) return
    runComparison({ origin, destination, max_extra_distance_pct: maxExtraDistance })
  }

  const comparison = state.status === 'loaded' ? state.result : state.status === 'loading' ? state.previous : null
  const currentScenario = state.status === 'loaded' && comparison ? {
    origin: comparison.origin,
    destination: comparison.destination,
    max_extra_distance_pct: comparison.max_extra_distance_pct,
  } : null

  function runComparison(scenario: CompareRequest) {
    const sameLocationPair = comparison?.origin === scenario.origin && comparison.destination === scenario.destination
    setOrigin(scenario.origin)
    setDestination(scenario.destination)
    setLimit(String(scenario.max_extra_distance_pct))
    setProfileFocus(null)
    setState({ status: 'loading', previous: sameLocationPair ? comparison : null })
    setRequest(scenario)
  }

  return (
    <div className="workspace">
      <aside className="sidebar" aria-label="Route scenario and results">
        <InterpretationPanel currentScenario={currentScenario} departures={departures} destinations={destinations} comparing={state.status === 'loading'} onApply={runComparison} />
        <RouteResults state={state} limit={request.max_extra_distance_pct} />
        <form className="scenario-panel" onSubmit={compare} aria-labelledby="scenario-heading">
          <div className="section-heading"><h2 id="scenario-heading">Manual scenario</h2></div>
          <div className="endpoint-fields">
            <label className="field">
              <span>Departure</span>
              <select value={origin} onChange={(event) => setOrigin(event.currentTarget.value)} required>
                {departures.map(({ alias }) => <option key={alias} value={alias}>{alias}</option>)}
              </select>
            </label>
            <label className="field">
              <span>Destination</span>
              <select value={destination} onChange={(event) => setDestination(event.currentTarget.value)} required>
                {destinations.map(({ alias }) => <option key={alias} value={alias}>{alias}</option>)}
              </select>
            </label>
          </div>
          <div className="field limit-field">
            <label htmlFor="manual-distance-limit">Max. extra distance</label>
            <span className="percentage-input">
              <input id="manual-distance-limit" type="number" min="0" step="any" value={limit} onChange={(event) => setLimit(event.currentTarget.value)} aria-describedby="limit-description" required />
              <span aria-hidden="true">%</span>
            </span>
          </div>
          <p id="limit-description" className="field-description">Relative to the shortest route.</p>
          <button className="secondary-button" type="submit" disabled={state.status === 'loading'}>
            Compare routes <span className="button-arrow" aria-hidden="true">→</span>
          </button>
        </form>
      </aside>

      <div className="map-column">
        <section className="map-panel" aria-labelledby="map-heading" aria-busy={state.status === 'loading'}>
          <div className="section-heading map-heading">
            <div className="map-heading-title">
              <h2 id="map-heading">Route map</h2>
              <span className="map-pair">{request.origin} <span aria-hidden="true">→</span> {request.destination}</span>
            </div>
            <span className="map-allowance"><strong data-testid="active-allowance">+{percentFormat.format(comparison?.max_extra_distance_pct ?? request.max_extra_distance_pct)}%</strong> distance allowance</span>
          </div>
          <div className="map-stage">
            <Suspense fallback={<p className="map-loading" role="status">Loading map…</p>}>
              <RouteMap comparison={comparison} graph={graph} profileFocus={profileFocus} />
            </Suspense>
            {comparison?.shortest_route && (
              <ul className="map-legend" aria-label="Route legend">
                <li><span className="route-swatch shortest" aria-hidden="true" /> Shortest route</li>
                {comparison.alternative_route && <li><span className="route-swatch alternative" aria-hidden="true" /> Lower-noise route</li>}
              </ul>
            )}
          </div>
          <footer className="map-footer">
            <span>{graph.version.startsWith('singapore-synthetic-') ? 'Synthetic route network' : 'Thesis route network'}</span>
            <span className="snapshot-version">{comparison?.graph_version ?? graph.version}</span>
          </footer>
        </section>
        <AltitudeProfile comparison={comparison} altitudes={graph.layer_altitudes_m} layerCount={graph.layer_count} onHover={setProfileFocus} />
      </div>
    </div>
  )
}

export default function App() {
  const [state, setState] = useState<GraphState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void fetchGraph(controller.signal)
      .then((graph) => {
        if (!controller.signal.aborted) setState({ status: 'loaded', graph })
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ status: 'error' })
      })
    return () => controller.abort()
  }, [attempt])

  function retry() {
    setState({ status: 'loading' })
    setAttempt((value) => value + 1)
  }

  return (
    <>
      <header className="app-bar">
        <div className="app-bar-inner">
          <span className="app-brand"><span className="brand-mark" aria-hidden="true" />Airspace Scenario Lab</span>
          <span className="app-context">Airspace research simulation</span>
        </div>
      </header>
      <main className="shell">
        <div className="page-heading">
          <div>
            <h1>Compare flight routes</h1>
            <p>Singapore’s low-altitude airspace</p>
          </div>
          {state.status === 'loaded' && (
            <dl className="network-stats" aria-label="Network overview">
              <div><dt>Altitude layers</dt><dd>{state.graph.layer_count}</dd></div>
              <div><dt>Active locations</dt><dd>{state.graph.active_point_count}</dd></div>
            </dl>
          )}
        </div>
        {state.status === 'loading' && <p className="inline-status" role="status">Loading the graph from the API…</p>}
        {state.status === 'loaded' && <RouteWorkspace graph={state.graph} />}
        {state.status === 'error' && (
          <div className="graph-error">
            <p className="inline-status error" role="alert">The graph could not be loaded. Check that the API is running.</p>
            <button className="primary-button" type="button" onClick={retry}>Try again</button>
          </div>
        )}
      </main>
    </>
  )
}

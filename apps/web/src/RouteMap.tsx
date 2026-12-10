import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { MapLibreOverlay } from '@deck.gl/maplibre'
import { AttributionControl, LngLatBounds, Map, NavigationControl, ScaleControl, setWorkerUrl } from 'maplibre-gl'
import type { FillExtrusionLayerSpecification, StyleSpecification } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import './RouteMap.css'
import type { CompareResult, GraphSummary } from './graph'
import {
  displayedHeights, getRoutePaths, layerColor, routeExtent, sceneLayers,
  type AirspaceNetwork, type LayerSelection, type ProfileFocus,
} from './routeScene'

setWorkerUrl(workerUrl)

const streetStyleUrl = 'https://tiles.openfreemap.org/styles/positron'
const buildingLayerId = 'airspace-3d-buildings'
const heightScales = [1, 25, 50, 75, 100, 125, 150]
const defaultScaleIndices = { terrain: 3, layers: 5 }
const noAltitudes: number[] = []

const fallbackStyle: StyleSpecification = {
  version: 8,
  sources: { singapore: { type: 'geojson', data: '/api/map/outline' } },
  layers: [
    { id: 'water', type: 'background', paint: { 'background-color': '#b4cad2' } },
    { id: 'land', type: 'fill', source: 'singapore', paint: { 'fill-color': '#e9ece2' } },
    { id: 'shoreline', type: 'line', source: 'singapore', paint: { 'line-color': '#8aa5ad', 'line-width': 1.15 } },
  ],
}

interface RouteMapProps {
  comparison: CompareResult | null
  graph: GraphSummary
  profileFocus?: ProfileFocus | null
}

type MapMode = 'terrain' | 'layers'

function withBuildings(style: StyleSpecification): StyleSpecification {
  if (style.sources.openmaptiles?.type !== 'vector') return style
  const buildings: FillExtrusionLayerSpecification = {
    id: buildingLayerId,
    type: 'fill-extrusion',
    source: 'openmaptiles',
    'source-layer': 'building',
    minzoom: 14,
    filter: ['all', ['has', 'render_height'], ['!=', ['get', 'hide_3d'], true]],
    paint: {
      'fill-extrusion-color': '#c2ccd0',
      'fill-extrusion-height': ['get', 'render_height'],
      'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
      'fill-extrusion-opacity': .76,
    },
  }
  const labelIndex = style.layers.findIndex(({ type }) => type === 'symbol')
  if (labelIndex === -1) return { ...style, layers: [...style.layers, buildings] }
  return { ...style, layers: [...style.layers.slice(0, labelIndex), buildings, ...style.layers.slice(labelIndex)] }
}

function tuneMap(map: Map, mode: MapMode, perspective: boolean) {
  const dark = mode === 'layers'
  const paint = (id: string, property: Parameters<Map['setPaintProperty']>[1], light: string, night: string) => {
    if (map.getLayer(id)) map.setPaintProperty(id, property, dark ? night : light)
  }
  paint('background', 'background-color', '#ebece4', '#243b46')
  if (map.getSource('singapore')) {
    paint('water', 'background-color', '#abc5d0', '#112630')
    paint('land', 'fill-color', '#e9ece2', '#263d48')
    paint('shoreline', 'line-color', '#8aa5ad', '#466068')
  } else {
    paint('water', 'fill-color', '#adc7d0', '#152e39')
    paint('park', 'fill-color', '#dbe6d5', '#213d41')
    paint('landcover_wood', 'fill-color', '#cfdfcd', '#214044')
    paint('landuse_residential', 'fill-color', '#e3e7de', '#314652')
    paint('building', 'fill-color', '#d0dad7', '#334b56')
    paint('building', 'fill-outline-color', '#bfcac7', '#3d5560')
    paint('waterway', 'line-color', '#9bb8c4', '#315662')

    for (const { id, type } of map.getStyle()?.layers ?? []) {
      if (type === 'line' && /^(highway|aeroway|railway|tunnel)_/.test(id)) {
        const casing = id.includes('casing')
        paint(id, 'line-color', casing ? '#cbd6d3' : '#f8f9f3', casing ? '#39535c' : '#536b73')
      }
      if (type === 'symbol' && (/^(label|water)_/.test(id) || id === 'airport')) {
        paint(id, 'text-color', '#385160', '#b8cbd2')
        paint(id, 'text-halo-color', '#edf3ee', '#263c45')
      }
    }
  }
  if (map.getLayer(buildingLayerId)) {
    map.setLayoutProperty(buildingLayerId, 'visibility', perspective && !dark ? 'visible' : 'none')
  }
}

function fitView(map: Map, extent: ReturnType<typeof routeExtent>, perspective: boolean, mode: MapMode) {
  const { west, south, east, north } = extent
  if (!Number.isFinite(west)) return
  const bounds = new LngLatBounds([west, south], [east, north])
  const { clientHeight: height, clientWidth: width } = map.getCanvas()
  const leftPadding = Math.min(115, width * .14)
  const rightPadding = Math.min(145, width * .18)
  const expandedLayers = mode === 'layers' && perspective

  map.fitBounds(bounds, {
    padding: expandedLayers ? {
      top: Math.floor(height * .43), bottom: Math.floor(height * .09),
      left: Math.floor(width * .12), right: Math.floor(width * .22),
    } : {
      top: Math.min(117, height * .2), bottom: Math.min(92, height * .15),
      left: leftPadding, right: rightPadding,
    },
    maxZoom: expandedLayers ? 12.15 : 13.2,
    pitch: perspective ? 57 : 0,
    bearing: perspective ? -27 : 0,
    duration: 0,
  })
}

export default function RouteMap({ comparison, graph, profileFocus = null }: RouteMapProps) {
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<Map | null>(null)
  const overlayRef = useRef<MapLibreOverlay | null>(null)
  const routeCount = useRef(0)
  const lastFit = useRef('')
  const appearance = useRef({ mode: 'terrain' as MapMode, perspective: true })
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const [renderedRoutes, setRenderedRoutes] = useState(0)
  const [basemap, setBasemap] = useState<'outline' | 'openfreemap'>('outline')
  const [perspective, setPerspective] = useState(true)
  const [mode, setMode] = useState<MapMode>('terrain')
  const [selection, setSelection] = useState<LayerSelection>('all')
  const [scaleIndices, setScaleIndices] = useState(defaultScaleIndices)
  const [network, setNetwork] = useState<AirspaceNetwork | null>(null)
  const [networkFailed, setNetworkFailed] = useState(false)
  const [resetCount, setResetCount] = useState(0)
  const scale = heightScales[scaleIndices[mode]]
  const altitudes = graph.layer_altitudes_m?.length === graph.layer_count ? graph.layer_altitudes_m : noAltitudes
  const heights = useMemo(() =>
    perspective ? displayedHeights(altitudes, graph.layer_count, scale) : noAltitudes,
  [altitudes, graph.layer_count, perspective, scale])
  const extent = useMemo(() => routeExtent(comparison, graph), [comparison, graph])
  const paths = useMemo(() => getRoutePaths(comparison, heights), [comparison, heights])
  const activeFocus = profileFocus && (profileFocus.route === 'shortest' ? comparison?.shortest_route : comparison?.alternative_route)
    ? profileFocus : null

  useEffect(() => {
    if (!container.current) return

    let map: Map
    try {
      map = new Map({
        container: container.current,
        style: fallbackStyle,
        center: [103.825, 1.355],
        zoom: 10.55,
        pitch: 57,
        bearing: -27,
        maxZoom: 17,
        maxPitch: 75,
        attributionControl: false,
        renderWorldCopies: false,
      })
    } catch {
      setFailed(true)
      return
    }

    mapRef.current = map
    const applyAppearance = () => tuneMap(map, appearance.current.mode, appearance.current.perspective)
    map.on('style.load', applyAppearance)
    map.getCanvas().setAttribute('aria-label', 'Interactive airspace map of Singapore')
    map.addControl(new NavigationControl({ visualizePitch: true }), 'bottom-right')
    map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-right')
    map.addControl(new AttributionControl({ compact: false }), 'bottom-right')

    const controller = new AbortController()
    let usingStreetStyle = false
    let streetTilesReady = false
    let fallbackTimer: ReturnType<typeof setTimeout> | undefined
    const fallBack = () => {
      if (!usingStreetStyle || streetTilesReady || controller.signal.aborted) return
      usingStreetStyle = false
      map.setStyle(fallbackStyle, { diff: false })
      setBasemap('outline')
    }

    map.once('load', () => {
      try {
        const overlay = new MapLibreOverlay({
          interleaved: false,
          onAfterRender: () => {
            if (!controller.signal.aborted) setRenderedRoutes(routeCount.current)
          },
          layers: [],
        })
        overlayRef.current = overlay
        map.addControl(overlay)
        setReady(true)
      } catch {
        setFailed(true)
        return
      }

      // The bundled outline renders while requesting the live street basemap.
      void fetch(streetStyleUrl, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(6500)]) })
        .then(async (response) => {
          if (!response.ok) throw new Error('Street map stylesheet unavailable')
          const style = await response.json() as StyleSpecification
          if (controller.signal.aborted) return
          usingStreetStyle = true
          map.setStyle(withBuildings(style), { diff: false })
          fallbackTimer = setTimeout(fallBack, 15000)
        })
        .catch(fallBack)
    })

    map.on('sourcedata', (event) => {
      // A slow glyph or one missed tile should not replace a working street map.
      if (!usingStreetStyle || streetTilesReady || event.sourceId !== 'openmaptiles' || !event.tile?.hasData()) return
      streetTilesReady = true
      clearTimeout(fallbackTimer)
      setBasemap('openfreemap')
    })

    const resize = new ResizeObserver(() => map.resize())
    resize.observe(container.current)
    return () => {
      controller.abort()
      clearTimeout(fallbackTimer)
      resize.disconnect()
      map.remove()
      overlayRef.current = null
      mapRef.current = null
      lastFit.current = ''
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setNetwork(null)
    setNetworkFailed(false)
    void fetch('/api/graph/network', { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error('Network layers unavailable')
        const data = await response.json() as AirspaceNetwork
        if (data.version !== graph.version || data.layer_count !== graph.layer_count) throw new Error('Network snapshot mismatch')
        if (!controller.signal.aborted) setNetwork(data)
      })
      .catch(() => {
        if (!controller.signal.aborted) setNetworkFailed(true)
      })
    return () => controller.abort()
  }, [graph.version, graph.layer_count])

  useEffect(() => {
    appearance.current = { mode, perspective }
    const map = mapRef.current
    if (map && ready) tuneMap(map, mode, perspective)
  }, [mode, perspective, ready])

  useEffect(() => {
    if (!ready || !overlayRef.current) return
    routeCount.current = paths.length
    overlayRef.current.setProps({ layers: sceneLayers({
      comparison, paths, network, selection, perspective, overview: mode === 'layers',
      heights, altitudes, extent, profileFocus: activeFocus,
    }) })
  }, [activeFocus, altitudes, comparison, extent, heights, mode, network, paths, perspective, ready, selection])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready) return
    const fitKey = [graph.version, comparison?.origin, comparison?.destination, perspective, mode, resetCount].join(':')
    if (lastFit.current === fitKey) return
    fitView(map, extent, perspective, mode)
    lastFit.current = fitKey
  }, [comparison, extent, graph.version, mode, perspective, ready, resetCount])

  function viewTerrain() {
    setMode('terrain')
    setSelection('all')
  }

  function viewLayers() {
    if (mode === 'terrain') setPerspective(true)
    setMode('layers')
  }

  function resetView() {
    viewTerrain()
    setPerspective(true)
    setScaleIndices(defaultScaleIndices)
    setResetCount((count) => count + 1)
  }

  return (
    <div className="route-map" data-testid="route-map" data-rendered-routes={renderedRoutes} data-mode={mode}
      data-basemap={basemap} data-view={perspective ? '3d' : '2d'} data-network-layers={network?.layer_count ?? 0}
      data-guide-planes={mode === 'layers' && perspective ? graph.layer_count : 0}
      data-height-scale={perspective ? scale : 0} data-active-layer={selection === 'all' ? 'all' : selection + 1}
      data-profile-highlight={activeFocus ? `${activeFocus.route}:${activeFocus.vertexIndex}` : undefined}>
      <div className="route-map-canvas" ref={container} />
      {ready && !failed && (
        <>
          <div className="route-map-tools">
            <div className="route-map-segment" role="group" aria-label="Map view">
              <button type="button" aria-label="Route view" aria-pressed={mode === 'terrain'} onClick={viewTerrain}>Terrain</button>
              <button type="button" aria-label="Airspace overview" aria-pressed={mode === 'layers'} onClick={viewLayers}>Layers</button>
            </div>
            <div className="route-map-segment" role="group" aria-label="Map perspective">
              <button type="button" aria-label="3D perspective" aria-pressed={perspective} onClick={() => setPerspective(true)}>3D</button>
              <button type="button" aria-label="2D map" aria-pressed={!perspective} onClick={() => setPerspective(false)}>2D</button>
            </div>
            <button className="route-map-reset" type="button" aria-label="Reset map view" title="Reset map view" onClick={resetView}>
              <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                <path d="M3.5 11a8.5 8.5 0 1 1 2.7 6.3M3.5 11V5.5M3.5 11H9" />
              </svg>
            </button>
          </div>
          {mode === 'layers' && (
            <div className="route-map-layer-panel" role="group" aria-label="Airspace layers">
              <div className="route-map-layer-header">
                <strong>Flight layers</strong>
                <button type="button" aria-label="All layers" aria-pressed={selection === 'all'} onClick={() => setSelection('all')}>All</button>
              </div>
              <div className="route-map-layers">
                {Array.from({ length: graph.layer_count }, (_, index) => graph.layer_count - index - 1).map((layer) => (
                  <button key={layer} type="button" aria-label={`Layer ${layer + 1}`}
                    style={{ '--level': `rgb(${layerColor(layer).slice(0, 3).join(',')})` } as CSSProperties}
                    aria-pressed={selection === layer} onClick={() => setSelection(layer)}>
                    <span><i aria-hidden="true" /> L{layer + 1}</span>
                    {altitudes.length > 0 && <span>{altitudes[layer].toFixed(2)} m</span>}
                  </button>
                ))}
              </div>
              {networkFailed && <span className="route-map-layer-note">Network edges unavailable</span>}
            </div>
          )}
          {perspective && (
            <label className="route-map-height">
              <span>Layer spacing <strong>{scale}×</strong></span>
              <input type="range" aria-label="Layer spacing"
                aria-valuetext={scale === 1 && altitudes.length ? 'True vertical scale' : `${scale} times`}
                min={0} max={heightScales.length - 1} step={1} value={scaleIndices[mode]}
                onChange={(event) => {
                  const index = Number(event.currentTarget.value)
                  setScaleIndices((indices) => ({ ...indices, [mode]: index }))
                }} />
            </label>
          )}
        </>
      )}
      {failed && <p className="route-map-error" role="status">The map is unavailable. Route details are available in the comparison panel.</p>}
    </div>
  )
}

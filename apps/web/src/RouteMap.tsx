import { useEffect, useRef, useState } from 'react'
import { LngLatBounds, Map, Marker, NavigationControl, ScaleControl, setWorkerUrl } from 'maplibre-gl'
import type { GeoJSONSource, StyleSpecification } from 'maplibre-gl'
import type { Feature, FeatureCollection, LineString } from 'geojson'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import './RouteMap.css'
import type { CompareResult } from './graph'

setWorkerUrl(workerUrl)

type RouteRole = 'shortest' | 'quieter'
type RouteFeature = Feature<LineString, { role: RouteRole }>

const routeSource = 'comparison-routes'
const routeLayers = ['shortest-route', 'quieter-route']
const mapStyle: StyleSpecification = {
  version: 8,
  sources: {
    singapore: { type: 'geojson', data: '/api/map/outline' },
    [routeSource]: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
  },
  layers: [
    { id: 'water', type: 'background', paint: { 'background-color': '#e4eeee' } },
    { id: 'land', type: 'fill', source: 'singapore', paint: { 'fill-color': '#f4f6ef' } },
    { id: 'shoreline', type: 'line', source: 'singapore', paint: { 'line-color': '#b5cbc5', 'line-width': 1.1 } },
    {
      id: 'route-outline', type: 'line', source: routeSource,
      layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': '#fff', 'line-width': 8 },
    },
    {
      id: 'shortest-route', type: 'line', source: routeSource,
      filter: ['==', ['get', 'role'], 'shortest'],
      layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': '#254eb3', 'line-width': 4.5 },
    },
    {
      id: 'quieter-route', type: 'line', source: routeSource,
      filter: ['==', ['get', 'role'], 'quieter'],
      layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': '#008875', 'line-width': 4.5, 'line-dasharray': [2, 2] },
    },
  ],
}

function routeFeatures(comparison: CompareResult | null): FeatureCollection<LineString, { role: RouteRole }> {
  const features: RouteFeature[] = []
  if (comparison?.shortest_route) {
    features.push({ type: 'Feature', geometry: comparison.shortest_route.geometry, properties: { role: 'shortest' } })
  }
  if (comparison?.alternative_route) {
    features.push({ type: 'Feature', geometry: comparison.alternative_route.geometry, properties: { role: 'quieter' } })
  }
  return { type: 'FeatureCollection', features }
}

function endpointMarker(map: Map, position: [number, number], alias: string, kind: 'origin' | 'destination') {
  const marker = document.createElement('span')
  marker.className = `route-endpoint route-endpoint--${kind}`
  marker.textContent = alias
  marker.setAttribute('aria-hidden', 'true')
  return new Marker({ element: marker, anchor: 'bottom', offset: [0, -6] }).setLngLat(position).addTo(map)
}

export default function RouteMap({ comparison }: { comparison: CompareResult | null }) {
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<Map | null>(null)
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const [renderedRoutes, setRenderedRoutes] = useState(0)

  useEffect(() => {
    if (!container.current) return

    let map: Map
    try {
      map = new Map({
        container: container.current,
        style: mapStyle,
        center: [103.825, 1.355],
        zoom: 10.2,
        maxZoom: 17,
        renderWorldCopies: false,
        dragRotate: false,
        pitchWithRotate: false,
      })
    } catch {
      setFailed(true)
      return
    }

    mapRef.current = map
    map.getCanvas().setAttribute('aria-label', 'Interactive map of routes in Singapore')
    map.addControl(new NavigationControl({ showCompass: false }), 'bottom-right')
    map.addControl(new ScaleControl({ unit: 'metric' }), 'bottom-left')
    map.once('load', () => setReady(true))
    map.on('idle', () => {
      // A route may span several tiles, so count rendered roles rather than features.
      const drawn = map.queryRenderedFeatures({ layers: routeLayers })
      setRenderedRoutes(new Set(drawn.map((feature) => feature.properties.role)).size)
    })
    const resize = new ResizeObserver(() => map.resize())
    resize.observe(container.current)
    return () => {
      resize.disconnect()
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready) return

    const data = routeFeatures(comparison)
    map.getSource<GeoJSONSource>(routeSource)?.setData(data)
    const shortest = comparison?.shortest_route?.geometry.coordinates
    if (!comparison || !shortest?.length) return

    const bounds = new LngLatBounds()
    for (const feature of data.features) {
      for (const [longitude, latitude] of feature.geometry.coordinates) {
        bounds.extend([longitude, latitude])
      }
    }
    map.fitBounds(bounds, { padding: 52, maxZoom: 13, duration: 0 })
    const origin = endpointMarker(map, shortest[0], comparison.origin, 'origin')
    const destination = endpointMarker(map, shortest[shortest.length - 1], comparison.destination, 'destination')
    return () => {
      origin.remove()
      destination.remove()
    }
  }, [comparison, ready])

  return (
    <div className="route-map" data-testid="route-map" data-rendered-routes={renderedRoutes}>
      <div className="route-map-canvas" ref={container} />
      {failed && <p className="route-map-error" role="status">The map is unavailable. Route details are available in the comparison panel.</p>}
    </div>
  )
}

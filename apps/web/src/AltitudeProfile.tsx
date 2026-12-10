import { useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import type { ComparedRoute, CompareResult } from './graph'
import './AltitudeProfile.css'

type ProfileRoute = 'shortest' | 'quieter'

export type ProfileFocus = { route: ProfileRoute; vertexIndex: number }

interface ProfileProps {
  comparison: CompareResult | null
  altitudes: readonly number[] | null | undefined
  layerCount: number
  onHover?: (focus: ProfileFocus | null) => void
}

interface ProfilePoint {
  layer: number
  kilometers: number
}

interface ProfileSeries {
  route: ProfileRoute
  label: string
  points: ProfilePoint[]
}

const Distance = new Intl.NumberFormat('en-SG', { maximumFractionDigits: 2 })
const Altitude = new Intl.NumberFormat('en-SG', { maximumFractionDigits: 2 })

function profileSeries(route: ComparedRoute | null, variant: ProfileRoute, label: string): ProfileSeries | null {
  if (!route?.vertices.length) return null
  const points: ProfilePoint[] = []
  for (const { layer, cumulative_distance_cm } of route.vertices) {
    if (typeof cumulative_distance_cm !== 'number' || !Number.isFinite(cumulative_distance_cm)) return null
    points.push({ layer, kilometers: cumulative_distance_cm / 100_000 })
  }
  return { route: variant, label, points }
}

function distanceStep(maximum: number, plotWidth: number) {
  const target = maximum / Math.max(2, Math.floor(plotWidth / 95))
  const scale = 10 ** Math.floor(Math.log10(target))
  return ([1, 2, 2.5, 5, 10].find((step) => step * scale >= target) ?? 10) * scale
}

function ProfileChart({ series, altitudes, layerCount, onHover, isThesisGraph }: Omit<ProfileProps, 'comparison'> & { series: ProfileSeries[]; isThesisGraph: boolean }) {
  const titleId = useId()
  const instructionId = useId()
  const plotContainer = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(720)
  const [selected, setSelected] = useState<ProfileRoute>('shortest')
  const [vertexIndex, setVertexIndex] = useState<number | null>(null)

  useLayoutEffect(() => {
    const element = plotContainer.current
    if (!element) return
    const measure = () => setWidth(Math.max(220, element.clientWidth))
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const hasAltitudes = altitudes?.length === layerCount
  const levels = Array.from({ length: layerCount }, (_, layer) => hasAltitudes ? altitudes[layer] : layer + 1)
  const minLevel = Math.min(...levels)
  const verticalRange = Math.max(1, Math.max(...levels) - minLevel)
  const maxDistance = Math.max(0.01, ...series.map(({ points }) => points[points.length - 1].kilometers))
  const left = hasAltitudes ? 77 : 38
  const right = width - 14
  const top = 23
  const bottom = 105
  const plotWidth = right - left
  const x = (kilometers: number) => left + kilometers / maxDistance * plotWidth
  const y = (layer: number) => bottom - (levels[layer] - minLevel) / verticalRange * (bottom - top)
  const step = distanceStep(maxDistance, plotWidth)
  const distanceTicks = Array.from({ length: Math.floor(maxDistance / step) + 1 }, (_, index) => index * step)

  const inspected = series.find(({ route }) => route === selected) ?? series[0]
  const activePoint = vertexIndex == null ? null : inspected.points[vertexIndex]

  function changePoint(index: number | null, route = inspected.route) {
    if (index === vertexIndex && route === inspected.route) return
    setVertexIndex(index)
    onHover?.(index == null ? null : { route, vertexIndex: index })
  }

  function inspectAt(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect()
    const cursorX = (event.clientX - box.left) / box.width * width
    const distance = (cursorX - left) / plotWidth * maxDistance
    const pointIndex = inspected.points.reduce((nearest, point, index, points) =>
      Math.abs(point.kilometers - distance) < Math.abs(points[nearest].kilometers - distance) ? index : nearest, 0)
    changePoint(pointIndex)
  }

  function inspectWithKeys(event: KeyboardEvent<SVGSVGElement>) {
    const last = inspected.points.length - 1
    const current = vertexIndex ?? 0
    let next: number | null
    switch (event.key) {
      case 'ArrowLeft':
      case 'ArrowDown': next = Math.max(0, current - 1); break
      case 'ArrowUp':
      case 'ArrowRight': next = Math.min(last, current + 1); break
      case 'Home': next = 0; break
      case 'End': next = last; break
      case 'Escape': next = null; break
      default: return
    }
    event.preventDefault()
    changePoint(next)
  }

  function describe(point: ProfilePoint) {
    const altitude = hasAltitudes ? ` · ${Altitude.format(levels[point.layer])} m` : ''
    return `L${point.layer + 1}${altitude} · ${Distance.format(point.kilometers)} km`
  }

  return (
    <section className="altitude-profile" aria-labelledby={titleId} data-testid="altitude-profile" data-profile-series={series.length}>
      <div className="altitude-profile-heading">
        <h2 id={titleId}>Altitude profile</h2>
        <div className="altitude-profile-legend" role="group" aria-label="Route to inspect">
          {series.map(({ route, label }) => (
            <button key={route} type="button" className={`altitude-profile-${route}`} aria-pressed={route === inspected.route}
              onClick={() => { setSelected(route); changePoint(null, route) }}>
              <span aria-hidden="true" />{label}
            </button>
          ))}
        </div>
      </div>
      <div className="altitude-profile-plot" ref={plotContainer}>
        <svg viewBox={`0 0 ${width} 151`} width={width} height="151" role="slider" tabIndex={0}
          aria-label={`${inspected.label} profile position`} aria-describedby={instructionId}
          aria-orientation="horizontal" aria-valuemin={1} aria-valuemax={inspected.points.length} aria-valuenow={(vertexIndex ?? 0) + 1}
          aria-valuetext={describe(activePoint ?? inspected.points[0])}
          onPointerDown={inspectAt} onPointerMove={inspectAt}
          onPointerUp={(event) => { if (event.pointerType === 'touch') inspectAt(event) }}
          onPointerLeave={(event) => { if (event.pointerType !== 'touch') changePoint(null) }} onPointerCancel={() => changePoint(null)}
          onFocus={() => { if (vertexIndex == null) changePoint(0) }} onBlur={() => changePoint(null)} onKeyDown={inspectWithKeys}>
          <text className="altitude-profile-axis-title" x="1" y="10">
            {hasAltitudes ? (isThesisGraph ? 'Thesis layer altitude' : 'Layer altitude') : 'Network layer'}
          </text>
          {levels.map((altitude, layer) => (
            <g key={layer}>
              <line className="altitude-profile-grid" x1={left} x2={right} y1={y(layer)} y2={y(layer)} />
              <text className="altitude-profile-tick" x={left - 9} y={y(layer)} textAnchor="end" dominantBaseline="middle">
                {hasAltitudes ? `L${layer + 1} · ${Altitude.format(altitude)} m` : `L${layer + 1}`}
              </text>
            </g>
          ))}
          {distanceTicks.map((kilometers, index) => (
            <g key={index}>
              <line className="altitude-profile-grid altitude-profile-grid-distance" x1={x(kilometers)} x2={x(kilometers)} y1={top} y2={bottom + 5} />
              <text className="altitude-profile-tick" x={x(kilometers)} y={bottom + 21} textAnchor={x(kilometers) > right - 25 ? 'end' : 'middle'}>
                {Distance.format(kilometers)} km
              </text>
            </g>
          ))}
          <text className="altitude-profile-axis-title" x={left + plotWidth / 2} y={145} textAnchor="middle">
            Distance along route
          </text>
          {[...series].reverse().map(({ route, points }) => (
            <polyline key={route} className={`altitude-profile-line altitude-profile-${route}`}
              points={points.map(({ layer, kilometers }) => `${x(kilometers)},${y(layer)}`).join(' ')} />
          ))}
          {activePoint && (
            <g>
              <line x1={x(activePoint.kilometers)} x2={x(activePoint.kilometers)} y1={top} y2={bottom} className="altitude-profile-cursor" />
              <circle cx={x(activePoint.kilometers)} cy={y(activePoint.layer)} r="5" className={`altitude-profile-marker altitude-profile-${inspected.route}`} />
            </g>
          )}
        </svg>
      </div>
      <footer className="altitude-profile-footer" data-inspecting={activePoint != null}>
        <p className="altitude-profile-instruction" id={instructionId}>Tap, hover, or use the arrow keys to locate a point on the map.</p>
        {activePoint && <output className="altitude-profile-readout" aria-hidden="true">{inspected.label} · {describe(activePoint)}</output>}
      </footer>
    </section>
  )
}

export default function AltitudeProfile({ comparison, ...props }: ProfileProps) {
  if (!comparison || props.layerCount < 1) return null
  const shortest = profileSeries(comparison.shortest_route, 'shortest', 'Shortest')
  if (!shortest) return null
  const quieter = profileSeries(comparison.alternative_route, 'quieter', 'Lower noise')
  return <ProfileChart key={`${comparison.graph_version}:${comparison.origin}:${comparison.destination}:${comparison.max_extra_distance_pct}`}
    isThesisGraph={comparison.graph_version === 'singapore-graph2-v1'} series={quieter ? [shortest, quieter] : [shortest]} {...props} />
}

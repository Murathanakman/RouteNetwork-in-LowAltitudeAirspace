import type { Color, Layer } from '@deck.gl/core'
import { LineLayer, PathLayer, ScatterplotLayer, SolidPolygonLayer, TextLayer } from '@deck.gl/layers'
import type { CompareResult, ComparedRoute, GraphSummary } from './graph'

type LayerPoint = [longitude: number, latitude: number, layer: number]
type MapPoint = [longitude: number, latitude: number, elevation: number]
type RouteRole = 'shortest' | 'quieter'

export type LayerSelection = number | 'all'
export interface ProfileFocus { route: RouteRole; vertexIndex: number }

export interface AirspaceEdge {
  source: LayerPoint
  target: LayerPoint
}

export interface AirspaceNetwork {
  version: string
  layer_count: number
  edges: AirspaceEdge[]
}

interface LineSegment {
  source: MapPoint
  target: MapPoint
}

interface RoutePath {
  role: RouteRole
  points: MapPoint[]
  runs: MapPoint[][]
  risers: LineSegment[]
  altitudeLabel: { point: MapPoint; layer: number } | null
}

interface GuidePlane {
  layer: number
  corners: MapPoint[]
}

interface RouteExtent {
  west: number
  south: number
  east: number
  north: number
}

const levelColors: Color[] = [[135, 180, 215], [96, 206, 187], [162, 195, 217], [190, 173, 239], [128, 167, 247]]
const routeColors: Record<RouteRole, Color> = { shortest: [59, 130, 246], quieter: [23, 213, 169] }
const noDepth = { depthCompare: 'always', depthWriteEnabled: false } as const

export function layerColor(layer: number): Color {
  return levelColors[layer % levelColors.length]
}

export function displayedHeights(altitudes: number[], layerCount: number, scale: number): number[] {
  return Array.from({ length: layerCount }, (_, layer) => {
    const low = altitudes[0] ?? 0
    const altitude = altitudes[layer] ?? low + layer * 6
    return low + (altitude - low) * scale
  })
}

export function routeExtent(comparison: CompareResult | null, graph: GraphSummary): RouteExtent {
  const routes = [comparison?.shortest_route, comparison?.alternative_route]
  const routePoints = routes.flatMap((route) => route?.geometry.coordinates ?? [])
  const points = routePoints.length ? routePoints : graph.locations.map(({ longitude, latitude }) => [longitude, latitude])
  const longitudes = points.map(([longitude]) => longitude)
  const latitudes = points.map(([, latitude]) => latitude)
  return {
    west: Math.min(...longitudes),
    east: Math.max(...longitudes),
    south: Math.min(...latitudes),
    north: Math.max(...latitudes),
  }
}

function position([longitude, latitude, layer]: LayerPoint, heights: number[]): MapPoint {
  return [longitude, latitude, heights[layer] ?? 0]
}

function onGround([longitude, latitude]: MapPoint): MapPoint {
  return [longitude, latitude, 0]
}

function getAltitudeLabel(route: ComparedRoute, peak: number, points: MapPoint[]): RoutePath['altitudeLabel'] {
  let anchor: MapPoint | undefined
  let length = 0
  route.vertices.forEach(({ layer }, index) => {
    if (layer !== peak) return
    const start = points[index]
    anchor ??= start
    if (route.vertices[index + 1]?.layer !== peak) return
    const end = points[index + 1]
    const runLength = Math.hypot(end[0] - start[0], end[1] - start[1])
    if (runLength <= length) return
    anchor = [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2, start[2]]
    length = runLength
  })
  return anchor ? { point: anchor, layer: peak } : null
}

function routePath(route: ComparedRoute, role: RouteRole, heights: number[]): RoutePath {
  const points = route.geometry.coordinates.map(([longitude, latitude], index) =>
    position([longitude, latitude, route.vertices[index]?.layer ?? 0], heights),
  )
  const runs: MapPoint[][] = []
  const risers: LineSegment[] = []
  if (!points.length) return { role, points, runs, risers, altitudeLabel: null }

  let run = [points[0]]
  for (let index = 1; index < points.length; index++) {
    const source = points[index - 1]
    const target = points[index]
    if (source[0] !== target[0] || source[1] !== target[1]) {
      run.push(target)
    } else if (source[2] !== target[2]) {
      // PathLayer tessellates in XY, so pure vertical edges are rendered as LineLayer segments.
      risers.push({ source, target })
      if (run.length > 1) runs.push(run)
      run = [target]
    }
  }
  if (run.length > 1) runs.push(run)
  const peak = Math.max(...route.vertices.map(({ layer }) => layer))
  return { role, points, runs, risers, altitudeLabel: getAltitudeLabel(route, peak, points) }
}

export function getRoutePaths(comparison: CompareResult | null, heights: number[]): RoutePath[] {
  const paths: RoutePath[] = []
  // Draw the shortest route last so coincident segments retain a visible line and outline.
  if (comparison?.alternative_route) paths.push(routePath(comparison.alternative_route, 'quieter', heights))
  if (comparison?.shortest_route) paths.push(routePath(comparison.shortest_route, 'shortest', heights))
  return paths.filter(({ points }) => points.length >= 2)
}

function guidePlanes(extent: RouteExtent, heights: number[]): GuidePlane[] {
  const lonPadding = Math.max((extent.east - extent.west) * .12, .004)
  const latPadding = Math.max((extent.north - extent.south) * .18, .004)
  return heights.map((height, layer) => ({
    layer,
    corners: [
      [extent.west - lonPadding, extent.south - latPadding, height],
      [extent.east + lonPadding, extent.south - latPadding, height],
      [extent.east + lonPadding, extent.north + latPadding, height],
      [extent.west - lonPadding, extent.north + latPadding, height],
    ],
  }))
}

function layerGuides(planes: GuidePlane[], selection: LayerSelection): Layer[] {
  return [
    new SolidPolygonLayer<GuidePlane>({
      id: 'airspace-guide-planes', data: planes, getPolygon: ({ corners }) => corners,
      getFillColor: ({ layer }) => {
        const [red, green, blue] = layerColor(layer)
        return [red, green, blue, selection === layer ? 63 : selection === 'all' ? 19 : 5]
      },
      parameters: noDepth,
    }),
    new PathLayer<GuidePlane>({
      id: 'airspace-guide-outlines', data: planes,
      getPath: ({ corners }) => [...corners, corners[0]],
      getColor: ({ layer }) => {
        const [red, green, blue] = layerColor(layer)
        return [red, green, blue, selection === 'all' || selection === layer ? 177 : 56]
      },
      getWidth: ({ layer }) => selection === layer ? 2.2 : 1.15,
      widthUnits: 'pixels', parameters: noDepth,
    }),
    new TextLayer<GuidePlane>({
      id: 'airspace-guide-names', data: planes,
      getPosition: ({ corners }) => corners[0], getText: ({ layer }) => `L${layer + 1}`,
      getSize: 12, getPixelOffset: [-15, 0], fontWeight: 750, fontFamily: 'system-ui',
      background: true, backgroundPadding: [4, 2], getBackgroundColor: [15, 37, 56, 232],
      getColor: ({ layer }) => layerColor(layer), parameters: noDepth,
    }),
  ]
}

function networkEdges(network: AirspaceNetwork, selection: LayerSelection, perspective: boolean, extent: RouteExtent) {
  const seen = new Set<string>()
  const eastMargin = Math.max((extent.east - extent.west) * .12, .004)
  const northMargin = Math.max((extent.north - extent.south) * .18, .004)
  const inScene = ([longitude, latitude]: LayerPoint) =>
    longitude >= extent.west - eastMargin && longitude <= extent.east + eastMargin
    && latitude >= extent.south - northMargin && latitude <= extent.north + northMargin
  return network.edges.filter(({ source, target }) => {
    if (!inScene(source) || !inScene(target)) return false
    if (!perspective && source[2] !== target[2]) return false
    if (selection !== 'all' && source[2] !== selection && target[2] !== selection) return false
    const left = source.join(',')
    const right = target.join(',')
    const key = left < right ? `${left}|${right}` : `${right}|${left}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

function groundProjection(paths: RoutePath[]): Layer[] {
  const trace = paths.flatMap(({ runs }) => runs.map((run) => run.map(onGround)))
  const highestAtPoint = new Map<string, MapPoint>()
  for (const { altitudeLabel, risers } of paths) {
    const points = risers.flatMap(({ source, target }) => [source, target])
    if (altitudeLabel) points.push(altitudeLabel.point)
    for (const point of points) {
      const key = point.slice(0, 2).join(',')
      if (point[2] > (highestAtPoint.get(key)?.[2] ?? 0)) highestAtPoint.set(key, point)
    }
  }

  const marks: LineSegment[] = []
  for (const [longitude, latitude, height] of highestAtPoint.values()) {
    const step = Math.max(height / 17, 75)
    for (let bottom = 0; bottom < height; bottom += step) {
      marks.push({ source: [longitude, latitude, bottom], target: [longitude, latitude, Math.min(bottom + step * .5, height)] })
    }
  }
  return [
    new PathLayer<MapPoint[]>({
      id: 'route-ground-projection', data: trace, getPath: (run) => run,
      getColor: [21, 39, 56, 96], getWidth: 2, widthUnits: 'pixels', parameters: noDepth,
    }),
    new LineLayer<LineSegment>({
      id: 'route-altitude-projection', data: marks,
      getSourcePosition: ({ source }) => source, getTargetPosition: ({ target }) => target,
      getColor: [34, 57, 75, 156], getWidth: 1, widthUnits: 'pixels', parameters: noDepth,
    }),
  ]
}

function routeLayers(path: RoutePath): Layer[] {
  const { role, runs, risers } = path
  return [true, false].flatMap((halo) => {
    const id = `route-${role}${halo ? '-halo' : ''}`
    const color = halo ? [11, 35, 53, 238] as Color : routeColors[role]
    const width = (role === 'quieter' ? 5.5 : 4.5) + (halo ? 3.5 : 0)
    const lines: Layer[] = []
    if (runs.length) lines.push(new PathLayer<MapPoint[]>({
      id, data: runs, getPath: (run) => run, getWidth: width, getColor: color,
      widthUnits: 'pixels', capRounded: true, jointRounded: true, parameters: noDepth,
    }))
    if (risers.length) lines.push(new LineLayer<LineSegment>({
      id: `${id}-risers`, data: risers, getSourcePosition: ({ source }) => source,
      getTargetPosition: ({ target }) => target, getColor: color, getWidth: width,
      widthUnits: 'pixels', parameters: noDepth,
    }))
    return lines
  })
}

function placeLabels(comparison: CompareResult, points: MapPoint[]): Layer[] {
  const endpoints = [
    { position: points[0], alias: comparison.origin },
    { position: points[points.length - 1], alias: comparison.destination },
  ]
  return [
    new ScatterplotLayer<typeof endpoints[number]>({
      id: 'route-endpoints', data: endpoints, getPosition: ({ position }) => position,
      getRadius: 6.5, radiusUnits: 'pixels', getFillColor: [15, 42, 65], stroked: true,
      getLineWidth: 2, lineWidthUnits: 'pixels', getLineColor: [241, 248, 255], parameters: noDepth,
    }),
    new TextLayer<typeof endpoints[number]>({
      id: 'route-endpoint-labels', data: endpoints, getPosition: ({ position }) => position,
      getText: ({ alias }) => alias, getSize: 13, getPixelOffset: [0, -21], fontWeight: 750, fontFamily: 'system-ui',
      background: true, backgroundPadding: [6, 3], getBackgroundColor: [14, 36, 57, 242],
      getColor: [244, 248, 253], parameters: noDepth,
    }),
  ]
}

interface SceneOptions {
  comparison: CompareResult | null
  paths: RoutePath[]
  network: AirspaceNetwork | null
  selection: LayerSelection
  perspective: boolean
  overview: boolean
  heights: number[]
  altitudes: number[]
  extent: RouteExtent
  profileFocus: ProfileFocus | null
}

export function sceneLayers({
  comparison, paths, network, selection, perspective, overview, heights, altitudes, extent, profileFocus,
}: SceneOptions): Layer[] {
  const layers: Layer[] = []
  if (overview && perspective) layers.push(...layerGuides(guidePlanes(extent, heights), selection))
  if (network && overview) {
    layers.push(new LineLayer<AirspaceEdge>({
      id: 'airspace-network',
      data: networkEdges(network, selection, perspective, extent),
      getSourcePosition: ({ source }) => position(source, heights),
      getTargetPosition: ({ target }) => position(target, heights),
      getColor: ({ source, target }) => {
        if (source[2] !== target[2]) return [163, 182, 201, 22]
        const [red, green, blue] = layerColor(source[2])
        return [red, green, blue, selection === 'all' ? 42 : 128]
      },
      getWidth: ({ source, target }) => source[2] === target[2] ? 1.15 : .7,
      widthUnits: 'pixels', parameters: noDepth,
    }))
  }

  if (!paths.length) return layers
  if (perspective && !overview) layers.push(...groundProjection(paths))
  layers.push(...paths.flatMap(routeLayers))
  const transitionPoints = paths.flatMap(({ risers }) => risers.map(({ target }) => target))
  if (transitionPoints.length) layers.push(new ScatterplotLayer<MapPoint>({
    id: 'route-layer-transitions', data: transitionPoints, getPosition: (point) => point,
    getRadius: 3.4, radiusUnits: 'pixels', stroked: true, getLineWidth: 1.3, lineWidthUnits: 'pixels',
    getFillColor: [216, 236, 255], getLineColor: [11, 35, 53], parameters: noDepth,
  }))

  if (perspective && !overview) {
    const labels = paths.flatMap(({ altitudeLabel, role }) => altitudeLabel ? [{ ...altitudeLabel, role }] : [])
    layers.push(new TextLayer<typeof labels[number]>({
      id: 'route-altitude-labels', data: labels,
      getPosition: ({ point }) => point,
      getText: ({ layer }) => altitudes[layer] === undefined ? `L${layer + 1}` : `L${layer + 1} - ${altitudes[layer].toFixed(2)} m`,
      getSize: 12, getPixelOffset: ({ role }) => [0, role === 'shortest' ? -20 : 20],
      fontWeight: 725, fontFamily: 'system-ui', background: true, backgroundPadding: [6, 3],
      getBackgroundColor: [14, 36, 57, 235], getColor: ({ role }) => routeColors[role], parameters: noDepth,
    }))
  }

  const shortest = paths.find(({ role }) => role === 'shortest')
  if (comparison && shortest) layers.push(...placeLabels(comparison, shortest.points))

  const focusedPath = paths.find(({ role }) => role === profileFocus?.route)
  const focused = profileFocus && focusedPath?.points[profileFocus.vertexIndex]
  if (focused) layers.push(new ScatterplotLayer<MapPoint>({
    id: 'route-profile-focus', data: [focused], getPosition: (point) => point,
    getRadius: 10, radiusUnits: 'pixels', stroked: true, getLineWidth: 2.7, lineWidthUnits: 'pixels',
    getFillColor: [9, 34, 52, 220], getLineColor: [250, 252, 255], parameters: noDepth,
  }))

  return layers
}

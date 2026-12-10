import { expect, test, type Response } from '@playwright/test'
import type { AirspaceNetwork } from '../src/routeScene'

function isComparison(response: Response) {
  return response.request().method() === 'POST' && new URL(response.url()).pathname === '/api/compare'
}

test('renders two V7 → D3 routes at 10% and only the shortest at 5%', async ({ page }) => {
  const [firstResponse, outlineResponse] = await Promise.all([
    page.waitForResponse(isComparison),
    page.waitForResponse((response) => new URL(response.url()).pathname === '/api/map/outline'),
    page.goto('/'),
  ])

  expect(firstResponse.ok()).toBeTruthy()
  expect(outlineResponse.ok()).toBeTruthy()
  expect(firstResponse.request().postDataJSON()).toEqual({
    origin: 'V7',
    destination: 'D3',
    max_extra_distance_pct: 10,
  })
  expect(await firstResponse.json()).toMatchObject({ status: 'alternative_found' })

  await expect(page.getByLabel('Departure')).toHaveValue('V7')
  await expect(page.getByLabel('Destination')).toHaveValue('D3')
  const distance = page.getByLabel('Max. extra distance')
  await expect(distance).toHaveValue('10')

  const routes = page.getByTestId('route-result')
  const map = page.getByTestId('route-map')
  const profile = page.getByTestId('altitude-profile')
  await expect(routes).toHaveCount(2)
  const shortest = routes.filter({ hasText: 'Shortest route' })
  await expect(shortest).toContainText(/7\.68\s*km/)
  await expect(shortest).toContainText('2.187')
  const alternative = routes.filter({ hasText: '0.778' })
  await expect(alternative).toContainText(/8\.17\s*km/)
  await expect(map).toHaveAttribute('data-rendered-routes', '2', { timeout: 15_000 })
  await expect(profile).toHaveAttribute('data-profile-series', '2')
  await expect(profile).toContainText('L5 · 85.34 m')
  const cursor = profile.getByRole('slider', { name: 'Shortest profile position' })
  await cursor.press('Home')
  await expect(map).toHaveAttribute('data-profile-highlight', 'shortest:0')
  await cursor.press('ArrowRight')
  await expect(cursor).toHaveAttribute('aria-valuetext', /L2 · 67\.06 m/)
  await expect(map).toHaveAttribute('data-profile-highlight', 'shortest:1')
  await cursor.press('Escape')

  await distance.fill('-1')
  expect(await distance.evaluate((input: HTMLInputElement) => input.checkValidity())).toBe(false)
  await expect(routes).toHaveCount(2)

  await distance.fill('5')
  const [secondResponse] = await Promise.all([
    page.waitForResponse(isComparison),
    page.getByRole('button', { name: 'Compare routes' }).click(),
  ])

  expect(secondResponse.ok()).toBeTruthy()
  expect(secondResponse.request().postDataJSON()).toEqual({
    origin: 'V7',
    destination: 'D3',
    max_extra_distance_pct: 5,
  })
  expect(await secondResponse.json()).toMatchObject({
    status: 'no_improving_alternative',
    alternative_route: null,
  })
  await expect(routes).toHaveCount(1)
  await expect(shortest).toContainText(/7\.68\s*km/)
  await expect(shortest).toContainText('2.187')
  await expect(alternative).toHaveCount(0)
  await expect(page.getByText('No lower-noise route fits the 5% limit.')).toBeVisible()
  await expect(map).toHaveAttribute('data-rendered-routes', '1', { timeout: 15_000 })
  await expect(profile).toHaveAttribute('data-profile-series', '1')
})

test('loads the five-layer thesis network and switches the map perspective and layer', async ({ page }) => {
  await page.route('https://tiles.openfreemap.org/**', (route) => route.abort())
  const [networkResponse] = await Promise.all([
    page.waitForResponse((response) => new URL(response.url()).pathname === '/api/graph/network'),
    page.goto('/'),
  ])
  expect(networkResponse.ok()).toBeTruthy()
  const network: AirspaceNetwork = await networkResponse.json()
  expect(network).toMatchObject({ version: 'singapore-graph2-v1', layer_count: 5 })
  const layers = new Set(network.edges.flatMap(({ source, target }) => [source[2], target[2]]))
  expect([...layers].sort()).toEqual([0, 1, 2, 3, 4])
  expect(network.edges.some(({ source, target }) =>
    source[0] === target[0] && source[1] === target[1] && source[2] !== target[2],
  )).toBeTruthy()

  const map = page.getByTestId('route-map')
  await expect(map).toHaveAttribute('data-network-layers', '5')
  await expect(map).toHaveAttribute('data-view', '3d')
  await expect(map).toHaveAttribute('data-mode', 'terrain')
  const overview = map.getByRole('button', { name: 'Airspace overview', exact: true })
  const routeView = map.getByRole('button', { name: 'Route view', exact: true })
  const allLayers = map.getByRole('button', { name: 'All layers', exact: true })
  const topLayer = map.getByRole('button', { name: 'Layer 5', exact: true })
  const perspective3d = map.getByRole('button', { name: '3D perspective', exact: true })
  const perspective2d = map.getByRole('button', { name: '2D map', exact: true })

  await overview.click()
  await expect(map).toHaveAttribute('data-mode', 'layers')
  await expect(map).toHaveAttribute('data-guide-planes', '5')
  await expect(overview).toHaveAttribute('aria-pressed', 'true')
  await expect(allLayers).toHaveAttribute('aria-pressed', 'true')
  const spacing = map.getByRole('slider', { name: 'Layer spacing' })
  await spacing.press('Home')
  await expect(spacing).toHaveAttribute('aria-valuetext', 'True vertical scale')
  await expect(map).toHaveAttribute('data-height-scale', '1')
  await topLayer.click()
  await expect(map).toHaveAttribute('data-active-layer', '5')
  await expect(topLayer).toHaveAttribute('aria-pressed', 'true')
  await expect(allLayers).toHaveAttribute('aria-pressed', 'false')
  await perspective2d.click()
  await expect(map).toHaveAttribute('data-view', '2d')
  await expect(map).toHaveAttribute('data-guide-planes', '0')
  await expect(topLayer).toHaveAttribute('aria-pressed', 'true')
  await perspective3d.click()
  await expect(map).toHaveAttribute('data-view', '3d')
  await routeView.click()
  await expect(map).toHaveAttribute('data-mode', 'terrain')
  await expect(routeView).toHaveAttribute('aria-pressed', 'true')
  await expect(map).toHaveAttribute('data-active-layer', 'all')
  await expect(topLayer).toHaveCount(0)
  await expect(map).toHaveAttribute('data-rendered-routes', '2', { timeout: 15_000 })
})

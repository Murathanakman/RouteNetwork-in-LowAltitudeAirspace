import { expect, test, type Response } from '@playwright/test'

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
  await expect(routes).toHaveCount(2)
  const shortest = routes.filter({ hasText: 'Shortest route' })
  await expect(shortest).toContainText(/7\.68\s*km/)
  await expect(shortest).toContainText('2.187')
  const alternative = routes.filter({ hasText: '0.778' })
  await expect(alternative).toContainText(/8\.17\s*km/)
  await expect(map).toHaveAttribute('data-rendered-routes', '2', { timeout: 15_000 })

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
})

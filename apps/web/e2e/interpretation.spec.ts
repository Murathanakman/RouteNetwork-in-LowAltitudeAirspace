import { expect, test, type Page, type Request } from '@playwright/test'

const original = { origin: 'V7', destination: 'D3', max_extra_distance_pct: 10 }
const refined = { ...original, max_extra_distance_pct: 5 }

function isPostTo(request: Request, path: string) {
  return request.method() === 'POST' && new URL(request.url()).pathname === path
}

async function interpret(page: Page, text: string) {
  await page.getByLabel('Describe your scenario').fill(text)
  const [response] = await Promise.all([
    page.waitForResponse((response) => isPostTo(response.request(), '/api/interpret')),
    page.getByRole('button', { name: 'Interpret request' }).click(),
  ])
  return response
}

test('reviews bilingual requests and changes only the limit in a follow-up', async ({ page }) => {
  const compareRequests: Request[] = []
  page.on('request', (request) => {
    if (isPostTo(request, '/api/compare')) compareRequests.push(request)
  })
  await page.goto('/')
  const map = page.getByTestId('route-map')
  await expect(map).toHaveAttribute('data-rendered-routes', '2', { timeout: 15_000 })
  await expect(page.getByTestId('active-allowance')).toHaveText('+10%')
  await expect(page.getByTestId('altitude-profile')).toHaveAttribute('data-profile-series', '2')
  expect(compareRequests.at(-1)?.postDataJSON()).toEqual(original)
  const initialComparisons = compareRequests.length

  await page.getByRole('button', { name: 'New request' }).click()
  const english = await interpret(page, 'From V7 to D3, keep extra distance to 10%.')
  expect(english.ok()).toBeTruthy()
  expect(await english.json()).toMatchObject({ status: 'ready', scenario: original })
  await expect(page.getByRole('heading', { name: 'Review interpretation' })).toBeVisible()
  const suggestedDeparture = page.getByLabel('Suggested departure')
  const suggestedDestination = page.getByLabel('Suggested destination')
  const suggestedLimit = page.getByLabel('Suggested max. extra distance')
  await expect(suggestedDeparture).toHaveValue('V7')
  await expect(suggestedDestination).toHaveValue('D3')
  await expect(suggestedLimit).toHaveValue('10')
  await suggestedDeparture.selectOption('V1')
  await suggestedLimit.fill('9')
  await expect(suggestedDeparture).toHaveValue('V1')
  await expect(suggestedLimit).toHaveValue('9')
  expect(compareRequests).toHaveLength(initialComparisons)
  await expect(map).toHaveAttribute('data-rendered-routes', '2')

  const turkish = await interpret(page, 'V7’den D3’e en fazla %10 ek mesafeyle bir rota bul.')
  expect(turkish.ok()).toBeTruthy()
  expect(await turkish.json()).toMatchObject({ status: 'ready', scenario: original })
  await expect(suggestedDeparture).toHaveValue('V7')
  await expect(suggestedDestination).toHaveValue('D3')
  await expect(suggestedLimit).toHaveValue('10')

  await page.getByRole('button', { name: 'Refine limit' }).click()
  const followUp = await interpret(page, '%5’e indir')
  expect(followUp.ok()).toBeTruthy()
  expect(followUp.request().postDataJSON()).toMatchObject({ mode: 'refine', current_scenario: original })
  expect(await followUp.json()).toMatchObject({ status: 'ready', scenario: refined })
  await expect(suggestedDeparture).toHaveValue('V7')
  await expect(suggestedDestination).toHaveValue('D3')
  await expect(suggestedLimit).toHaveValue('5')
  expect(compareRequests).toHaveLength(initialComparisons)
  await expect(map).toHaveAttribute('data-rendered-routes', '2')

  const [comparison] = await Promise.all([
    page.waitForResponse((response) => isPostTo(response.request(), '/api/compare')),
    page.getByRole('button', { name: 'Apply and compare' }).click(),
  ])
  expect(comparison.request().postDataJSON()).toEqual(refined)
  expect(await comparison.json()).toMatchObject({ status: 'no_improving_alternative', alternative_route: null })
  await expect(page.getByTestId('route-result')).toHaveCount(1)
  await expect(map).toHaveAttribute('data-rendered-routes', '1', { timeout: 15_000 })
  await expect(page.getByTestId('active-allowance')).toHaveText('+5%')
  await expect(page.getByTestId('altitude-profile')).toHaveAttribute('data-profile-series', '1')
})

test('keeps the manual comparison available during a model outage', async ({ page }) => {
  await page.goto('/')
  const map = page.getByTestId('route-map')
  await expect(map).toHaveAttribute('data-rendered-routes', '2', { timeout: 15_000 })

  const unavailable = await interpret(page, 'Simulate interpreter outage')
  expect(unavailable.status()).toBe(503)
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(map).toHaveAttribute('data-rendered-routes', '2')

  await page.getByLabel('Max. extra distance', { exact: true }).fill('5')
  const [comparison] = await Promise.all([
    page.waitForResponse((response) => isPostTo(response.request(), '/api/compare')),
    page.getByRole('button', { name: 'Compare routes', exact: true }).click(),
  ])
  expect(comparison.request().postDataJSON()).toEqual(refined)
  expect(comparison.ok()).toBeTruthy()
  await expect(map).toHaveAttribute('data-rendered-routes', '1', { timeout: 15_000 })
})

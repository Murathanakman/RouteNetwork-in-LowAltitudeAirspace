# Airspace Scenario Lab

Airspace Scenario Lab extends a capstone project on low-altitude route networks in Singapore. The application is being built to compare simulated routes by distance and modeled noise. The original C, Python, and QGIS research files are in [`C/`](C/), [`Python/`](Python/), and [`QGIS/`](QGIS/).

FastAPI serves a versioned graph, a route comparison, and a natural-language interpreter. The React app draws routes on an interactive Singapore map and compares their distance and modeled noise. See the [project plan](PROJECT_PLAN.md) for milestones and acceptance criteria.

## Run locally

Use Python 3.13 and a standalone Node.js 24 installation. From the project root, run the API in one terminal.

```sh
cd apps/api
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m uvicorn airspace_api.main:app --reload
```

Run the web app in a second terminal from the project root.

```sh
cd apps/web
npm ci
npm run dev
```

Open [the web app](http://localhost:5173). The Vite dev server proxies API requests to FastAPI on port 8000. FastAPI exposes [health](http://localhost:8000/healthz), [the graph summary](http://localhost:8000/api/graph), and [OpenAPI documentation](http://localhost:8000/docs).

The form opens with the V7 → D3 demo at 10%. Set the allowance to 5% and select **Compare routes** to see the shorter route on its own. The basemap uses [the archived Singapore outline](<Python/Datasets/Singapore Boundary/SingaporeBoundary.geojson>) served by the API.

## Compare routes

Use aliases from the graph catalog. The origin is a vertiport, the destination is a delivery site, and the allowance is a nonnegative percentage of the shortest route's distance.

```sh
curl -fsS http://localhost:8000/api/compare \
  -H 'Content-Type: application/json' \
  -d '{"origin":"V7","destination":"D3","max_extra_distance_pct":10}'
```

The response includes the graph version, the applied limit in centimeters (`max_distance_cm`), and each route's distance in meters, noise score, edge IDs, layer-aware vertices, and WGS 84 GeoJSON geometry. `alternative_found` returns a strictly lower-scoring route within the limit. `no_improving_alternative` returns only the shortest route. `no_route` means the destination is unreachable in the snapshot.

## Interpret a request

Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the API server's environment before starting Uvicorn. The default configuration uses `gemini-3.5-flash-lite` and `route-intent-baseline-v0`. Use `AIRSPACE_LLM_MODEL` or `AIRSPACE_PROMPT_VERSION` to override them. The manual form works without an API key.

In the web app, use **New request** with `V7’den D3’e en fazla %10 ek mesafeyle bir rota bul.` or `From V7 to D3, keep extra distance to 10%.` Review the suggested fields and their source quotes, edit them if needed, then select **Apply and compare**. Select **Refine limit** and enter `%5’e indir` to propose a new percentage for the active comparison. This mode preserves the departure and destination.

`POST /api/interpret` takes `text` and `mode` (`new` or `refine`). In `refine` mode, also pass the active `current_scenario` using the `/api/compare` request shape. A `ready` response contains an editable `scenario`, checked `evidence`, and the prompt and model identifiers. `needs_clarification` and `unsupported` carry a message. Provider failures return an HTTP error with a reason code. Applying a suggestion calls `/api/compare`.

## Evaluate Gemini prompts

The [evaluation guide](evals/README.md) explains the fixed bilingual test set, the two-prompt Gemini benchmark, and how to reproduce the results. The live benchmark reads the Gemini key from the process environment or a local `apps/api/.env` file.

## Verify

Run `python -m pytest` in `apps/api` with the virtual environment active. Run `npm test` and `npm run build` in `apps/web`.

After installing the API dependencies, use `npx playwright install chromium` and `npm run test:e2e` in `apps/web`. Playwright starts both services and checks the API responses, editable interpretation card, and rendered map routes. The browser suite substitutes scripted replies at the model-provider boundary so it runs without API keys. It uses `apps/api/.venv` when present. Set `AIRSPACE_API_PYTHON` to use another Python executable, or `AIRSPACE_BROWSER_CHANNEL=chrome` to use an installed Google Chrome.

## Deployment

The [deployment guide](docs/deployment.md) covers the single-image build, the synthetic demo snapshot, and the GitHub Actions workflows for testing, private Cloud Run staging, and promotion of the verified image to production.

## Graph snapshot

The [manifest](data/graph_manifest.json) pins the original [edge table](C/Graph2/2018_114.txt) and [coordinate table](Python/Outputs/all_points.txt) by SHA-256. The API validates the inputs and converts EPSG:3414 coordinates to WGS 84 (`EPSG:4326`) for the web app. The snapshot contains 114 recorded locations, 112 locations attached to edges, five layers, and 2,018 directed edges. The endpoint catalog contains seven vertiports and 12 delivery sites.

The snapshot represents a historical simulation. Its noise scores are normalized model values. Review the source data's redistribution terms before packaging it for a public deployment.

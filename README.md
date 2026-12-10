# Airspace Scenario Lab — LLM-Assisted Low-Altitude Route Network Design

Compare the shortest route with a lower-noise alternative on a simulated low-altitude airspace network in Singapore. The app integrates Gemini 3.5 Flash-Lite as a large language model (LLM) to extract route constraints from English or Turkish requests. A deterministic graph solver computes the routes, and React and MapLibre display their distances and modeled noise scores.

This project extends my undergraduate thesis on low-altitude route networks with LLM prompt engineering, a reproducible evaluation, and production AI deployment workflows. The original C, Python, and QGIS research is preserved in [`C/`](C/), [`Python/`](Python/), and [`QGIS/`](QGIS/). [Passing CI run](https://github.com/Murathanakman/RouteNetwork-in-LowAltitudeAirspace/actions/runs/48379729709)

## Watch the 3D demo

This 72-second walkthrough shows the five altitude layers over Singapore, the linked altitude profile, and how Gemini interprets a follow-up that tightens the V7 → D3 distance allowance from 10% to 5%.

https://github.com/user-attachments/assets/0265f51a-735f-4dd8-8a92-f714631f098e

[Open the video directly](https://github.com/user-attachments/assets/0265f51a-735f-4dd8-8a92-f714631f098e)

## Try the demo

Build and start the single-image demo from the repository root. The manual form works without an API key.

```sh
docker build -t airspace-scenario-lab .
docker run --rm -p 127.0.0.1:8080:8080 airspace-scenario-lab
```

Open [the demo on localhost](http://127.0.0.1:8080). The form starts with **V7 → D3** and a **10%** extra-distance allowance. Change the allowance to **5%** and select **Compare routes** to see the quieter option disappear.

| Allowance over the shortest route | Routes shown on the map |
| --- | --- |
| 10% | Shortest route at 7,712.13 m and 2.23 noise score. Quieter route at 8,232.08 m and 0.83 noise score. |
| 5% | Shortest route at 7,712.13 m and 2.23 noise score. |

To try natural language, copy `apps/api/.env.example` to `apps/api/.env`, set `GEMINI_API_KEY`, and add `--env-file apps/api/.env` to the `docker run` command. In **New request**, enter “Find a quieter route from V7 to D3 with at most 10% extra distance.” Review the editable fields and the quoted text supporting them, then select **Apply and compare**. Choose **Refine limit**, enter “%5’e indir,” and apply the result. The follow-up keeps V7 and D3 and changes the distance allowance.

Use **Terrain** to inspect the routes over Singapore’s streets and shoreline. **Layers** shows the five altitude planes above the same map. Select a layer to isolate it, switch between **3D** and **2D**, or adjust the displayed vertical scale. The altitude labels retain their original values at every scale.

The **Altitude profile** plots each route’s layer against cumulative distance along the archived graph. Hover or use the arrow keys to highlight the corresponding route point on the map. The profile updates with the comparison, so the lower-noise trace disappears when a route no longer fits the distance allowance.

Run the app from source to explore the original archive. Its nominal layer altitudes range from 60.96 m to 85.34 m. For V7 → D3 the 7.68 km shortest route climbs through all five layers and descends to layer 2, while the 8.17 km lower-noise route cruises on layer 2. The 10% allowance fits both routes. The 5% allowance fits only the shortest route. [Run from source](#run-from-source)

## How it works

```mermaid
flowchart LR
    Text[English or Turkish request] --> Interpret[FastAPI interpretation endpoint]
    Interpret --> Gemini[Gemini LLM structured extraction]
    Gemini --> Review[Server validation and editable review]
    Review --> Compare[FastAPI comparison endpoint]
    Form[Manual form] --> Compare
    Compare --> Solver[Shortest-path and constrained noise search]
    Solver --> Map[3D map and altitude profile]
```

`POST /api/interpret` checks Gemini’s response against the JSON schema, the graph catalog, and exact quotes from the request. A verified scenario appears in the review card. The endpoint can ask the user to clarify an ambiguous request. A refine request keeps the current departure and destination.

`POST /api/compare` uses reverse Dijkstra to establish the shortest distance. A second search keeps nondominated distance and noise labels and finds the lowest modeled noise score within the distance cap. It displays an alternative when that route improves on the shortest route’s score. Both input paths use the same solver and return GeoJSON.

The Gemini adapter uses bounded retries with backoff, a 10-second per-attempt limit, and a 30-second total deadline. Structured logs record the model, prompt, graph version, latency, and outcome. The manual form remains usable when Gemini is unavailable or its request budget is exhausted.

## LLM prompt engineering and evaluation

I compared an instruction-only baseline with a few-shot variant that adds worked examples. Both prompts used the same Gemini LLM, JSON schema, and validation rules. I evaluated them on 50 held-out requests in 25 English–Turkish pairs. An exact match requires the expected interpretation status and all expected scenario fields. The p95 measurements include retry time.

| Prompt | Exact matches | Incorrect `ready` decisions | Terminal provider errors | p95 latency |
| --- | ---: | ---: | ---: | ---: |
| Baseline instructions | 48/50 (96%) | 0/27 | 0 | 23.1 s |
| Instructions with examples | 48/50 (96%) | 0/26 | 1 | 20.8 s |

Both prompts tied on exact matches. The examples prompt had one terminal timeout. The baseline met the release check of zero incorrect `ready` decisions and zero terminal provider errors in this run, so it is the app default. Its two misses returned `unsupported` for a Turkish departure correction and an unknown location alias. [Evaluation dataset](evals/route_intent_holdout.jsonl) · [Reproduction guide](evals/README.md)

## Production AI deployment workflow

GitHub Actions verifies the FastAPI tests, the scripted evaluation, React tests and build, and the Linux AMD64 image. The container smoke test checks the app, graph, map data, and manual comparison with Gemini unavailable. Cloud Run staging and image-promotion workflows are prepared. Cloud rollout is pending. [CI result](https://github.com/Murathanakman/RouteNetwork-in-LowAltitudeAirspace/actions/runs/48379729709) · [Deployment guide](docs/deployment.md)

### Run from source

Use Python 3.13 and Node.js 24. From the repository root, start FastAPI in one terminal.

```sh
cd apps/api
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m uvicorn airspace_api.main:app --reload
```

Start React in a second terminal.

```sh
cd apps/web
npm ci
npm run dev
```

Open [the Vite app](http://localhost:5173) or [the API reference](http://localhost:8000/docs). Enable Gemini by setting `GEMINI_API_KEY` or `GOOGLE_API_KEY` in the FastAPI process environment. The defaults are `gemini-3.5-flash-lite` and `route-intent-baseline-v0`, with overrides through `AIRSPACE_LLM_MODEL` and `AIRSPACE_PROMPT_VERSION`.

Run `python -m pytest` from `apps/api` and `npm test` from `apps/web`. To run the browser suite, install Chromium with `npx playwright install chromium` and run `npm run test:e2e` from `apps/web`. The suite uses scripted Gemini responses to check the review card, route rendering, and manual fallback.

## Data and attribution

The Docker demo uses [`singapore-synthetic-v1`](data/demo/graph_manifest.json) with fictional routes and modeled noise scores. MapLibre and deck.gl display the network above an OpenFreeMap basemap derived from OpenStreetMap. The packaged outline comes from Natural Earth. [OpenFreeMap](https://openfreemap.org/quick_start/) · [OpenStreetMap data and attribution](https://www.openstreetmap.org/copyright) · [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/)

The source development setup and evaluation use the [archived graph](data/graph_manifest.json) with 114 recorded locations, five layers, and 2,018 directed edges. The manifest pins the original source tables by SHA-256, and the API converts their coordinates from EPSG:3414 to WGS 84. [Project plan](PROJECT_PLAN.md)

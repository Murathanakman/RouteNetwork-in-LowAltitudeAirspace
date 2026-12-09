# Deployment

## Run the packaged demo locally

The image contains the built React app, the FastAPI service, and the versioned synthetic deployment graph. FastAPI serves the UI and API on one origin. From the repository root, run the container and the smoke check in separate terminals.

```sh
docker build -t airspace-scenario-lab .
docker run --rm -p 127.0.0.1:8080:8080 airspace-scenario-lab
python3.13 scripts/check_deployment.py --url http://127.0.0.1:8080 --latency-samples 30
```

The check exercises the built JS, `/healthz`, the graph, the map outline, the missing-key error, and the manual V7 → D3 comparison. At 10% the map has a shortest route and a quieter alternative. At 5% it has the shortest route. The check also prints the number of warm manual comparisons and the client-observed p95. To test Gemini locally, start the container with `--env-file apps/api/.env` and add `--live-gemini` to the smoke check. The key is injected at runtime.

## Deployment data

`singapore-synthetic-v1` uses fictional locations, directed corridors, and modeled noise scores. It keeps the 7 departure and 12 delivery aliases and the 10% → 5% demo behavior. The distances and noise scores are specific to this dataset. Generate its points, edges, and hashed manifest with `python scripts/generate_demo_graph.py` using the locked API dependencies. The UI identifies the dataset and labels it as synthetic.

The deployment coastline is the Singapore feature (`ADM0_A3=SGP`) from Natural Earth 5.1.2. The original capstone snapshot and outline remain available in the local development configuration. The container packages the synthetic dataset and the Natural Earth outline. [Natural Earth source data](https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_10m_admin_0_countries.geojson) · [Natural Earth public-domain terms](https://www.naturalearthdata.com/about/terms-of-use/)

## GitHub Actions

The CI workflow runs the API tests, scripted evaluator, web tests, production build, and Linux AMD64 container smoke check. The deployment workflows use manual dispatch. Staging publishes the tested image to Artifact Registry and verifies a tagged Cloud Run revision with a signed identity token. Production takes a successful staging run ID and promotes the same image digest.

When a Google Cloud project is ready for deployment, provision Artifact Registry and two Cloud Run services in the same project and region. Configure GitHub Actions Workload Identity Federation for the relevant repository and release branches. Use separate staging and production deployer identities, with permission to deploy their services and act as their runtime identities. Staging also needs write access to the Artifact Registry repository. Give each runtime identity access only to its service’s Gemini secret. Give each smoke identity the Cloud Run Invoker role on its service and let the corresponding deployer mint that identity’s ID token. [GitHub OIDC federation](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines#github-actions) · [Cloud Run secret configuration](https://cloud.google.com/run/docs/configuring/services/secrets) · [Cloud Run deployment permissions](https://cloud.google.com/run/docs/reference/iam/roles)

| Scope | GitHub Actions variables |
| --- | --- |
| Repository | `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_ARTIFACT_REPOSITORY`, `GCP_WORKLOAD_IDENTITY_PROVIDER` |
| Each of `staging` and `production` | `GCP_DEPLOY_SERVICE_ACCOUNT`, `CLOUD_RUN_SERVICE`, `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT`, `CLOUD_RUN_SMOKE_SERVICE_ACCOUNT`, `GEMINI_SECRET_NAME`, `GEMINI_SECRET_VERSION` |
| Optional per environment | `AIRSPACE_LLM_REQUESTS_PER_MINUTE`, `AIRSPACE_LLM_REQUESTS_PER_DAY` |

Store the Gemini key value in Secret Manager and set `GEMINI_SECRET_VERSION` to a numeric version. The workflow uses it to set `GEMINI_API_KEY` at runtime. The workflow files must be on the default branch for manual dispatch. [GitHub manual workflow dispatch](https://docs.github.com/actions/managing-workflow-runs/manually-running-a-workflow)

1. Run **Deploy staging**. The workflow checks that anonymous requests are denied, verifies the candidate digest and demo, and records warm manual-route p95 for 30 samples.
2. Run **Deploy staging** again to create a second revision. With a prior revision available, the workflow switches to it, checks health, restores the new revision, and records the rollback rehearsal.
3. Run **Promote production** with the successful staging run ID. It verifies staging still serves that digest, checks the production candidate before moving traffic, and verifies the public URL after promotion. A failed post-switch check restores the previous revision when one exists.

## Runtime limits and logs

The workflows configure a 45-second Cloud Run request timeout and a maximum of one instance per service, with scale-to-zero. The application allows Gemini up to 30 seconds total per interpretation. The defaults admit 3 interpretations in a rolling minute and 60 in a rolling day per process. The counters reset when the process restarts, and staging and production have separate counters. Each admitted interpretation can use up to three provider attempts. Gemini’s project quota and Google Cloud billing are separate from this application limit. [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)

Filter Cloud Logging by `jsonPayload.event="interpretation_request"`. Each event records app, graph, prompt, and model versions, latency, provider attempts, outcome, and error code. The request text and key are omitted. The Actions summaries record warm manual-route latency and sample count, while the two live smoke calls report their individual interpretation durations.

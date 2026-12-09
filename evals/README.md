# Route intent evaluation

The [held-out set](route_intent_holdout.jsonl) contains 50 synthetic requests organized into 25 bilingual pairs. It includes 28 ready scenarios, 12 cases that need clarification, and 10 unsupported requests. The set covers explicit constraints, decimal percentages, corrections, missing or unknown locations, and follow-ups that may change only the distance limit. Prompts and illustrations from the application tests are kept out of the set.

## Run the comparison

Install the [API dependencies](../README.md#run-locally). In `apps/api`, copy `.env.example` to `.env` and fill in `GEMINI_API_KEY` locally. An existing `GEMINI_API_KEY` or `GOOGLE_API_KEY` in the process environment takes precedence. [Google AI Studio API keys](https://aistudio.google.com/api-keys)

```sh
cd apps/api
python -m airspace_api.evaluate --preflight
python -m airspace_api.evaluate --fixture
python -m airspace_api.evaluate
```

The live command sends the 50 test inputs to Gemini 3.5 Flash-Lite with each of two prompt versions. Use `--limit N` to run the first N cases, or repeat `--case ID` to investigate specific cases. The preflight verifies the dataset without model calls. Fixture mode exercises the same parser and scorer with scripted answers.

The Gemini adapter makes at most three HTTP attempts within 30 seconds, with up to 10 seconds for each attempt. Local timeouts and HTTP 408, 503, and 504 responses can trigger a retry with backoff and jitter. The evaluator also handles a rate-limit response with its own bounded retry. [Gemini retry guidance](https://aistudio.google.com/docs/troubleshooting#retry-strategy)

The tool writes JSON and Markdown reports under `evals/results/` by default. The reports include the snapshot and dataset identifiers, model and prompt versions, per-case results, and example errors. Provider diagnostics report the duration and outcome of each attempt and how much time was spent waiting to retry. Reports and the local `.env` are ignored by Git.

## What the scores mean

- Each combination gets the same inputs, graph, JSON schema, and server-side scenario verification. `route-intent-baseline-v0` uses the instructions. `route-intent-v1` adds labeled examples to those same instructions.
- Exact match requires the correct ready, clarification, or unsupported status and the correct scenario fields when ready. A false-ready result is any ready response with an incorrect status or scenario. Field accuracy uses all ground-truth ready cases. Clarification recall uses all cases labeled as needing clarification.
- p95 is the nearest-rank latency of attempted cases, including elapsed retry waits. The recovery count shows calls that received a usable provider response after HTTP 503. Token counts and price estimates cover reported usage, including Gemini thinking tokens. Estimates use the standard uncached paid rates per million tokens verified on December 9, 2026, at USD 0.30 input and USD 2.50 output. [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)
- A release recommendation requires both prompts to complete the full live test set. A candidate must have zero false-ready results and zero provider errors. Eligible prompts are ranked by exact match, p95, and estimated cost. The application can set the selected model and prompt through `AIRSPACE_LLM_MODEL` and `AIRSPACE_PROMPT_VERSION`.

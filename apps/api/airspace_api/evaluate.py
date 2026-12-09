"""Run the route interpreter against the frozen bilingual holdout set."""

import argparse
import asyncio
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import shlex
import sys
from time import perf_counter
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError

from .compare import CompareRequest, resolve_location
from .eval_metrics import recommend, render_markdown, summarize
from .graph import PROJECT_ROOT, GraphSnapshot, load_graph
from .interpret import (
    ALIAS_EVIDENCE, BASELINE_PROMPT_VERSION, PERCENT_EVIDENCE, PROMPT_VERSION, InterpretRequest, interpret_scenario,
)
from .llm import (
    ATTEMPT_TIMEOUT_SECONDS, DEFAULT_MODEL, MAX_ATTEMPTS, RETRY_BACKOFF_SECONDS, RETRY_JITTER_SECONDS,
    RETRYABLE_HTTP_STATUSES, TIMEOUT_SECONDS, AttemptTiming, ModelProvider, ModelReply, ProviderError,
    build_model_provider,
)
from .routing import compare_routes

DATASET = PROJECT_ROOT / "evals/route_intent_holdout.jsonl"
DEFAULT_ENV = PROJECT_ROOT / "apps/api/.env"
PROMPT_VERSIONS = (BASELINE_PROMPT_VERSION, PROMPT_VERSION)
KEY_NAMES = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
PAYG_USD_PER_MILLION = {"gemini-3.5-flash-lite": (0.30, 2.50)}
MIN_INTERVAL_SECONDS = 7.0
MAX_RATE_LIMIT_WAIT_SECONDS = 60.0
DEFAULT_RATE_LIMIT_WAIT_SECONDS = 25.0


class Expected(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "needs_clarification", "unsupported"]
    scenario: CompareRequest | None


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    language: Literal["en", "tr"]
    bucket: str
    request: InterpretRequest
    expected: Expected


def load_cases(data: bytes, graph: GraphSnapshot) -> list[Case]:
    cases: list[Case] = []
    ids: set[str] = set()
    departures = {item.alias for item in graph.summary.locations if item.kind == "vertiport"}
    destinations = {item.alias for item in graph.summary.locations if item.kind == "delivery_site"}
    for line_number, line in enumerate(data.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            case = Case.model_validate_json(line)
        except ValidationError as error:
            raise ValueError(f"Invalid holdout case at line {line_number}: {error}") from error
        if case.id in ids:
            raise ValueError(f"Duplicate holdout case ID: {case.id}")
        current = case.request.current_scenario
        expected = case.expected.scenario
        if (case.request.mode == "refine") != (current is not None):
            raise ValueError(f"Invalid refinement context in {case.id}")
        if (case.expected.status == "ready") != (expected is not None):
            raise ValueError(f"Expected ready status and scenario disagree in {case.id}")
        for scenario in (current, expected):
            if scenario is not None and (scenario.origin not in departures or scenario.destination not in destinations):
                raise ValueError(f"Scenario label is outside the graph catalog in {case.id}")
        if current is not None and expected is not None:
            if (current.origin, current.destination) != (expected.origin, expected.destination):
                raise ValueError(f"Expected refinement changes endpoints in {case.id}")
        cases.append(case)
        ids.add(case.id)
    if Counter(case.language for case in cases) != {"en": 25, "tr": 25}:
        raise ValueError("Expected 50 holdout cases with 25 per language")
    return cases


def load_api_key(path: Path) -> str:
    for key in KEY_NAMES:
        value = os.getenv(key, "").strip()
        if value:
            return value
    values: dict[str, str] = {}
    if path.is_file():
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            key, separator, raw_value = line.strip().removeprefix("export ").partition("=")
            key = key.strip()
            if not separator or key not in KEY_NAMES:
                continue
            try:
                tokens = shlex.split(raw_value.strip(), comments=True)
            except ValueError:
                raise ValueError(f"Invalid API key entry at {path.name}:{line_number}") from None
            if len(tokens) > 1:
                raise ValueError(f"Invalid API key entry at {path.name}:{line_number}")
            if tokens and tokens[0]:
                values[key] = tokens[0].strip()
    return values.get("GEMINI_API_KEY") or values.get("GOOGLE_API_KEY", "")


def fixture_provider(case: Case) -> ModelProvider:
    """Supply ground truth as scripted extraction data to exercise the real validator."""
    text = case.request.text
    extraction = dict.fromkeys(("origin", "destination", "max_extra_distance_pct", "origin_text", "destination_text", "limit_text"))
    extraction.update(status=case.expected.status, language=case.language)
    expected = case.expected.scenario
    if expected is not None:
        limit = expected.max_extra_distance_pct
        limit_quote = next((
            match.group() for match in PERCENT_EVIDENCE.finditer(text)
            if float(next(group for group in match.groups() if group).replace("−", "-").replace(",", ".")) == limit
        ), None)
        extraction.update(max_extra_distance_pct=limit, limit_text=limit_quote)
        if case.request.mode == "new":
            aliases = {match.group().upper(): match.group() for match in ALIAS_EVIDENCE.finditer(text)}
            extraction.update(origin=expected.origin, destination=expected.destination,
                              origin_text=aliases.get(expected.origin), destination_text=aliases.get(expected.destination))

    async def provider(_prompt: str, _context: str, _schema: dict) -> ModelReply:
        return ModelReply(text=json.dumps(extraction), model="scripted-fixture")

    return provider


def estimated_cost(model: str, reply: ModelReply | None) -> float | None:
    prices = PAYG_USD_PER_MILLION.get(model)
    if reply is None or prices is None or reply.input_tokens is None or reply.output_tokens is None:
        return None
    return (reply.input_tokens * prices[0] + reply.output_tokens * prices[1]) / 1_000_000


def route_status(graph: GraphSnapshot, scenario: CompareRequest | None) -> str | None:
    if scenario is None:
        return None
    source = resolve_location(graph, scenario.origin, "vertiport", "origin")
    target = resolve_location(graph, scenario.destination, "delivery_site", "destination")
    comparison = compare_routes(graph.outgoing, source, target, scenario.max_extra_distance_pct)
    if comparison is None:
        return "no_route"
    return "alternative_found" if comparison.alternative is not None else "no_improving_alternative"


async def call_case(case: Case, graph: GraphSnapshot, provider: ModelProvider, model: str, prompt: str) -> tuple[dict, bool, float]:
    reply: ModelReply | None = None
    actual = None
    error_code = None
    provider_failure: ProviderError | None = None
    attempt_timings: list[AttemptTiming] = []
    retry_waits_ms: list[float] = []
    case_started = perf_counter()
    stop_provider = False
    retries = 0

    async def capture(system_prompt: str, context: str, schema: dict) -> ModelReply:
        nonlocal reply
        reply = await provider(system_prompt, context, schema)
        return reply

    for attempt in range(2):
        start = perf_counter()
        try:
            actual, _ = await interpret_scenario(case.request, graph, capture, prompt)
            break
        except ProviderError as error:
            attempt_timings.extend(error.attempts)
            retry_waits_ms.extend(error.retry_waits_ms)
            error_code = error.code
            provider_failure = error
            if error.status_code == 429 or error.code == "provider_rate_limited":
                wait_seconds = error.retry_after_seconds or DEFAULT_RATE_LIMIT_WAIT_SECONDS
                if attempt == 0 and wait_seconds <= MAX_RATE_LIMIT_WAIT_SECONDS:
                    retries += 1
                    error_code = None
                    provider_failure = None
                    wait_started = perf_counter()
                    await asyncio.sleep(wait_seconds)
                    retry_waits_ms.append(round(1000 * (perf_counter() - wait_started), 3))
                    continue
                stop_provider = True
            elif error.code == "provider_unconfigured" or error.upstream_status in {401, 403}:
                stop_provider = True
            break
        except HTTPException as error:
            error_code = error.detail.get("code", f"http_{error.status_code}") if isinstance(error.detail, dict) else f"http_{error.status_code}"
            break

    latency_ms = 1000 * (perf_counter() - case_started)
    if reply is not None:
        attempt_timings.extend(reply.attempts)
        retry_waits_ms.extend(reply.retry_waits_ms)
    scenario = actual.scenario if actual else None
    expected = case.expected.scenario
    row = {
        "case_id": case.id,
        "language": case.language,
        "bucket": case.bucket,
        "mode": case.request.mode,
        "text": case.request.text,
        "expected_status": case.expected.status,
        "expected_scenario": expected.model_dump() if expected else None,
        "actual_status": actual.status if actual else None,
        "actual_scenario": scenario.model_dump() if scenario else None,
        "route_status": route_status(graph, scenario),
        "latency_ms": round(latency_ms, 3),
        "attempts": [asdict(timing) for timing in attempt_timings],
        "retry_waits_ms": retry_waits_ms,
        "input_tokens": reply.input_tokens if reply else None,
        "output_tokens": reply.output_tokens if reply else None,
        "estimated_cost_usd": estimated_cost(model, reply),
        "error_code": error_code,
        "failure_stage": provider_failure.failure_stage if provider_failure else None,
        "upstream_status": provider_failure.upstream_status if provider_failure else None,
        "finish_reason": provider_failure.finish_reason if provider_failure else None,
        "rate_limit_retries": retries,
        "recovered_503": bool(reply and reply.gemini_503_retries),
    }
    return row, stop_provider, start


async def run_cases(
    cases: list[Case],
    graph: GraphSnapshot,
    variants: list[dict],
    api_key: str,
    is_fixture: bool,
    interval: float,
) -> None:
    provider = None if is_fixture else build_model_provider(DEFAULT_MODEL, api_key)
    next_attempt = 0.0
    attempted = 0
    for index, case in enumerate(cases):
        # Pair both prompts per case and alternate their order to reduce timing bias.
        for variant in variants if index % 2 == 0 else reversed(variants):
            if provider is not None:
                await asyncio.sleep(max(0, next_attempt - perf_counter()))
            row, stop, last_attempt = await call_case(
                case, graph, provider or fixture_provider(case), DEFAULT_MODEL, variant["prompt_version"]
            )
            variant["rows"].append(row)
            next_attempt = last_attempt + interval
            attempted += 1
            if not is_fixture and (attempted % 10 == 0 or stop):
                print(f"gemini: {attempted}/{len(cases) * len(variants)} cases evaluated", file=sys.stderr, flush=True)
            if stop:
                return


def write_report(report: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "report.md").write_text(render_markdown(report), encoding="utf-8")


def rerun_command(args: argparse.Namespace, mode: str) -> str:
    command = ["python", "-m", "airspace_api.evaluate"]
    if mode != "live":
        command.append(f"--{mode}")
    if args.limit is not None:
        command.extend(("--limit", str(args.limit)))
    for case_id in args.case_ids or ():
        command.extend(("--case", case_id))
    if args.interval_seconds is not None:
        command.extend(("--interval-seconds", str(args.interval_seconds)))
    return f"cd apps/api && {shlex.join(command)}"


async def evaluate(args: argparse.Namespace) -> int:
    graph = load_graph()
    dataset = DATASET.read_bytes()
    full_cases = load_cases(dataset, graph)
    cases = full_cases[:args.limit]
    if args.case_ids:
        requested = set(args.case_ids)
        missing = requested.difference(case.id for case in full_cases)
        if missing:
            raise ValueError(f"Unknown holdout cases: {', '.join(sorted(missing))}")
        cases = [case for case in full_cases if case.id in requested]
    mode = "preflight" if args.preflight else "fixture" if args.fixture else "live"
    api_key = load_api_key(args.env_file) if mode == "live" else ""
    if mode == "live" and not api_key:
        raise ValueError(
            f"Missing GEMINI_API_KEY or GOOGLE_API_KEY. Set the environment, use {args.env_file}, "
            "or run --preflight without live calls."
        )

    timestamp = datetime.now(UTC)
    output_dir = args.output_dir or PROJECT_ROOT / "evals/results" / timestamp.strftime("%Y%m%dT%H%M%S.%fZ")
    variants = [
        {"name": f"gemini/{prompt}", "model": DEFAULT_MODEL, "prompt_version": prompt, "rows": []}
        for prompt in PROMPT_VERSIONS
    ]
    complete = False
    try:
        if mode != "preflight":
            await run_cases(
                cases, graph, variants, api_key, mode == "fixture",
                MIN_INTERVAL_SECONDS if args.interval_seconds is None else args.interval_seconds,
            )
        complete = all(len(variant["rows"]) == len(cases) for variant in variants)
    finally:
        for variant in variants:
            variant["summary"] = summarize(variant["rows"], expected_count=len(cases))
        report = {
            "dataset": str(DATASET.relative_to(PROJECT_ROOT)),
            "dataset_sha256": sha256(dataset).hexdigest(),
            "graph_version": graph.summary.version,
            "mode": mode,
            "generated_at": timestamp.isoformat(),
            "planned_variants": len(PROMPT_VERSIONS),
            "selected_cases": len(cases),
            "holdout_cases": len(full_cases),
            "recommendation": None,
            "rerun_command": rerun_command(args, mode),
            "pricing": {"as_of": "2026-12-09", "usd_per_million_tokens": PAYG_USD_PER_MILLION},
            "gemini_retry_policy": {
                "total_timeout_seconds": TIMEOUT_SECONDS,
                "attempt_timeout_seconds": ATTEMPT_TIMEOUT_SECONDS,
                "max_attempts": MAX_ATTEMPTS,
                "initial_backoff_seconds": RETRY_BACKOFF_SECONDS,
                "jitter_ceiling_seconds": RETRY_JITTER_SECONDS,
                "retryable_http_statuses": sorted(RETRYABLE_HTTP_STATUSES),
            },
            "variants": variants,
        }
        if mode == "live" and complete and not args.case_ids and len(cases) == len(full_cases):
            report["recommendation"] = recommend(variants)
        write_report(report, output_dir)
        print(f"{mode} report: {output_dir / 'report.md'}", flush=True)

    if mode == "fixture" and any(variant["summary"]["exact_match_rate"] != 1 for variant in variants):
        return 1
    return int(mode == "live" and not complete)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    # Keep the commands printed in earlier Gemini reports usable.
    parser.add_argument("--provider", choices=("gemini",), help=argparse.SUPPRESS)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fixture", action="store_true", help="Exercise the evaluator without contacting any model API.")
    modes.add_argument("--preflight", action="store_true", help="Validate the holdout and write the planned matrix without executing it.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--limit", type=int, help="Evaluate only the first N holdout cases.")
    selection.add_argument("--case", dest="case_ids", action="append", help="Evaluate a holdout case by ID (repeatable).")
    parser.add_argument("--interval-seconds", type=float, help="Set the minimum interval between live calls to the same provider.")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    if args.interval_seconds is not None and (args.interval_seconds < 0 or not isfinite(args.interval_seconds)):
        parser.error("--interval-seconds must be finite and nonnegative")
    try:
        return asyncio.run(evaluate(args))
    except (OSError, ValueError) as error:
        parser.exit(status=2, message=f"Evaluation could not run: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())

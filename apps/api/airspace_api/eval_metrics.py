import json
from collections import Counter
from itertools import groupby
from math import ceil
from operator import itemgetter
from typing import Any

type Row = dict[str, Any]
type Summary = dict[str, Any]

FIELDS = ("origin", "destination", "max_extra_distance_pct")


def is_exact(row: Row) -> bool:
    return (
        row["error_code"] is None
        and row["actual_status"] == row["expected_status"]
        and row["actual_scenario"] == row["expected_scenario"]
    )


def _rate(correct: int, total: int) -> float | None:
    return correct / total if total else None


def _breakdown(rows: list[Row], field: str) -> dict[str, dict]:
    by_value = itemgetter(field)
    breakdown = {}
    for value, group in groupby(sorted(rows, key=by_value), key=by_value):
        cases = list(group)
        count = sum(is_exact(row) for row in cases)
        breakdown[value] = {"attempted": len(cases), "exact_match_count": count, "exact_match_rate": count / len(cases)}
    return breakdown


def _total(rows: list[Row], field: str) -> int | float | None:
    values = [row[field] for row in rows]
    return sum(values) if values and all(value is not None for value in values) else None


def _p95(durations: list[float]) -> float | None:
    return sorted(durations)[ceil(.95 * len(durations)) - 1] if durations else None


def summarize(rows: list[Row], expected_count: int) -> Summary:
    attempted = len(rows)
    expected_ready = [row for row in rows if row["expected_status"] == "ready"]
    actual_ready = [row for row in rows if row["actual_status"] == "ready"]
    expected_clarifications = [row for row in rows if row["expected_status"] == "needs_clarification"]
    exact_matches = sum(is_exact(row) for row in rows)
    false_ready = sum(not is_exact(row) for row in actual_ready)
    return {
        "attempted": attempted,
        "expected_count": expected_count,
        "exact_match_count": exact_matches,
        "exact_match_rate": _rate(exact_matches, attempted),
        "status_accuracy": _rate(sum(row["actual_status"] == row["expected_status"] for row in rows), attempted),
        "field_accuracy": {
            field: _rate(
                sum(
                    row["actual_status"] == "ready"
                    and row["error_code"] is None
                    and (row["actual_scenario"] or {}).get(field) == row["expected_scenario"][field]
                    for row in expected_ready
                ),
                len(expected_ready),
            )
            for field in FIELDS
        },
        "ready_count": len(actual_ready),
        "false_ready_count": false_ready,
        "false_ready_rate": _rate(false_ready, len(actual_ready)),
        "clarification_recall": _rate(
            sum(is_exact(row) for row in expected_clarifications), len(expected_clarifications)
        ),
        "error_count": sum(row["error_code"] is not None for row in rows),
        "recovered_503_count": sum(bool(row.get("recovered_503")) for row in rows),
        "p95_latency_ms": _p95([row["latency_ms"] for row in rows]),
        "input_tokens": _total(rows, "input_tokens"),
        "output_tokens": _total(rows, "output_tokens"),
        "estimated_cost_usd": _total(rows, "estimated_cost_usd"),
        "by_language": _breakdown(rows, "language"),
        "by_bucket": _breakdown(rows, "bucket"),
    }


def recommend(variants: list[dict]) -> str | None:
    eligible = [
        variant for variant in variants
        if (
            variant["summary"]["attempted"] == variant["summary"]["expected_count"] > 0
            and variant["summary"]["false_ready_count"] == 0
            and variant["summary"]["error_count"] == 0
        )
    ]
    if not eligible:
        return None

    def rank(variant: dict) -> tuple:
        summary = variant["summary"]
        cost = summary["estimated_cost_usd"]
        return (
            -summary["exact_match_rate"],
            summary["p95_latency_ms"],
            cost if cost is not None else float("inf"),
            variant["name"],
        )

    return min(eligible, key=rank)["name"]


def _percent(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "—"


def _outcome(status: str | None, scenario: dict | None) -> str:
    return json.dumps({"status": status, "scenario": scenario}, ensure_ascii=False)


def _timing_cell(durations: list[float]) -> str:
    p95 = _p95(durations)
    return f"{len(durations)} / {p95:.0f} ms" if p95 is not None else "—"


def _attempt_timing(variants: list[dict]) -> list[str]:
    timing_rows = []
    for variant in variants:
        rows = variant["rows"]
        timed = [row for row in rows if row.get("attempts")]
        if not timed:
            continue
        first = [row["attempts"][0]["duration_ms"] for row in timed]
        waits = [duration for row in timed for duration in row.get("retry_waits_ms", [])]
        retries = [attempt["duration_ms"] for row in timed for attempt in row["attempts"][1:]]
        deadlines = Counter(
            number
            for row in timed
            for number, attempt in enumerate(row["attempts"], start=1)
            if "deadline" in attempt["outcome"].lower()
        )
        deadline_counts = ", ".join(f"#{number} × {count}" for number, count in sorted(deadlines.items()))
        timing_rows.append(
            f"| {variant['name']} | {len(timed)}/{len(rows)} | {_timing_cell(first)} "
            f"| {_timing_cell(waits)} | {_timing_cell(retries)} | {deadline_counts or '0'} |"
        )
    if not timing_rows:
        return []
    return [
        "",
        "## Attempt timing",
        "",
        "Each phase shows its sample count and p95 duration. Retry waits use elapsed backoff time. Deadline counts identify which attempt was active when the local deadline expired.",
        "",
        "| Variant | Timed cases | First attempt | Retry wait | Subsequent attempts | Local deadlines by attempt |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
        *timing_rows,
    ]


def render_markdown(report: dict) -> str:
    mode = report["mode"]
    lines = [
        "# Route intent evaluation",
        "",
        {
            "live": "Live model run. Latencies are runner-observed wall time, including provider failures.",
            "fixture": "Fixture run. Scripted responses validate the evaluation pipeline and fixture measurements are for testing.",
            "preflight": "Preflight run. Live model responses are pending.",
        }[mode],
        "",
        f"Dataset `{report['dataset']}` · Graph `{report['graph_version']}` · Planned variants {report['planned_variants']}",
    ]
    if digest := report.get("dataset_sha256"):
        lines.append(f"Dataset SHA-256 `{digest}`")
    if policy := report.get("gemini_retry_policy"):
        lines.extend([
            "",
            f"Gemini request budget is {policy['total_timeout_seconds']:g} s total, "
            f"with at most {policy['max_attempts']} attempts of up to {policy['attempt_timeout_seconds']:g} s each.",
        ])
    if report["variants"]:
        lines.extend([
            "",
            "| Variant | Cases | Exact | Departure / destination / limit | Incorrect ready | Clarification recall | Errors | 503 recoveries | p95 | Input / output tokens | Est. USD |",
            "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |",
        ])
        for variant in report["variants"]:
            summary = variant["summary"]
            fields = " / ".join(_percent(summary["field_accuracy"][field]) for field in FIELDS)
            latency = summary["p95_latency_ms"]
            latency_text = f"{latency:.0f} ms" if latency is not None else "—"
            cost = summary["estimated_cost_usd"]
            cost_text = f"${cost:.5f}" if cost is not None else "—"
            tokens = " / ".join(str(summary[field]) if summary[field] is not None else "—" for field in ("input_tokens", "output_tokens"))
            lines.append(
                f"| {variant['name']} (`{variant['model']}`, `{variant['prompt_version']}`) "
                f"| {summary['attempted']}/{summary['expected_count']} | {_percent(summary['exact_match_rate'])} "
                f"| {fields} | {summary['false_ready_count']}/{summary['ready_count']} "
                f"| {_percent(summary['clarification_recall'])} | {summary['error_count']} "
                f"| {summary.get('recovered_503_count', '—')} | {latency_text} "
                f"| {tokens} | {cost_text} |"
            )
        lines.extend([
            "",
            "Field accuracy is calculated on cases expected to be ready. The incorrect-ready count is shown out of all ready responses. USD values are uncached list-price estimates from reported token usage.",
        ])
    selection = report["recommendation"] if mode == "live" else None
    lines.extend([
        "",
        f"**Recommended variant** `{selection}`." if selection else "**Release candidate** A recommendation requires a complete live comparison and a prompt that passes the release checks.",
        "",
        "Release checks require complete case coverage, zero incorrect `ready` decisions, and zero provider errors. Eligible variants are ranked by exact matches, then lower p95 latency and estimated cost.",
    ])
    lines.extend(_attempt_timing(report["variants"]))
    failures = [
        (variant["name"], row)
        for variant in report["variants"]
        for row in variant["rows"]
        if not is_exact(row)
    ][:2]
    if failures:
        lines.extend(["", "## Observed errors"])
        for variant_name, row in failures:
            received = row["error_code"] or _outcome(row["actual_status"], row["actual_scenario"])
            diagnostics = [str(row[field]) for field in ("failure_stage", "upstream_status", "finish_reason") if row.get(field) is not None]
            request_text = " ".join(row["text"].split())
            lines.extend([
                "",
                f"- `{variant_name}` · `{row['case_id']}` · {request_text}",
                f"  - Expected `{_outcome(row['expected_status'], row['expected_scenario'])}`",
                f"  - Received `{received}`",
            ])
            if diagnostics:
                lines.append(f"  - Provider diagnostics `{' / '.join(diagnostics)}`")
    rerun = report.get("rerun_command", "cd apps/api && python -m airspace_api.evaluate")
    lines.extend(["", "## Rerun", "", "```sh", rerun, "```", ""])
    return "\n".join(lines)

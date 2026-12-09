from airspace_api.eval_metrics import recommend, render_markdown, summarize

SCENARIO = {"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10}


def case(**overrides):
    return {
        "case_id": "ready-en",
        "language": "en",
        "bucket": "explicit",
        "mode": "new",
        "text": "Compare V7 to D3 with a 10% limit.",
        "expected_status": "ready",
        "expected_scenario": SCENARIO,
        "actual_status": "ready",
        "actual_scenario": SCENARIO,
        "latency_ms": 100,
        "input_tokens": 12,
        "output_tokens": 7,
        "estimated_cost_usd": 0.00001,
        "error_code": None,
        **overrides,
    }


def test_score_ready_errors_and_missing_metadata():
    clarification = {"expected_status": "needs_clarification", "expected_scenario": None, "bucket": "missing_limit"}
    rows = [
        case(),
        case(case_id="wrong-limit", language="tr", actual_scenario=SCENARIO | {"max_extra_distance_pct": 5}),
        case(case_id="unexpected-ready", **clarification),
        case(case_id="correct-clarification", actual_status="needs_clarification", actual_scenario=None, **clarification),
        case(case_id="provider-timeout", actual_status=None, actual_scenario=None, latency_ms=500,
             input_tokens=None, output_tokens=None, estimated_cost_usd=None, error_code="provider_timeout"),
    ]

    summary = summarize(rows, expected_count=5)

    assert summary["exact_match_count"] == 2
    assert summary["exact_match_rate"] == 2 / 5
    assert summary["status_accuracy"] == 3 / 5
    assert summary["field_accuracy"] == {"origin": 2 / 3, "destination": 2 / 3, "max_extra_distance_pct": 1 / 3}
    assert summary["false_ready_count"] == 2
    assert summary["false_ready_rate"] == 2 / 3
    assert summary["clarification_recall"] == 1 / 2
    assert summary["error_count"] == 1
    assert summary["p95_latency_ms"] == 500
    assert summary["by_language"]["tr"]["exact_match_rate"] == 0
    assert summary["by_bucket"]["missing_limit"]["exact_match_rate"] == 1 / 2
    assert summary["input_tokens"] is None
    assert summary["output_tokens"] is None
    assert summary["estimated_cost_usd"] is None


def test_nearest_rank_p95_and_complete_usage():
    rows = [case(latency_ms=i) for i in range(1, 21)]
    summary = summarize(rows, expected_count=20)

    assert summary["p95_latency_ms"] == 19
    assert summary["input_tokens"] == 240
    assert summary["output_tokens"] == 140
    assert summarize([], expected_count=50)["p95_latency_ms"] is None


def test_recommendation_filters_incomplete_and_unsafe_variants_before_ranking():
    base = summarize([case()], expected_count=1)

    def variant(name, **summary):
        return {"name": name, "summary": base | summary}

    variants = [
        variant("incomplete", expected_count=50, p95_latency_ms=1),
        variant("unsafe", false_ready_count=1, p95_latency_ms=2),
        variant("unreliable", error_count=1, p95_latency_ms=3),
        variant("less-accurate", exact_match_rate=0, p95_latency_ms=4),
        variant("slower", p95_latency_ms=60),
        variant("fast-but-expensive", p95_latency_ms=50, estimated_cost_usd=0.01),
        variant("fast-and-cheap", p95_latency_ms=50, estimated_cost_usd=0.001),
    ]

    assert recommend(variants) == "fast-and-cheap"
    assert recommend(variants[:3]) is None


def test_markdown_labels_fixtures_and_includes_observed_errors():
    rows = [case(actual_scenario=SCENARIO | {"max_extra_distance_pct": 5})]
    variant = {"name": "fixture-one", "model": "scripted", "prompt_version": "v1", "summary": summarize(rows, 1), "rows": rows}
    report = {
        "mode": "fixture", "dataset": "holdout.jsonl", "graph_version": "graph-v1", "planned_variants": 4,
        "variants": [variant], "recommendation": "fixture-one", "rerun_command": "python -m airspace_api.evaluate",
    }

    markdown = render_markdown(report)

    assert "Fixture run" in markdown
    assert "Recommended variant" not in markdown
    assert "## Attempt timing" not in markdown
    assert "## Observed errors" in markdown
    assert '"max_extra_distance_pct": 10' in markdown
    assert '"max_extra_distance_pct": 5' in markdown
    assert "python -m airspace_api.evaluate" in markdown


def test_markdown_separates_first_attempt_retry_wait_and_active_deadline():
    initial_deadline = case(
        case_id="first-deadline",
        attempts=[{"duration_ms": 12000, "http_status": None, "outcome": "local_deadline"}],
        retry_waits_ms=[],
    )
    retry_deadline = case(
        case_id="retry-deadline",
        attempts=[
            {"duration_ms": 570, "http_status": 503, "outcome": "http"},
            {"duration_ms": 10000, "http_status": None, "outcome": "local_deadline"},
        ],
        retry_waits_ms=[510],
    )
    successful_retry = case(
        case_id="retry-succeeded",
        attempts=[
            {"duration_ms": 90, "http_status": 429, "outcome": "http"},
            {"duration_ms": 530, "http_status": 200, "outcome": "ok"},
        ],
        retry_waits_ms=[320],
    )
    variants = []
    for name, rows in (
        ("gemini/baseline", [initial_deadline, retry_deadline, successful_retry]),
        ("gemini/v1", [initial_deadline, case()]),
        ("legacy", [case()]),
    ):
        variants.append({
            "name": name,
            "model": "gemini",
            "prompt_version": name,
            "summary": summarize(rows, len(rows)),
            "rows": rows,
        })
    report = {
        "mode": "live",
        "dataset": "holdout.jsonl",
        "graph_version": "graph-v1",
        "planned_variants": 3,
        "variants": variants,
        "recommendation": None,
    }

    markdown = render_markdown(report)
    timing = markdown.split("## Attempt timing", 1)[1]

    assert "| gemini/baseline | 3/3 | 3 / 12000 ms | 2 / 510 ms | 2 / 10000 ms | #1 × 1, #2 × 1 |" in timing
    assert "| gemini/v1 | 1/2 | 1 / 12000 ms | — | — | #1 × 1 |" in timing
    assert "| legacy |" not in timing

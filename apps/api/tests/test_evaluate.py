import argparse
import asyncio
import json

import pytest

from airspace_api import evaluate


def test_full_fixture_matrix_reuses_the_interpreter_without_a_live_provider(tmp_path, monkeypatch):
    def unexpected_provider(*args):
        raise AssertionError("A fixture should not construct a live provider")

    monkeypatch.setattr(evaluate, "build_model_provider", unexpected_provider)
    args = argparse.Namespace(
        fixture=True, preflight=False, limit=None, case_ids=None,
        interval_seconds=None, env_file=tmp_path / ".env", output_dir=tmp_path / "results",
    )

    assert asyncio.run(evaluate.evaluate(args)) == 0

    report = json.loads((args.output_dir / "report.json").read_text(encoding="utf-8"))
    assert report["mode"] == "fixture"
    assert report["recommendation"] is None
    assert len(report["variants"]) == report["planned_variants"] == 2
    for variant in report["variants"]:
        assert variant["summary"]["exact_match_count"] == variant["summary"]["attempted"] == 50
        assert variant["summary"]["estimated_cost_usd"] is None
        assert variant["summary"]["false_ready_count"] == 0


@pytest.mark.parametrize("limit,case_ids,can_recommend", [(None, None, True), (1, None, False), (None, ["tr-19"], False)])
def test_gemini_live_selection_requires_the_full_holdout(tmp_path, monkeypatch, limit, case_ids, can_recommend):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    run_cases = evaluate.run_cases

    async def run_scripted_cases(cases, graph, variants, api_key, is_fixture, interval):
        assert api_key == "fake-gemini-key"
        assert not is_fixture
        await run_cases(cases, graph, variants, api_key, True, interval)

    monkeypatch.setattr(evaluate, "run_cases", run_scripted_cases)
    args = argparse.Namespace(
        fixture=False, preflight=False, limit=limit, case_ids=case_ids,
        interval_seconds=0, env_file=tmp_path / ".env", output_dir=tmp_path / "results",
    )

    assert asyncio.run(evaluate.evaluate(args)) == 0

    report = json.loads((args.output_dir / "report.json").read_text(encoding="utf-8"))
    assert report["mode"] == "live"
    assert (report["recommendation"] is not None) == can_recommend
    if case_ids:
        assert [row["case_id"] for row in report["variants"][0]["rows"]] == case_ids

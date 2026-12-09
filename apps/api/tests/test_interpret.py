import json

import pytest
from fastapi.testclient import TestClient

from airspace_api.llm import ModelReply, get_model_provider
from airspace_api.main import app


SCENARIO = {"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10}


@pytest.fixture
def client():
    original_overrides = dict(app.dependency_overrides)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)


def extraction(**changes):
    return {
        "status": "ready",
        "language": "en",
        "origin": "V7",
        "destination": "D3",
        "max_extra_distance_pct": 10,
        "origin_text": "V7",
        "destination_text": "D3",
        "limit_text": "10%",
        **changes,
    }


def stub_model(payload):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    calls = []

    async def model(system_prompt, user_text, schema):
        calls.append((system_prompt, user_text, schema))
        return ModelReply(text=text, model="test-model")

    app.dependency_overrides[get_model_provider] = lambda: model
    return calls


@pytest.mark.parametrize(
    ("text", "language", "limit_text"),
    [
        ("Find a quieter route from V7 to D3 with at most 10% extra distance.", "en", "10%"),
        ("V7’den D3’e daha sessiz bir rota bul, en fazla %10 uzasın.", "tr", "%10"),
        ("Find a quieter route from V7 to D3 with up to 10 percent extra distance.", "en", "10 percent"),
        ("V7’den D3’e daha sessiz bir rota bul, en fazla yüzde 10 uzasın.", "tr", "yüzde 10"),
    ],
)
def test_bilingual_requests_return_the_same_scenario(client, monkeypatch, text, language, limit_text):
    monkeypatch.delenv("AIRSPACE_PROMPT_VERSION", raising=False)
    calls = stub_model(extraction(language=language, limit_text=limit_text))

    response = client.post("/api/interpret", json={"text": text})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["mode"] == "new"
    assert body["scenario"] == SCENARIO
    assert body["evidence"] == {"origin": "V7", "destination": "D3", "max_extra_distance_pct": limit_text}
    assert body["model"] == "test-model"
    assert body["prompt_version"] == "route-intent-baseline-v0"
    assert len(calls) == 1


def test_refinement_changes_only_the_distance_allowance(client):
    calls = stub_model(extraction(
        language="tr",
        origin=None,
        destination=None,
        max_extra_distance_pct=5,
        origin_text=None,
        destination_text=None,
        limit_text="%5",
    ))

    response = client.post("/api/interpret", json={
        "text": "%5’e indir",
        "mode": "refine",
        "current_scenario": SCENARIO,
    })

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["mode"] == "refine"
    assert body["scenario"] == SCENARIO | {"max_extra_distance_pct": 5}
    assert body["evidence"]["max_extra_distance_pct"] == "%5"
    assert len(calls) == 1
    comparison = client.post("/api/compare", json=body["scenario"])
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["status"] == "no_improving_alternative"


def test_refinement_cannot_apply_endpoint_changes_proposed_by_model(client):
    stub_model(extraction(
        origin="V6",
        destination="D4",
        max_extra_distance_pct=5,
        origin_text=None,
        destination_text=None,
        limit_text="%5",
    ))

    response = client.post("/api/interpret", json={
        "text": "%5’e indir",
        "mode": "refine",
        "current_scenario": SCENARIO,
    })

    assert response.status_code == 200, response.text
    body = response.json()
    if body["status"] == "ready":
        assert body["scenario"] == SCENARIO | {"max_extra_distance_pct": 5}
    else:
        assert body["status"] in {"needs_clarification", "unsupported"}
        assert body["scenario"] is None


@pytest.mark.parametrize("scenario", [None, SCENARIO | {"origin": "V99"}])
def test_refinement_requires_valid_current_scenario_before_calling_model(client, scenario):
    calls = stub_model(extraction())

    response = client.post("/api/interpret", json={
        "text": "%5’e indir",
        "mode": "refine",
        "current_scenario": scenario,
    })

    assert response.status_code == 422, response.text
    assert calls == []


@pytest.mark.parametrize(
    "changes",
    [
        {"limit_text": "25%", "max_extra_distance_pct": 25},
        {"max_extra_distance_pct": 25},
        {"origin": "V6"},
    ],
)
def test_unverified_evidence_requests_clarification(client, changes):
    stub_model(extraction(**changes))

    response = client.post("/api/interpret", json={"text": "V7 to D3 with at most 10% extra distance."})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "needs_clarification"
    assert response.json()["scenario"] is None


@pytest.mark.parametrize("text", [
    "V7 to D3, up to 100% extra distance.",
    "V70 to D3, up to 10% extra distance.",
    "V7 to D3, up to −10% extra distance.",
])
def test_evidence_cannot_be_clipped_from_a_different_value(client, text):
    stub_model(extraction())

    response = client.post("/api/interpret", json={"text": text})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "needs_clarification"
    assert response.json()["scenario"] is None


def test_unsupported_request_has_no_routable_scenario(client):
    stub_model(extraction(
        status="unsupported",
        origin=None,
        destination=None,
        max_extra_distance_pct=None,
        origin_text=None,
        destination_text=None,
        limit_text=None,
    ))

    response = client.post("/api/interpret", json={"text": "Show live wind speed."})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "unsupported"
    assert response.json()["scenario"] is None


def test_malformed_model_output_is_reported_as_provider_failure(client):
    stub_model("not JSON")

    response = client.post("/api/interpret", json={"text": "V7 to D3, up to 10% extra distance."})

    assert response.status_code == 502, response.text


def test_comparison_survives_without_a_configured_provider(client, monkeypatch):
    for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AIRSPACE_LLM_MODEL"):
        monkeypatch.delenv(key, raising=False)

    response = client.post("/api/interpret", json={"text": "V7 to D3, up to 10% extra distance."})
    assert response.status_code == 503, response.text

    comparison = client.post("/api/compare", json=SCENARIO)
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["status"] == "alternative_found"

import json

from fastapi.testclient import TestClient

from airspace_api import budget, main
from airspace_api.graph import load_graph
from airspace_api.llm import AttemptTiming, ModelReply, get_model_provider
from airspace_api.main import create_app


def test_built_frontend_and_api_share_an_origin(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('app')", encoding="utf-8")
    (tmp_path / "index.html").write_text('<script src="/assets/app.js"></script>', encoding="utf-8")

    with TestClient(create_app(tmp_path)) as client:
        index = client.get("/")
        assert index.status_code == 200 and "/assets/app.js" in index.text
        assert index.headers["cache-control"] == "no-cache"
        assert client.head("/").status_code == 200
        assert client.get("/assets/app.js").text == "console.log('app')"
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/api/graph").json()["version"] == "singapore-graph2-v1"
        assert client.get("/api/missing").status_code == 404
        assert client.post("/api/missing", json={}).status_code == 404


def test_startup_uses_configured_graph_and_outline(tmp_path, monkeypatch):
    graph = load_graph()
    assets = tmp_path / "demo"
    assets.mkdir()
    manifest = assets / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    outline = assets / "outline.geojson"
    outline.write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")
    monkeypatch.setenv("AIRSPACE_GRAPH_MANIFEST", "demo/manifest.json")
    monkeypatch.setenv("AIRSPACE_MAP_OUTLINE", "demo/outline.geojson")
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)

    def selected_graph(*, manifest_path):
        assert manifest_path == manifest
        return graph

    monkeypatch.setattr(main, "load_graph", selected_graph)
    with TestClient(create_app(tmp_path / "missing-web-dist")) as client:
        assert client.get("/healthz").status_code == 200
        response = client.get("/api/map/outline")
        assert response.headers["content-type"] == "application/geo+json"
        assert response.json() == {"type": "FeatureCollection", "features": []}


def test_quota_preserves_manual_comparison_and_logs_without_request_text(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AIRSPACE_APP_VERSION", "release-123")
    monkeypatch.setenv("AIRSPACE_LLM_REQUESTS_PER_MINUTE", "1")
    monkeypatch.setenv("AIRSPACE_LLM_REQUESTS_PER_DAY", "1")
    monkeypatch.delenv("AIRSPACE_PROMPT_VERSION", raising=False)
    time = 0.0
    monkeypatch.setattr(budget, "monotonic", lambda: time)
    app = create_app(tmp_path)
    model_calls = []

    async def fake_model(system_prompt, context, schema):
        model_calls.append(context)
        return ModelReply(
            text=json.dumps({
                "status": "ready", "language": "en", "origin": "V7", "destination": "D3",
                "max_extra_distance_pct": 10, "origin_text": "V7", "destination_text": "D3", "limit_text": "10%",
            }),
            model="fixture-model", attempts=(AttemptTiming(100, 200, "http"),),
        )

    app.dependency_overrides[get_model_provider] = lambda: fake_model
    text = "V7 to D3 with at most 10% extra distance, private example marker."

    with TestClient(app) as client:
        invalid = client.post("/api/interpret", json={"text": text, "mode": "refine"})
        assert invalid.status_code == 422
        first = client.post("/api/interpret", json={"text": text})
        assert first.status_code == 200 and first.json()["status"] == "ready"
        blocked = client.post("/api/interpret", json={"text": text})
        assert blocked.status_code == 429
        assert blocked.json()["detail"]["code"] == "interpretation_rate_limited"
        assert blocked.headers["retry-after"] == "86400"
        assert client.post("/api/compare", json=first.json()["scenario"]).json()["status"] == "alternative_found"
        time = 60.0
        assert client.post("/api/interpret", json={"text": text}).headers["retry-after"] == "86340"
        time = 86_400.0
        assert client.post("/api/interpret", json={"text": text}).status_code == 200

    output = capsys.readouterr().out
    assert "private example marker" not in output
    assert len(model_calls) == 2
    events = [json.loads(line) for line in output.splitlines()]
    assert [(record["status_code"], record["error_code"]) for record in events] == [
        (422, "missing_current_scenario"), (200, None), (429, "interpretation_rate_limited"),
        (429, "interpretation_rate_limited"), (200, None),
    ]
    assert all(record["event"] == "interpretation_request" for record in events)
    assert all(record["app_version"] == "release-123" for record in events)
    assert all(record["graph_version"] == "singapore-graph2-v1" for record in events)
    assert all(record["prompt_version"] == "route-intent-baseline-v0" for record in events)
    assert all(record["latency_ms"] >= 0 for record in events)
    assert events[1]["model"] == "fixture-model"
    assert events[1]["outcome"] == "ready" and events[1]["provider_attempts"] == 1

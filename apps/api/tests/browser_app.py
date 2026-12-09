"""Serve the real browser-test app with scripted responses at the model boundary."""

import json

from airspace_api.llm import ModelReply, ProviderError, get_model_provider
from airspace_api.main import app


async def model_fixture(_system_prompt: str, context_json: str, _schema: dict) -> ModelReply:
    context = json.loads(context_json)
    text = context["text"]
    if text == "Simulate interpreter outage":
        raise ProviderError(status_code=503, code="provider_unconfigured")

    result = {
        "status": "ready",
        "language": "tr",
        "origin": None,
        "destination": None,
        "max_extra_distance_pct": 5,
        "origin_text": None,
        "destination_text": None,
        "limit_text": "%5",
    }
    if text == "From V7 to D3, keep extra distance to 10%.":
        assert context["mode"] == "new"
        result.update(
            language="en", origin="V7", destination="D3", max_extra_distance_pct=10,
            origin_text="V7", destination_text="D3", limit_text="10%",
        )
    elif text == "V7’den D3’e en fazla %10 ek mesafeyle bir rota bul.":
        assert context["mode"] == "new"
        result.update(
            origin="V7", destination="D3", max_extra_distance_pct=10,
            origin_text="V7", destination_text="D3", limit_text="%10",
        )
    elif text == "%5’e indir":
        assert context["mode"] == "refine"
        assert context["current_scenario"] == {
            "origin": "V7", "destination": "D3", "max_extra_distance_pct": 10,
        }
    else:
        raise AssertionError(f"Unrecognized browser test input: {text}")

    return ModelReply(text=json.dumps(result), model="browser-fixture")


app.dependency_overrides[get_model_provider] = lambda: model_fixture

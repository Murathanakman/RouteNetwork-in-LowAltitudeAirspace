import asyncio
import json

import httpx2
import pytest

from airspace_api import llm
from airspace_api.llm import DEFAULT_MODEL, ProviderError, build_model_provider, get_model_provider

SCHEMA = {
    "type": "object",
    "properties": {"status": {"type": "string"}},
    "required": ["status"],
    "additionalProperties": False,
}
SYSTEM_PROMPT = "Extract the scenario."
USER_TEXT = "%5’e indir"


@pytest.fixture(autouse=True)
def clean_model_env(monkeypatch):
    for name in ("AIRSPACE_LLM_MODEL", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def mock_transport(monkeypatch, handler):
    original = httpx2.AsyncClient
    clients = []

    def client(**kwargs):
        instance = original(transport=httpx2.MockTransport(handler), **kwargs)
        clients.append(instance)
        return instance

    monkeypatch.setattr(httpx2, "AsyncClient", client)
    return clients


def capture_retry_delays(monkeypatch):
    delays = []

    async def sleep(seconds):
        delays.append(seconds)

    monkeypatch.setattr(llm, "sleep", sleep)
    return delays


def interpret():
    return asyncio.run(get_model_provider()(SYSTEM_PROMPT, USER_TEXT, SCHEMA))


def test_gemini_uses_native_schema_and_extracts_answer(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fixture-key")
    calls = []

    def reply(request):
        calls.append(request)
        assert request.method == "POST"
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.url.path == f"/v1beta/models/{DEFAULT_MODEL}:generateContent"
        assert not request.url.query
        assert request.headers["x-goog-api-key"] == "fixture-key"
        payload = json.loads(request.content)
        assert payload["systemInstruction"]["parts"] == [{"text": SYSTEM_PROMPT}]
        assert payload["contents"] == [{"role": "user", "parts": [{"text": USER_TEXT}]}]
        assert payload["generationConfig"]["responseJsonSchema"] == SCHEMA
        assert payload["generationConfig"]["responseMimeType"] == "application/json"
        return httpx2.Response(200, json={
            "candidates": [{
                "finishReason": "STOP",
                "content": {"parts": [
                    {"text": "private thought", "thought": True},
                    {"text": '{"status":"ready"}'},
                ]},
            }],
            "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20, "thoughtsTokenCount": 30},
        })

    mock_transport(monkeypatch, reply)
    result = interpret()
    assert result.model == DEFAULT_MODEL
    assert result.text == '{"status":"ready"}'
    assert (result.input_tokens, result.output_tokens) == (100, 50)
    assert result.gemini_503_retries == 0
    assert len(calls) == 1
    assert [(attempt.http_status, attempt.outcome) for attempt in result.attempts] == [(200, "http")]
    assert result.attempts[0].duration_ms >= 0
    assert result.retry_waits_ms == ()


def test_gemini_uses_configured_model_and_key_precedence(monkeypatch):
    monkeypatch.setenv("AIRSPACE_LLM_MODEL", " gemini-fixture-model ")
    monkeypatch.setenv("GEMINI_API_KEY", " fixture-key ")
    monkeypatch.setenv("GOOGLE_API_KEY", "fallback-key")

    def reply(request):
        assert request.url.path == "/v1beta/models/gemini-fixture-model:generateContent"
        assert request.headers["x-goog-api-key"] == "fixture-key"
        return httpx2.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
            "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 55},
        })

    mock_transport(monkeypatch, reply)
    result = interpret()
    assert result.model == "gemini-fixture-model"
    assert result.text == '{"status":"ready"}'
    assert (result.input_tokens, result.output_tokens) == (120, 55)


def test_explicit_model_provider_uses_its_supplied_credentials(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "runtime-key")

    def reply(request):
        assert request.url.path == "/v1beta/models/gemini-eval-model:generateContent"
        assert request.headers["x-goog-api-key"] == "eval-key"
        return httpx2.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
        })

    mock_transport(monkeypatch, reply)
    provider = build_model_provider("gemini-eval-model", " eval-key ")
    assert asyncio.run(provider(SYSTEM_PROMPT, USER_TEXT, SCHEMA)).model == "gemini-eval-model"


def test_missing_key_fails_only_when_provider_is_called():
    with pytest.raises(ProviderError) as error:
        interpret()
    assert (error.value.status_code, error.value.code) == (503, "provider_unconfigured")
    assert error.value.failure_stage == "configuration"


@pytest.mark.parametrize(
    ("upstream_status", "body", "status", "code", "stage", "reason"),
    [
        (429, {}, 429, "provider_rate_limited", "http", None),
        (408, {}, 504, "provider_timeout", "http", None),
        (504, {}, 504, "provider_timeout", "http", None),
        (403, {"error": "upstream credential details"}, 502, "provider_failed", "http", None),
        (200, {"candidates": [{"finishReason": "MAX_TOKENS"}]}, 502, "provider_failed", "response_extraction", "MAX_TOKENS"),
        (200, {"candidates": [{"finishReason": "private upstream data"}]}, 502, "provider_failed", "response_extraction", None),
        (200, {"candidates": []}, 502, "provider_failed", "response_extraction", None),
    ],
)
def test_provider_errors_are_normalized(monkeypatch, upstream_status, body, status, code, stage, reason):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    requests = []

    def reply(request):
        requests.append(request)
        return httpx2.Response(upstream_status, json=body)

    mock_transport(monkeypatch, reply)

    with pytest.raises(ProviderError) as error:
        interpret()
    assert (error.value.status_code, error.value.code) == (status, code)
    assert (error.value.upstream_status, error.value.failure_stage, error.value.finish_reason) == (
        upstream_status, stage, reason,
    )
    assert str(error.value) == code
    expected_attempts = llm.MAX_ATTEMPTS if upstream_status in {408, 504} else 1
    assert len(requests) == expected_attempts
    assert [(attempt.http_status, attempt.outcome) for attempt in error.value.attempts] == [
        (upstream_status, "http"),
    ] * expected_attempts
    assert len(delays) == len(error.value.retry_waits_ms) == expected_attempts - 1


def test_transport_timeout_is_normalized(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)

    def timeout(request):
        raise httpx2.ReadTimeout("fixture", request=request)

    mock_transport(monkeypatch, timeout)
    with pytest.raises(ProviderError) as error:
        interpret()
    assert (error.value.status_code, error.value.code) == (504, "provider_timeout")
    assert error.value.failure_stage == "deadline"
    assert [(attempt.http_status, attempt.outcome) for attempt in error.value.attempts] == [
        (None, "deadline"),
    ] * llm.MAX_ATTEMPTS
    assert len(delays) == len(error.value.retry_waits_ms) == llm.MAX_ATTEMPTS - 1


def test_connection_error_has_sanitized_transport_stage(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")

    def fail(request):
        raise httpx2.ConnectError("private transport data", request=request)

    mock_transport(monkeypatch, fail)
    with pytest.raises(ProviderError) as error:
        interpret()
    assert (error.value.status_code, error.value.code, error.value.failure_stage) == (
        502, "provider_failed", "transport",
    )
    assert str(error.value) == "provider_failed"
    assert [(attempt.http_status, attempt.outcome) for attempt in error.value.attempts] == [(None, "transport")]


def test_retry_after_is_carried_to_the_evaluator(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    mock_transport(monkeypatch, lambda request: httpx2.Response(429, headers={"Retry-After": "8"}))

    with pytest.raises(ProviderError) as error:
        interpret()

    assert error.value.upstream_status == 429
    assert error.value.retry_after_seconds == 8


def test_gemini_retries_one_503_on_the_same_client(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    requests = []

    def reply(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx2.Response(503, headers={"Retry-After": "2.5"})
        return httpx2.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
        })

    clients = mock_transport(monkeypatch, reply)

    result = interpret()

    assert result.text == '{"status":"ready"}'
    assert result.gemini_503_retries == 1
    assert len(clients) == 1
    assert len(requests) == 2
    assert requests[0].url == requests[1].url
    assert requests[0].content == requests[1].content
    assert len(delays) == 1
    assert delays[0] >= 2.5
    assert [(attempt.http_status, attempt.outcome) for attempt in result.attempts] == [(503, "http"), (200, "http")]
    assert len(result.retry_waits_ms) == 1
    assert result.retry_waits_ms[0] >= 0


def test_gemini_stops_after_three_attempts_with_exponential_backoff(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    requests = []

    def unavailable(request):
        requests.append(request)
        return httpx2.Response(503)

    mock_transport(monkeypatch, unavailable)

    with pytest.raises(ProviderError) as error:
        interpret()

    assert len(requests) == 3
    assert len(delays) == 2
    assert 1.0 <= delays[0] <= 1.25
    assert 2.0 <= delays[1] <= 2.25
    assert (error.value.status_code, error.value.upstream_status, error.value.failure_stage) == (502, 503, "http")
    assert [attempt.http_status for attempt in error.value.attempts] == [503, 503, 503]
    assert len(error.value.retry_waits_ms) == 2


def test_gemini_skips_503_retry_when_retry_after_exceeds_deadline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    requests = []

    def unavailable(request):
        requests.append(request)
        return httpx2.Response(503, headers={"Retry-After": str(llm.TIMEOUT_SECONDS + 1)})

    mock_transport(monkeypatch, unavailable)

    with pytest.raises(ProviderError) as error:
        interpret()

    assert len(requests) == 1
    assert delays == []
    assert (error.value.status_code, error.value.upstream_status, error.value.failure_stage) == (502, 503, "http")
    assert [attempt.http_status for attempt in error.value.attempts] == [503]
    assert error.value.retry_waits_ms == ()


@pytest.mark.parametrize("first_status", [None, 408, 504])
def test_gemini_recovers_after_a_timeout_on_the_same_client(monkeypatch, first_status):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    attempts = []

    def reply(request):
        attempts.append(request)
        if len(attempts) == 1:
            if first_status is None:
                raise httpx2.ReadTimeout("fixture", request=request)
            return httpx2.Response(first_status)
        return httpx2.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
        })

    clients = mock_transport(monkeypatch, reply)

    result = interpret()

    assert result.text == '{"status":"ready"}'
    assert result.gemini_503_retries == 0
    assert len(clients) == 1
    assert len(attempts) == 2
    assert len(delays) == len(result.retry_waits_ms) == 1
    assert [(attempt.http_status, attempt.outcome) for attempt in result.attempts] == [
        (first_status, "deadline" if first_status is None else "http"), (200, "http"),
    ]


def test_gemini_counts_two_prior_503s_on_third_attempt_success(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    attempts = []

    def reply(request):
        attempts.append(request)
        if len(attempts) < 3:
            return httpx2.Response(503)
        return httpx2.Response(200, json={
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
        })

    clients = mock_transport(monkeypatch, reply)
    result = interpret()

    assert result.gemini_503_retries == 2
    assert len(clients) == 1
    assert len(attempts) == 3
    assert len(delays) == len(result.retry_waits_ms) == 2
    assert [attempt.http_status for attempt in result.attempts] == [503, 503, 200]


def test_gemini_retries_share_one_total_deadline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    attempts = []

    async def run():
        loop = asyncio.get_running_loop()
        real_time = loop.time
        elapsed = 0.0
        monkeypatch.setattr(loop, "time", lambda: real_time() + elapsed)

        async def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds

        async def reply(request):
            nonlocal elapsed
            attempts.append(request)
            if len(attempts) < 3:
                elapsed += 9.0
                return httpx2.Response(503)
            # The third attempt is under 10 seconds on its own but over the combined budget.
            elapsed += 9.5
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            return httpx2.Response(200, json={
                "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
            })

        monkeypatch.setattr(llm, "sleep", sleep)
        mock_transport(monkeypatch, reply)
        return await get_model_provider()(SYSTEM_PROMPT, USER_TEXT, SCHEMA)

    with pytest.raises(ProviderError) as error:
        asyncio.run(run())

    assert len(attempts) == 3
    assert (error.value.status_code, error.value.code, error.value.failure_stage) == (
        504, "provider_timeout", "deadline",
    )
    assert [(attempt.http_status, attempt.outcome) for attempt in error.value.attempts] == [
        (503, "http"), (503, "http"), (None, "deadline"),
    ]
    assert [attempt.duration_ms for attempt in error.value.attempts] == pytest.approx([9000, 9000, 9500], abs=50)
    assert len(error.value.retry_waits_ms) == 2
    assert error.value.retry_waits_ms[0] >= 1000


def test_gemini_limits_each_attempt_before_the_total_deadline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    delays = capture_retry_delays(monkeypatch)
    attempts = []

    async def run():
        loop = asyncio.get_running_loop()
        real_time = loop.time
        elapsed = 0.0
        monkeypatch.setattr(loop, "time", lambda: real_time() + elapsed)

        async def reply(request):
            nonlocal elapsed
            attempts.append(request)
            if len(attempts) == 1:
                elapsed += llm.ATTEMPT_TIMEOUT_SECONDS + 1
                await asyncio.sleep(0)
                await asyncio.sleep(0)
            return httpx2.Response(200, json={
                "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"status":"ready"}'}]}}],
            })

        mock_transport(monkeypatch, reply)
        return await get_model_provider()(SYSTEM_PROMPT, USER_TEXT, SCHEMA)

    result = asyncio.run(run())

    assert result.text == '{"status":"ready"}'
    assert len(attempts) == 2
    assert len(delays) == 1
    assert [(attempt.http_status, attempt.outcome) for attempt in result.attempts] == [
        (None, "deadline"), (200, "http"),
    ]


def test_gemini_captures_retry_wait_cancelled_by_deadline(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fixture-key")
    mock_transport(monkeypatch, lambda request: httpx2.Response(503))

    async def run():
        loop = asyncio.get_running_loop()
        real_time = loop.time
        elapsed = 0.0
        monkeypatch.setattr(loop, "time", lambda: real_time() + elapsed)

        async def sleep(seconds):
            nonlocal elapsed
            elapsed += llm.TIMEOUT_SECONDS + 1
            await asyncio.sleep(0)
            await asyncio.sleep(0)

        monkeypatch.setattr(llm, "sleep", sleep)
        return await get_model_provider()(SYSTEM_PROMPT, USER_TEXT, SCHEMA)

    with pytest.raises(ProviderError) as error:
        asyncio.run(run())

    assert error.value.failure_stage == "deadline"
    assert [(attempt.http_status, attempt.outcome) for attempt in error.value.attempts] == [(503, "http")]
    assert len(error.value.retry_waits_ms) == 1
    assert error.value.retry_waits_ms[0] >= (llm.TIMEOUT_SECONDS + 1) * 1000

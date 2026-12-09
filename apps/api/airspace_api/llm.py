from asyncio import CancelledError, get_running_loop, sleep, timeout_at
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from math import isfinite
from os import getenv
from random import uniform
from typing import Literal
from urllib.parse import quote

import httpx2

TIMEOUT_SECONDS = 30.0
ATTEMPT_TIMEOUT_SECONDS = 10.0
MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0
RETRY_JITTER_SECONDS = 0.25
RETRYABLE_HTTP_STATUSES = frozenset({408, 503, 504})
MAX_OUTPUT_TOKENS = 768
DEFAULT_MODEL = "gemini-3.5-flash-lite"
KNOWN_INCOMPLETE_FINISH_REASONS = frozenset({
    "MAX_TOKENS", "CONTINUATION", "SAFETY", "RECITATION", "LANGUAGE", "OTHER",
    "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "MALFORMED_RESPONSE",
})


@dataclass(frozen=True, slots=True)
class AttemptTiming:
    duration_ms: float
    http_status: int | None
    outcome: Literal["http", "deadline", "transport", "cancelled"]


@dataclass(frozen=True, slots=True)
class ModelReply:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    gemini_503_retries: int = 0
    attempts: tuple[AttemptTiming, ...] = ()
    retry_waits_ms: tuple[float, ...] = ()


type ModelProvider = Callable[[str, str, dict], Awaitable[ModelReply]]
type FailureStage = Literal["configuration", "deadline", "transport", "http", "response_extraction"]


class ProviderError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        *,
        retry_after_seconds: float | None = None,
        upstream_status: int | None = None,
        failure_stage: FailureStage | None = None,
        finish_reason: str | None = None,
        attempts: tuple[AttemptTiming, ...] = (),
        retry_waits_ms: tuple[float, ...] = (),
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.retry_after_seconds = retry_after_seconds
        self.upstream_status = upstream_status
        self.failure_stage = failure_stage
        self.finish_reason = finish_reason if finish_reason in KNOWN_INCOMPLETE_FINISH_REASONS else None
        self.attempts = attempts
        self.retry_waits_ms = retry_waits_ms


def _gemini_text(body: dict, upstream_status: int) -> str:
    candidate = body["candidates"][0]
    reason = candidate["finishReason"]
    if reason != "STOP":
        raise ProviderError(
            502, "provider_failed", upstream_status=upstream_status, failure_stage="response_extraction",
            finish_reason=reason if isinstance(reason, str) else None,
        )
    return "".join(
        part["text"] for part in candidate["content"]["parts"] if "text" in part and not part.get("thought")
    )


def _token_count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _token_usage(body: dict) -> tuple[int | None, int | None]:
    usage = body.get("usageMetadata")
    if not isinstance(usage, dict):
        return None, None
    generated = _token_count(usage.get("candidatesTokenCount"))
    thinking = _token_count(usage.get("thoughtsTokenCount", 0))
    output = generated + thinking if generated is not None and thinking is not None else None
    return _token_count(usage.get("promptTokenCount")), output


def _retry_after(header: str) -> float | None:
    try:
        seconds = float(header)
    except ValueError:
        return None
    return seconds if isfinite(seconds) and seconds >= 0 else None


async def _interpret(system_prompt: str, text: str, schema: dict, *, model: str, key: str) -> ModelReply:
    if not key:
        raise ProviderError(503, "provider_unconfigured", failure_stage="configuration")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:generateContent"
    headers = {"x-goog-api-key": key}
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
        },
    }
    loop = get_running_loop()
    deadline = loop.time() + TIMEOUT_SECONDS
    budget = timeout_at(deadline)
    attempts: list[AttemptTiming] = []
    retry_waits_ms: list[float] = []

    def failure(status: int, code: str, **diagnostics) -> ProviderError:
        return ProviderError(
            status, code, attempts=tuple(attempts), retry_waits_ms=tuple(retry_waits_ms), **diagnostics,
        )

    async def post(client: httpx2.AsyncClient) -> httpx2.Response:
        started = loop.time()
        http_status = None
        outcome = "transport"
        try:
            async with timeout_at(min(started + ATTEMPT_TIMEOUT_SECONDS, deadline)):
                response = await client.post(url, headers=headers, json=payload)
            http_status = response.status_code
            outcome = "http"
            return response
        except (TimeoutError, httpx2.TimeoutException):
            outcome = "deadline"
            raise
        except CancelledError:
            outcome = "deadline" if budget.expired() else "cancelled"
            raise
        finally:
            attempts.append(AttemptTiming(round((loop.time() - started) * 1000, 3), http_status, outcome))

    response = None
    try:
        async with budget, httpx2.AsyncClient(timeout=ATTEMPT_TIMEOUT_SECONDS) as client:
            for index in range(MAX_ATTEMPTS):
                try:
                    response = await post(client)
                except (TimeoutError, httpx2.TimeoutException):
                    response = None
                if response is not None and response.status_code not in RETRYABLE_HTTP_STATUSES:
                    break
                if index + 1 == MAX_ATTEMPTS:
                    break

                retry_after = _retry_after(response.headers.get("retry-after", "")) if response is not None else None
                backoff = RETRY_BACKOFF_SECONDS * 2**index + uniform(0, RETRY_JITTER_SECONDS)
                delay = max(backoff, retry_after or 0)
                if loop.time() + delay >= deadline:
                    break
                wait_started = loop.time()
                try:
                    await sleep(delay)
                finally:
                    retry_waits_ms.append(round((loop.time() - wait_started) * 1000, 3))
    except (TimeoutError, httpx2.TimeoutException):
        raise failure(504, "provider_timeout", failure_stage="deadline") from None
    except httpx2.HTTPError:
        raise failure(502, "provider_failed", failure_stage="transport") from None

    if response is None:
        raise failure(504, "provider_timeout", failure_stage="deadline")
    if response.status_code == 429:
        raise failure(
            429, "provider_rate_limited", retry_after_seconds=_retry_after(response.headers.get("retry-after", "")),
            upstream_status=response.status_code, failure_stage="http",
        )
    if response.status_code in {408, 504}:
        raise failure(504, "provider_timeout", upstream_status=response.status_code, failure_stage="http")
    if not response.is_success:
        raise failure(502, "provider_failed", upstream_status=response.status_code, failure_stage="http")

    try:
        body = response.json()
        output = _gemini_text(body, response.status_code)
        input_tokens, output_tokens = _token_usage(body)
    except ProviderError as error:
        error.attempts = tuple(attempts)
        error.retry_waits_ms = tuple(retry_waits_ms)
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise failure(
            502, "provider_failed", upstream_status=response.status_code, failure_stage="response_extraction",
        ) from None
    if not output.strip():
        raise failure(
            502, "provider_failed", upstream_status=response.status_code, failure_stage="response_extraction",
        )
    return ModelReply(
        text=output, model=model, input_tokens=input_tokens, output_tokens=output_tokens,
        gemini_503_retries=sum(attempt.http_status == 503 for attempt in attempts[:-1]),
        attempts=tuple(attempts), retry_waits_ms=tuple(retry_waits_ms),
    )


def build_model_provider(model: str, api_key: str) -> ModelProvider:
    return partial(_interpret, model=model, key=api_key.strip())


def configured_model() -> str:
    return getenv("AIRSPACE_LLM_MODEL", "").strip() or DEFAULT_MODEL


def get_model_provider() -> ModelProvider:
    key = getenv("GEMINI_API_KEY", "").strip() or getenv("GOOGLE_API_KEY", "")
    return build_model_provider(configured_model(), key)

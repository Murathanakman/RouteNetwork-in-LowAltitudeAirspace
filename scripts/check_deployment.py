"""Verify the packaged demo against a local container or a Cloud Run service."""

import argparse
import json
from html.parser import HTMLParser
from math import ceil
from os import getenv
from time import perf_counter
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

GRAPH_VERSION = "singapore-synthetic-v1"
PROMPT_VERSION = "route-intent-baseline-v0"
MODEL = "gemini-3.5-flash-lite"
SCENARIO = {"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10}
REFINED = SCENARIO | {"max_extra_distance_pct": 5}
NEW_REQUEST = {"text": "V7’den D3’e daha düşük gürültülü bir rota bul. Ek mesafe en fazla %10 olsun."}
type InterpretationCheck = Literal["live_gemini", "missing_key_fallback", "manual_only"]


class ModuleScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        source = fields.get("src")
        if tag == "script" and fields.get("type") == "module" and source and source.startswith("/assets/"):
            self.paths.append(source)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_deployment(url: str, interpretation: InterpretationCheck, latency_samples: int) -> dict:
    parsed = urlsplit(url)
    require(
        parsed.scheme in {"http", "https"} and bool(parsed.hostname) and parsed.username is None
        and parsed.password is None and parsed.path in {"", "/"} and not parsed.query and not parsed.fragment,
        "Use an HTTP or HTTPS service origin without credentials, path, query, or fragment.",
    )
    origin = url.rstrip("/")
    identity_token = getenv("CLOUD_RUN_IDENTITY_TOKEN", "").strip()
    require(not identity_token or parsed.scheme == "https", "Cloud Run identity tokens require HTTPS.")

    def request(path: str, *, payload: dict | None = None, status: int = 200) -> bytes:
        data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
        req = Request(origin + path, data=data)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if identity_token:
            req.add_unredirected_header("Authorization", f"Bearer {identity_token}")
        try:
            with urlopen(req, timeout=40) as response:
                require(response.url == req.full_url, f"{path} redirected during the smoke check.")
                code, body = response.status, response.read()
        except HTTPError as error:
            with error:
                code, body = error.code, error.read()
        require(code == status, f"{path} returned HTTP {code} instead of {status}.")
        return body

    require(json.loads(request("/healthz"))["status"] == "ok", "The health check failed.")
    ui = ModuleScripts()
    ui.feed(request("/").decode())
    require(bool(ui.paths), "The React entry page is missing a built module asset.")
    for asset in ui.paths:
        require(bool(request(asset)), "A React module asset is empty.")
    request("/api/nonexistent-smoke-check", status=404)
    request("/.env", status=404)

    graph = json.loads(request("/api/graph"))
    require(graph["version"] == GRAPH_VERSION, "The expected deployment graph is missing.")
    aliases = {site["alias"] for site in graph["locations"]}
    require(aliases == {f"V{i}" for i in range(1, 8)} | {f"D{i}" for i in range(1, 13)}, "The graph catalog changed.")
    outline = json.loads(request("/api/map/outline"))
    require(outline["type"] == "FeatureCollection" and bool(outline["features"]), "The map outline is empty.")

    interpretation_ms: list[int] = []
    if interpretation == "live_gemini":
        refinement = {"mode": "refine", "text": "%5’e indir", "current_scenario": SCENARIO}
        for payload, expected in ((NEW_REQUEST, SCENARIO), (refinement, REFINED)):
            started = perf_counter()
            reply = json.loads(request("/api/interpret", payload=payload))
            interpretation_ms.append(round(1000 * (perf_counter() - started)))
            require(reply["status"] == "ready" and reply["scenario"] == expected, "Gemini returned an unexpected scenario.")
            require(reply["prompt_version"] == PROMPT_VERSION and reply["model"] == MODEL, "The selected Gemini configuration changed.")
    elif interpretation == "missing_key_fallback":
        error = json.loads(request("/api/interpret", payload=NEW_REQUEST, status=503))
        require(error["detail"]["code"] == "provider_unconfigured", "The missing-key fallback changed.")

    for payload, expected_status in ((SCENARIO, "alternative_found"), (REFINED, "no_improving_alternative")):
        result = json.loads(request("/api/compare", payload=payload))
        require(result["graph_version"] == GRAPH_VERSION and result["status"] == expected_status, "The comparison result changed.")
        require(result["shortest_route"] is not None, "The shortest route is missing.")
        alternative = result["alternative_route"]
        if expected_status == "alternative_found":
            require(alternative is not None and alternative["noise_score"] < result["shortest_route"]["noise_score"],
                    "The alternative route must have a lower noise score.")
        else:
            require(alternative is None, "The 5% limit must leave only the shortest route.")

    comparison_ms: list[float] = []
    for _ in range(latency_samples):
        started = perf_counter()
        request("/api/compare", payload=SCENARIO)
        comparison_ms.append(1000 * (perf_counter() - started))
    return {
        "graph": GRAPH_VERSION,
        "routes_at_10_percent": 2,
        "routes_at_5_percent": 1,
        "interpretation": interpretation,
        "interpretation_ms": interpretation_ms,
        "warm_comparison_samples": len(comparison_ms),
        "warm_comparison_p95_ms": round(sorted(comparison_ms)[ceil(.95 * len(comparison_ms)) - 1], 2) if comparison_ms else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Origin of the packaged service.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--live-gemini", dest="interpretation", action="store_const", const="live_gemini",
                       help="Use the deployed Gemini configuration for two requests.")
    modes.add_argument("--manual-only", dest="interpretation", action="store_const", const="manual_only",
                       help="Verify the UI and route API without interpreting a request.")
    parser.set_defaults(interpretation="missing_key_fallback")
    parser.add_argument("--latency-samples", type=int, default=0, help="Number of warm manual route comparisons to time.")
    args = parser.parse_args()
    if args.latency_samples < 0:
        parser.error("--latency-samples must be nonnegative.")
    try:
        print(json.dumps(check_deployment(args.url, args.interpretation, args.latency_samples)))
    except (KeyError, TypeError, ValueError, URLError, TimeoutError) as error:
        parser.exit(1, f"Deployment verification failed ({error}).\n")


if __name__ == "__main__":
    main()

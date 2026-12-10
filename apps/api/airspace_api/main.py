from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .budget import InterpretationBudget
from .compare import router as compare_router
from .graph import MANIFEST_PATH, PROJECT_ROOT, GraphNetwork, GraphSummary, load_graph, network_geometry
from .interpret import router as interpret_router

SINGAPORE_OUTLINE = Path("Python/Datasets/Singapore Boundary/SingaporeBoundary.geojson")
WEB_DIST = PROJECT_ROOT / "apps/web/dist"
system_router = APIRouter()


def configured_path(name: str, default: Path) -> Path:
    override = getenv(name, "").strip()
    relative = Path(override) if override else default
    path = (PROJECT_ROOT / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(PROJECT_ROOT):
        raise ValueError(f"{name} must be a repository-relative path")
    if not path.is_file():
        raise ValueError(f"{name} does not identify a file")
    return path


@asynccontextmanager
async def lifespan(app: FastAPI):
    manifest = configured_path("AIRSPACE_GRAPH_MANIFEST", MANIFEST_PATH)
    app.state.graph = load_graph(manifest_path=manifest)
    app.state.outline = configured_path("AIRSPACE_MAP_OUTLINE", SINGAPORE_OUTLINE)
    app.state.interpretation_budget = InterpretationBudget.from_environment()
    yield


@system_router.get("/healthz")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@system_router.get("/api/graph")
async def graph_summary(request: Request) -> GraphSummary:
    return request.app.state.graph.summary


@system_router.get("/api/graph/network")
def graph_network(request: Request) -> GraphNetwork:
    """Return directed edges with WGS 84 coordinates and zero-based layer indices."""
    return network_geometry(request.app.state.graph)


@system_router.get("/api/map/outline", response_class=FileResponse)
def map_outline(request: Request) -> FileResponse:
    return FileResponse(request.app.state.outline, media_type="application/geo+json")


def create_app(web_dist: Path = WEB_DIST) -> FastAPI:
    version = getenv("AIRSPACE_APP_VERSION", "").strip() or "0.1.0"
    app = FastAPI(
        title="Airspace Scenario Lab — LLM-Assisted Low-Altitude Route Network Design",
        version=version,
        lifespan=lifespan,
    )
    app.include_router(compare_router)
    app.include_router(interpret_router)
    app.include_router(system_router)

    index = web_dist / "index.html"
    if index.is_file():
        app.mount("/assets", StaticFiles(directory=web_dist / "assets"), name="web-assets")

        @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
        def web_index() -> FileResponse:
            return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()

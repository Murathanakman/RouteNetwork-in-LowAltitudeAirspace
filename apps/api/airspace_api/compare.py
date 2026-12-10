from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat

from .graph import GraphSnapshot, Vertex
from .routing import Route, compare_routes, distance_budget_cm

router = APIRouter()


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    origin: str
    destination: str
    max_extra_distance_pct: FiniteFloat = Field(ge=0, strict=True)


class RouteVertex(BaseModel):
    node_id: int
    layer: int
    cumulative_distance_cm: int = Field(ge=0, description="Sum of archived edge lengths up to this vertex.")


class LineString(BaseModel):
    type: Literal["LineString"] = "LineString"
    coordinates: list[tuple[float, float]]


class RouteResponse(BaseModel):
    distance_m: float
    noise_score: float
    edge_ids: list[int]
    vertices: list[RouteVertex]
    geometry: LineString


class CompareResponse(BaseModel):
    status: Literal["alternative_found", "no_improving_alternative", "no_route"]
    graph_version: str
    origin: str
    destination: str
    max_extra_distance_pct: float
    max_distance_cm: int | None = None
    shortest_route: RouteResponse | None = None
    alternative_route: RouteResponse | None = None


def resolve_location(graph: GraphSnapshot, alias: str, kind: str, field: str) -> Vertex:
    for location in graph.summary.locations:
        if location.alias == alias and location.kind == kind:
            return location.node_id, location.layer
    raise HTTPException(
        status_code=422,
        detail={"code": "invalid_location", "field": field, "message": f"Expected a known {kind} alias."},
    )


def verification_failure() -> HTTPException:
    return HTTPException(
        status_code=500,
        detail={"code": "route_verification_failed", "message": "The calculated route failed verification."},
    )


def verified_response(
    graph: GraphSnapshot,
    route: Route,
    source: Vertex,
    target: Vertex,
    max_distance_cm: int,
) -> RouteResponse:
    current = source
    vertices = [RouteVertex(node_id=source[0], layer=source[1], cumulative_distance_cm=0)]
    distance = noise = 0
    for edge in route.edges:
        if edge not in graph.outgoing.get(current, ()):
            raise verification_failure()
        current = edge.target
        distance += edge.length_cm
        noise += edge.noise_score_milli
        node_id, layer = current
        vertices.append(RouteVertex(node_id=node_id, layer=layer, cumulative_distance_cm=distance))

    if (
        not route.edges
        or current != target
        or (distance, noise) != (route.distance_cm, route.noise_score_milli)
        or distance > max_distance_cm
    ):
        raise verification_failure()

    return RouteResponse(
        distance_m=distance / 100,
        noise_score=noise / 1000,
        edge_ids=[edge.edge_id for edge in route.edges],
        vertices=vertices,
        geometry=LineString(coordinates=[graph.points[vertex.node_id] for vertex in vertices]),
    )


@router.post("/api/compare")
def compare(payload: CompareRequest, request: Request) -> CompareResponse:
    graph: GraphSnapshot = request.app.state.graph
    source = resolve_location(graph, payload.origin, "vertiport", "origin")
    target = resolve_location(graph, payload.destination, "delivery_site", "destination")
    result = compare_routes(graph.outgoing, source, target, payload.max_extra_distance_pct)
    common = {"graph_version": graph.summary.version, **payload.model_dump()}
    if result is None:
        return CompareResponse(status="no_route", **common)

    shortest = verified_response(graph, result.shortest, source, target, result.shortest.distance_cm)
    max_distance_cm = distance_budget_cm(result.shortest.distance_cm, payload.max_extra_distance_pct)
    if max_distance_cm != result.max_distance_cm:
        raise verification_failure()

    alternative = None
    if result.alternative is not None:
        alternative = verified_response(graph, result.alternative, source, target, max_distance_cm)
        if result.alternative.noise_score_milli >= result.shortest.noise_score_milli:
            raise verification_failure()

    return CompareResponse(
        status="alternative_found" if alternative is not None else "no_improving_alternative",
        max_distance_cm=max_distance_cm,
        shortest_route=shortest,
        alternative_route=alternative,
        **common,
    )

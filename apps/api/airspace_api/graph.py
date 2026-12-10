from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from types import MappingProxyType
from typing import Literal, Self

from pydantic import BaseModel, Field, FiniteFloat, model_validator
from pyproj import Transformer

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = Path("data/graph_manifest.json")
type Vertex = tuple[int, int]  # (location ID, altitude layer)
type NetworkPosition = tuple[float, float, int]  # (WGS 84 longitude, latitude, zero-based layer)


class ArchivedFile(BaseModel, frozen=True):
    path: str
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class CatalogEntry(BaseModel, frozen=True):
    alias: str = Field(pattern=r"^[VD][1-9][0-9]*$")
    kind: Literal["vertiport", "delivery_site"]
    node_id: int = Field(ge=0)
    layer: int = Field(ge=0)


class Location(CatalogEntry):
    longitude: float
    latitude: float


class GraphCounts(BaseModel, frozen=True):
    version: str
    point_count: int = Field(gt=0)
    active_point_count: int = Field(gt=0)
    edge_count: int = Field(gt=0)
    layer_count: int = Field(gt=0)
    layer_altitudes_m: tuple[FiniteFloat, ...] = Field(
        default=(), description="Nominal model altitudes in zero-based layer order."
    )

    @model_validator(mode="after")
    def validate_layer_altitudes(self) -> Self:
        if self.layer_altitudes_m and (
            len(self.layer_altitudes_m) != self.layer_count
            or any(lower >= upper for lower, upper in pairwise(self.layer_altitudes_m))
        ):
            raise ValueError("Layer altitudes must increase and cover every layer")
        return self


class Manifest(GraphCounts):
    source_revision: str
    source_crs: str
    output_crs: Literal["EPSG:4326"]
    edges: ArchivedFile
    points: ArchivedFile
    locations: tuple[CatalogEntry, ...]


class GraphSummary(GraphCounts):
    locations: tuple[Location, ...]


class NetworkEdge(BaseModel):
    source: NetworkPosition
    target: NetworkPosition


class GraphNetwork(BaseModel):
    version: str
    layer_count: int
    edges: tuple[NetworkEdge, ...]


@dataclass(frozen=True, slots=True)
class Edge:
    edge_id: int
    source: Vertex
    target: Vertex
    length_cm: int
    flight_cost_milli: int
    noise_score_milli: int
    total_cost_milli: int


@dataclass(frozen=True, slots=True)
class GraphSnapshot:
    summary: GraphSummary
    points: Mapping[int, tuple[float, float]]  # (longitude, latitude)
    outgoing: Mapping[Vertex, tuple[Edge, ...]]


def network_geometry(graph: GraphSnapshot) -> GraphNetwork:
    def position(vertex: Vertex) -> NetworkPosition:
        node, layer = vertex
        return (*graph.points[node], layer)

    return GraphNetwork(
        version=graph.summary.version,
        layer_count=graph.summary.layer_count,
        edges=tuple(
            NetworkEdge(source=position(edge.source), target=position(edge.target))
            for edges in graph.outgoing.values()
            for edge in edges
        ),
    )


def verified_text(root: Path, source: ArchivedFile) -> str:
    path = (root / source.path).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"Snapshot source must be inside the project: {source.path}")
    content = path.read_bytes()
    if sha256(content).hexdigest() != source.sha256:
        raise ValueError(f"SHA-256 mismatch for {source.path}")
    return content.decode("utf-8")


def read_points(text: str, transformer: Transformer) -> dict[int, tuple[float, float]]:
    points = {}
    for line_number, line in enumerate(text.splitlines(), 1):
        try:
            node, x, y = line.split()
            node_id = int(node)
            if node_id < 0 or node_id in points:
                raise ValueError("invalid or duplicate point ID")
            lon, lat = transformer.transform(float(x), float(y))
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("invalid WGS 84 coordinate")
        except ValueError as exc:
            raise ValueError(f"Point record {line_number}: {exc}") from exc
        points[node_id] = lon, lat
    return points


def scaled_decimal(raw: str, scale: int) -> int:
    value = Decimal(raw) * scale
    if not value.is_finite() or value < 0 or value != value.to_integral_value():
        raise ValueError(f"invalid nonnegative fixed-precision value: {raw}")
    return int(value)


def read_edges(text: str, points: Mapping[int, tuple[float, float]], layer_count: int) -> tuple[Edge, ...]:
    edges: list[Edge] = []
    ids: set[int] = set()
    arcs: set[tuple[Vertex, Vertex]] = set()
    layer_changes = {0: 0, 1: 1, 2: -1}
    for line_number, line in enumerate(text.splitlines(), 1):
        try:
            fields = line.split()
            edge_id, start, end, start_layer, end_layer, kind = map(int, fields[:6])
            length, flight_cost, noise_score, total_cost = fields[6:]
            source, target = (start, start_layer), (end, end_layer)
            if edge_id <= 0 or edge_id in ids or (source, target) in arcs:
                raise ValueError("duplicate arc or invalid or duplicate edge ID")
            if start not in points or end not in points:
                raise ValueError("missing endpoint coordinates")
            if not (0 <= start_layer < layer_count and 0 <= end_layer < layer_count):
                raise ValueError("endpoint layer is outside the snapshot")
            if layer_changes.get(kind) != end_layer - start_layer or (kind != 0) != (start == end):
                raise ValueError("edge direction disagrees with its endpoints")
            length_cm = scaled_decimal(length, 100)
            if length_cm == 0:
                raise ValueError("edge length must be positive")
            edge = Edge(
                edge_id=edge_id,
                source=source,
                target=target,
                length_cm=length_cm,
                flight_cost_milli=scaled_decimal(flight_cost, 1000),
                noise_score_milli=scaled_decimal(noise_score, 1000),
                total_cost_milli=scaled_decimal(total_cost, 1000),
            )
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"Edge record {line_number}: {exc}") from exc
        edges.append(edge)
        ids.add(edge_id)
        arcs.add((source, target))
    return tuple(sorted(edges, key=lambda edge: edge.edge_id))


def load_graph(root: Path = PROJECT_ROOT, *, manifest_path: Path = MANIFEST_PATH) -> GraphSnapshot:
    manifest = Manifest.model_validate_json((root / manifest_path).read_bytes())
    transformer = Transformer.from_crs(manifest.source_crs, manifest.output_crs, always_xy=True)
    points = read_points(verified_text(root, manifest.points), transformer)
    edges = read_edges(verified_text(root, manifest.edges), points, manifest.layer_count)
    vertices = {vertex for edge in edges for vertex in (edge.source, edge.target)}
    if (
        len(points) != manifest.point_count
        or len({node for node, _ in vertices}) != manifest.active_point_count
        or len(edges) != manifest.edge_count
        or len({layer for _, layer in vertices}) != manifest.layer_count
    ):
        raise ValueError(f"Graph counts do not match manifest {manifest.version}")

    locations = []
    aliases = set()
    for entry in manifest.locations:
        if entry.alias in aliases or (entry.node_id, entry.layer) not in vertices:
            raise ValueError(f"Duplicate alias or inactive catalog endpoint: {entry.alias}")
        aliases.add(entry.alias)
        lon, lat = points[entry.node_id]
        locations.append(Location(**entry.model_dump(), longitude=lon, latitude=lat))

    outgoing: dict[Vertex, list[Edge]] = defaultdict(list)
    for edge in edges:
        outgoing[edge.source].append(edge)
    summary = GraphSummary(
        version=manifest.version,
        point_count=manifest.point_count,
        active_point_count=manifest.active_point_count,
        edge_count=manifest.edge_count,
        layer_count=manifest.layer_count,
        layer_altitudes_m=manifest.layer_altitudes_m,
        locations=tuple(locations),
    )
    return GraphSnapshot(
        summary=summary,
        points=MappingProxyType(points),
        outgoing=MappingProxyType({vertex: tuple(options) for vertex, options in outgoing.items()}),
    )

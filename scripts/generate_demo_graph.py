"""Regenerate the synthetic deployment snapshot with the locked API dependencies."""

import json
from hashlib import sha256
from math import dist
from pathlib import Path

from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/demo"
VERSION = "singapore-synthetic-v1"

# Fictional endpoints in Singapore. Layer indices are also part of the demo catalog.
DEPARTURES = (
    (103.707, 1.328, 0), (103.752, 1.391, 0), (103.793, 1.399, 1), (103.853, 1.392, 0),
    (103.924, 1.378, 0), (103.925, 1.319, 1), (103.753, 1.345, 0),
)
DELIVERIES = (
    (103.747, 1.329, 0), (103.791, 1.313, 0), (103.822, 1.343, 1), (103.836, 1.311, 2),
    (103.817, 1.382, 0), (103.875, 1.347, 3), (103.896, 1.326, 4), (103.890, 1.402, 0),
    (103.860, 1.330, 0), (103.762, 1.362, 0), (103.934, 1.352, 0), (103.805, 1.354, 0),
)
CORRIDOR_START = 6
CORRIDOR_END = 9
QUIET_WAYPOINT = 19
LOWEST_LAYER_ALTITUDE_M = 60
VERTICAL_DISTANCE_M = 30


def generate() -> None:
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:3414", always_xy=True)
    endpoints = DEPARTURES + DELIVERIES
    coordinates = [transformer.transform(lon, lat) for lon, lat, _ in endpoints]
    coordinates.append(transformer.transform(103.7875, 1.357))
    edges: list[str] = []

    def add_edge(start: int, end: int, start_layer: int, end_layer: int, noise: float) -> None:
        kind = {0: 0, 1: 1, -1: 2}[end_layer - start_layer]
        length = dist(coordinates[start], coordinates[end]) if kind == 0 else VERTICAL_DISTANCE_M
        flight_cost = round(length / 1000, 3)
        edges.append(
            f"{len(edges) + 1} {start} {end} {start_layer} {end_layer} {kind} "
            f"{length:.2f} {flight_cost:.3f} {noise:.3f} {flight_cost + noise:.3f}\n"
        )

    for node, (_, _, layer) in enumerate(endpoints):
        for lower in range(layer):
            add_edge(node, node, lower, lower + 1, 0.03)
            add_edge(node, node, lower + 1, lower, 0.03)
        if node < len(DEPARTURES) and node != CORRIDOR_START:
            add_edge(node, CORRIDOR_START, 0, 0, 0.35)
        if node >= len(DEPARTURES) and node != CORRIDOR_END:
            add_edge(CORRIDOR_END, node, 0, 0, 0.35)

    # Shorter direct corridor and a quieter detour between the 5% and 10% limits.
    add_edge(CORRIDOR_START, CORRIDOR_END, 0, 0, 2.20)
    add_edge(CORRIDOR_START, QUIET_WAYPOINT, 0, 0, 0.40)
    add_edge(QUIET_WAYPOINT, CORRIDOR_END, 0, 0, 0.40)

    DATASET.mkdir(parents=True, exist_ok=True)
    points = "".join(f"{node} {x:.3f} {y:.3f}\n" for node, (x, y) in enumerate(coordinates))
    sources = {"edges": "".join(edges).encode(), "points": points.encode()}
    layer_count = max(layer for _, _, layer in endpoints) + 1
    manifest = {
        "version": VERSION,
        "source_revision": VERSION,
        "source_crs": "EPSG:3414",
        "output_crs": "EPSG:4326",
        "point_count": len(coordinates),
        "active_point_count": len(coordinates),
        "edge_count": len(edges),
        "layer_count": layer_count,
        "layer_altitudes_m": [LOWEST_LAYER_ALTITUDE_M + layer * VERTICAL_DISTANCE_M for layer in range(layer_count)],
        "locations": [
            {
                "alias": f"{prefix}{index + 1}",
                "kind": kind,
                "node_id": offset + index,
                "layer": layer,
            }
            for prefix, kind, offset, catalog in (
                ("V", "vertiport", 0, DEPARTURES),
                ("D", "delivery_site", len(DEPARTURES), DELIVERIES),
            )
            for index, (_, _, layer) in enumerate(catalog)
        ],
    }
    for name, content in sources.items():
        path = DATASET / f"{name}.txt"
        path.write_bytes(content)
        manifest[name] = {"path": path.relative_to(ROOT).as_posix(), "sha256": sha256(content).hexdigest()}
    (DATASET / "graph_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate()

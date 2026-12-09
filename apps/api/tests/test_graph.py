from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from airspace_api.graph import ArchivedFile, load_graph, read_edges, verified_text
from airspace_api.main import app


def test_snapshot_counts_catalog_and_coordinates():
    graph = load_graph()
    assert graph.summary.version == "singapore-graph2-v1"
    assert (graph.summary.point_count, graph.summary.active_point_count) == (114, 112)
    assert (graph.summary.edge_count, graph.summary.layer_count) == (2018, 5)
    assert sum(map(len, graph.outgoing.values())) == 2018

    locations = {entry.alias: entry for entry in graph.summary.locations}
    assert sum(entry.kind == "vertiport" for entry in locations.values()) == 7
    assert sum(entry.kind == "delivery_site" for entry in locations.values()) == 12
    assert (locations["V7"].node_id, locations["V7"].layer) == (6, 0)
    assert (locations["D3"].node_id, locations["D3"].layer) == (9, 1)
    assert all(103.5 < point.longitude < 104.1 and 1.1 < point.latitude < 1.6 for point in locations.values())


def test_archived_graph_preserves_zero_noise_and_centimeter_weights():
    graph = load_graph()
    edges = [edge for options in graph.outgoing.values() for edge in options]
    assert sum(edge.noise_score_milli == 0 for edge in edges) == 154
    assert next(edge.length_cm for edge in edges if edge.edge_id == 1) == 762


def test_rejects_changed_source_bytes(tmp_path: Path):
    (tmp_path / "edges.txt").write_text("changed archive", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verified_text(tmp_path, ArchivedFile(path="edges.txt", sha256="a" * 64))


def test_rejects_edges_with_missing_coordinates_or_duplicate_arcs():
    edge = "1 0 1 0 0 0 12.00 0.000 0.000 0.000"
    points = {0: (103.8, 1.3), 1: (103.9, 1.4)}
    with pytest.raises(ValueError, match="missing endpoint coordinates"):
        read_edges(edge, {0: points[0]}, 1)

    duplicate = "2 0 1 0 0 0 12.00 0.000 0.000 0.000"
    with pytest.raises(ValueError, match="duplicate arc"):
        read_edges(f"{edge}\n{duplicate}", points, 1)


def test_api_serves_loaded_snapshot():
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        response = client.get("/api/graph")
        assert response.status_code == 200
        graph = response.json()
        assert graph["version"] == "singapore-graph2-v1"
        assert graph["edge_count"] == 2018
        assert len(graph["locations"]) == 19

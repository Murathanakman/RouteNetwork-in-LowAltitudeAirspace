from dataclasses import replace
from itertools import groupby, pairwise

import pytest
from fastapi.testclient import TestClient

import airspace_api.compare as compare_api
from airspace_api.main import app
from airspace_api.routing import compare_routes


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    ("percent", "max_distance_cm", "alternative_expected"),
    [(10, 844871, True), (5, 806468, False)],
)
def test_v7_to_d3_comparison(client, percent, max_distance_cm, alternative_expected):
    response = client.post(
        "/api/compare",
        json={"origin": "V7", "destination": "D3", "max_extra_distance_pct": percent},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["graph_version"] == "singapore-graph2-v1"
    assert result["max_distance_cm"] == max_distance_cm
    assert result["status"] == (
        "alternative_found" if alternative_expected else "no_improving_alternative"
    )

    shortest = result["shortest_route"]
    assert shortest["distance_m"] == pytest.approx(7680.65)
    assert shortest["noise_score"] == pytest.approx(2.187)

    alternative = result["alternative_route"]
    if alternative_expected:
        assert alternative["distance_m"] == pytest.approx(8167.76)
        assert alternative["noise_score"] == pytest.approx(0.778)
    else:
        assert alternative is None

    graph = app.state.graph
    edges_by_id = {
        edge.edge_id: edge for edges in graph.outgoing.values() for edge in edges
    }
    routes = [shortest, alternative] if alternative_expected else [shortest]
    for route in routes:
        edges = [edges_by_id[edge_id] for edge_id in route["edge_ids"]]
        vertices = [(vertex["node_id"], vertex["layer"]) for vertex in route["vertices"]]
        assert vertices[0] == (6, 0)
        assert vertices[-1] == (9, 1)
        assert list(pairwise(vertices)) == [(edge.source, edge.target) for edge in edges]
        length_cm = sum(edge.length_cm for edge in edges)
        assert length_cm <= max_distance_cm
        assert route["distance_m"] == pytest.approx(length_cm / 100)
        assert route["noise_score"] == pytest.approx(
            sum(edge.noise_score_milli for edge in edges) / 1000
        )
        expected_coordinates = [list(graph.points[node_id]) for node_id, _ in vertices]
        geometry = route["geometry"]
        assert geometry["type"] == "LineString"
        coordinates = geometry["coordinates"]
        assert coordinates[0] == expected_coordinates[0]
        assert coordinates[-1] == expected_coordinates[-1]
        # A projected vertical edge may retain or collapse its repeated position.
        assert [point for point, _ in groupby(coordinates)] == [
            point for point, _ in groupby(expected_coordinates)
        ]


@pytest.mark.parametrize(
    "overrides",
    [{"origin": "V999"}, {"destination": "V3"}, {"max_extra_distance_pct": -1}],
)
def test_compare_rejects_invalid_inputs(client, overrides):
    payload = {"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10}
    response = client.post("/api/compare", json=payload | overrides)
    assert response.status_code == 422


def test_compare_distinguishes_unreachable_destination(client):
    graph = app.state.graph
    app.state.graph = replace(graph, outgoing={})
    try:
        response = client.post(
            "/api/compare",
            json={"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10},
        )
    finally:
        app.state.graph = graph
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "no_route"
    assert result["shortest_route"] is None
    assert result["alternative_route"] is None


@pytest.mark.parametrize("corruption", ["distance", "budget"])
def test_compare_rejects_inconsistent_solver_output(client, monkeypatch, corruption):
    def corrupt_solver_result(*args):
        result = compare_routes(*args)
        assert result is not None
        if corruption == "distance":
            shortest = replace(result.shortest, distance_cm=result.shortest.distance_cm + 1)
            return replace(result, shortest=shortest)
        return replace(result, max_distance_cm=result.max_distance_cm + 1)

    monkeypatch.setattr(compare_api, "compare_routes", corrupt_solver_result)
    response = client.post(
        "/api/compare",
        json={"origin": "V7", "destination": "D3", "max_extra_distance_pct": 10},
    )
    assert response.status_code == 500, response.text
    assert response.json()["detail"]["code"] == "route_verification_failed"

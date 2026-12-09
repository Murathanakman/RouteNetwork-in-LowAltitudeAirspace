from collections.abc import Iterator
from fractions import Fraction

import pytest

from airspace_api.graph import Edge, Vertex
from airspace_api.routing import compare_routes


def vertex(node_id: int) -> Vertex:
    return node_id, 0


def graph_from_rows(rows: list[tuple[int, int, int, int]]) -> dict[Vertex, tuple[Edge, ...]]:
    outgoing: dict[Vertex, list[Edge]] = {}
    for edge_id, (start, end, length_cm, noise) in enumerate(rows, start=1):
        edge = Edge(edge_id, vertex(start), vertex(end), length_cm, 0, noise, 0)
        outgoing.setdefault(edge.source, []).append(edge)
    return {source: tuple(edges) for source, edges in outgoing.items()}


def simple_path_costs(
    outgoing: dict[Vertex, tuple[Edge, ...]], source: Vertex, target: Vertex
) -> list[tuple[int, int]]:
    def visit(current: Vertex, seen: frozenset[Vertex]) -> Iterator[tuple[int, int]]:
        if current == target:
            yield 0, 0
            return
        for edge in outgoing.get(current, ()):
            if edge.target not in seen:
                for length, noise in visit(edge.target, seen | {edge.target}):
                    yield length + edge.length_cm, noise + edge.noise_score_milli

    return list(visit(source, frozenset({source})))


@pytest.mark.parametrize("percent", [0, 5, 9.99, 10, 11.5, 12.5])
def test_bounded_routes_match_exact_simple_path_enumeration(percent: float):
    # Prefixes that join at vertex 1 have different distance/noise tradeoffs.
    # The return edge 1 -> 4 creates a zero-noise directed cycle.
    outgoing = graph_from_rows([
        (0, 1, 100, 12),
        (1, 5, 100, 0),
        (0, 2, 60, 0),
        (2, 1, 60, 2),
        (0, 3, 60, 0),
        (3, 1, 63, 2),
        (0, 4, 60, 0),
        (4, 1, 65, 0),
        (1, 4, 1, 0),
    ])
    source, target = vertex(0), vertex(5)
    paths = simple_path_costs(outgoing, source, target)
    shortest = min(paths)
    budget = shortest[0] * (1 + Fraction(str(percent)) / 100)
    best = min((noise, length) for length, noise in paths if length <= budget)

    result = compare_routes(outgoing, source, target, percent)

    assert result is not None
    assert (result.shortest.distance_cm, result.shortest.noise_score_milli) == shortest
    assert result.max_distance_cm == budget.numerator // budget.denominator
    if best[0] == shortest[1]:
        assert result.alternative is None
    else:
        assert result.alternative is not None
        assert (result.alternative.noise_score_milli, result.alternative.distance_cm) == best


def test_shortest_uses_noise_as_tiebreaker_and_omits_equal_noise_detour():
    outgoing = graph_from_rows([
        (0, 2, 100, 8),
        (0, 1, 40, 2),
        (1, 2, 60, 1),
        (0, 3, 50, 1),
        (3, 2, 60, 2),
    ])

    result = compare_routes(outgoing, vertex(0), vertex(2), 10)

    assert result is not None
    assert (result.shortest.distance_cm, result.shortest.noise_score_milli) == (100, 3)
    assert result.alternative is None


def test_unreachable_target_respects_edge_direction():
    outgoing = graph_from_rows([(0, 1, 100, 0)])

    assert compare_routes(outgoing, vertex(1), vertex(0), 10) is None

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from heapq import heappop, heappush
from itertools import count

from .graph import Edge, Vertex

type Adjacency = Mapping[Vertex, tuple[Edge, ...]]
type Cost = tuple[int, int]  # (distance in centimeters, noise score in thousandths)


@dataclass(frozen=True, slots=True)
class Route:
    edges: tuple[Edge, ...]
    distance_cm: int
    noise_score_milli: int


@dataclass(frozen=True, slots=True)
class Comparison:
    shortest: Route
    alternative: Route | None
    max_distance_cm: int


@dataclass(frozen=True, slots=True, eq=False)
class Label:
    vertex: Vertex
    distance_cm: int
    noise_score_milli: int
    previous: Label | None
    edge: Edge | None

    def dominates(self, other: Label) -> bool:
        return self.distance_cm <= other.distance_cm and self.noise_score_milli <= other.noise_score_milli


def shortest_paths_to(outgoing: Adjacency, target: Vertex) -> tuple[dict[Vertex, Cost], dict[Vertex, Edge]]:
    """Find minimum distances to the target, breaking distance ties by noise."""
    incoming: dict[Vertex, list[Edge]] = defaultdict(list)
    for edges in outgoing.values():
        for edge in edges:
            incoming[edge.target].append(edge)

    costs = {target: (0, 0)}
    next_edge: dict[Vertex, Edge] = {}
    queue = [(0, 0, target)]
    while queue:
        distance, noise, vertex = heappop(queue)
        if costs[vertex] != (distance, noise):
            continue
        for edge in incoming[vertex]:
            candidate = (distance + edge.length_cm, noise + edge.noise_score_milli)
            current = costs.get(edge.source)
            if current is None or candidate < current:
                costs[edge.source] = candidate
                next_edge[edge.source] = edge
                heappush(queue, (*candidate, edge.source))

    return costs, next_edge


def rebuild_route(label: Label) -> Route:
    edges = []
    step = label
    while step.previous is not None:
        assert step.edge is not None
        edges.append(step.edge)
        step = step.previous
    return Route(tuple(reversed(edges)), label.distance_cm, label.noise_score_milli)


def least_noise_alternative(
    outgoing: Adjacency,
    source: Vertex,
    target: Vertex,
    shortest: Route,
    costs_to_target: Mapping[Vertex, Cost],
    max_distance_cm: int,
) -> Route | None:
    initial = Label(source, 0, 0, None, None)
    frontiers = {source: [initial]}
    order = count()
    queue = [(0, 0, next(order), initial)]
    while queue:
        noise, distance, _, label = heappop(queue)
        if label not in frontiers[label.vertex]:
            continue
        if label.vertex == target:
            return rebuild_route(label)

        for edge in outgoing.get(label.vertex, ()):
            remaining = costs_to_target.get(edge.target)
            candidate_distance = distance + edge.length_cm
            candidate_noise = noise + edge.noise_score_milli
            if remaining is None or candidate_distance + remaining[0] > max_distance_cm:
                continue
            if candidate_noise >= shortest.noise_score_milli:
                continue

            candidate = Label(edge.target, candidate_distance, candidate_noise, label, edge)
            existing = frontiers.setdefault(edge.target, [])
            # At the same vertex, a dominated prefix cannot improve any continuation.
            if any(option.dominates(candidate) for option in existing):
                continue
            existing[:] = [option for option in existing if not candidate.dominates(option)]
            existing.append(candidate)
            heappush(queue, (candidate_noise, candidate_distance, next(order), candidate))

    return None


def distance_budget_cm(distance_cm: int, max_extra_distance_pct: float) -> int:
    allowance = Fraction(str(max_extra_distance_pct))
    if allowance < 0:
        raise ValueError("The distance allowance must be nonnegative")
    # An integer-centimeter route must fit under the unrounded budget.
    return distance_cm * (100 + allowance) // 100


def compare_routes(
    outgoing: Adjacency,
    source: Vertex,
    target: Vertex,
    max_extra_distance_pct: float,
) -> Comparison | None:
    costs, next_edge = shortest_paths_to(outgoing, target)
    if source not in costs:
        return None

    path = []
    vertex = source
    while vertex != target:
        edge = next_edge[vertex]
        path.append(edge)
        vertex = edge.target

    shortest = Route(tuple(path), *costs[source])
    max_distance_cm = distance_budget_cm(shortest.distance_cm, max_extra_distance_pct)
    alternative = least_noise_alternative(outgoing, source, target, shortest, costs, max_distance_cm)
    return Comparison(shortest, alternative, max_distance_cm)

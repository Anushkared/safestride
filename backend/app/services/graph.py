from itertools import islice

import networkx as nx

from ..validation import ApiError, distance
from .safety import score


def make_graph(edges):
    graph = nx.Graph()
    for a, b, evidence in edges:
        length = distance(a, b)
        if length > .01:
            graph.add_edge(a, b, length=length, duration=length / 1.27, evidence=evidence)
    return graph


def edge_cost(length, observed, confidence, preference):
    if preference == 0:
        return length
    strength = preference * 2 if preference <= .5 else 1 + 4 * (preference - .5)
    # Separately configured uncertainty and unknown coverage terms. Neither is measured risk.
    return length * (1 + strength * ((1 - observed / 100) + .25 * (1 - confidence)
                                     if observed is not None and confidence >= .10 else .55))


def optimise(graph, start, end, preference, detour, night=False):
    if not graph or start not in graph or end not in graph or start == end:
        raise ApiError("ROUTE_NOT_FOUND", "The walking graph has no valid path between these points.", 422)
    for _, _, edge in graph.edges(data=True):
        scores = score(edge["evidence"], night)
        edge["cost"] = edge_cost(edge["length"], scores["observed_score"], scores["confidence"], preference)
    try:
        baseline = nx.dijkstra_path(graph, start, end, weight="length")
        max_length = nx.path_weight(graph, baseline, "length") * (1 + detour / 100)
        paths = [baseline]
        for path in islice(nx.shortest_simple_paths(graph, start, end, weight="cost"), 35):
            if path not in paths and nx.path_weight(graph, path, "length") <= max_length + 1e-6:
                paths.append(path)
            if len(paths) == 3:
                break
        return paths
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        raise ApiError("ROUTE_NOT_FOUND", "These points are disconnected in the walking graph.", 422) from None


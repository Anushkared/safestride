import math

import networkx as nx
import pytest

from app.config import DAY, NIGHT
from app.services.demo import A, B, PATHS, demo_graph
from app.services.graph import edge_cost, optimise
from app.services.mapping import Corridor, infrastructure, walkable
from app.services.safety import common_comparison, indicator, rank, score, validate_weights
from app.validation import ApiError


def test_weights():
    validate_weights(DAY)
    validate_weights(NIGHT)
    assert NIGHT["lighting"] == .4 and NIGHT["facilities"] > DAY["facilities"]
    for invalid in ({**DAY, "lighting": float("nan")}, {**DAY, "lighting": -.1}, {**DAY, "lighting": .3}):
        with pytest.raises(ValueError):
            validate_weights(invalid)


def test_normalisation_and_missing_indicators():
    assert indicator("lighting", 180, 1, 1)["score"] == 100
    assert indicator("lighting", -15, 1, 1)["score"] == 0
    assert score({})["observed_score"] is None
    assert score({})["ranking_score"] is None
    assert score({})["classification"] == "Insufficient data"
    assert all(f["effective_weight"] == 0 for f in score({})["indicators"])


def test_partial_coverage_and_confidence():
    evidence = {"lighting":indicator("lighting", 80, .5, .8), "infrastructure":indicator("infrastructure", 40, 1, .5)}
    result = score(evidence)
    assert result["observed_score"] == 60
    assert result["confidence"] == .20
    assert result["data_coverage"] == .325
    assert result["ranking_score"] == 12
    assert score(evidence, True)["observed_score"] > result["observed_score"]


def test_night_requires_lighting_for_high():
    full = {key:indicator(key, 93, 1, 1) for key in DAY}
    assert score(full, True)["classification"] == "High indicator score"
    del full["lighting"]
    assert score(full, True)["classification"] == "Moderate indicator score"


def candidate(identifier, metres, evidence):
    return dict(id=identifier, distance_m=metres, duration_s=metres/1.27, labels=[], warnings=[], **score(evidence))


def test_fair_comparison_matches_shared_factors_and_cap():
    evidence = {key:indicator(key, 65, 1, 1) for key in ("lighting","infrastructure","facilities")}
    a = candidate("a", 100, {**evidence, "incidents":indicator("incidents", 100, 1, 1)})
    b = candidate("b", 110, {**evidence, "lighting":indicator("lighting", 95, 1, 1)})
    common = common_comparison([a,b])
    assert "incidents" not in common["keys"]
    assert common["scores"]["b"] > common["scores"]["a"]
    ordered, _, eligible = rank([a,b], 1, 30)
    assert ordered[0]["id"] == "b"
    assert "Safety-prioritised route" in b["labels"]
    ordered, _, eligible = rank([candidate("a",100,evidence),candidate("b",131,evidence)], 1, 30)
    assert eligible == 1 and not ordered[1]["is_within_detour"]


def test_sparse_routes_get_distance_ranking():
    a = candidate("a",100,{"activity":indicator("activity",30,1,1)})
    b = candidate("b",110,{"lighting":indicator("lighting",100,1,1)})
    routes, comparison, _ = rank([a,b],1,30)
    assert routes[0] == a and comparison["weight"] == 0
    assert all("Safety-prioritised route" not in item["labels"] for item in routes)


def test_graph_baseline_weighted_detour_and_disconnected():
    graph = demo_graph()
    baseline, weighted, *_ = optimise(graph, A, B, 1, 30, True)
    assert baseline == PATHS[0]
    assert weighted == PATHS[2]
    assert nx.path_weight(graph, weighted, "cost") < nx.path_weight(graph, baseline, "cost")
    assert optimise(graph,A,B,1,0) == [baseline]
    graph.add_node((0, 0))
    with pytest.raises(ApiError, match="disconnected"):
        optimise(graph,A,(0,0),1,30)
    assert edge_cost(100,0,.2,0) == 100
    assert edge_cost(100,None,0,1) == pytest.approx(265)
    assert edge_cost(100,20,.8,1) > edge_cost(100,95,.8,1)


def test_mapped_lighting_unknown_and_restricted_access():
    elements = [
        dict(type="way", tags={"highway":"footway","lit":"yes"},geometry=[{"lon":0,"lat":0},{"lon":.001,"lat":0}]),
        dict(type="way", tags={"highway":"residential"},geometry=[{"lon":.001,"lat":0},{"lon":.002,"lat":0}]),
        dict(type="node", tags={"highway":"street_lamp"},lon=.0018,lat=0),
    ]
    corridor = Corridor(elements,[0,0],"2026-01-01T00:00:00Z",False)
    evidence, segments, lamps = corridor.analyse([[0,0],[.002,0]])
    light = evidence["lighting"]
    assert light["lit_m"] > 70 and light["unknown_m"] > 100 and light["unlit_m"] == 0
    assert math.isclose(sum(segment["length_m"] for segment in segments),222.39)
    assert len(lamps) == 1
    assert not walkable({"highway":"footway","access":"private"})
    assert not walkable({"highway":"motorway","foot":"yes"})
    assert infrastructure({"highway":"steps"}) == 38


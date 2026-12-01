from math import isclose, isfinite

from ..config import DAY, NIGHT, NAMES
from ..models import iso, utc

UNKNOWN = {
    "incidents": "No suitable verified historical dataset covers this route.",
    "activity": "Measured footfall data is unavailable.",
}


def clamp(value):
    return max(0, min(100, value))


def validate_weights(weights):
    if set(weights) != set(NAMES) or any(not isfinite(w) or w < 0 for w in weights.values()):
        raise ValueError("Invalid indicator weights")
    if not isclose(sum(weights.values()), 1, abs_tol=1e-9):
        raise ValueError("Indicator weights must sum to one")


def weights_for(night):
    return NIGHT if night else DAY


for weights in (DAY, NIGHT):
    validate_weights(weights)


def indicator(key, score=None, coverage=0, reliability=0, source=None, source_type=None,
              observed_at=None, retrieved_at=None, status=None, explanation=None, **details):
    known = score is not None and coverage > 0
    return dict(key=key, name=NAMES[key], score=round(clamp(score), 2) if known else None,
                coverage=min(1, coverage) if known else 0, reliability=min(1, max(0, reliability)) if known else 0,
                source=source, source_type=source_type, observed_at=observed_at, retrieved_at=retrieved_at,
                status=(status or ("available" if coverage >= .999 else "partial")) if known else "unavailable",
                explanation=explanation or UNKNOWN.get(key, "Comparable data is unavailable."), **details)


def score(evidence, night=False, config=None):
    config = config or {}
    factors = []
    for key, weight in weights_for(night).items():
        item = evidence.get(key) or indicator(key)
        if item["status"] == "unavailable" or item["score"] is None:
            item = {**item, "score": None, "coverage": 0, "reliability": 0}
        factors.append(dict(item, weight=weight, effective_weight=weight * item["coverage"] * item["reliability"]))
    confidence = sum(f["effective_weight"] for f in factors)
    coverage = sum(f["weight"] * f["coverage"] for f in factors)
    observed = sum(f["effective_weight"] * (f["score"] or 0) for f in factors) / confidence if confidence else None
    ranking = observed * confidence ** config.get("RANK_CONFIDENCE_POWER", 1) if confidence else None
    classification = "Insufficient data"
    if observed is not None and confidence + 1e-9 >= config.get("MODERATE_CONFIDENCE", .5):
        high = observed >= config.get("HIGH_SCORE", 80) and confidence + 1e-9 >= config.get("HIGH_CONFIDENCE", .7)
        if night and factors[0]["coverage"] < config.get("NIGHT_HIGH_LIGHTING_COVERAGE", .65):
            high = False
        classification = ("High indicator score" if high else "Moderate indicator score"
                          if observed >= config.get("MODERATE_SCORE", 60) else "Low indicator score")
    return dict(observed_score=round(observed, 2) if observed is not None else None,
                ranking_score=round(ranking, 2) if ranking is not None else None,
                confidence=round(confidence, 5), data_coverage=round(coverage, 5),
                classification=classification, indicators=factors)


def common_comparison(routes):
    if not routes:
        return {"weight": 0, "keys": [], "scores": {}}
    shared = [{f["key"]: f for f in route["indicators"]} for route in routes]
    weights = {key: min(items[key]["effective_weight"] for items in shared) for key in NAMES}
    total = sum(weights.values())
    scores = {route["id"]: round(sum(weights[key] * (items[key]["score"] or 0) for key in NAMES) / total, 2)
              for route, items in zip(routes, shared)} if total else {}
    return dict(weight=round(total, 5), keys=[key for key in NAMES if weights[key]], scores=scores)


def rank(routes, preference, detour, minimum=.5):
    shortest = min(routes, key=lambda r: (r["distance_m"], r["duration_s"]))
    eligible = [r for r in routes if r["distance_m"] <= shortest["distance_m"] * (1 + detour / 100) + 1e-6]
    common = common_comparison(eligible)
    comparable = common["weight"] >= minimum and len(eligible) > 1
    observed = common["scores"]
    # Compare on the same factor mix and discount that shared evidence consistently.
    def utility(route, safety):
        speed = shortest["distance_m"] / route["distance_m"]
        evidence = observed.get(route["id"], 0) * common["weight"] / 100
        return (1 - safety) * speed + safety * evidence if comparable else speed

    ordered = sorted(eligible, key=lambda r: (-utility(r, preference), r["distance_m"], r["id"]))
    if len(ordered) == 1:
        ordered[0]["labels"].append("Only route within detour limit" if len(routes) > 1 else "Only walking route available")
    shortest["labels"].append("Shortest of returned routes" if shortest.get("routing_source") == "Valhalla"
                              else "Shortest walking route")
    if comparable:
        if max(observed.values()) - min(observed.values()) > .01:
            max(eligible, key=lambda r: (utility(r, 1), -r["distance_m"]))["labels"].append("Safety-prioritised route")
        max(eligible, key=lambda r: (utility(r, .5), -r["distance_m"]))["labels"].append("Balanced route")
    elif len(routes) > 1 and len(eligible) > 1:
        for route in routes:
            route["warnings"].append("Shared evidence is too limited for a safety recommendation. Routes are ordered by distance.")
    outside = sorted((route for route in routes if route not in eligible), key=lambda r: r["distance_m"])
    for route in outside:
        route["labels"].append("Exceeds detour limit")
    stamp = iso(utc())
    for route in routes:
        route.update(is_within_detour=route in eligible, additional_distance_m=round(route["distance_m"] - shortest["distance_m"]),
                     additional_time_s=round(route["duration_s"] - shortest["duration_s"]),
                     analysis_timestamp=stamp)
    return ordered + outside, common_comparison(routes), len(eligible)


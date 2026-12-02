from shapely import LineString

from ..models import iso, utc
from .graph import make_graph, optimise
from .safety import indicator

PLACES = [
    dict(name="Juniper Library", address="West Campus · Illustrative district", coordinates=[77.5918, 12.9773]),
    dict(name="Cedar Metro", address="Central District · Illustrative district", coordinates=[77.6042, 12.9785]),
    dict(name="Aster Commons", address="Garden Quarter · Illustrative district", coordinates=[77.5985, 12.9798]),
]
A, B, C = [tuple(place["coordinates"]) for place in PLACES]
PATHS = [
    [A, (77.5941,12.9773), (77.5951,12.9780), (77.5994,12.9780), (77.6004,12.9785), B],
    [A, (77.5928,12.9760), (77.5969,12.9760), (77.5980,12.9764),(77.6025,12.9764), (77.6025,12.9785), B],
    [A, (77.5918,12.9792), (77.5946,12.9798), C, (77.6014,12.9798), (77.6042,12.9791), B],
]
FACILITIES = [
    dict(name="Aster Clinic", kind="clinic", coordinates=[77.5997,12.98035]),
    dict(name="Garden Police Post", kind="police", coordinates=[77.5953,12.9802]),
    dict(name="Cedar Medical Centre", kind="hospital", coordinates=[77.6022,12.9770]),
]
SHOPS = [
    dict(type="node", id=1, lon=77.5982, lat=12.9800, tags=dict(name="Aster Corner Market", shop="convenience", opening_hours="24/7")),
    dict(type="node", id=2, lon=77.6015, lat=12.9796, tags=dict(name="Cedar Cycle Shop", shop="bicycle", opening_hours="Mo-Sa 09:00-20:00")),
    dict(type="node", id=3, lon=77.6039, lat=12.9786, tags=dict(name="Juniper Books", shop="books")),
]


def route_samples(route):
    """Place fictional observations on the illustrative graph only."""
    points = route["geometry"]["coordinates"]
    line = LineString(points if points[0] < points[-1] else points[::-1])
    lamps = [line.interpolate(fraction, normalized=True).coords[0] for fraction in (.13, .3, .52, .72, .9)]
    activity = route["evidence"]["activity"]["score"]
    incident_score = route["evidence"]["incidents"]["score"]
    count, level = (72, "Busy") if activity >= 75 else (46, "Moderate") if activity >= 60 else (28, "Light")
    cases = [dict(id="demo-incident-1", category="Blocked footpath", age_days=2,
                  coordinates=line.interpolate(.36, normalized=True).coords[0])]
    if incident_score < 75:
        cases.append(dict(id="demo-incident-2", category="Bicycle near-miss", age_days=5,
                          coordinates=line.interpolate(.69, normalized=True).coords[0]))
    return lamps, dict(source="SafeStride synthetic fixture",
                       crowd=dict(pedestrians=count, minutes=15, level=level,
                                  coordinates=line.interpolate(.57, normalized=True).coords[0]),
                       incidents=cases)


def sample(key, value, explanation, coverage=1, **details):
    return indicator(key, value, coverage, .92, "SafeStride synthetic fixture", "demonstration_data",
                     retrieved_at=iso(utc()), explanation=explanation, **details)


def edge_evidence(branch, index):
    lit = ([0, None, 0, 100, None], [100, 0, None, 100, 100, None], [100, 100, 100, 100, 100, 100])[branch][index]
    return dict(
        lighting=sample("lighting", lit, "Illustrative street-lighting tags."),
        infrastructure=sample("infrastructure", [45, 74, 93][branch], "Illustrative pedestrian infrastructure."),
        incidents=sample("incidents", [49, 70, 89][branch], "Synthetic historical incident exposure."),
        facilities=sample("facilities", [57, 62, 82][branch], "Illustrative mapped facilities."),
        activity=sample("activity", [49, 66, 78][branch], "Synthetic activity evidence."),
    )


def demo_graph():
    return make_graph((a, b, edge_evidence(branch, i))
                      for branch, path in enumerate(PATHS) for i, (a, b) in enumerate(zip(path, path[1:])))


def routes(start, end, preference, detour, night):
    graph = demo_graph()
    paths = optimise(graph, tuple(start), tuple(end), preference, detour, night)
    result = []
    for path in paths:
        edges = [graph[a][b] for a, b in zip(path, path[1:])]
        total = sum(edge["length"] for edge in edges)
        evidence = {}
        for key in edges[0]["evidence"]:
            known = [(edge["length"], edge["evidence"][key]) for edge in edges if edge["evidence"][key]["score"] is not None]
            covered = sum(length for length, _ in known)
            item = edges[0]["evidence"][key]
            evidence[key] = sample(key, sum(length * f["score"] for length, f in known) / covered if covered else None,
                                   item["explanation"], covered / total)
        segments = []
        for a, b, edge in zip(path, path[1:], edges):
            light = edge["evidence"]["lighting"]["score"]
            segments.append(dict(coordinates=[a, b], length_m=edge["length"], coverage=light is not None,
                                 lighting="unknown" if light is None else "lit" if light else "unlit"))
        lit_length = sum(s["length_m"] for s in segments if s["lighting"] == "lit")
        unlit = sum(s["length_m"] for s in segments if s["lighting"] == "unlit")
        evidence["lighting"].update(lit_m=round(lit_length), unlit_m=round(unlit), unknown_m=round(total-lit_length-unlit))
        result.append(dict(geometry=dict(type="LineString", coordinates=path), distance_m=total,
                           duration_s=sum(edge["duration"] for edge in edges), evidence=evidence, segments=segments))
    return result


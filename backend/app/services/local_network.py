import json
from functools import lru_cache
from pathlib import Path

import networkx as nx
from shapely import LineString, Point

from ..models import iso, utc
from ..validation import ApiError, coordinates, distance
from .graph import optimise
from .mapping import infrastructure, walkable
from .safety import indicator


@lru_cache(maxsize=3)
def load_graph(path, modified):
    # For a curated OSM-derived extract, node coordinates must coincide at intersections.
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if raw.get("type") != "FeatureCollection":
        raise ValueError("Local network must be a GeoJSON FeatureCollection.")
    graph = nx.DiGraph()
    stamp = iso(utc())
    for feature in raw["features"]:
        tags = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        if geometry.get("type") != "LineString" or not walkable(tags):
            continue
        points = [tuple(coordinates(p)) for p in geometry["coordinates"]]
        speed = 1.0 if tags.get("highway") == "steps" else 1.27
        light = {"yes":100,"no":0}.get(tags.get("lit"))
        description = "Tags from the configured local pedestrian network."
        evidence = {
            "lighting":indicator("lighting",light,1,.84,"Local pedestrian network","mapped_data",
                                 retrieved_at=stamp,explanation=description),
            "infrastructure":indicator("infrastructure",infrastructure(tags),1,.76,"Local pedestrian network",
                                       "estimated_proxy",retrieved_at=stamp,status="estimated",explanation=description),
        }
        direction = tags.get("oneway:foot")
        for a,b in zip(points,points[1:]):
            length = distance(a,b)
            if length <= .01 or length > 2000:
                continue
            data = dict(length=length,duration=length/speed,evidence=evidence)
            if direction != "-1":
                graph.add_edge(a,b,**data)
            if direction not in ("yes","1","true"):
                graph.add_edge(b,a,**data)
    return graph


def local_candidates(path, start, end, preferences):
    if not path:
        return None
    file = Path(path)
    try:
        base = load_graph(str(file), file.stat().st_mtime_ns)
    except (OSError,ValueError,KeyError,TypeError,ApiError):
        return None
    if not base:
        return None
    # Only attach user points to a nearby mapped node. Geometry contains no invented connector.
    anchors = [min(base.nodes, key=lambda node: distance(node, point)) for point in (start,end)]
    if anchors[0] == anchors[1] or any(distance(a,b) > 75 for a,b in zip(anchors,(start,end))):
        return None
    graph = base.copy()
    try:
        selected = optimise(graph,*anchors,preferences["safety_preference"],preferences["max_detour"],
                            preferences["night_mode"])
    except ApiError:
        return None
    output = []
    for points in selected:
        edges = [graph[a][b] for a,b in zip(points,points[1:])]
        total = sum(edge["length"] for edge in edges)
        segments = []
        for a,b,edge in zip(points,points[1:],edges):
            light = edge["evidence"]["lighting"]["score"]
            infra = edge["evidence"]["infrastructure"]["score"]
            segments.append(dict(coordinates=[a,b],length_m=edge["length"],coverage=light is not None,infrastructure_score=infra,
                                 lighting="unknown" if light is None else "lit" if light else "unlit"))
        facts = {}
        for key in ("lighting","infrastructure"):
            known = [(edge["length"],edge["evidence"][key]) for edge in edges if edge["evidence"][key]["score"] is not None]
            covered = sum(length for length,_ in known)
            if known:
                first = known[0][1]
                facts[key] = indicator(key,sum(length*f["score"] for length,f in known)/covered,covered/total,
                                       first["reliability"],first["source"],first["source_type"],
                                       retrieved_at=first["retrieved_at"],explanation=first["explanation"])
        light_totals = {key+"_m":round(sum(s["length_m"] for s in segments if s["lighting"] == key))
                        for key in ("lit","unlit","unknown")}
        facts.setdefault("lighting",indicator("lighting"))
        facts["lighting"].update(light_totals)
        output.append(dict(geometry=dict(type="LineString",coordinates=list(points)),distance_m=total,
                           duration_s=sum(edge["duration"] for edge in edges),local_evidence=facts,local_segments=segments))
    return output


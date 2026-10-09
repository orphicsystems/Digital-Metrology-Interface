"""Provenance/dependency projection for the visualizer.

Edges are retained computational relationships. They are not physical coupling
and not statistical similarity. This module does not run NCP correction,
covariance propagation, or incremental recomputation.
"""
from __future__ import annotations

from typing import Any

GRAPH_SCHEMA = "gaugelink.visualizer-graph.v1"
PROVENANCE = "provenance"
PHYSICAL = "NOT_ESTABLISHED"
STATISTICAL = "NOT_USED_FOR_THIS_CHANNEL"
NODE_KINDS = {"raw-source", "correction-profile", "covariance", "analysis", "audit", "claim"}
RESULT_KINDS = {"covariance", "analysis", "audit", "claim"}
NCP_GRAPH_KEYS = ("dependency_graph", "artifact_graph", "source_graph", "graph")
REVIEW_STATUSES = {"REFUSED"}


def ncp_artifact_binding(native: dict[str, Any] | None) -> str:
    """Name how much of an NCP inspect record is available. Do not walk unknown schemas."""
    if type(native) is not dict or not native:
        return "NOT_BOUND"
    if any(key in native for key in NCP_GRAPH_KEYS):
        return "PRESENT_UNPROJECTED"
    results = native.get("results")
    if type(results) is dict and results:
        return "RESULTS_RETAINED_PROJECTION"
    if native.get("executions"):
        return "RESULTS_RETAINED_PROJECTION"
    return "NOT_BOUND"


def default_graph_focus(model: dict[str, Any] | None) -> str:
    if not model:
        return "selection"
    status = ((model.get("profile") or {}).get("calibrationApplicability") or {}).get("status")
    return "calibration-review" if status in REVIEW_STATUSES else "selection"


def _node(identity: str, kind: str, **metadata: Any) -> dict[str, Any]:
    if kind not in NODE_KINDS:
        raise ValueError("Unknown provenance node kind")
    return {"id": identity, "kind": kind, "relationKind": PROVENANCE, **metadata}


def _edge(source: str, target: str) -> dict[str, Any]:
    return {"from": source, "to": target, "relationKind": PROVENANCE}


def event_node_id(event_id: str | None) -> str | None:
    return None if event_id is None else f"raw:{event_id}"


def analysis_node_id(analysis: dict[str, Any] | None) -> str | None:
    if analysis is None or type(analysis.get("id")) is not str or not analysis["id"]:
        return None
    return f"analysis:{analysis['id']}"


def _is_measurement(row: dict[str, Any]) -> bool:
    return row.get("status") != "interrupted"


def build_provenance_graph(events: list[dict[str, Any]], analysis: dict[str, Any] | None,
                           profile: dict[str, Any], *, mode: str,
                           scenario: str | None = None,
                           ncp_native: dict[str, Any] | None = None) -> dict[str, Any]:
    """Project the computational neighborhood of one scalar force channel.

    The edges come from retained events, the correction profile, analysis
    source links, the arithmetic audit, and declared claims. An unknown NCP
    graph schema is not walked. Incremental recomputation is not performed.
    """
    applicability = profile.get("calibrationApplicability") or {}
    binding = ncp_artifact_binding(ncp_native) if mode == "retained" else "NOT_BOUND"
    nodes = [
        _node("correction-profile", "correction-profile",
              label="Correction profile",
              status=applicability.get("status"),
              calibrationRef=profile.get("calibrationRef"),
              configurationId=profile.get("configurationId")),
        _node("covariance", "covariance",
              label="Observation covariance",
              status="UNKNOWN",
              bound=False,
              jointCovariance="NOT_BOUND"),
    ]
    edges = [_edge("correction-profile", "covariance")]
    for row in events:
        identity = f"raw:{row['id']}"
        nodes.append(_node(identity, "raw-source", label=row["id"], eventId=row["id"],
                           status=row["status"], token=row.get("originalToken")))
        if _is_measurement(row):
            edges.append(_edge(identity, "correction-profile"))
    linked = set(analysis["sourceEventIds"]) if analysis else set()
    analysis_id = analysis_node_id(analysis)
    if analysis is not None and analysis_id is not None:
        nodes.append(_node(analysis_id, "analysis", label=analysis.get("label") or analysis["id"],
                           analysisId=analysis["id"], status="AVAILABLE",
                           uncertainty=analysis.get("uncertainty"),
                           audit=analysis.get("audit")))
        edges.append(_edge("covariance", analysis_id))
        for event_id in analysis["sourceEventIds"]:
            edges.append(_edge(f"raw:{event_id}", analysis_id))
        nodes.append(_node("audit", "audit", label="Arithmetic audit",
                           status=analysis.get("audit") or "NOT_PERFORMED"))
        edges.append(_edge(analysis_id, "audit"))
        if analysis.get("nominalComparison") is not None:
            nodes.append(_node("claim:nominal", "claim", label="Nominal comparison",
                               status=analysis.get("nominalComparison"),
                               claimType="estimated"))
            edges.append(_edge(analysis_id, "claim:nominal"))
    graph = {
        "schema": GRAPH_SCHEMA,
        "source": "synthetic_declaration" if mode == "synthetic" else "retained_projection",
        "scenario": scenario,
        "ncpArtifactGraph": binding,
        "recomputed": False,
        "relationKinds": {
            "provenance": "Retained computational edges from source to result and claim",
            "physicalCoupling": PHYSICAL,
            "statisticalSimilarity": STATISTICAL,
        },
        "nodes": nodes,
        "edges": edges,
        "linkedEventIds": sorted(linked),
        "note": ("Selecting a reading shows its raw source, correction profile, "
                 "covariance, analysis and downstream claims. This is a provenance "
                 "graph, not a spatial sensor graph and not statistical similarity."),
    }
    graph = validate_graph(graph)
    refused = applicability.get("status") in REVIEW_STATUSES
    flagged = {row["id"] for row in review_impact(graph)["needsReview"]} if refused else set()
    for node in graph["nodes"]:
        node["needsReview"] = node["id"] in flagged
    graph["reviewRequired"] = refused
    graph["reviewReason"] = ("Correction profile is refused; downstream retained results need review"
                             if refused else None)
    return graph


def validate_graph(graph: dict[str, Any]) -> dict[str, Any]:
    if type(graph) is not dict or graph.get("schema") != GRAPH_SCHEMA:
        raise ValueError("Unsupported visualizer provenance graph")
    kinds = graph.get("relationKinds") or {}
    if kinds.get("physicalCoupling") != PHYSICAL:
        raise ValueError("Provenance graph cannot claim physical coupling")
    if kinds.get("statisticalSimilarity") not in {STATISTICAL, "FIXTURE_ONLY"}:
        raise ValueError("Statistical similarity cannot be mixed into provenance edges")
    if graph.get("recomputed") is not False:
        raise ValueError("Visualizer graph projection cannot recompute NCP results")
    identities = [row.get("id") for row in graph.get("nodes") or []]
    if any(type(item) is not str or not item for item in identities) or len(set(identities)) != len(identities):
        raise ValueError("Provenance nodes require unique identifiers")
    known = set(identities)
    for edge in graph.get("edges") or []:
        if edge.get("relationKind") != PROVENANCE:
            raise ValueError("Visualizer edges must be provenance relationships")
        if edge.get("from") not in known or edge.get("to") not in known:
            raise ValueError("Provenance edge refers to a missing node")
        if edge["from"] == edge["to"]:
            raise ValueError("Provenance edge cannot be reflexive")
    return graph


def children(graph: dict[str, Any]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {row["id"]: [] for row in graph["nodes"]}
    for edge in graph["edges"]:
        out[edge["from"]].append(edge["to"])
    return out


def parents(graph: dict[str, Any]) -> dict[str, list[str]]:
    incoming: dict[str, list[str]] = {row["id"]: [] for row in graph["nodes"]}
    for edge in graph["edges"]:
        incoming[edge["to"]].append(edge["from"])
    return incoming


def _walk(start: str, adjacency: dict[str, list[str]]) -> list[str]:
    seen: list[str] = []
    pending = list(adjacency.get(start, []))
    while pending:
        current = pending.pop(0)
        if current in seen:
            continue
        seen.append(current)
        pending.extend(adjacency.get(current, []))
    return seen


def neighborhood(graph: dict[str, Any], node_id: str | None) -> dict[str, Any]:
    """Ancestors and descendants of one node. Missing nodes stay empty."""
    validate_graph(graph)
    if node_id is None or node_id not in {row["id"] for row in graph["nodes"]}:
        return {"selectedNodeId": node_id, "ancestors": [], "descendants": [],
                "relatedNodeIds": [], "found": False}
    ancestors = _walk(node_id, parents(graph))
    descendants = _walk(node_id, children(graph))
    related = [node_id, *ancestors, *descendants]
    return {
        "selectedNodeId": node_id,
        "ancestors": ancestors,
        "descendants": descendants,
        "relatedNodeIds": list(dict.fromkeys(related)),
        "found": True,
        "relationKind": PROVENANCE,
    }


def review_impact(graph: dict[str, Any], *, source_id: str = "correction-profile") -> dict[str, Any]:
    """Name downstream results that need review if the correction source changes.

    This is a provenance walk. It does not recompute values or covariance.
    """
    if not graph:
        return {"changedSourceId": source_id, "found": False, "needsReview": [],
                "recomputed": False, "relationKind": PROVENANCE,
                "physicalCoupling": PHYSICAL, "statisticalSimilarity": STATISTICAL,
                "reviewRequired": False,
                "note": "No provenance graph is bound."}
    view = neighborhood(graph, source_id)
    by_id = {row["id"]: row for row in graph["nodes"]}
    needs = [by_id[identity] for identity in view["descendants"]
             if by_id[identity]["kind"] in RESULT_KINDS]
    return {
        "changedSourceId": source_id,
        "found": view["found"],
        "needsReview": [{"id": row["id"], "kind": row["kind"], "label": row.get("label"),
                         "status": row.get("status")} for row in needs],
        "recomputed": False,
        "relationKind": PROVENANCE,
        "physicalCoupling": PHYSICAL,
        "statisticalSimilarity": STATISTICAL,
        "reviewRequired": bool(graph.get("reviewRequired")),
        "note": ("These downstream retained results need review because the correction "
                 "profile is refused. Incremental recomputation remains NCP's job."
                 if graph.get("reviewRequired") else
                 "If this correction profile is withdrawn or replaced, these downstream "
                 "retained results need review. Incremental recomputation remains NCP's job."),
    }


def _empty_reveal(event_id: str | None) -> dict[str, Any]:
    return {
        "selectedEventId": event_id,
        "selectedNodeId": event_node_id(event_id),
        "found": False,
        "analysisLink": None,
        "roles": {"rawSource": None, "correctionProfile": None, "covariance": None,
                  "analysis": None, "audit": None, "claims": []},
        "relatedNodeIds": [],
        "relationKind": PROVENANCE,
        "physicalCoupling": PHYSICAL,
        "statisticalSimilarity": STATISTICAL,
    }


def selection_reveal(graph: dict[str, Any] | None, event_id: str | None,
                     analysis: dict[str, Any] | None) -> dict[str, Any]:
    """Name the retained neighborhood of one selected measurement.

    Unlinked or interrupted events do not inherit analysis or claims just
    because they share a channel-level correction profile.
    """
    if not graph:
        return _empty_reveal(event_id)
    validate_graph(graph)
    by_id = {row["id"]: row for row in graph["nodes"]}
    raw_id = event_node_id(event_id)
    raw = None if raw_id is None else by_id.get(raw_id)
    linked = set(analysis["sourceEventIds"]) if analysis else set()
    linked_to_analysis = bool(event_id and analysis is not None and event_id in linked)
    analysis_id = analysis_node_id(analysis)
    claims = [row for row in graph["nodes"] if row["kind"] == "claim"]
    is_measurement = raw is not None and raw.get("status") != "interrupted"
    roles = {
        "rawSource": raw,
        "correctionProfile": by_id.get("correction-profile") if is_measurement else None,
        "covariance": by_id.get("covariance") if is_measurement else None,
        "analysis": by_id.get(analysis_id) if linked_to_analysis and analysis_id else None,
        "audit": by_id.get("audit") if linked_to_analysis else None,
        "claims": claims if linked_to_analysis else [],
    }
    related = []
    for item in (roles["rawSource"], roles["correctionProfile"], roles["covariance"],
                 roles["analysis"], roles["audit"], *roles["claims"]):
        if item is not None:
            related.append(item["id"])
    return {
        "selectedEventId": event_id,
        "selectedNodeId": raw_id,
        "found": raw is not None,
        "analysisLink": None if analysis is None else linked_to_analysis,
        "roles": roles,
        "relatedNodeIds": related,
        "relationKind": PROVENANCE,
        "physicalCoupling": PHYSICAL,
        "statisticalSimilarity": STATISTICAL,
    }

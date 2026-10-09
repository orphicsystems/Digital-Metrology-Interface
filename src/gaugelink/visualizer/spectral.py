"""Bounded Laplacian diagnostics on known abstract graphs.

This is a graph-connectivity check. It is not provenance, physical coupling,
calibration, or fault identification. A single scalar force channel does not
use a spatial sensor graph. Do not generalize these fixtures into a sensor
network until withheld multi-channel runs exist and a baseline comparison
favors the spectral feature.
"""
from __future__ import annotations

import json
import math
from importlib.resources import files
from typing import Any

SCHEMA = "gaugelink.known-graph.v1"
CHANNEL_SCHEMA = "gaugelink.spectral-channels.v1"
ZERO = 1e-8
MEANING = (
    "A vanishing second-smallest Laplacian eigenvalue means the graph is "
    "disconnected. The multiplicity of eigenvalue 0 equals the number of "
    "connected components. Disconnection includes isolated nodes and also "
    "two or more nonempty disjoint groups. It does not by itself identify "
    "an isolated node, a physical coupling, a calibration error, or a fault."
)


def load_fixtures() -> dict[str, Any]:
    return json.loads(files("gaugelink").joinpath("fixtures/known-graphs.json").read_text())


def load_channel_fixtures() -> dict[str, Any]:
    return json.loads(files("gaugelink").joinpath("fixtures/spectral-channels.json").read_text())


def adjacency(nodes: list[str], edges: list[list[str]]) -> list[list[float]]:
    index = {name: i for i, name in enumerate(nodes)}
    size = len(nodes)
    matrix = [[0.0] * size for _ in range(size)]
    for pair in edges:
        if len(pair) != 2 or pair[0] not in index or pair[1] not in index:
            raise ValueError("Known-graph edge refers to a missing node")
        if pair[0] == pair[1]:
            raise ValueError("Known-graph fixtures are simple undirected graphs")
        i, j = index[pair[0]], index[pair[1]]
        matrix[i][j] = matrix[j][i] = 1.0
    return matrix


def laplacian(nodes: list[str], edges: list[list[str]]) -> list[list[float]]:
    adjacent = adjacency(nodes, edges)
    degrees = [sum(row) for row in adjacent]
    size = len(nodes)
    return [[(degrees[i] if i == j else 0.0) - adjacent[i][j] for j in range(size)]
            for i in range(size)]


def connected_components(nodes: list[str], edges: list[list[str]]) -> list[list[str]]:
    parent = {name: name for name in nodes}

    def find(name: str) -> str:
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    for left, right in edges:
        a, b = find(left), find(right)
        if a != b:
            parent[b] = a
    groups: dict[str, list[str]] = {}
    for name in nodes:
        groups.setdefault(find(name), []).append(name)
    return list(groups.values())


def isolated_nodes(nodes: list[str], edges: list[list[str]]) -> list[str]:
    touched = {name for pair in edges for name in pair}
    return [name for name in nodes if name not in touched]


def _jacobi_eigenvalues(matrix: list[list[float]], *, sweeps: int = 32) -> list[float]:
    """Symmetric Jacobi rotations. Fixtures stay small; this is not a sensor solver."""
    size = len(matrix)
    if size == 0:
        return []
    work = [row[:] for row in matrix]
    for _ in range(sweeps):
        peak, p, q = 0.0, 0, 1
        for i in range(size):
            for j in range(i + 1, size):
                if abs(work[i][j]) > peak:
                    peak, p, q = abs(work[i][j]), i, j
        if peak < ZERO:
            break
        diff = work[q][q] - work[p][p]
        tau = (diff / (2 * work[p][q])) if work[p][q] else 0.0
        t = math.copysign(1 / (abs(tau) + math.hypot(1, tau)), tau) if tau else 1.0
        c = 1 / math.hypot(1, t)
        s = t * c
        app, aqq, apq = work[p][p], work[q][q], work[p][q]
        work[p][p] = app - t * apq
        work[q][q] = aqq + t * apq
        work[p][q] = work[q][p] = 0.0
        for i in range(size):
            if i in {p, q}:
                continue
            aip, aiq = work[i][p], work[i][q]
            work[i][p] = work[p][i] = c * aip - s * aiq
            work[i][q] = work[q][i] = s * aip + c * aiq
    return sorted(work[i][i] for i in range(size))


def diagnose(nodes: list[str], edges: list[list[str]]) -> dict[str, Any]:
    values = _jacobi_eigenvalues(laplacian(nodes, edges))
    groups = connected_components(nodes, edges)
    isolated = isolated_nodes(nodes, edges)
    zeros = sum(1 for value in values if abs(value) <= ZERO)
    second = values[1] if len(values) > 1 else None
    return {
        "schema": "gaugelink.spectral-connectivity.v1",
        "relationKind": "statistical_similarity",
        "physicalCoupling": "NOT_ESTABLISHED",
        "provenance": "NOT_THIS_DIAGNOSTIC",
        "calibration": "NOT_ESTABLISHED",
        "faultIdentification": "NOT_ESTABLISHED",
        "nodeCount": len(nodes),
        "edgeCount": len(edges),
        "eigenvalues": values,
        "secondSmallestEigenvalue": second,
        "zeroEigenvalueMultiplicity": zeros,
        "connectedComponents": len(groups),
        "componentSizes": sorted(len(group) for group in groups),
        "isolatedNodes": isolated,
        "disconnected": len(groups) > 1,
        "meaning": MEANING,
        "not": ["isolated_nodes_only", "physical_coupling", "calibration", "fault_identification"],
    }


def fixture_report(name: str, fixture: dict[str, Any] | None = None) -> dict[str, Any]:
    document = fixture or load_fixtures()[name]
    if document.get("schema") != SCHEMA:
        raise ValueError("Unsupported known-graph fixture")
    report = diagnose(document["nodes"], document["edges"])
    report["fixture"] = name
    report["expected"] = document.get("expected")
    return report


def pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 2:
        return None
    mean_l = sum(left) / len(left)
    mean_r = sum(right) / len(right)
    num = sum((a - mean_l) * (b - mean_r) for a, b in zip(left, right))
    den_l = math.sqrt(sum((a - mean_l) ** 2 for a in left))
    den_r = math.sqrt(sum((b - mean_r) ** 2 for b in right))
    if den_l == 0 or den_r == 0:
        return None
    return num / (den_l * den_r)


def similarity_graph(series: dict[str, list[float]], *, threshold: float) -> dict[str, Any]:
    nodes = list(series)
    edges: list[list[str]] = []
    correlations: list[dict[str, Any]] = []
    for i, left in enumerate(nodes):
        for right in nodes[i + 1:]:
            value = pearson(series[left], series[right])
            correlations.append({"from": left, "to": right, "pearson": value})
            if value is not None and abs(value) >= threshold:
                edges.append([left, right])
    return {"nodes": nodes, "edges": edges, "correlations": correlations,
            "threshold": threshold, "relationKind": "statistical_similarity"}


def _baseline_components(nodes: list[str], edges: list[list[str]]) -> int:
    return len(connected_components(nodes, edges))


def experiment_run(name: str, run: dict[str, Any], *, threshold: float) -> dict[str, Any]:
    graph = similarity_graph(run["series"], threshold=threshold)
    report = diagnose(graph["nodes"], graph["edges"])
    baseline = _baseline_components(graph["nodes"], graph["edges"])
    return {
        "run": name,
        "role": run.get("role"),
        "relationKind": "statistical_similarity",
        "physicalCoupling": "NOT_ESTABLISHED",
        "provenance": "NOT_THIS_EXPERIMENT",
        "threshold": threshold,
        "expectedComponents": run.get("expectedComponents"),
        "baselineConnectedComponents": baseline,
        "spectralConnectedComponents": report["connectedComponents"],
        "secondSmallestEigenvalue": report["secondSmallestEigenvalue"],
        "zeroEigenvalueMultiplicity": report["zeroEigenvalueMultiplicity"],
        "isolatedNodes": report["isolatedNodes"],
        "agreeWithBaseline": baseline == report["connectedComponents"],
        "agreeWithExpected": report["connectedComponents"] == run.get("expectedComponents"),
        "outperformsBaseline": False,
        "note": ("Spectral component count is the Laplacian view of the same "
                 "thresholded correlation graph the covariance baseline uses. "
                 "Agreement is expected; this is not a performance win."),
        "correlations": graph["correlations"],
        "meaning": MEANING,
    }


def experiment_report(document: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bounded multi-channel check on synthetic withheld series.

    The feature is statistical similarity. It is not applied to the scalar
    force-channel provenance graph. Drive topology-estimation methods are not
    imported; their assumptions remain unchecked.
    """
    fixture = document or load_channel_fixtures()
    if fixture.get("schema") != CHANNEL_SCHEMA:
        raise ValueError("Unsupported spectral-channel fixture")
    if fixture.get("relationKind") != "statistical_similarity":
        raise ValueError("Channel experiment must stay statistical similarity")
    if fixture.get("physicalCoupling") != "NOT_ESTABLISHED":
        raise ValueError("Channel experiment cannot claim physical coupling")
    threshold = fixture["threshold"]
    runs = {name: experiment_run(name, row, threshold=threshold)
            for name, row in fixture["runs"].items()}
    withheld = [row for row in runs.values() if row["role"] == "withheld"]
    return {
        "schema": "gaugelink.spectral-experiment.v1",
        "relationKind": "statistical_similarity",
        "physicalCoupling": "NOT_ESTABLISHED",
        "provenance": "NOT_THIS_EXPERIMENT",
        "calibration": "NOT_ESTABLISHED",
        "faultIdentification": "NOT_ESTABLISHED",
        "appliedToScalarForceChannel": False,
        "threshold": threshold,
        "runs": runs,
        "withheldAgreement": all(row["agreeWithBaseline"] and row["agreeWithExpected"]
                                 for row in withheld),
        "outperformsCovarianceBaseline": False,
        "meaning": MEANING,
        "note": fixture.get("note"),
    }


def main() -> int:
    reports = {name: fixture_report(name) for name in load_fixtures()}
    print(json.dumps({"knownGraphs": reports, "experiment": experiment_report()},
                     indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

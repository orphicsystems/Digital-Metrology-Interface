"use strict";
// Illustrative playback only. These functions never modify retained events.
const MIN_WINDOW = 12;
function copy(state) { return Object.assign({}, state); }
function initialPlayback(eventCount, visibleLimit) {
  if (eventCount < 0 || visibleLimit < MIN_WINDOW) throw new Error("Invalid playback bounds");
  return { index: 0, playing: false, windowSize: Math.min(visibleLimit, Math.max(eventCount, MIN_WINDOW)),
           eventCount: eventCount, visibleLimit: visibleLimit };
}
function visibleBounds(playback) {
  const count = playback.eventCount, window = playback.windowSize;
  if (count <= window) return [0, count];
  const start = Math.max(0, playback.index - Math.floor(window / 2));
  const end = Math.min(count, start + window);
  return [Math.max(0, end - window), end];
}
function selectPlayback(playback, index) {
  if (playback.eventCount === 0) return Object.assign(copy(playback), { index: 0, playing: false });
  return Object.assign(copy(playback), { index: Math.min(Math.max(0, index), playback.eventCount - 1) });
}
function advancePlayback(playback) {
  if (playback.eventCount === 0 || playback.index >= playback.eventCount - 1)
    return Object.assign(copy(playback), { playing: false });
  return Object.assign(copy(playback), { index: playback.index + 1, playing: true });
}
function togglePlay(playback) {
  if (playback.eventCount === 0) return Object.assign(copy(playback), { playing: false });
  if (playback.playing) return Object.assign(copy(playback), { playing: false });
  const next = playback.index >= playback.eventCount - 1 ? selectPlayback(playback, 0) : playback;
  return Object.assign(copy(next), { playing: true });
}
function zoomPlayback(playback, direction) {
  let size = playback.windowSize;
  if (direction === "in") size = Math.max(MIN_WINDOW, Math.floor(size / 1.6));
  else if (direction === "out") size = Math.min(playback.visibleLimit, Math.ceil(size * 1.6));
  else throw new Error("Zoom direction must be in or out");
  return Object.assign(copy(playback), { windowSize: size });
}
function eventNodeId(eventId) { return eventId == null ? null : `raw:${eventId}`; }
function analysisNodeId(analysis) {
  return analysis && typeof analysis.id === "string" && analysis.id ? `analysis:${analysis.id}` : null;
}
function graphChildren(graph) {
  const out = {};
  (graph.nodes || []).forEach(row => { out[row.id] = []; });
  (graph.edges || []).forEach(edge => { out[edge.from].push(edge.to); });
  return out;
}
function walkFrom(start, adjacency) {
  const seen = [];
  const pending = (adjacency[start] || []).slice();
  while (pending.length) {
    const current = pending.shift();
    if (seen.includes(current)) continue;
    seen.push(current);
    pending.push(...(adjacency[current] || []));
  }
  return seen;
}
function reviewImpact(graph, sourceId) {
  const changed = sourceId || "correction-profile";
  const empty = {
    changedSourceId: changed, found: false, needsReview: [], recomputed: false,
    relationKind: "provenance", physicalCoupling: "NOT_ESTABLISHED",
    statisticalSimilarity: "NOT_USED_FOR_THIS_CHANNEL",
    reviewRequired: false,
    note: "No provenance graph is bound."
  };
  if (!graph || !graph.nodes) return empty;
  const known = new Set(graph.nodes.map(row => row.id));
  if (!known.has(changed)) return empty;
  const descendants = walkFrom(changed, graphChildren(graph));
  const byId = {};
  graph.nodes.forEach(row => { byId[row.id] = row; });
  const kinds = new Set(["covariance", "analysis", "audit", "claim"]);
  const already = graph.reviewRequired === true;
  return {
    changedSourceId: changed, found: true,
    needsReview: descendants.filter(id => kinds.has(byId[id].kind)).map(id => ({
      id, kind: byId[id].kind, label: byId[id].label == null ? null : byId[id].label,
      status: byId[id].status == null ? null : byId[id].status
    })),
    recomputed: false, relationKind: "provenance",
    physicalCoupling: "NOT_ESTABLISHED",
    statisticalSimilarity: "NOT_USED_FOR_THIS_CHANNEL",
    reviewRequired: already,
    note: already
      ? "These downstream retained results need review because the correction profile is refused. Incremental recomputation remains NCP's job."
      : "If this correction profile is withdrawn or replaced, these downstream retained results need review. Incremental recomputation remains NCP's job."
  };
}
function emptyReveal(eventId) {
  return {
    selectedEventId: eventId, selectedNodeId: eventNodeId(eventId), found: false,
    analysisLink: null,
    roles: { rawSource: null, correctionProfile: null, covariance: null, analysis: null, audit: null, claims: [] },
    relatedNodeIds: [], relationKind: "provenance", physicalCoupling: "NOT_ESTABLISHED",
    statisticalSimilarity: "NOT_USED_FOR_THIS_CHANNEL"
  };
}
function selectionReveal(graph, eventId, analysis) {
  if (!graph || !graph.nodes) return emptyReveal(eventId);
  const byId = {};
  graph.nodes.forEach(row => { byId[row.id] = row; });
  const rawId = eventNodeId(eventId);
  const raw = rawId == null ? null : (byId[rawId] || null);
  const linked = analysis ? new Set(analysis.sourceEventIds) : new Set();
  const linkedToAnalysis = !!(eventId && analysis && linked.has(eventId));
  const analysisId = analysisNodeId(analysis);
  const claims = graph.nodes.filter(row => row.kind === "claim");
  const isMeasurement = raw != null && raw.status !== "interrupted";
  const roles = {
    rawSource: raw,
    correctionProfile: isMeasurement ? (byId["correction-profile"] || null) : null,
    covariance: isMeasurement ? (byId.covariance || null) : null,
    analysis: linkedToAnalysis && analysisId ? (byId[analysisId] || null) : null,
    audit: linkedToAnalysis ? (byId.audit || null) : null,
    claims: linkedToAnalysis ? claims : []
  };
  const related = [];
  [roles.rawSource, roles.correctionProfile, roles.covariance, roles.analysis, roles.audit, ...roles.claims]
    .forEach(item => { if (item) related.push(item.id); });
  return {
    selectedEventId: eventId, selectedNodeId: rawId, found: raw != null,
    analysisLink: analysis == null ? null : linkedToAnalysis, roles, relatedNodeIds: related,
    relationKind: "provenance", physicalCoupling: "NOT_ESTABLISHED",
    statisticalSimilarity: "NOT_USED_FOR_THIS_CHANNEL"
  };
}
function projectSelection(model, playback) {
  const events = model.events;
  const bounds = visibleBounds(playback);
  const event = events.length ? events[playback.index] : null;
  const analysis = model.analysis;
  const linked = analysis ? new Set(analysis.sourceEventIds) : new Set();
  const diagnostics = new Set((model.diagnostics || []).map(row => row.relatedEventId));
  const selectedId = event ? event.id : null;
  const graph = model.graph;
  return {
    selectedEventId: selectedId,
    selectedIndex: event ? playback.index : null,
    playing: playback.playing,
    trace: { start: bounds[0], end: bounds[1], eventIds: events.slice(bounds[0], bounds[1]).map(row => row.id) },
    pipelineStageIds: event ? event.path.slice() : [],
    evidenceEventId: selectedId,
    analysisLink: analysis ? linked.has(selectedId) : null,
    diagnosticEventId: diagnostics.has(selectedId) ? selectedId : null,
    graphReveal: selectionReveal(graph, selectedId, analysis),
    reviewImpact: graph ? reviewImpact(graph) : reviewImpact(null),
    agentExecution: "NOT_RECORDED",
    sourceMutated: false
  };
}
function sourceKind(model) {
  if (model.source && model.source.mode === "retained") return "REPLAY";
  if (model.source && model.source.mode === "synthetic") return "SIMULATION";
  return "UNKNOWN";
}
function lookupField(model, path) {
  if (path === "source.kind") return sourceKind(model);
  let current = path.startsWith("calibration.")
    ? ((model.profile && model.profile.calibrationApplicability) || {})
    : model;
  const keys = path.startsWith("calibration.") ? path.split(".").slice(1) : path.split(".");
  for (const key of keys) {
    if (current == null || typeof current !== "object") return null;
    current = current[key];
  }
  return current === undefined ? null : current;
}
function compareSources(left, right) {
  const fields = [
    ["source.mode", "Source mode"], ["source.kind", "Inspection kind"],
    ["summary.status", "Run status"], ["summary.events", "Event count"],
    ["health.transport", "Transport"], ["health.dataQuality", "Data quality"],
    ["health.analysis", "Analysis validity"], ["health.physicalQualification", "Physical qualification"],
    ["health.calibration", "Calibration reference"], ["analysis.value", "Declared result"],
    ["analysis.unit", "Result unit"], ["analysis.uncertainty", "Uncertainty"],
    ["analysis.audit", "Arithmetic audit"], ["profile.instrument", "Instrument"],
    ["profile.configurationId", "Configuration"], ["calibration.status", "Profile applicability"],
    ["calibration.validatedRange", "Validated range"], ["calibration.reasons", "Applicability reasons"]
  ];
  const leftRef = left.profile ? left.profile.calibrationRef : null;
  const rightRef = right.profile ? right.profile.calibrationRef : null;
  const leftStatus = left.profile && left.profile.calibrationApplicability ? left.profile.calibrationApplicability.status : null;
  const rightStatus = right.profile && right.profile.calibrationApplicability ? right.profile.calibrationApplicability.status : null;
  return {
    schema: "gaugelink.visualizer-compare.v1",
    computedAccuracy: false,
    merged: false,
    substituted: false,
    calibrationChanged: leftRef !== rightRef || leftStatus !== rightStatus,
    leftNeedsReview: reviewImpact(left.graph || null).needsReview,
    rightNeedsReview: reviewImpact(right.graph || null).needsReview,
    leftSourceId: left.source.runId,
    rightSourceId: right.source.runId,
    fields: fields.map(([id, label]) => {
      const lv = lookupField(left, id), rv = lookupField(right, id);
      return { id, label, left: lv, right: rv, same: JSON.stringify(lv) === JSON.stringify(rv) };
    })
  };
}
function indicatedApplicability(model, event) {
  const base = Object.assign({}, (model.profile && model.profile.calibrationApplicability) || {});
  const bounds = base.validatedRange;
  if (!event || typeof event.value !== "number" || !Array.isArray(bounds) || bounds.length !== 2) {
    base.indicatedInRange = null;
    return base;
  }
  const inRange = event.value >= bounds[0] && event.value <= bounds[1];
  const reasons = (base.reasons || []).slice();
  let status = base.status;
  if (!inRange) {
    status = "REFUSED";
    if (!reasons.some(item => String(item).toLowerCase().includes("outside")))
      reasons.push("Indicated force is outside the validated range");
  }
  base.indicatedInRange = inRange;
  base.status = status;
  base.reasons = reasons;
  return base;
}
function evidenceExport(model, view, scope) {
  if (scope !== "selected-event" && scope !== "current-source") throw new Error("Export scope must be selected-event or current-source");
  const analysis = model.analysis;
  const event = view.selectedIndex == null ? null : model.events[view.selectedIndex];
  const payload = {
    schema: "gaugelink.visualizer-export.v1",
    scope,
    newEvidenceLedger: false,
    sourceMutated: false,
    authority: model.authority,
    source: {
      mode: model.source.mode, kind: sourceKind(model), live: false,
      runId: model.source.runId, manifestId: model.source.manifestId || null,
      scenario: model.source.scenario || null
    },
    identifiers: {
      runId: model.source.runId, manifestId: model.source.manifestId || null,
      selectedEventId: view.selectedEventId || null,
      analysisId: analysis ? analysis.id : null,
      configurationId: model.profile ? model.profile.configurationId : null,
      sampleRef: model.profile ? model.profile.sampleRef : null,
      procedureRef: model.profile ? model.profile.procedureRef : null,
      selectedNodeId: view.graphReveal ? view.graphReveal.selectedNodeId : null,
      relatedNodeIds: view.graphReveal && view.graphReveal.relatedNodeIds ? view.graphReveal.relatedNodeIds.slice() : [],
      needsReviewIds: view.reviewImpact && view.reviewImpact.needsReview ? view.reviewImpact.needsReview.map(row => row.id) : []
    },
    graph: {
      relationKind: "provenance",
      recomputed: false,
      reviewRequired: !!(model.graph && model.graph.reviewRequired),
      ncpArtifactGraph: model.graph ? model.graph.ncpArtifactGraph : null
    },
    health: model.health,
    note: "Projection export. Not a new evidence store or analysis execution."
  };
  if (scope === "selected-event") {
    payload.event = event ? {
      id: event.id, status: event.status, originalToken: event.originalToken,
      unit: event.unit, byteCount: event.byteCount, recordedTime: event.recordedTime,
      timestampOrigin: event.timestampOrigin, sourceLink: event.sourceLink,
      qualityFlags: event.qualityFlags || []
    } : null;
  } else {
    payload.eventIds = model.events.map(row => row.id);
    payload.eventCount = model.events.length;
  }
  return payload;
}
globalThis.GaugeLinkReplay = { initialPlayback, visibleBounds, selectPlayback, advancePlayback, togglePlay, zoomPlayback, projectSelection, sourceKind, compareSources, indicatedApplicability, evidenceExport, selectionReveal, reviewImpact, eventNodeId };

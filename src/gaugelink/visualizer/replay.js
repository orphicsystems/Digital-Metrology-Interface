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
function resetZoom(playback) {
  return Object.assign(copy(playback), { windowSize: playback.visibleLimit });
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
const STATUS_CODES = {
  NP: "Not performed. No retained NCP execution receipt is bound.",
  UNK: "Unknown. Completeness, qualification, or calibration is not established.",
  NA: "Not applicable or not authorized. A frontend control cannot grant this."
};
const FAULT_DEMO_TITLES = ["malformed", "interrupted"];
const STAGE_IDS = ["instrument", "interface", "bytes", "decode", "validate", "retain", "analysis", "report"];
function statusMeters(model) {
  const health = model.health, summary = model.summary;
  const transport = health.transport, events = summary.events, accepted = summary.accepted;
  return [
    {
      id: "transport", label: "Transport", detail: "Bounded receive · no transmit",
      value: transport, kind: "state", code: null,
      numerator: transport === "BOUNDED_STOP" ? 1 : null,
      denominator: (transport === "BOUNDED_STOP" || transport === "FAULT") ? 1 : null,
      fill: transport === "BOUNDED_STOP" ? 1 : null, countNote: null,
      explanation: transport === "BOUNDED_STOP"
        ? "Receive completed its declared bound. This is a transport state, not completeness or physical qualification."
        : "Transport is a receive-path state. It is not a measured percentage."
    },
    {
      id: "completeness", label: "Data completeness", detail: "Host receipt, not sensor time",
      value: health.dataCompleteness, kind: "unknown", code: "UNK",
      numerator: null, denominator: null, fill: null,
      countNote: events ? (accepted + " accepted of " + events + " retained events") : "No retained events",
      explanation: STATUS_CODES.UNK + " Accepted-event counts are not a completeness percentage."
    },
    {
      id: "physical", label: "Physical qualification", detail: "Software success is not certification",
      value: health.physicalQualification, kind: "unknown", code: "UNK",
      numerator: null, denominator: null, fill: null, countNote: null,
      explanation: STATUS_CODES.UNK + " Physical qualification stays independent of transport health."
    }
  ];
}
function statusPills(model) {
  const analysis = model.analysis, health = model.health, agent = model.agentUse;
  const execution = (agent.stages || []).find(row => row.id === "execution") || {state: "NOT_AUTHORIZED"};
  const analysisPill = analysis
    ? {id: "analysis", label: "Analysis", code: null, value: health.analysis,
       detail: analysis.label || "Declared result is bound",
       explanation: "A retained result is present. This does not mean NCP ran in this session."}
    : {id: "analysis", label: "Analysis", code: "NP", value: health.analysis,
       detail: "Declared NCP result unavailable in this fixture", explanation: STATUS_CODES.NP};
  const calibrationPill = health.calibration === "REFERENCED"
    ? {id: "calibration", label: "Calibration", code: null, value: health.calibration,
       detail: (model.profile && model.profile.calibrationRef) || "Reference recorded",
       explanation: "A calibration reference is recorded. Applicability is a separate inspector."}
    : {id: "calibration", label: "Calibration", code: "UNK", value: health.calibration,
       detail: "No certificate bound", explanation: STATUS_CODES.UNK};
  return [analysisPill, calibrationPill, {
    id: "agent", label: "Agent grant", code: "NA", value: execution.state || "NOT_AUTHORIZED",
    detail: agent.reason || "Proposal not recorded",
    explanation: STATUS_CODES.NA + " Confidence does not authorize execution."
  }];
}
function gaugeState(model, event) {
  const profile = model.profile || {};
  const applicability = indicatedApplicability(model, event);
  const bounds = applicability.validatedRange;
  const hasRange = Array.isArray(bounds) && bounds.length === 2 && bounds.every(item => typeof item === "number" && Number.isFinite(item));
  const base = {
    quantity: profile.quantity || "force", channel: profile.channelId,
    unit: event && event.unit != null ? event.unit : profile.unit,
    applicability: applicability.status, clamped: false, fabricatedRange: false
  };
  if (!event) return Object.assign({state: "empty", token: null, display: "—", parsedValue: null, range: null, needle: null, reason: "NO DATA"}, base);
  const token = event.originalToken;
  const value = typeof event.value === "number" && Number.isFinite(event.value) ? event.value : null;
  const display = token != null ? token : "—";
  if (value == null || event.status === "rejected" || event.status === "interrupted") {
    return Object.assign({
      state: event.status === "rejected" || event.status === "interrupted" ? "invalid" : "unknown",
      token, display, parsedValue: value, range: hasRange ? bounds.slice() : null, needle: null,
      reason: event.error || event.status
    }, base);
  }
  if (!hasRange) return Object.assign({
    state: "no-declared-range", token, display, parsedValue: value, range: null, needle: null,
    reason: "No declared validated range. The needle is not placed."
  }, base);
  const low = bounds[0], high = bounds[1];
  if (low === high) return Object.assign({
    state: "no-declared-range", token, display, parsedValue: value, range: [low, high], needle: null,
    reason: "Declared range has no span. The needle is not placed."
  }, base);
  if (value < low || value > high) return Object.assign({
    state: "out-of-range", token, display, parsedValue: value, range: [low, high], needle: null,
    reason: "Indicated force is outside the validated range"
  }, base);
  return Object.assign({
    state: "ready", token, display, parsedValue: value, range: [low, high],
    needle: (value - low) / (high - low), reason: null
  }, base);
}
function stageFields(model, event, stageId) {
  const profile = model.profile || {}, analysis = model.analysis;
  const row = (label, value) => ({label, value});
  if (stageId === "instrument") return {
    inputs: [row("Source mode", model.source.mode), row("Live", model.source.live)],
    outputs: [row("Instrument", profile.instrument)],
    identifiers: [row("Run", model.source.runId), row("Channel", profile.channelId)]
  };
  if (stageId === "interface") return {
    inputs: [row("Declared record format", profile.declaredRecordFormat), row("Runtime", profile.runtimeIdentity)],
    outputs: [row("Interface software", profile.interfaceSoftware)],
    identifiers: [row("Configuration", profile.configurationId)]
  };
  if (stageId === "bytes") return {
    inputs: [row("Raw hex", event.rawHex || "(empty)"), row("Timestamp origin", event.timestampOrigin)],
    outputs: [row("Byte count", event.byteCount), row("Raw text", event.rawText || "(empty)")],
    identifiers: [row("Event", event.id)]
  };
  if (stageId === "decode") return {
    inputs: [row("Raw text", event.rawText || "(empty)")],
    outputs: [row("Original token", event.originalToken),
              row("Parsed value", typeof event.value === "number" ? event.value : null),
              row("Display precision digits", event.displayPrecisionDigits)],
    identifiers: [row("Token source", event.originalTokenSource)]
  };
  if (stageId === "validate") return {
    inputs: [row("Original token", event.originalToken), row("Instrument resolution", event.instrumentResolution)],
    outputs: [row("Status", event.status), row("Quality flags", (event.qualityFlags || []).join(", "))],
    identifiers: [row("Event", event.id)]
  };
  if (stageId === "retain") return {
    inputs: [row("Status", event.status), row("Recorded time", event.recordedTime), row("Sensor time", event.acquisitionTime)],
    outputs: [row("Retained event", event.id), row("Source link", event.sourceLink)],
    identifiers: [row("Analysis links", (event.analysisResultIds || []).join(", ") || "None")]
  };
  if (stageId === "analysis") {
    if (!analysis) return {
      inputs: [row("Selected event", event.id)], outputs: [row("Result", null)],
      identifiers: [row("NCP execution", "NOT_RECORDED")]
    };
    return {
      inputs: [row("Source event ids", (analysis.sourceEventIds || []).join(", "))],
      outputs: [row("Result", analysis.value), row("Unit", analysis.unit),
                row("Uncertainty", analysis.uncertainty), row("Transformation", analysis.transformation)],
      identifiers: [row("Result id", analysis.id), row("Algorithm", analysis.algorithmVersion), row("Audit", analysis.audit)]
    };
  }
  return {
    inputs: [row("Selected event", event.id), row("Analysis link", (event.analysisResultIds || []).join(", ") || "None")],
    outputs: [row("Inspection", "Read-only projection")],
    identifiers: [row("Authority", "read-only")]
  };
}
function stageInspection(model, event, stageId) {
  const meta = (model.stages || []).find(row => row.id === stageId);
  if (!meta) throw new Error("Unknown processing stage");
  if (!event) return {
    id: stageId, label: meta.label, detail: meta.detail, status: "unavailable",
    failureReason: null, onSelectedPath: false, inputs: [], outputs: [], identifiers: [],
    explanation: "No event is selected."
  };
  const path = event.path || [];
  const onPath = path.indexOf(stageId) >= 0;
  const analysis = model.analysis;
  const linked = !!(analysis && (analysis.sourceEventIds || []).indexOf(event.id) >= 0);
  let status = "skipped", failure = null, explanation = "This stage is not on the selected event’s retained path.";
  if (stageId === "bytes" && event.status === "interrupted") {
    status = "failed"; failure = event.error || "Transport interruption";
    explanation = "Bytes were not retained for this interruption.";
  } else if (stageId === "decode" && event.status === "rejected" && event.originalToken == null) {
    status = "failed"; failure = event.error || "Decode did not produce a token";
    explanation = "The original token is unknown. Display digits are not instrument resolution.";
  } else if (stageId === "validate" && event.status === "rejected") {
    status = "failed"; failure = event.error || "Validation rejected this reading";
    explanation = "Rejected events stay in the trace. No sample is invented.";
  } else if (stageId === "analysis") {
    if (!analysis) {
      status = "unavailable"; failure = "NCP was not executed. No analysis receipt is bound.";
      explanation = STATUS_CODES.NP;
    } else if (!linked) {
      status = "skipped"; failure = "Selected event is not a source of the retained result.";
      explanation = "Analysis is present on the source, but this event is not linked.";
    } else { status = "completed"; explanation = "Selected event contributes to the retained result."; }
  } else if (stageId === "report") {
    if (!analysis && !onPath) {
      status = "unavailable"; failure = "No retained report is bound.";
      explanation = "Inspection continues. Missing NCP integration stays visible.";
    } else if (onPath) { status = "completed"; explanation = "Read-only inspection of retained records."; }
    else status = "skipped";
  } else if (onPath) {
    status = "completed"; explanation = "This stage is on the selected event’s evidenced path.";
  } else if (event.status === "rejected" || event.status === "interrupted" || event.status === "unlinked") {
    explanation = "Earlier failure or missing link skipped this stage.";
  }
  const fields = stageFields(model, event, stageId);
  return {
    id: stageId, label: meta.label, detail: meta.detail, status, failureReason: failure,
    onSelectedPath: onPath, inputs: fields.inputs, outputs: fields.outputs,
    identifiers: fields.identifiers, explanation
  };
}
function allStageInspections(model, event) {
  return STAGE_IDS.map(id => stageInspection(model, event, id));
}
function faultDemoSource(workspace, currentId) {
  const rows = (workspace.catalog || []).filter(row => FAULT_DEMO_TITLES.indexOf(row.title) >= 0 && row.unavailable !== true)
    .sort((a, b) => FAULT_DEMO_TITLES.indexOf(a.title) - FAULT_DEMO_TITLES.indexOf(b.title));
  if (!rows.length) return {sourceId: null, available: false, reason: "No synthetic fault fixture is in this catalog."};
  const chosen = rows.find(row => row.id !== currentId) || rows[0];
  return {sourceId: chosen.id, available: true, title: chosen.title,
          reason: "Loads a synthetic fault fixture. Retained observations are not altered."};
}
function graphNodeInspection(model, nodeId) {
  const graph = model.graph;
  if (!graph || nodeId == null) return {selectedNodeId: nodeId, found: false, node: null, ancestors: [], descendants: [],
    explanation: "No provenance node is selected."};
  const byId = {};
  (graph.nodes || []).forEach(row => { byId[row.id] = row; });
  const incoming = {};
  (graph.nodes || []).forEach(row => { incoming[row.id] = []; });
  (graph.edges || []).forEach(edge => { incoming[edge.to].push(edge.from); });
  const ancestors = walkFrom(nodeId, incoming);
  const descendants = walkFrom(nodeId, graphChildren(graph));
  const node = byId[nodeId] || null;
  return {
    selectedNodeId: nodeId, found: !!node,
    node: node ? {id: node.id, kind: node.kind, label: node.label, status: node.status, needsReview: !!node.needsReview} : null,
    ancestors, descendants,
    explanation: "Selecting a result names contributing observations, the correction profile, and downstream dependants. Values are not recomputed."
  };
}
function authoritativeSelection(model, playback, view) {
  const event = view.selectedIndex == null ? null : model.events[view.selectedIndex];
  const start = view.trace.start, end = view.trace.end;
  return {
    sourceId: model.source.runId, sourceMode: model.source.mode,
    eventId: event ? event.id : null, channel: model.profile ? model.profile.channelId : null,
    playbackIndex: playback.index, playing: playback.playing,
    visibleStart: start, visibleEnd: end,
    visibleRange: end ? (start + 1) + "–" + end : "0–0",
    eventCount: playback.eventCount
  };
}
globalThis.GaugeLinkReplay = { initialPlayback, visibleBounds, selectPlayback, advancePlayback, togglePlay, zoomPlayback, resetZoom, projectSelection, sourceKind, compareSources, indicatedApplicability, evidenceExport, selectionReveal, reviewImpact, eventNodeId, STATUS_CODES, statusMeters, statusPills, gaugeState, stageInspection, allStageInspections, faultDemoSource, graphNodeInspection, authoritativeSelection };

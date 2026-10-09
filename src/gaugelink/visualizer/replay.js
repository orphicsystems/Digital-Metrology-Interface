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
function projectSelection(model, playback) {
  const events = model.events;
  const bounds = visibleBounds(playback);
  const event = events.length ? events[playback.index] : null;
  const analysis = model.analysis;
  const linked = analysis ? new Set(analysis.sourceEventIds) : new Set();
  const diagnostics = new Set((model.diagnostics || []).map(row => row.relatedEventId));
  const selectedId = event ? event.id : null;
  return {
    selectedEventId: selectedId,
    selectedIndex: event ? playback.index : null,
    playing: playback.playing,
    trace: { start: bounds[0], end: bounds[1], eventIds: events.slice(bounds[0], bounds[1]).map(row => row.id) },
    pipelineStageIds: event ? event.path.slice() : [],
    evidenceEventId: selectedId,
    analysisLink: analysis ? linked.has(selectedId) : null,
    diagnosticEventId: diagnostics.has(selectedId) ? selectedId : null,
    agentExecution: "NOT_RECORDED",
    sourceMutated: false
  };
}
globalThis.GaugeLinkReplay = { initialPlayback, visibleBounds, selectPlayback, advancePlayback, togglePlay, zoomPlayback, projectSelection };

"use strict";
const fs = require("fs");
const path = require("path");
eval(fs.readFileSync(path.join(__dirname, "../src/gaugelink/visualizer/replay.js"), "utf8"));
const contract = JSON.parse(fs.readFileSync(path.join(__dirname, "playback-contract.json"), "utf8"));
const replay = globalThis.GaugeLinkReplay;
let state = replay.initialPlayback(contract.eventCount, contract.visibleLimit);
for (const step of contract.steps) {
  if (step.operation === "select") state = replay.selectPlayback(state, step.argument);
  else if (step.operation === "zoom-in") state = replay.zoomPlayback(state, "in");
  else if (step.operation === "zoom-out") state = replay.zoomPlayback(state, "out");
  else if (step.operation === "advance") state = replay.advancePlayback(state);
  const bounds = replay.visibleBounds(state);
  if (state.index !== step.index || state.playing !== step.playing || state.windowSize !== step.windowSize
      || bounds[0] !== step.start || bounds[1] !== step.end) {
    throw new Error(`Replay contract mismatch at ${step.operation}: ${JSON.stringify({state, bounds, step})}`);
  }
}
const model = {events: [{id: "a", path: ["bytes"]}, {id: "b", path: ["analysis"]}], analysis: {sourceEventIds: ["b"]}, diagnostics: []};
const projected = replay.projectSelection(model, replay.selectPlayback(replay.initialPlayback(2, 240), 1));
if (projected.selectedEventId !== "b" || projected.analysisLink !== true || projected.agentExecution !== "NOT_RECORDED" || projected.sourceMutated !== false)
  throw new Error("Selection projection mismatch");
const samples = JSON.parse(fs.readFileSync(path.join(__dirname, "../src/gaugelink/fixtures/visualizer-samples.json"), "utf8"));
const normal = replay.gaugeState(samples.normal, samples.normal.events[1]);
if (normal.state !== "no-declared-range" || normal.needle !== null || normal.display !== "2.020")
  throw new Error("A gauge position requires an evidenced range");
const outOfRange = replay.gaugeState(samples["out-of-range"], samples["out-of-range"].events[2]);
if (outOfRange.state !== "out-of-range" || outOfRange.needle !== null || samples["out-of-range"].events[2].value !== 8)
  throw new Error("Out-of-range values must remain exact and must not be clamped");
const stale = replay.gaugeState(samples.stale, samples.stale.events[0]);
if (stale.state !== "range-not-applicable" || stale.needle !== null || stale.rangeApplicable !== false)
  throw new Error("A refused calibration range must not drive the gauge");
let replayWindow = replay.initialPlayback(500, 240);
replayWindow = replay.zoomPlayback(replayWindow, "in");
replayWindow = replay.resetZoom(replayWindow);
if (replayWindow.windowSize !== 500 || replayWindow.visibleLimit !== 500 || replayWindow.displayLimit !== 240)
  throw new Error("Full-event-range reset mismatch");
let atEnd = replay.selectPlayback(replay.initialPlayback(3, 240), 2);
if (replay.togglePlay(atEnd).playing) throw new Error("Play must not restart at the last event");
let fromStart = replay.togglePlay(replay.initialPlayback(3, 240));
fromStart = replay.advancePlayback(fromStart);
fromStart = replay.selectPlayback(fromStart, 1);
fromStart = replay.advancePlayback(fromStart);
if (fromStart.index !== 2 || fromStart.playing)
  throw new Error("Playback must stop on the last event");
console.log("replay contract: PASS");

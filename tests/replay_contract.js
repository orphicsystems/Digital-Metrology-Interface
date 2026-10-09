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
console.log("replay contract: PASS");

"use strict";
const fs = require("fs");
const path = require("path");
eval(fs.readFileSync(path.join(__dirname, "../src/gaugelink/visualizer/replay.js"), "utf8"));
const replay = globalThis.GaugeLinkReplay;
const samples = JSON.parse(fs.readFileSync(path.join(__dirname, "../src/gaugelink/fixtures/visualizer-samples.json"), "utf8"));
const cases = {
  normal: { index: 1 },
  "out-of-range": { index: 2 },
  interrupted: { index: 3 },
  empty: { index: 0 },
  malformed: { index: 1 }
};
const result = {};
for (const [name, spec] of Object.entries(cases)) {
  const model = samples[name];
  const view = replay.projectSelection(model, replay.selectPlayback(replay.initialPlayback(model.events.length, 240), spec.index));
  if (!view.graphReveal || view.sourceMutated !== false) throw new Error(`graph projection missing for ${name}`);
  if (view.reviewImpact.recomputed !== false) throw new Error(`review impact must not recompute ${name}`);
  if (view.graphReveal.physicalCoupling !== "NOT_ESTABLISHED") throw new Error(`physical coupling claimed for ${name}`);
  result[name] = {
    index: spec.index,
    relatedNodeIds: view.graphReveal.relatedNodeIds,
    needsReview: view.reviewImpact.needsReview.map(row => row.id),
    analysisLink: view.graphReveal.analysisLink
  };
}
if (result.normal.relatedNodeIds[0] !== "raw:demo-reading-002") throw new Error("normal selection mismatch");
if (result["out-of-range"].analysisLink !== false) throw new Error("out-of-range must stay unlinked");
if (result.interrupted.relatedNodeIds.join(",") !== "raw:demo-interruption-004") throw new Error("interrupted neighborhood mismatch");
console.log("GRAPH_CONTRACT " + JSON.stringify(result));

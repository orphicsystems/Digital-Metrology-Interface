"use strict";
const fs = require("fs");
const path = require("path");
eval(fs.readFileSync(path.join(__dirname, "../src/gaugelink/visualizer/replay.js"), "utf8"));
const replay = globalThis.GaugeLinkReplay;
const samples = JSON.parse(fs.readFileSync(path.join(__dirname, "../src/gaugelink/fixtures/visualizer-samples.json"), "utf8"));
const left = samples.normal;
const right = samples.stale;
const table = replay.compareSources(left, right);
if (table.computedAccuracy !== false || table.merged !== false || table.substituted !== false)
  throw new Error("Compare must not invent accuracy");
const status = table.fields.find(row => row.id === "calibration.status");
if (!status || status.left !== "NOT_ESTABLISHED" || status.right !== "REFUSED" || status.same !== false)
  throw new Error("Compare calibration status mismatch");
if (table.calibrationChanged !== true || !table.rightNeedsReview || table.rightNeedsReview.length !== 3)
  throw new Error("Compare must name review impact when the calibration reference differs");
const view = replay.projectSelection(left, replay.selectPlayback(replay.initialPlayback(left.events.length, 240), 1));
const exported = replay.evidenceExport(left, view, "selected-event");
if (exported.newEvidenceLedger !== false || exported.event.id !== "demo-reading-002" || exported.source.live !== false)
  throw new Error("Export package mismatch");
const outside = replay.indicatedApplicability(samples["out-of-range"], samples["out-of-range"].events[2]);
if (outside.indicatedInRange !== false || outside.status !== "REFUSED")
  throw new Error("Out-of-range applicability mismatch");
console.log("workspace contract: PASS");

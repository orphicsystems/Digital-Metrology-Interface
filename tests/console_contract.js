"use strict";
const fs = require("fs");
const path = require("path");
eval(fs.readFileSync(path.join(__dirname, "../src/gaugelink/visualizer/replay.js"), "utf8"));
const samples = JSON.parse(fs.readFileSync(path.join(__dirname, "../src/gaugelink/fixtures/visualizer-samples.json"), "utf8"));
const R = globalThis.GaugeLinkReplay;
const normal = samples.normal;
const meters = R.statusMeters(normal);
const completeness = meters.find(row => row.id === "completeness");
if (!completeness || completeness.fill != null || completeness.numerator != null)
  throw new Error("completeness bar must stay unfilled");
const physical = meters.find(row => row.id === "physical");
if (!physical || physical.fill != null || physical.value !== "NOT_ESTABLISHED")
  throw new Error("physical qualification must stay unknown and unfilled");
if (meters.some(row => row.fill != null || row.numerator != null || row.denominator != null))
  throw new Error("No status bar may imply a percentage without measured numerator and denominator");
const gauge = R.gaugeState(normal, normal.events[1]);
if (gauge.display !== "2.020" || gauge.needle != null || gauge.clamped !== false)
  throw new Error("normal fixture cannot place a needle without a declared range");
const oor = samples["out-of-range"];
const outside = R.gaugeState(oor, oor.events[2]);
if (outside.state !== "out-of-range" || outside.needle != null)
  throw new Error("out-of-range values must not be clamped onto the scale");
const inside = R.gaugeState(oor, oor.events[0]);
if (inside.state !== "ready" || inside.needle !== 0)
  throw new Error("in-range indication must place the needle on the declared range");
const rejected = samples.malformed.events[1];
const decode = R.stageInspection(samples.malformed, rejected, "decode");
if (decode.status !== "fixture-declared-failure") throw new Error("malformed fixture failure must be labelled as declared");
const analysis = R.stageInspection(samples.malformed, rejected, "analysis");
if (analysis.status !== "not-performed") throw new Error("missing NCP receipt must stay not-performed");
const zoomed = R.zoomPlayback(R.initialPlayback(100, 240), "in");
if (R.resetZoom(zoomed).windowSize !== 100) throw new Error("resetZoom must restore the full event range");
const catalog = Object.keys(samples).map(title => ({id: "synthetic-" + title + "-v1", title, unavailable: false}));
const demo = R.faultDemoSource({catalog}, "synthetic-normal-v1");
if (!demo.available || demo.sourceId !== "synthetic-malformed-v1")
  throw new Error("fault demo must select the malformed fixture");
const emptyPlay = R.advancePlayback(R.initialPlayback(0, 240));
if (emptyPlay.playing !== false) throw new Error("empty replay must not keep playing");
const last = R.advancePlayback(Object.assign(R.selectPlayback(R.initialPlayback(4, 240), 3), {playing: true}));
if (last.playing !== false || last.index !== 3) throw new Error("replay must stop on the last event");
const stale = samples.stale;
const staleApp = R.indicatedApplicability(stale, stale.events[0]);
const staleGauge = R.gaugeState(stale, stale.events[0]);
if (staleApp.status !== "REFUSED" || staleGauge.needle !== null || staleGauge.rangeApplicable !== false)
  throw new Error("stale calibration must not position the gauge needle");
const fault = R.stageInspection(samples.malformed, rejected, "decode");
if (fault.status !== "fixture-declared-failure" || !fault.explanation.includes("Synthetic fault fixture"))
  throw new Error("fixture fault labels must remain distinct from executed failures");
const analysisStage = R.stageInspection(normal, normal.events[1], "analysis");
if (analysisStage.status !== "not-performed" || !analysisStage.failureReason.includes("receipt"))
  throw new Error("a fixture result must not claim NCP execution without a receipt");
const normalPill = R.statusPills(normal, normal.events[1]).find(row => row.id === "analysis");
if (normalPill.code !== "NP" || !normalPill.explanation.includes("not executed"))
  throw new Error("synthetic analysis pill must identify non-execution");
const longEvents = Array.from({length: 4096}, (_, index) => ({
  id: `e-${index}`, value: index, status: index % 97 === 0 ? "rejected" : "accepted"
}));
const longIndices = R.traceDisplayIndices(longEvents, 0, longEvents.length, 2050, 240);
if (longIndices.length > 240 || !longIndices.includes(2050)
    || !longIndices.some(index => longEvents[index].status === "rejected"))
  throw new Error("trace downsampling must retain the exact selection and visible fault gaps");
const agent = R.statusPills(samples.normal).find(row => row.id === "agent");
if (!agent || agent.code !== "NA" || agent.value !== "NOT_AUTHORIZED")
  throw new Error("agent grant must stay NA / NOT_AUTHORIZED");
console.log("console contract: PASS");

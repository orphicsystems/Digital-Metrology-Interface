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
if (decode.status !== "failed") throw new Error("malformed decode must fail");
const analysis = R.stageInspection(samples.malformed, rejected, "analysis");
if (analysis.status !== "unavailable") throw new Error("missing NCP receipt must stay unavailable");
const zoomed = R.zoomPlayback(R.initialPlayback(100, 240), "in");
if (R.resetZoom(zoomed).windowSize !== 240) throw new Error("resetZoom must restore the visible limit");
const catalog = Object.keys(samples).map(title => ({id: "synthetic-" + title + "-v1", title, unavailable: false}));
const demo = R.faultDemoSource({catalog}, "synthetic-normal-v1");
if (!demo.available || demo.sourceId !== "synthetic-malformed-v1")
  throw new Error("fault demo must select the malformed fixture");
console.log("console contract: PASS");

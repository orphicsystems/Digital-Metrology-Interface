"use strict";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";
import fs from "node:fs/promises";

const require = createRequire(import.meta.url);
const puppeteer = require("puppeteer-core");
const html = process.env.GAUGELINK_ACCEPTANCE_HTML;
const chrome = process.env.GAUGELINK_CHROME;
if (!html || !chrome) {
  console.error("GAUGELINK_ACCEPTANCE_HTML and GAUGELINK_CHROME are required");
  process.exit(2);
}

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: "new",
  args: ["--no-sandbox", "--disable-gpu", "--font-render-hinting=none"]
});
const page = await browser.newPage();
const failures = [];
const assert = (cond, message) => { if (!cond) failures.push(message); };

await page.setViewport({ width: 1440, height: 1798, deviceScaleFactor: 1 });
await page.goto(pathToFileURL(path.resolve(html)).href);
await page.waitForSelector("#app:not([hidden])");

const screenshotDir = process.env.GAUGELINK_SCREENSHOT_DIR;
if (screenshotDir) await fs.mkdir(screenshotDir, { recursive: true });

const unknownFills = await page.$$eval(
  '.track[data-kind="unknown"] .fill',
  els => els.filter(el => getComputedStyle(el).display !== "none").length
);
assert(unknownFills === 0, "unknown status bars must not render a fill");
assert(await page.$$eval(".track .fill", els => els.length) === 0,
  "status rails must not draw decorative percentage fills");
assert(await page.$eval("#primary", el => el.textContent.includes("2.000")), "first token visible");
assert(await page.$eval("#acquisition button", el => el.disabled), "capture stays disabled");
assert(await page.$eval("#trace svg", el => el.getAttribute("aria-label").includes("Horizontal axis") && el.getAttribute("aria-label").includes("Vertical axis")),
  "trace labels both axes and units");
assert(await page.$$eval("[data-component]", els => els.every(el => el.dataset.selectedEvent === "demo-reading-001")),
  "panels share the authoritative selected event");
if (screenshotDir) await page.screenshot({ path: path.join(screenshotDir, "console-desktop-1440.png"), fullPage: true });
await page.click("#mode");
await page.keyboard.press("ArrowRight");
assert(await page.$eval("#reading", el => el.textContent.trim()) === "2.020", "keyboard next selects and synchronizes the event");
await page.keyboard.press("Home");

await page.$eval("#scrub", el => { el.value = "1"; el.dispatchEvent(new Event("input", { bubbles: true })); });
assert(await page.$eval("#reading", el => el.textContent.trim()) === "2.020", "selected token stays 2.020");
assert(await page.$eval("#evidence", el => el.textContent.includes("2.02")), "parsed value may drop a trailing zero");
assert(await page.$eval("#evidence", el => el.textContent.includes("Unknown") && el.textContent.toLowerCase().includes("sensor")),
  "missing sensor time stays unknown");
assert(await page.$eval("#pointDetail", el => el.textContent.includes("host receipt") && el.textContent.includes("sensor time")),
  "selected point keeps host receipt and sensor time distinct");
assert(await page.$$eval("[data-component]", els => els.every(el => el.dataset.selectedEvent === "demo-reading-002")),
  "scrubbing synchronizes every panel selection");

await page.click('button[data-stage="decode"]');
assert(await page.$eval("#stageInspector", el => el.textContent.includes("2.020")), "decode inspector shows the token");
await page.click('button[data-pill="calibration"]');
assert(await page.$eval("#profile", el => el.textContent.includes("NOT_ESTABLISHED")), "calibration inspector opens");
await page.click('button[data-pill="analysis"]');
assert(await page.$eval("#analysis", el => el.textContent.length > 10), "analysis inspector opens");
assert(await page.$eval("#analysis", el => el.textContent.includes("NCP NOT EXECUTED") && el.textContent.includes("NOT_PERFORMED")),
  "synthetic result is identified as a fixture declaration with no execution");
await page.click('#graphNodes button[data-node="analysis:demo-result-mean"]');
assert(await page.$eval("#graphInspector", el => el.textContent.includes("Contributing observations") && el.textContent.includes("raw:demo-reading-002")),
  "selected provenance result reveals contributing observations");
await page.click('button[data-pill="agent"]');
assert(await page.$eval("#agentRecords", el => el.textContent.includes("NOT_AUTHORIZED") && el.textContent.includes("NOT_RECORDED") && el.textContent.includes("demo-result-mean")),
  "agent panel shows grant, execution receipt and retained result records separately");
await page.click('button[data-journey="compare"]');
await page.select("#compareSource", "synthetic-stale-v1");
assert(await page.$eval("#compare", el => el.textContent.includes("Calibration"))
  && await page.$eval("#compare-panel", el => el.textContent.includes("does not compute accuracy")),
  "compare journey preserves calibration labels and does not claim accuracy");
assert(await page.$eval("#selection", el => el.textContent.includes("demo-reading-002")),
  "changing journeys preserves the authoritative selected event");
await page.click('button[data-journey="inspect"]');

await page.click("#faultDemo");
assert(await page.$eval("#source", el => el.value.includes("malformed")), "fault demo loads the synthetic fault fixture");
assert(await page.$eval("#announce", el => el.textContent.includes("not altered")), "fault demo does not claim mutation");
if (await page.$$('#diagnostics button').then(rows => rows.length)) {
  await page.click("#diagnostics button");
  assert(await page.$eval("#selection", el => el.textContent.includes("demo-reading-002")),
    "diagnostic selects its related event");
  assert(await page.$eval('#stages button[data-stage="decode"]', el => el.getAttribute("aria-current") === "true"),
    "malformed diagnostic opens the evidenced decode failure stage");
}

await page.select("#source", "synthetic-empty-v1");
assert(await page.$eval("#primary", el => el.textContent.includes("—")), "empty source stays empty");
await page.select("#source", "synthetic-stale-v1");
assert(await page.$eval("#profile", el => el.textContent.includes("REFUSED")), "stale calibration is refused");
assert(await page.$eval("#pills [data-pill=calibration] .badge", el => el.textContent.includes("REF")),
  "selected stale calibration pill reports REF");
assert(await page.$$eval("#gaugeScale .needle", els => els.length) === 0, "stale calibration does not position the gauge");
await page.select("#source", "synthetic-out-of-range-v1");
await page.$eval("#scrub", el => { el.value = "2"; el.dispatchEvent(new Event("input", { bubbles: true })); });
assert(await page.$$eval("#gaugeScale .needle", els => els.length) === 0, "out-of-range does not place a needle");
await page.select("#source", "synthetic-normal-v1");
await page.$eval("#scrub", el => { el.value = "0"; el.dispatchEvent(new Event("input", { bubbles: true })); });
await page.click("#play");
await new Promise(resolve => setTimeout(resolve, 2300));
assert(await page.$eval("#selection", el => el.textContent.includes("demo-reading-004")), "playback reaches the final retained event");
assert(await page.$eval("#play", el => el.textContent === "Play"), "playback stops at the final event");
await page.$eval("#scrub", el => { el.value = "3"; el.dispatchEvent(new Event("input", { bubbles: true })); });
await page.click("#play");
assert(await page.$eval("#play", el => el.textContent === "Play"), "Play does not restart from the last event");
await page.click('button[data-journey="export"]');
await page.click("#download");
assert(await page.$eval("#announce", el => el.textContent.toLowerCase().includes("export")), "export announces identifiers");

for (const [width, height, label] of [[1024, 1366, "tablet"], [768, 1024, "small-tablet"], [390, 844, "mobile"]]) {
  await page.setViewport({ width, height, deviceScaleFactor: 1 });
  await page.waitForTimeout(100);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert(overflow <= 0, `${width}px ${label} viewport must not scroll horizontally`);
  const tooSmall = await page.$$eval("button:not(:disabled)", els => els.filter(el => el.getBoundingClientRect().height < 40).length);
  assert(tooSmall === 0, `${width}px ${label} controls must keep readable touch targets`);
  if (screenshotDir) await page.screenshot({ path: path.join(screenshotDir, `console-${label}-${width}.png`), fullPage: true });
}

await browser.close();
if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("console browser acceptance: PASS");

"use strict";
import { createRequire } from "node:module";
import path from "node:path";
import { pathToFileURL } from "node:url";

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

const unknownFills = await page.$$eval(
  '.track[data-kind="unknown"] .fill',
  els => els.filter(el => getComputedStyle(el).display !== "none").length
);
assert(unknownFills === 0, "unknown status bars must not render a fill");
assert(await page.$eval("#primary", el => el.textContent.includes("2.000")), "first token visible");
assert(await page.$eval("#acquisition button", el => el.disabled), "capture stays disabled");

await page.$eval("#scrub", el => { el.value = "1"; el.dispatchEvent(new Event("input", { bubbles: true })); });
assert(await page.$eval("#reading", el => el.textContent.trim()) === "2.020", "selected token stays 2.020");
assert(await page.$eval("#evidence", el => el.textContent.includes("2.02")), "parsed value may drop a trailing zero");
assert(await page.$eval("#evidence", el => el.textContent.includes("Unknown") && el.textContent.toLowerCase().includes("sensor")),
  "missing sensor time stays unknown");

await page.click('button[data-stage="decode"]');
assert(await page.$eval("#stageInspector", el => el.textContent.includes("2.020")), "decode inspector shows the token");
await page.click('button[data-pill="calibration"]');
assert(await page.$eval("#profile", el => el.textContent.includes("NOT_ESTABLISHED")), "calibration inspector opens");
await page.click('button[data-pill="analysis"]');
assert(await page.$eval("#analysis", el => el.textContent.length > 10), "analysis inspector opens");

await page.click("#faultDemo");
assert(await page.$eval("#source", el => el.value.includes("malformed")), "fault demo loads the synthetic fault fixture");
assert(await page.$eval("#announce", el => el.textContent.includes("not altered")), "fault demo does not claim mutation");

await page.select("#source", "synthetic-empty-v1");
assert(await page.$eval("#primary", el => el.textContent.includes("—")), "empty source stays empty");
await page.select("#source", "synthetic-stale-v1");
assert(await page.$eval("#profile", el => el.textContent.includes("REFUSED")), "stale calibration is refused");
await page.select("#source", "synthetic-out-of-range-v1");
await page.$eval("#scrub", el => { el.value = "2"; el.dispatchEvent(new Event("input", { bubbles: true })); });
assert(await page.$$eval("#gaugeScale .needle", els => els.length) === 0, "out-of-range does not place a needle");
await page.select("#source", "synthetic-normal-v1");
await page.click('button[data-journey="export"]');
await page.click("#download");
assert(await page.$eval("#announce", el => el.textContent.toLowerCase().includes("export")), "export announces identifiers");

const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
assert(overflow <= 0, "1440 viewport must not scroll horizontally");

await browser.close();
if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("console browser acceptance: PASS");

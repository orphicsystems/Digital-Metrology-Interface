"""Figma instrument shell. Styling is token-driven and mapped to authorized frames."""
from __future__ import annotations

import html
import json
import os
from importlib.resources import files
from pathlib import Path
from typing import Any

from ..cli import write_new
from .model import retained_model, synthetic_model, validate_model
from .workspace import (FIGMA_SHELL, WORKSPACE_SCHEMA, build_workspace,
                        synthetic_workspace, validate_workspace)

COMPONENTS = (
    {"id": "source-selector", "reads": ["catalog", "source"], "writes": ["sourceId"],
     "anatomy": ["mode label", "source list", "live-unsupported notice"],
     "states": ["replay", "simulation", "unavailable", "live-unsupported"]},
    {"id": "journey-nav", "reads": ["journeys", "session.journey"], "writes": ["journey"],
     "anatomy": ["inspect", "compare", "diagnose", "export"],
     "states": ["current", "available"]},
    {"id": "health-strip", "reads": ["health"], "writes": [],
     "anatomy": ["transport", "data quality", "analysis validity", "physical qualification"],
     "states": ["ok", "warning", "danger"]},
    {"id": "run-metadata", "reads": ["source", "summary", "health", "authority"], "writes": [],
     "anatomy": ["run status", "termination", "event count"],
     "states": ["ready", "empty", "unavailable"]},
    {"id": "primary-measurement", "reads": ["selection", "profile", "analysis.uncertainty"], "writes": [],
     "anatomy": ["quantity", "original token", "unit", "uncertainty"],
     "states": ["ready", "empty", "unknown-uncertainty"]},
    {"id": "measurement-trace", "reads": ["events", "playback"], "writes": ["selection"],
     "anatomy": ["windowed series", "selected point", "gap"],
     "states": ["ready", "empty", "interrupted"]},
    {"id": "event-timeline", "reads": ["events", "selection"], "writes": ["selection"],
     "anatomy": ["event id", "status", "token"],
     "states": ["ready", "empty", "selected"]},
    {"id": "processing-map", "reads": ["stages", "selection.pipelineStageIds"], "writes": [],
     "anatomy": ["logical stage", "selected path"],
     "states": ["ready", "no-selection"]},
    {"id": "dependency-graph", "reads": ["graph", "selection.graphReveal", "selection.reviewImpact"],
     "writes": ["graphFocus"],
     "anatomy": ["raw source", "correction profile", "covariance", "analysis", "claims", "review impact"],
     "states": ["selected-neighborhood", "calibration-review", "analysis-unlinked", "empty"]},
    {"id": "evidence-inspector", "reads": ["selection.evidenceEventId", "events"], "writes": ["selection"],
     "anatomy": ["original token", "raw bytes", "timestamp origin"],
     "states": ["ready", "empty", "unlinked"]},
    {"id": "correction-profile", "reads": ["profile.calibrationApplicability", "selection"], "writes": [],
     "anatomy": ["status", "instrument match", "validated range", "reasons"],
     "states": ["not-established", "applicable", "refused", "out-of-range"]},
    {"id": "provenance", "reads": ["analysis", "profile", "selection.analysisLink"], "writes": [],
     "anatomy": ["result", "transformation", "audit", "uncertainty"],
     "states": ["linked", "unlinked", "analysis-unavailable"]},
    {"id": "diagnostic-timeline", "reads": ["diagnostics"], "writes": ["selection"],
     "anatomy": ["kind", "summary", "related event"],
     "states": ["ready", "empty", "recovered"]},
    {"id": "compare-panel", "reads": ["compare"], "writes": ["compareSourceId"],
     "anatomy": ["field", "left", "right", "same"],
     "states": ["ready", "empty", "no-accuracy"]},
    {"id": "evidence-export", "reads": ["export"], "writes": ["exportScope"],
     "anatomy": ["scope", "identifiers", "download"],
     "states": ["selected-event", "current-source"]},
    {"id": "acquisition-hold", "reads": ["authority"], "writes": [],
     "anatomy": ["disabled capture", "disabled reconnect", "disabled transmit"],
     "states": ["held"]},
    {"id": "agent-use", "reads": ["agentUse"], "writes": [],
     "anatomy": ["proposal", "checks", "execution"],
     "states": ["agent-not-recorded", "not-authorized"]},
)

TOKENS = (
    "color-canvas", "color-surface", "color-inset", "color-text", "color-muted", "color-line",
    "color-accent", "color-warning", "color-danger", "color-ok", "color-focus",
    "font-body", "font-title", "font-data",
    "space-1", "space-2", "space-3", "radius", "size-focus", "motion-duration",
)

TOKEN_ROLES = {
    "color-canvas": "Page ground",
    "color-surface": "Panel fill",
    "color-inset": "Inset display and hold surfaces",
    "color-text": "Primary text",
    "color-muted": "Secondary text and captions",
    "color-line": "Borders and rules",
    "color-accent": "Selection and identity",
    "color-warning": "Degraded or unknown status text",
    "color-danger": "Fault, refuse, or unavailable status text",
    "color-ok": "Accepted or available status text",
    "color-focus": "Visible keyboard focus",
    "font-body": "UI copy; Space Grotesk via SIL OFL, then the system stack",
    "font-title": "Headings; Orbitron via SIL OFL, then the system stack",
    "font-data": "Numerals, identifiers, and bytes; IBM Plex Mono via SIL OFL",
    "space-1": "Tight padding",
    "space-2": "Panel padding",
    "space-3": "Section gap",
    "radius": "Panel corner",
    "size-focus": "Focus outline width",
    "motion-duration": "Illustrative playback interval; ignored when reduced motion",
}

GLOSSARY = {
    "source": "A retained run or synthetic demonstration already loaded in this page",
    "replay": "Inspection of a retained Station run; not live capture",
    "simulation": "Deterministic synthetic fixture; not a physical instrument",
    "live": "Unsupported in this inspection shell",
    "indication": "The original numeric token from the selected event",
    "uncertainty": "Declared analysis uncertainty; unknown stays unknown",
    "validated range": "Indicated-force domain declared on a correction profile",
    "physical qualification": "Independent of transport health and must stay NOT_ESTABLISHED here",
    "export": "A projection identifier package, not a new evidence ledger",
    "dependency graph": "Retained computational edges from raw source to result and claim",
    "physical coupling": "Not established by this provenance graph",
    "statistical similarity": "Not used for a single scalar force channel",
    "review impact": "Downstream retained results that need review if the correction profile changes",
}


def component_inventory() -> dict[str, Any]:
    return {
        "shell": "figma-instrument",
        "theme": "replaceable",
        "figma": {
            **dict(FIGMA_SHELL),
            "url": ("https://www.figma.com/design/"
                    f"{FIGMA_SHELL['authorizedFile']}?node-id="
                    f"{FIGMA_SHELL['authorizedNode'].replace(':', '-')}"),
            "workspaceUrl": ("https://www.figma.com/design/"
                             f"{FIGMA_SHELL['authorizedFile']}?node-id="
                             f"{FIGMA_SHELL['workspaceNode'].replace(':', '-')}"),
            "fonts": {
                "source": "Google Fonts",
                "license": "SIL Open Font License 1.1",
                "bundled": False,
                "faces": ["Orbitron", "IBM Plex Mono", "Space Grotesk"],
            },
            "note": "Visual language from GaugeLink Console; inventory mapping from GaugeLink Workspace",
        },
        "components": list(COMPONENTS),
        "tokens": list(TOKENS),
        "tokenRoles": dict(TOKEN_ROLES),
        "glossary": dict(GLOSSARY),
        "journeys": ["inspect", "compare", "diagnose", "export"],
        "states": ["loading", "ready", "empty", "malformed", "interrupted", "recovered",
                   "stale", "out-of-range", "analysis-unavailable", "unsupported",
                   "agent-not-recorded", "unavailable"],
        "responsive": {
            "minReadableWidthPx": 360,
            "narrowBreakpointPx": 700,
            "traceMinHeightPx": 180,
        },
        "aesthetic": {
            "status": "ESTABLISHED",
            "direction": "Purpose-built digital instrument with Y2K display typography",
            "forbiddenNow": ["generic SaaS card grid", "unrelated cyberpunk effects",
                             "bundled font files", "live-looking ornamental needles"],
        },
    }


def _json_for_script(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render(model: dict[str, Any]) -> bytes:
    """Render one self-contained instrument page from a validated view model."""
    validate_model(model)
    return render_workspace(build_workspace([model], selected_id=model["source"]["runId"]))


def render_workspace(workspace: dict[str, Any]) -> bytes:
    """Render the instrument workspace using the authorized Figma tokens."""
    validate_workspace(workspace)
    replay = files("gaugelink.visualizer").joinpath("replay.js").read_text(encoding="utf-8")
    selected = workspace["models"].get(workspace["selectedSourceId"])
    title = "GaugeLink — instrument workspace"
    if selected is not None:
        title = f"GaugeLink — {selected['source']['label']}"
    before, after = _HTML.split("__REPLAY__", 1)
    page = (before.replace("__TITLE__", html.escape(title))
            .replace("__WORKSPACE__", _json_for_script(workspace))
            .replace("__MODEL__", _json_for_script(selected or {"schema": WORKSPACE_SCHEMA, "unavailable": True}))
            + replay + after)
    return page.encode("utf-8")


def export(output: str | Path, *, directory: str | Path | None = None, scenario: str | None = None,
           workspace: bool = False) -> dict[str, Any]:
    """Write one no-clobber visualizer outside any retained source run."""
    destination = Path(output)
    if workspace:
        if directory is not None or scenario is not None:
            raise ValueError("Workspace export is the synthetic catalog; use --run for one retained source")
        document = synthetic_workspace()
        selected = document["models"][document["selectedSourceId"]]
        write_new(destination, render_workspace(document))
        os.chmod(destination, 0o600)
        return {"status": "VISUALIZER_READY", "output": str(destination), "mode": "workspace",
                "scenario": None, "events": selected["summary"]["events"],
                "sources": len(document["catalog"]),
                "new_acquisition": False, "new_execution": False, "read_only": True, "run_authorized": False}
    if (directory is None) == (scenario is None):
        raise ValueError("Choose exactly one retained run or synthetic demonstration")
    if directory is not None:
        root = Path(directory).resolve(strict=True)
        resolved = destination.parent.resolve(strict=True) / destination.name
        if resolved.is_relative_to(root):
            raise ValueError("Choose a visualizer output outside the retained run")
        model = retained_model(directory)
    else:
        model = synthetic_model(str(scenario))
    write_new(destination, render(model))
    os.chmod(destination, 0o600)
    return {"status": "VISUALIZER_READY", "output": str(destination), "mode": model["source"]["mode"],
            "scenario": model["source"]["scenario"], "events": len(model["events"]),
            "new_acquisition": False, "new_execution": False, "read_only": True, "run_authorized": False}


_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Orbitron:wght@500;700&family=Space+Grotesk:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{--color-canvas:#e6ece3;--color-surface:#f4f7f1;--color-inset:#1b1e1c;--color-text:#1a1d1b;--color-muted:#6b736c;--color-line:#2a2e2b;--color-accent:#1a1d1b;--color-warning:#8a6a12;--color-danger:#8d2a22;--color-ok:#24573a;--color-focus:#0b57d0;--font-body:"Space Grotesk",system-ui,sans-serif;--font-title:"Orbitron",system-ui,sans-serif;--font-data:"IBM Plex Mono",ui-monospace,monospace;--space-1:10px;--space-2:22px;--space-3:18px;--radius:28px;--size-focus:3px;--motion-duration:650ms;--stroke:1.5px;--radius-pill:999px;--radius-inset:22px;--radius-stage:16px}
@media(prefers-color-scheme:dark){:root{--color-canvas:#121412;--color-surface:#1b1e1c;--color-inset:#0d0f0e;--color-text:#f2f5f0;--color-muted:#9aa39b;--color-line:#d8ece4;--color-accent:#f2f5f0;--color-warning:#e6c56a;--color-danger:#ffb4b4;--color-ok:#9ddeb8;--color-focus:#8ab4ff}}
*{box-sizing:border-box}body{margin:0;background:var(--color-canvas);color:var(--color-text);font:15px/1.45 var(--font-body)}
button,input,select{font:inherit;color:inherit}main{max-width:1440px;margin:auto;padding:28px 36px;display:grid;gap:var(--space-3)}
header,section,nav{background:var(--color-surface);border:var(--stroke) solid var(--color-line);border-radius:var(--radius);padding:var(--space-2);min-width:0}
header{display:grid;grid-template-columns:minmax(0,1fr) minmax(16rem,26rem);gap:var(--space-2);align-items:start}
.brand{grid-column:1;margin:0;font:700 11px/1 var(--font-title);letter-spacing:.28em;text-transform:uppercase;color:var(--color-muted)}
h1{grid-column:1;font:700 clamp(1.8rem,5vw,2.6rem)/1 var(--font-title);letter-spacing:.08em;text-transform:uppercase;margin:0}
#mode{grid-column:1;margin:0}
#notes{grid-column:2;grid-row:1/span 3;margin:0;background:var(--color-inset);color:#d7ddd3;border-radius:var(--radius-inset);padding:18px 22px;min-height:7.5rem;font:13px/1.45 var(--font-data)}
.toolbar,nav,.health,.meta,#journeyGoal{grid-column:1/-1}
h2{font:700 15px/1.3 var(--font-title);letter-spacing:.12em;text-transform:uppercase;margin:0 0 var(--space-1)}
p,small{color:var(--color-muted)}.meta,.health{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--space-1)}
.meta div,.health div,.status{border:var(--stroke) solid var(--color-line);border-radius:var(--radius-pill);padding:12px 16px;overflow-wrap:anywhere}
.health div small,.meta div small{letter-spacing:.08em;text-transform:uppercase}
.controls,.journeys,.toolbar{display:flex;flex-wrap:wrap;gap:var(--space-1);align-items:center}
.controls input,.toolbar select{flex:1 1 8rem;min-width:0}
button,select{background:transparent;border:var(--stroke) solid var(--color-line);padding:8px 14px;border-radius:var(--radius-pill);font:700 11px/1 var(--font-title);letter-spacing:.12em;text-transform:uppercase}
button[aria-current="page"],.journeys button[aria-current="page"],button[aria-current="true"]{background:var(--color-text);color:var(--color-surface);outline:none}
button:focus-visible,input:focus-visible,select:focus-visible,a:focus-visible,circle:focus-visible{outline:var(--size-focus) solid var(--color-focus);outline-offset:2px}
svg{width:100%;height:220px;background:var(--color-canvas);border:var(--stroke) solid var(--color-line);border-radius:var(--radius-inset)}
line,polyline{fill:none;stroke:var(--color-accent)}circle{fill:var(--color-surface);stroke:var(--color-accent);stroke-width:1.5}
circle[data-selected="true"]{fill:var(--color-accent)}.point-warning{stroke:var(--color-danger)}
ol,ul{padding-left:0;list-style:none}#timeline,#diagnostics,#graphNodes,#reviewImpact,#agentStages,#graphEdges{display:grid;gap:8px}
#timeline li button,#diagnostics li button{width:100%;text-align:left;font:13px/1.4 var(--font-data);letter-spacing:0;text-transform:none}
li[data-selected="true"]{outline:var(--stroke) solid var(--color-accent);border-radius:var(--radius-pill)}
#stages{display:flex;flex-wrap:wrap;gap:8px}
#stages li{flex:1 1 6.5rem;border:var(--stroke) solid var(--color-line);border-radius:var(--radius-stage);padding:10px;text-align:center}
#stages li[data-selected="true"]{background:var(--color-text);color:var(--color-surface);outline:none}
#stages li[data-selected="true"] small{color:var(--color-surface)}
#graphNodes{display:flex;flex-wrap:wrap}
#graphNodes li{flex:1 1 9rem;border:var(--stroke) solid var(--color-line);border-radius:var(--radius-stage);padding:10px 12px}
#graphNodes li[data-selected="true"]{background:var(--color-text);color:var(--color-surface);outline:none}
dl{display:grid;grid-template-columns:12rem minmax(0,1fr);gap:6px 12px;margin:0}dt{color:var(--color-muted);font-family:var(--font-data)}
dd{margin:0;font-family:var(--font-data);overflow-wrap:anywhere}
pre{white-space:pre-wrap;font-family:var(--font-data);background:var(--color-inset);color:#d8ece4;padding:16px 18px;border-radius:var(--radius-inset)}
table{width:100%;border-collapse:collapse;font-family:var(--font-data)}th,td{border:var(--stroke) solid var(--color-line);padding:var(--space-1);text-align:left;overflow-wrap:anywhere}
.primary{font-family:var(--font-data);font-size:clamp(2.6rem,8vw,6rem);font-weight:500;letter-spacing:-.04em;line-height:.9;margin:8px 0;color:var(--color-text)}
.hold{border-style:dashed;background:var(--color-inset);color:#d7ddd3}
.hold h2,.hold p{color:#d7ddd3}.hold button{opacity:.55;cursor:not-allowed;color:#f2f5f0;border-color:#f2f5f0}
.skip{position:absolute;left:-999px}.skip:focus{left:var(--space-2);top:var(--space-2);background:var(--color-surface);padding:var(--space-1);z-index:2}
[data-status="warning"]{color:var(--color-warning)}[data-status="danger"]{color:var(--color-danger)}[data-status="ok"]{color:var(--color-ok)}
[hidden]{display:none!important}
@media(max-width:700px){main{padding:var(--space-2)}header,.meta,.health,dl{grid-template-columns:1fr}#notes{grid-row:auto;min-height:0}h1{font-size:1.6rem}.primary{font-size:2.2rem}svg{height:180px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head>
<body data-shell="figma-instrument">
<a class="skip" href="#primary">Skip to reading</a>
<p id="boot" role="status">Loading projection…</p>
<main id="app" hidden>
<header data-component="run-metadata">
<p class="brand">GaugeLink / NCP · instrument console</p>
<h1>GaugeLink</h1>
<p id="mode"></p>
<p id="notes"></p>
<div data-component="source-selector" class="toolbar">
<label for="source">Source</label>
<select id="source" aria-label="Run or demonstration source"></select>
<span id="sourceKind"></span>
</div>
<nav data-component="journey-nav" class="journeys" aria-label="Workspace journeys">
<button type="button" data-journey="inspect">Inspect</button>
<button type="button" data-journey="compare">Compare</button>
<button type="button" data-journey="diagnose">Diagnose</button>
<button type="button" data-journey="export">Export</button>
</nav>
<p id="journeyGoal"></p>
<div class="health" data-component="health-strip" id="health"></div>
<div class="meta" id="metadata"></div>
</header>
<section data-component="acquisition-hold" class="hold" id="acquisition">
<h2>Acquisition hold</h2>
<p>Playback, zoom, and inspection never open a port, reconnect hardware, or grant permission.</p>
<div class="controls">
<button type="button" disabled>Capture</button>
<button type="button" disabled>Reconnect</button>
<button type="button" disabled>Transmit</button>
</div>
</section>
<section data-component="primary-measurement" id="inspect-primary">
<h2>Primary measurement</h2>
<p class="primary" id="primary">—</p>
<p><span id="primaryUnit"></span> · <span id="primaryQuantity"></span> · uncertainty <span id="primaryUncertainty">Unknown</span></p>
<p id="primaryStatus"></p>
</section>
<section data-component="measurement-trace" id="inspect-trace">
<h2>Measurement trace</h2>
<small id="traceBasis"></small>
<div id="trace"></div>
<div class="controls">
<button id="prev" type="button">Previous</button>
<button id="play" type="button">Play</button>
<input id="scrub" type="range" min="0" value="0" aria-label="Select recorded event">
<button id="zoomOut" type="button">Zoom out</button>
<button id="zoomIn" type="button">Zoom in</button>
</div>
<small id="windowNote"></small>
</section>
<section data-component="event-timeline" id="inspect-timeline">
<h2>Event timeline</h2>
<ol id="timeline"></ol>
</section>
<section data-component="processing-map" id="inspect-map">
<h2>Processing map</h2>
<small>Declared logical stages. The retained dependency graph below is the inspectable neighborhood.</small>
<ol id="stages"></ol>
</section>
<section data-component="dependency-graph" id="inspect-graph">
<h2>Dependency graph</h2>
<small>Retained computational relationships. Not physical coupling and not statistical similarity.</small>
<dl id="graphKinds"></dl>
<p id="graphNote"></p>
<dl id="graphRoles"></dl>
<div class="controls">
<button type="button" id="graphSelection">Show selected neighborhood</button>
<button type="button" id="graphReview">Highlight review if correction changes</button>
</div>
<ol id="graphNodes"></ol>
<p>Declared edges</p>
<ul id="graphEdges"></ul>
<p>If the correction profile is withdrawn or replaced, these retained results need review:</p>
<ul id="reviewImpact"></ul>
<small id="reviewNote"></small>
</section>
<section data-component="evidence-inspector" id="inspect-evidence">
<h2>Evidence</h2>
<p><strong id="reading">—</strong> <span id="unit"></span> <span id="eventStatus"></span></p>
<dl id="evidence"></dl>
<pre id="raw"></pre>
</section>
<section data-component="correction-profile" id="inspect-profile">
<h2>Correction profile</h2>
<div id="profile"></div>
</section>
<section data-component="provenance" id="inspect-provenance">
<h2>Provenance and analysis</h2>
<div id="analysis"></div>
</section>
<section data-component="diagnostic-timeline" id="diagnose-panel">
<h2>Diagnostics</h2>
<p id="diagnoseNote"></p>
<ol id="diagnostics"></ol>
</section>
<section data-component="compare-panel" id="compare-panel" hidden>
<h2>Compare sources</h2>
<p>Declared fields only. This view does not compute accuracy or merge series.</p>
<div class="toolbar">
<label for="compareSource">Second source</label>
<select id="compareSource" aria-label="Comparison source"></select>
</div>
<div id="compare"></div>
</section>
<section data-component="evidence-export" id="export-panel" hidden>
<h2>Evidence export</h2>
<p>Downloads projection identifiers. It does not create a second evidence store.</p>
<fieldset class="controls">
<legend>Scope</legend>
<label><input type="radio" name="exportScope" value="selected-event" checked> Selected event</label>
<label><input type="radio" name="exportScope" value="current-source"> Current source</label>
</fieldset>
<dl id="exportIds"></dl>
<button id="download" type="button">Download identifiers</button>
</section>
<section data-component="agent-use">
<h2>Agent use</h2>
<p id="agentStatus"></p>
<ol id="agentStages"></ol>
</section>
</main>
<p id="announce" role="status"></p>
<script id="workspace" type="application/json">__WORKSPACE__</script>
<script id="view-model" type="application/json">__MODEL__</script>
<script>__REPLAY__</script>
<script>
(()=>{const R=globalThis.GaugeLinkReplay;
let workspace;
try{workspace=JSON.parse(document.getElementById("workspace").textContent)}
catch(err){document.getElementById("boot").textContent="Projection could not be read. Evidence was not replaced.";return}
const $=id=>document.getElementById(id);
function defaultFocus(id){const next=workspace.models&&workspace.models[id];const status=next&&next.profile&&next.profile.calibrationApplicability?next.profile.calibrationApplicability.status:null;return status==="REFUSED"?"calibration-review":"selection"}
const session={sourceId:workspace.selectedSourceId,compareSourceId:null,journey:"inspect",exportScope:"selected-event",graphFocus:defaultFocus(workspace.selectedSourceId),playbackBySource:{},loadError:null};
let lastFocus=null;
function model(){return workspace.models[session.sourceId]}
function playback(){const m=model();if(!m)return null;if(!session.playbackBySource[session.sourceId])session.playbackBySource[session.sourceId]=R.initialPlayback(m.events.length,m.rendering.visibleWindow);return session.playbackBySource[session.sourceId]}
function setPlayback(next){session.playbackBySource[session.sourceId]=next}
const text=(id,v)=>$(id).textContent=v??"Unknown";
function esc(v){return String(v??"Unknown").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function tone(v){v=String(v??"").toUpperCase();return /FAULT|REJECT|ERROR|INTERRUPT|UNAVAILABLE|NOT_AUTHORIZED|UNLINKED|REFUSED|OUT_OF/.test(v)?"danger":/UNKNOWN|NOT_|INCOMPLETE|HELD|EMPTY|RECOVER|STALE|DEGRADED|DECLARED|IDENTITY/.test(v)?"warning":"ok"}
function kv(rows){return rows.map(([a,b])=>`<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join("")}
function chip(label,value){return `<div><small>${esc(label)}</small><br><b data-status="${tone(value)}">${esc(value)}</b></div>`}
function failed(){return (workspace.failedSources||[]).find(row=>row.id===session.sourceId)}
function paint(){
 const error=failed();
 $("boot").hidden=true;$("app").hidden=false;
 $("source").value=session.sourceId;
 if(error){$("mode").textContent=`${error.label}. Synthetic data was not substituted.`;$("notes").textContent=error.unavailableReason||"Source unavailable";$("health").innerHTML="";$("metadata").innerHTML=chip("Source","UNAVAILABLE");text("primary","—");text("announce",error.unavailableReason||"Source unavailable");return}
 const m=model();if(!m){text("boot","Selected source is unavailable. Evidence was not replaced.");$("boot").hidden=false;$("app").hidden=true;return}
 const play=playback(),view=R.projectSelection(m,play),event=view.selectedEventId?m.events[view.selectedIndex]:null;
 const kind=R.sourceKind(m);
 text("mode",`${m.source.label} · ${kind} · replay, not live capture`);
 text("notes",(m.notes||[]).join(" · "));
 $("sourceKind").textContent=LIVE_LABEL(m);
 $("health").innerHTML=[
   ["Transport",m.health.transport],["Data quality",m.health.dataQuality||m.health.dataCompleteness],
   ["Analysis validity",m.health.analysis],["Physical qualification",m.health.physicalQualification]
 ].map(([a,b])=>chip(a,b)).join("");
 $("metadata").innerHTML=[["Run",m.summary.status],["Events",m.summary.events],["Capture stop",m.summary.termination],["Calibration reference",m.health.calibration]].map(([a,b])=>chip(a,b)).join("");
 text("journeyGoal",(workspace.journeys.find(row=>row.id===session.journey)||{}).goal||"");
 document.querySelectorAll("[data-journey]").forEach(button=>button.setAttribute("aria-current",button.dataset.journey===session.journey?"page":"false"));
 $("compare-panel").hidden=session.journey!=="compare";
 $("export-panel").hidden=session.journey!=="export";
 const showInspect=session.journey==="inspect"||session.journey==="diagnose";
 ["inspect-primary","inspect-trace","inspect-timeline","inspect-map","inspect-graph","inspect-evidence","inspect-profile","inspect-provenance"].forEach(id=>$(id).hidden=!showInspect);
 $("diagnose-panel").hidden=!showInspect;
 if(session.compareSourceId===session.sourceId)session.compareSourceId=null;
 primary(m,event);text("traceBasis",m.summary.recordedTimestampBasis);trace(m,view);timeline(m,view);pipeline(m,view);graphPanel(m,view);evidence(event);profile(m,event);provenance(m,view,event);diagnostics(m,view);compare(m);exportPanel(m,view);agent(m);
 const focus={inspect:"inspect-primary",compare:"compare-panel",diagnose:"diagnose-panel",export:"export-panel"}[session.journey];
 const focusKey=session.journey+":"+session.sourceId;
 if(focus&&!$(focus).hidden&&focusKey!==lastFocus){lastFocus=focusKey;$(focus).scrollIntoView({block:"start",behavior:"auto"});}
 $("scrub").max=Math.max(0,m.events.length-1);$("scrub").value=play.index;$("play").textContent=play.playing?"Pause":"Play";
 ["prev","play","zoomIn","zoomOut","scrub"].forEach(id=>$(id).disabled=!m.events.length);
}
function LIVE_LABEL(m){return m.source.mode==="retained"?"REPLAY · not live":"SIMULATION · not live"}
function fillSources(select,selected,skip){
 const prior=select.onchange;select.onchange=null;
 select.innerHTML=(workspace.catalog||[]).filter(row=>row.id!==skip).map(row=>`<option value="${esc(row.id)}" ${row.id===selected?"selected":""}>${esc(row.title)} · ${esc(row.kind)}${row.unavailable?" · UNAVAILABLE":""}</option>`).join("");
 select.value=selected||"";
 select.onchange=prior;
}
function activateSource(id){session.sourceId=id;session.loadError=null;const next=workspace.models[id];const status=next&&next.profile&&next.profile.calibrationApplicability?next.profile.calibrationApplicability.status:null;session.graphFocus=status==="REFUSED"?"calibration-review":"selection";if(session.compareSourceId===id)session.compareSourceId=null;$("source").value=id;paint();text("announce",`Source ${id}`)}
function primary(m,event){
 if(!event){text("primary","—");text("primaryUnit",m.profile.unit||"");text("primaryQuantity",m.profile.quantity||"");text("primaryUncertainty","Unknown");text("primaryStatus","NO DATA");return}
 text("primary",event.originalToken??(Number.isFinite(event.value)?String(event.value):"—"));
 text("primaryUnit",event.unit||m.profile.unit||"value unavailable");
 text("primaryQuantity",m.profile.quantity||"");
 const uncertainty=m.analysis&&m.analysis.uncertainty!=null?m.analysis.uncertainty:"Unknown";
 text("primaryUncertainty",uncertainty);text("primaryStatus",event.status);$("primaryStatus").dataset.status=tone(event.status);
}
function trace(m,view){const host=$("trace");if(!m.events.length){host.innerHTML="<p>No retained readings. Empty is an explicit state.</p>";text("windowNote","No events to render.");return}
 const rows=m.events.slice(view.trace.start,view.trace.end),values=rows.map(e=>e.value).filter(Number.isFinite);let lo=Math.min(...values),hi=Math.max(...values);if(!values.length){lo=0;hi=1}if(lo===hi){lo-=.5;hi+=.5}
 const W=800,H=220,p=28,x=i=>p+(i-view.trace.start)*((W-2*p)/Math.max(1,rows.length-1)),y=v=>H-p-(v-lo)*((H-2*p)/(hi-lo));
 let segment=[],lines="";rows.forEach((e,i)=>{if(Number.isFinite(e.value))segment.push(`${x(view.trace.start+i)},${y(e.value)}`);else if(segment.length){lines+=`<polyline points="${segment.join(" ")}"/>`;segment=[]}});if(segment.length)lines+=`<polyline points="${segment.join(" ")}"/>`;
 const points=rows.map((e,i)=>{const index=view.trace.start+i,yy=Number.isFinite(e.value)?y(e.value):H-p;return `<circle role="button" tabindex="0" aria-label="Select ${esc(e.id)}" data-index="${index}" data-selected="${index===view.selectedIndex}" class="${e.status==="accepted"||e.status==="recovered"?"":"point-warning"}" cx="${x(index)}" cy="${yy}" r="4"/>`}).join("");
 host.innerHTML=`<svg viewBox="0 0 ${W} ${H}" aria-label="Measurement trace">${lines}${points}</svg>`;
 host.querySelectorAll("circle").forEach(el=>{el.onclick=()=>choose(+el.dataset.index);el.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();e.stopPropagation();choose(+el.dataset.index)}}});
 text("windowNote",`${view.trace.start+1}–${view.trace.end} of ${m.events.length} shown. Retained records are unchanged.`)}
function timeline(m,view){
 $("timeline").innerHTML=m.events.length?m.events.map((row,index)=>`<li data-selected="${index===view.selectedIndex}"><button type="button" data-index="${index}">${esc(row.id)} · ${esc(row.status)} · ${esc(row.originalToken||row.unit||"no token")}</button></li>`).join(""):"<li>No events recorded.</li>";
 $("timeline").querySelectorAll("button").forEach(button=>button.onclick=()=>choose(+button.dataset.index));
}
function pipeline(m,view){const ids=new Set(view.pipelineStageIds);$("stages").innerHTML=m.stages.map(s=>`<li data-selected="${ids.has(s.id)}"><b>${esc(s.label)}</b><br><small>${esc(s.detail)}</small></li>`).join("")||"<li>No selected path.</li>"}
function graphPanel(m,view){
 const g=m.graph;
 $("graphSelection").setAttribute("aria-current",session.graphFocus==="selection"?"true":"false");
 $("graphReview").setAttribute("aria-current",session.graphFocus==="calibration-review"?"true":"false");
 if(!g){$("graphKinds").innerHTML="";text("graphNote","No retained dependency graph is bound.");$("graphRoles").innerHTML="";$("graphNodes").innerHTML="<li>No dependency graph in this projection.</li>";$("graphEdges").innerHTML="";$("reviewImpact").innerHTML="";text("reviewNote","");return}
 const kinds=g.relationKinds||{};
 $("graphKinds").innerHTML=kv([["Provenance",kinds.provenance],["Physical coupling",kinds.physicalCoupling],["Statistical similarity",kinds.statisticalSimilarity],["NCP artifact graph",g.ncpArtifactGraph],["Recomputed",g.recomputed],["Review required",g.reviewRequired]]);
 text("graphNote",g.note);
 const reveal=view.graphReveal||{},roles=reveal.roles||{},impact=view.reviewImpact||{};
 const highlight=new Set(session.graphFocus==="calibration-review"?(impact.needsReview||[]).map(row=>row.id):(reveal.relatedNodeIds||[]));
 $("graphRoles").innerHTML=kv([
  ["Raw source",roles.rawSource?roles.rawSource.label:null],
  ["Correction profile",roles.correctionProfile?roles.correctionProfile.status:null],
  ["Covariance",roles.covariance?roles.covariance.status:null],
  ["Analysis",roles.analysis?roles.analysis.label:null],
  ["Audit",roles.audit?roles.audit.status:null],
  ["Claims",(roles.claims||[]).map(row=>row.label).join(", ")||(reveal.found?"None":null)]
 ]);
 $("graphNodes").innerHTML=(g.nodes||[]).map(n=>`<li data-selected="${highlight.has(n.id)}" data-kind="${esc(n.kind)}"><b>${esc(n.label||n.id)}</b> · ${esc(n.kind)} · ${esc(n.status)}${n.needsReview?" · NEEDS REVIEW":""}</li>`).join("")||"<li>No nodes.</li>";
 $("graphEdges").innerHTML=(g.edges||[]).map(e=>`<li>${esc(e.from)} → ${esc(e.to)}</li>`).join("")||"<li>No edges.</li>";
 $("reviewImpact").innerHTML=(impact.needsReview||[]).length?(impact.needsReview||[]).map(row=>`<li data-selected="${session.graphFocus==="calibration-review"&&highlight.has(row.id)}">${esc(row.kind)} · ${esc(row.label||row.id)} · ${esc(row.status)}</li>`).join(""):"<li>No downstream retained results.</li>";
 text("reviewNote",impact.note);
}
function evidence(event){if(!event){text("reading","—");text("unit","");text("eventStatus","NO DATA");$("evidence").innerHTML=kv([["Relationship","Unknown"]]);text("raw","No bytes retained.");return}
 text("reading",event.originalToken??(Number.isFinite(event.value)?String(event.value):"—"));text("unit",event.unit||"value unavailable");text("eventStatus",event.status);$("eventStatus").dataset.status=tone(event.status);
 $("evidence").innerHTML=kv([["Event",event.id],["Original numeric token",event.originalToken],["Parsed value",Number.isFinite(event.value)?String(event.value):null],["Display precision digits",event.displayPrecisionDigits],["Instrument resolution",event.instrumentResolution],["Recorded time",event.recordedTime],["Timestamp origin",event.timestampOrigin],["Sensor time",event.acquisitionTime],["Bytes",event.byteCount],["Source link",event.sourceLink],["Quality",event.qualityFlags.join(", ")],["Analysis links",event.analysisResultIds.join(", ")||"None"],["Diagnostic",event.error]]);
 text("raw",`HEX ${event.rawHex||"(empty)"}\nTEXT ${event.rawText||"(empty)"}`)}
function profile(m,event){const a=R.indicatedApplicability(m,event);$("profile").innerHTML=`<p data-status="${tone(a.status)}">${esc(a.status)}</p><dl>${kv([["Instrument match",a.instrumentMatch],["Validated range",Array.isArray(a.validatedRange)?a.validatedRange.join(" … "):null],["Selected indication in range",a.indicatedInRange],["Applicability",(a.reasons||[]).join("; ")||null]])}</dl>`}
function provenance(m,view,event){const r=m.analysis,p=m.profile,a=R.indicatedApplicability(m,event);const cal=[["Calibration",p.calibrationRef],["Profile status",a.status],["Instrument match",a.instrumentMatch],["Validated range",Array.isArray(a.validatedRange)?a.validatedRange.join(" … "):null],["Applicability",(a.reasons||[]).join("; ")||null],["Uncertainty",r&&r.uncertainty!=null?r.uncertainty:"Unknown"]];if(!r){$("analysis").innerHTML=`<p data-status="warning">ANALYSIS UNAVAILABLE</p><dl>${kv([["Configuration",p.configurationId],["Runtime",p.runtimeIdentity],["Record format",p.declaredRecordFormat],["Interface software",p.interfaceSoftware],["Sample",p.sampleRef],["Procedure",p.procedureRef],...cal])}</dl>`;return}
 $("analysis").innerHTML=`<p data-status="${view.analysisLink?"ok":"warning"}">${view.analysisLink?"SELECTED EVENT CONTRIBUTES":"SELECTED EVENT NOT LINKED"}</p><dl>${kv([["Result",r.id],["Value",r.value],["Unit",r.unit],["Transformation",r.transformation],["Algorithm",r.algorithmVersion],["Uncertainty",r.uncertainty],["Nominal comparison",r.nominalComparison],["Audit",r.audit],["Configuration",p.configurationId],["Runtime",p.runtimeIdentity],["Record format",p.declaredRecordFormat],["Interface software",p.interfaceSoftware],["Channel",p.channelId],["Quantity",p.quantity],["Sample",p.sampleRef],["Procedure",p.procedureRef],...cal])}</dl>`}
function diagnostics(m,view){text("diagnoseNote",session.journey==="diagnose"?"Fault and recovery remain inspectable. This journey does not reconnect or retry acquisition.":"");
 const rows=m.diagnostics;$("diagnostics").innerHTML=rows.length?rows.map(row=>`<li data-selected="${row.relatedEventId===view.diagnosticEventId}"><button type="button" data-index="${row.index}">${esc(row.kind)}: ${esc(row.summary)}</button></li>`).join(""):"<li>No diagnostic events recorded.</li>";
 $("diagnostics").querySelectorAll("button").forEach(button=>button.onclick=()=>choose(+button.dataset.index))}
function compare(m){fillSources($("compareSource"),session.compareSourceId,session.sourceId);
 if(session.journey!=="compare")return;
 if(!session.compareSourceId||!workspace.models[session.compareSourceId]){$("compare").innerHTML="<p>Choose a second source. This view does not compute accuracy.</p>";return}
 const table=R.compareSources(m,workspace.models[session.compareSourceId]);
 const review=table.calibrationChanged?`<p>Calibration reference or applicability differs. Downstream retained results that need review:</p><table><thead><tr><th>Source</th><th>Results</th></tr></thead><tbody><tr><th>${esc(table.leftSourceId)}</th><td>${esc((table.leftNeedsReview||[]).map(row=>row.kind+" · "+(row.label||row.id)).join("; ")||"None")}</td></tr><tr><th>${esc(table.rightSourceId)}</th><td>${esc((table.rightNeedsReview||[]).map(row=>row.kind+" · "+(row.label||row.id)).join("; ")||"None")}</td></tr></tbody></table>`:`<p>Calibration reference and applicability match. This view still does not compute accuracy.</p>`;
 $("compare").innerHTML=`<table><thead><tr><th>Field</th><th>${esc(table.leftSourceId)}</th><th>${esc(table.rightSourceId)}</th></tr></thead><tbody>${table.fields.map(row=>`<tr data-same="${row.same}"><th>${esc(row.label)}</th><td>${esc(row.left)}</td><td>${esc(row.right)}</td></tr>`).join("")}</tbody></table>${review}`}
function exportPanel(m,view){const payload=R.evidenceExport(m,view,session.exportScope);
 $("exportIds").innerHTML=kv(Object.entries(payload.identifiers));}
function agent(m){text("agentStatus",`${m.agentUse.status}. ${m.agentUse.reason}`);$("agentStages").innerHTML=m.agentUse.stages.map(stage=>`<li><b>${esc(stage.label)}</b> <span data-status="${tone(stage.state)}">${esc(stage.state)}</span></li>`).join("")}
function choose(index,announce=true){const current=playback();if(!current)return;setPlayback(R.selectPlayback(current,index));paint();if(announce&&model()&&model().events[playback().index])text("announce",`Selected ${model().events[playback().index].id}`)}
let timer=null;function togglePlaying(){const current=playback();if(!current)return;setPlayback(R.togglePlay(current));clearInterval(timer);timer=null;const next=playback();if(next&&next.playing)timer=setInterval(()=>{setPlayback(R.advancePlayback(playback()));paint();if(!playback().playing)clearInterval(timer)},650);paint()}
fillSources($("source"),session.sourceId,null);
$("source").onchange=e=>activateSource(e.target.value);
$("compareSource").onchange=e=>{session.compareSourceId=e.target.value||null;paint()};
document.querySelectorAll("[data-journey]").forEach(button=>button.onclick=()=>{session.journey=button.dataset.journey;paint();text("announce",`${session.journey} journey`)});
$("graphSelection").onclick=()=>{session.graphFocus="selection";paint();text("announce","Selected measurement neighborhood")};
$("graphReview").onclick=()=>{session.graphFocus="calibration-review";paint();const n=((model()&&R.projectSelection(model(),playback()).reviewImpact)||{}).needsReview||[];text("announce",n.length?`Review ${n.map(row=>row.kind).join(", ")}`:"No downstream results need review")};
document.querySelectorAll("input[name=exportScope]").forEach(input=>input.onchange=()=>{session.exportScope=input.value;paint()});
$("download").onclick=()=>{const m=model();if(!m)return;const payload=R.evidenceExport(m,R.projectSelection(m,playback()),session.exportScope);const blob=new Blob([JSON.stringify(payload,null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=`gaugelink-export-${payload.identifiers.runId}-${payload.scope}.json`;a.click();URL.revokeObjectURL(a.href);text("announce",`Exported ${payload.scope} identifiers`)};
$("prev").onclick=()=>choose(playback().index-1);$("play").onclick=togglePlaying;$("scrub").oninput=e=>choose(+e.target.value);
$("zoomIn").onclick=()=>{setPlayback(R.zoomPlayback(playback(),"in"));paint()};$("zoomOut").onclick=()=>{setPlayback(R.zoomPlayback(playback(),"out"));paint()};
document.addEventListener("keydown",e=>{if(e.target instanceof Element && e.target.closest("button,input,a,select,textarea,circle"))return;const current=playback();if(!current)return;if(e.key==="ArrowRight")choose(current.index+1);else if(e.key==="ArrowLeft")choose(current.index-1);else if(e.key==="Home")choose(0);else if(e.key==="End")choose((model()||{events:[]}).events.length-1);else if(e.key===" "){e.preventDefault();togglePlaying()}});
paint()})();
</script></body></html>
"""

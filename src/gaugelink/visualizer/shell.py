"""Neutral test shell. Styling is token-driven and replaceable by a later design."""
from __future__ import annotations

import html
import json
import os
from importlib.resources import files
from pathlib import Path
from typing import Any

from ..cli import write_new
from .model import retained_model, synthetic_model, validate_model

COMPONENTS = (
    {"id": "run-metadata", "reads": ["source", "summary", "health", "authority"], "writes": []},
    {"id": "measurement-trace", "reads": ["events", "playback"], "writes": ["selection"]},
    {"id": "processing-map", "reads": ["stages", "selection.pipelineStageIds"], "writes": []},
    {"id": "evidence-inspector", "reads": ["selection.evidenceEventId", "events"], "writes": ["selection"]},
    {"id": "provenance", "reads": ["analysis", "profile", "selection.analysisLink"], "writes": []},
    {"id": "diagnostic-timeline", "reads": ["diagnostics"], "writes": ["selection"]},
    {"id": "agent-use", "reads": ["agentUse"], "writes": []},
)

TOKENS = (
    "color-canvas", "color-surface", "color-text", "color-muted", "color-line",
    "color-accent", "color-warning", "color-danger", "color-ok",
    "font-body", "font-data", "space-1", "space-2", "radius",
)


def component_inventory() -> dict[str, Any]:
    return {"shell": "neutral-test", "theme": "replaceable", "components": list(COMPONENTS), "tokens": list(TOKENS),
            "states": ["loading", "ready", "empty", "malformed", "interrupted", "recovered", "analysis-unavailable",
                       "unsupported", "agent-not-recorded"]}


def _json_for_script(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def render(model: dict[str, Any]) -> bytes:
    """Render one self-contained neutral page from a validated view model."""
    validate_model(model)
    replay = files("gaugelink.visualizer").joinpath("replay.js").read_text(encoding="utf-8")
    title = f"GaugeLink — {model['source']['label']}"
    before, after = _HTML.split("__REPLAY__", 1)
    page = (before.replace("__TITLE__", html.escape(title)).replace("__MODEL__", _json_for_script(model))
            + replay + after)
    return page.encode("utf-8")


def export(output: str | Path, *, directory: str | Path | None = None, scenario: str | None = None) -> dict[str, Any]:
    """Write one no-clobber visualizer outside any retained source run."""
    if (directory is None) == (scenario is None):
        raise ValueError("Choose exactly one retained run or synthetic demonstration")
    destination = Path(output)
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
<style>
:root{--color-canvas:#f3f3f3;--color-surface:#fff;--color-text:#1c1c1c;--color-muted:#555;--color-line:#c8c8c8;--color-accent:#222;--color-warning:#6d5600;--color-danger:#8d1d1d;--color-ok:#1d5a34;--font-body:system-ui,sans-serif;--font-data:ui-monospace,monospace;--space-1:8px;--space-2:16px;--radius:2px}
@media(prefers-color-scheme:dark){:root{--color-canvas:#161616;--color-surface:#222;--color-text:#f2f2f2;--color-muted:#b5b5b5;--color-line:#444;--color-accent:#ddd;--color-warning:#e6c56a;--color-danger:#ffb4b4;--color-ok:#9ddeb8}}
*{box-sizing:border-box}body{margin:0;background:var(--color-canvas);color:var(--color-text);font:15px/1.45 var(--font-body)}button,input{font:inherit;color:inherit}main{max-width:1100px;margin:auto;padding:var(--space-2);display:grid;gap:var(--space-2)}
header,section{background:var(--color-surface);border:1px solid var(--color-line);border-radius:var(--radius);padding:var(--space-2);min-width:0}h1,h2{font-size:1.1rem;margin:0 0 var(--space-1)}p,small{color:var(--color-muted)}
.meta{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:var(--space-1)}.meta div,.status{border:1px solid var(--color-line);padding:var(--space-1);overflow-wrap:anywhere}
.controls{display:flex;flex-wrap:wrap;gap:var(--space-1);align-items:center}.controls input{flex:1 1 8rem;min-width:0}button{background:var(--color-surface);border:1px solid var(--color-line);padding:6px 10px}
svg{width:100%;height:220px;background:var(--color-canvas);border:1px solid var(--color-line)}line,polyline{fill:none;stroke:var(--color-accent)}circle{fill:var(--color-surface);stroke:var(--color-accent)}circle[data-selected="true"]{fill:var(--color-accent)}.point-warning{stroke:var(--color-danger)}
ol,ul{padding-left:1.2rem}li[data-selected="true"]{outline:1px solid var(--color-accent)}dl{display:grid;grid-template-columns:12rem minmax(0,1fr);gap:6px 12px;margin:0}dt{color:var(--color-muted)}dd{margin:0;font-family:var(--font-data);overflow-wrap:anywhere}
pre{white-space:pre-wrap;font-family:var(--font-data);background:var(--color-canvas);padding:var(--space-1)}
[data-status="warning"]{color:var(--color-warning)}[data-status="danger"]{color:var(--color-danger)}[data-status="ok"]{color:var(--color-ok)}
@media(max-width:700px){.meta,dl{grid-template-columns:1fr}h1{font-size:1.3rem}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head>
<body><main>
<header data-component="run-metadata"><p>GaugeLink / NCP · neutral test shell</p><h1>GaugeLink</h1><p id="mode"></p><p id="notes"></p><div class="meta" id="metadata"></div></header>
<section data-component="measurement-trace"><h2>Measurement trace</h2><small id="traceBasis"></small><div id="trace"></div><div class="controls"><button id="prev" type="button">Previous</button><button id="play" type="button">Play</button><input id="scrub" type="range" min="0" value="0" aria-label="Select recorded event"><button id="zoomOut" type="button">Zoom out</button><button id="zoomIn" type="button">Zoom in</button></div><small id="windowNote"></small></section>
<section data-component="processing-map"><h2>Processing map</h2><small>Logical data flow. This is not an electrical simulation.</small><ol id="stages"></ol></section>
<section data-component="evidence-inspector"><h2>Evidence</h2><p><strong id="reading">—</strong> <span id="unit"></span> <span id="eventStatus"></span></p><dl id="evidence"></dl><pre id="raw"></pre></section>
<section data-component="provenance"><h2>Provenance and analysis</h2><div id="analysis"></div></section>
<section data-component="diagnostic-timeline"><h2>Diagnostics</h2><ol id="diagnostics"></ol></section>
<section data-component="agent-use"><h2>Agent use</h2><p id="agentStatus"></p><ol id="agentStages"></ol></section>
</main><p id="announce" role="status"></p>
<script id="view-model" type="application/json">__MODEL__</script>
<script>__REPLAY__</script>
<script>
(()=>{const R=globalThis.GaugeLinkReplay,m=JSON.parse(document.getElementById("view-model").textContent),$=id=>document.getElementById(id);
let playback=R.initialPlayback(m.events.length,m.rendering.visibleWindow);
const text=(id,v)=>$(id).textContent=v??"Unknown";
function esc(v){return String(v??"Unknown").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function tone(v){v=String(v).toUpperCase();return /FAULT|REJECT|ERROR|INTERRUPT|UNAVAILABLE|NOT_AUTHORIZED|UNLINKED/.test(v)?"danger":/UNKNOWN|NOT_|INCOMPLETE|HELD|EMPTY|RECOVER/.test(v)?"warning":"ok"}
function kv(rows){return rows.map(([a,b])=>`<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join("")}
function paint(){const view=R.projectSelection(m,playback),event=view.selectedEventId?m.events[view.selectedIndex]:null;
 text("mode",`${m.source.label} · replay, not live capture`);text("notes",(m.notes||[]).join(" · "));
 $("metadata").innerHTML=[["Run",m.summary.status],["Events",m.summary.events],["Capture stop",m.summary.termination],["Physical qualification",m.health.physicalQualification]].map(([a,b])=>`<div><small>${esc(a)}</small><br><b data-status="${tone(b)}">${esc(b)}</b></div>`).join("");
 text("traceBasis",m.summary.recordedTimestampBasis);trace(view);pipeline(view);evidence(event);provenance(view,event);diagnostics(view);agent();
 $("scrub").max=Math.max(0,m.events.length-1);$("scrub").value=playback.index;$("play").textContent=playback.playing?"Pause":"Play";}
function trace(view){const host=$("trace");if(!m.events.length){host.innerHTML="<p>No retained readings. Empty is an explicit state.</p>";text("windowNote","No events to render.");return}
 const rows=m.events.slice(view.trace.start,view.trace.end),values=rows.map(e=>e.value).filter(Number.isFinite);let lo=Math.min(...values),hi=Math.max(...values);if(!values.length){lo=0;hi=1}if(lo===hi){lo-=.5;hi+=.5}
 const W=800,H=220,p=28,x=i=>p+(i-view.trace.start)*((W-2*p)/Math.max(1,rows.length-1)),y=v=>H-p-(v-lo)*((H-2*p)/(hi-lo));
 let segment=[],lines="";rows.forEach((e,i)=>{if(Number.isFinite(e.value))segment.push(`${x(view.trace.start+i)},${y(e.value)}`);else if(segment.length){lines+=`<polyline points="${segment.join(" ")}"/>`;segment=[]}});if(segment.length)lines+=`<polyline points="${segment.join(" ")}"/>`;
 const points=rows.map((e,i)=>{const index=view.trace.start+i,yy=Number.isFinite(e.value)?y(e.value):H-p;return `<circle role="button" tabindex="0" aria-label="Select ${esc(e.id)}" data-index="${index}" data-selected="${index===view.selectedIndex}" class="${e.status==="accepted"||e.status==="recovered"?"":"point-warning"}" cx="${x(index)}" cy="${yy}" r="4"/>`}).join("");
 host.innerHTML=`<svg viewBox="0 0 ${W} ${H}" aria-label="Measurement trace">${lines}${points}</svg>`;
 host.querySelectorAll("circle").forEach(el=>{el.onclick=()=>choose(+el.dataset.index);el.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();e.stopPropagation();choose(+el.dataset.index)}}});
 text("windowNote",`${view.trace.start+1}–${view.trace.end} of ${m.events.length} shown. Retained records are unchanged.`)}
function pipeline(view){const ids=new Set(view.pipelineStageIds);$("stages").innerHTML=m.stages.map(s=>`<li data-selected="${ids.has(s.id)}"><b>${esc(s.label)}</b><br><small>${esc(s.detail)}</small></li>`).join("")||"<li>No selected path.</li>"}
function evidence(event){if(!event){text("reading","—");text("unit","");text("eventStatus","NO DATA");$("evidence").innerHTML=kv([["Relationship","Unknown"]]);text("raw","No bytes retained.");return}
 text("reading",event.originalToken??(Number.isFinite(event.value)?String(event.value):"—"));text("unit",event.unit||"value unavailable");text("eventStatus",event.status);$("eventStatus").dataset.status=tone(event.status);
 $("evidence").innerHTML=kv([["Event",event.id],["Original numeric token",event.originalToken],["Parsed value",Number.isFinite(event.value)?String(event.value):null],["Display precision digits",event.displayPrecisionDigits],["Instrument resolution",event.instrumentResolution],["Recorded time",event.recordedTime],["Timestamp origin",event.timestampOrigin],["Sensor time",event.acquisitionTime],["Bytes",event.byteCount],["Source link",event.sourceLink],["Quality",event.qualityFlags.join(", ")],["Analysis links",event.analysisResultIds.join(", ")||"None"],["Diagnostic",event.error]]);
 text("raw",`HEX ${event.rawHex||"(empty)"}\nTEXT ${event.rawText||"(empty)"}`)}
function provenance(view,event){const r=m.analysis,p=m.profile,a=p.calibrationApplicability||{};const cal=[["Calibration",p.calibrationRef],["Profile status",a.status],["Instrument match",a.instrumentMatch],["Validated range",Array.isArray(a.validatedRange)?a.validatedRange.join(" … "):null],["Applicability", (a.reasons||[]).join("; ")||null],["Uncertainty","Unknown"]];if(!r){$("analysis").innerHTML=`<p data-status="warning">ANALYSIS UNAVAILABLE</p><dl>${kv([["Configuration",p.configurationId],["Runtime",p.runtimeIdentity],["Record format",p.declaredRecordFormat],["Interface software",p.interfaceSoftware],["Sample",p.sampleRef],["Procedure",p.procedureRef],...cal])}</dl>`;return}
 $("analysis").innerHTML=`<p data-status="${view.analysisLink?"ok":"warning"}">${view.analysisLink?"SELECTED EVENT CONTRIBUTES":"SELECTED EVENT NOT LINKED"}</p><dl>${kv([["Result",r.id],["Value",r.value],["Unit",r.unit],["Transformation",r.transformation],["Algorithm",r.algorithmVersion],["Uncertainty",r.uncertainty],["Nominal comparison",r.nominalComparison],["Audit",r.audit],["Configuration",p.configurationId],["Runtime",p.runtimeIdentity],["Record format",p.declaredRecordFormat],["Interface software",p.interfaceSoftware],["Channel",p.channelId],["Quantity",p.quantity],["Sample",p.sampleRef],["Procedure",p.procedureRef],...cal])}</dl>`}
function diagnostics(view){const rows=m.diagnostics;$("diagnostics").innerHTML=rows.length?rows.map(row=>`<li data-selected="${row.relatedEventId===view.diagnosticEventId}"><button type="button" data-index="${row.index}">${esc(row.kind)}: ${esc(row.summary)}</button></li>`).join(""):"<li>No diagnostic events recorded.</li>";
 $("diagnostics").querySelectorAll("button").forEach(button=>button.onclick=()=>choose(+button.dataset.index))}
function agent(){text("agentStatus",`${m.agentUse.status}. ${m.agentUse.reason}`);$("agentStages").innerHTML=m.agentUse.stages.map(stage=>`<li><b>${esc(stage.label)}</b> <span data-status="${tone(stage.state)}">${esc(stage.state)}</span></li>`).join("")}
function choose(index,announce=true){playback=R.selectPlayback(playback,index);paint();if(announce&&m.events[playback.index])text("announce",`Selected ${m.events[playback.index].id}`)}
let timer=null;function play(){playback=R.togglePlay(playback);clearInterval(timer);timer=null;if(playback.playing)timer=setInterval(()=>{playback=R.advancePlayback(playback);paint();if(!playback.playing)clearInterval(timer)},650);paint()}
["prev","play","zoomIn","zoomOut"].forEach(id=>$(id).disabled=!m.events.length);
$("prev").onclick=()=>choose(playback.index-1);$("play").onclick=play;$("scrub").oninput=e=>choose(+e.target.value);
$("zoomIn").onclick=()=>{playback=R.zoomPlayback(playback,"in");paint()};$("zoomOut").onclick=()=>{playback=R.zoomPlayback(playback,"out");paint()};
document.addEventListener("keydown",e=>{if(e.target instanceof Element && e.target.closest("button,input,a,select,textarea,circle"))return;if(e.key==="ArrowRight")choose(playback.index+1);else if(e.key==="ArrowLeft")choose(playback.index-1);else if(e.key==="Home")choose(0);else if(e.key==="End")choose(m.events.length-1);else if(e.key===" "){e.preventDefault();play()}});
paint()})();
</script></body></html>
"""

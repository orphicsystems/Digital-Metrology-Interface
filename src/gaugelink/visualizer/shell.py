"""Figma instrument shell. Styling is token-driven and mapped to authorized frames."""
from __future__ import annotations

import html
import base64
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
     "anatomy": ["transport bar", "completeness bar", "physical bar",
                 "analysis pill", "calibration pill", "agent pill"],
     "states": ["ok", "warning", "danger", "unknown-unfilled"]},
    {"id": "run-metadata", "reads": ["source", "summary", "health", "authority"], "writes": [],
     "anatomy": ["run status", "termination", "event count"],
     "states": ["ready", "empty", "unavailable"]},
    {"id": "primary-measurement", "reads": ["selection", "profile", "analysis.uncertainty"], "writes": [],
     "anatomy": ["quantity", "channel", "original token", "unit", "declared-range gauge"],
     "states": ["ready", "empty", "unknown", "invalid", "out-of-range", "no-declared-range",
                "range-not-applicable"]},
    {"id": "measurement-trace", "reads": ["events", "playback"], "writes": ["selection"],
     "anatomy": ["windowed series", "selected point", "gap"],
     "states": ["ready", "empty", "interrupted"]},
    {"id": "event-timeline", "reads": ["events", "selection"], "writes": ["selection"],
     "anatomy": ["event id", "status", "token"],
     "states": ["ready", "empty", "selected"]},
    {"id": "processing-map", "reads": ["stages", "selection.pipelineStageIds"], "writes": ["stageId"],
     "anatomy": ["logical stage", "selected path", "stage inspector"],
     "states": ["ready", "no-selection", "completed", "failed", "fixture-declared-failure",
                "fixture-declared", "skipped", "not-performed", "unavailable"]},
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
     "anatomy": ["kind", "summary", "related event", "fault-demo"],
     "states": ["ready", "empty", "recovered", "fault-demo"]},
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
    "font-body": "UI copy; Space Grotesk if installed, then the system stack",
    "font-title": "Headings; Orbitron if installed, then the system stack",
    "font-data": "Numerals, identifiers, and bytes; IBM Plex Mono if installed",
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
    "NP": "Not performed. No retained NCP execution receipt is bound.",
    "UNK": "Unknown. Completeness, qualification, or calibration is not established.",
    "NA": "Not applicable or not authorized. A frontend control cannot grant this.",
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
                "source": "named SIL OFL faces with system fallbacks",
                "license": "SIL Open Font License 1.1",
                "bundled": True,
                "remote": False,
                "faces": ["Orbitron", "IBM Plex Mono", "Space Grotesk"],
                "delivery": "Licensed WOFF2 assets embedded in the offline page",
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
                             "decorative unknown percentages", "needles without an applicable range"],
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
    page_template = files("gaugelink.visualizer").joinpath("console_page.html").read_text(encoding="utf-8")
    fonts = files("gaugelink.visualizer").joinpath("assets", "fonts")
    font_tokens = {
        "__FONT_ORBITRON__": "orbitron-latin.woff2",
        "__FONT_SPACE__": "space-grotesk-latin.woff2",
        "__FONT_IBM400__": "ibm-plex-mono-400.woff2",
        "__FONT_IBM500__": "ibm-plex-mono-500.woff2",
        "__FONT_IBM600__": "ibm-plex-mono-600.woff2",
    }
    for token, filename in font_tokens.items():
        encoded = base64.b64encode(fonts.joinpath(filename).read_bytes()).decode("ascii")
        page_template = page_template.replace(token, f"data:font/woff2;base64,{encoded}")
    selected = workspace["models"].get(workspace["selectedSourceId"])
    title = "GaugeLink — instrument workspace"
    if selected is not None:
        title = f"GaugeLink — {selected['source']['label']}"
    before, after = page_template.split("__REPLAY__", 1)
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

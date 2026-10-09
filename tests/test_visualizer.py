"""Offline tests for the read-only Behind the Wires projection."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from gaugelink import visualizer


def embedded(raw: bytes) -> dict:
    start = raw.index(b'<script id="view-model" type="application/json">')
    start = raw.index(b">", start) + 1
    end = raw.index(b"</script>", start)
    return json.loads(raw[start:end])


@pytest.mark.parametrize("scenario", visualizer.SCENARIOS)
def test_synthetic_scenarios_are_deterministic_and_explicit(scenario):
    first = visualizer.render(visualizer.synthetic_model(scenario))
    second = visualizer.render(visualizer.synthetic_model(scenario))
    assert first == second
    model = embedded(first)
    assert model["source"]["label"] == "SYNTHETIC DEMONSTRATION"
    assert model["source"]["live"] is False and model["source"]["replay"] is True
    assert model["authority"] == {
        "readOnly": True, "acquisition": False, "reconnect": False,
        "transmit": False, "analysisExecution": False,
    }
    assert model["health"]["physicalQualification"] == "NOT_ESTABLISHED"
    assert model["summary"]["recordedTimestampBasis"] != model["summary"]["animationTiming"]


def test_normal_events_and_result_share_stable_evidence_ids():
    model = visualizer.synthetic_model("normal")
    assert model["analysis"]["sourceEventIds"] == [row["id"] for row in model["events"]]
    assert all(row["analysisResultIds"] == [model["analysis"]["id"]] for row in model["events"])
    assert all(set(row["path"]) == {stage["id"] for stage in model["stages"]}
               for row in model["events"])
    assert model["analysis"]["uncertainty"] is None
    assert model["health"]["calibration"] == "UNKNOWN"
    assert all(type(row["recordedTick"]) is str for row in model["events"])
    assert [row["originalToken"] for row in model["events"]] == ["2.000", "2.020", "2.040", "2.060"]
    assert all(row["displayPrecisionDigits"] == 3 for row in model["events"])
    assert all(row["instrumentResolution"] is None for row in model["events"])
    assert all(row["timestampOrigin"] == "synthetic_fixture_sequence_not_recorded_time"
               for row in model["events"])
    assert all(row["recordedTime"].startswith("synthetic fixture sequence ")
               for row in model["events"])
    assert model["profile"]["configurationId"] == "synthetic-profile-v1"
    assert model["profile"]["declaredRecordFormat"] == "numeric_and_N_CRLF"
    assert b".toFixed(" not in visualizer.render(model)


def test_large_retained_receipt_tick_remains_an_exact_string():
    event = visualizer._event("retained", 0, b"1 N\r\n", value=1.0, unit="N",
                              tick=2**53 + 1)
    assert event["recordedTick"] == "9007199254740993"
    assert event["timestampOrigin"] == "host_monotonic_chunk_receipt_not_sensor_sample"


def test_failure_and_empty_states_do_not_invent_analysis():
    malformed = visualizer.synthetic_model("malformed")
    assert [row["status"] for row in malformed["events"]] == ["accepted", "rejected"]
    assert malformed["events"][1]["rawText"] == "NOT_A_READING\r\n"
    assert malformed["events"][1]["originalToken"] is None
    assert "original_numeric_token_unknown" in malformed["events"][1]["qualityFlags"]
    assert "diagnostic_present" in malformed["events"][1]["qualityFlags"]
    assert malformed["analysis"] is None
    interrupted = visualizer.synthetic_model("interrupted")
    assert [row["status"] for row in interrupted["events"]][-2:] == ["interrupted", "recovered"]
    assert interrupted["health"]["transport"] == "FAULT"
    empty = visualizer.synthetic_model("empty")
    assert empty["events"] == [] and empty["analysis"] is None
    assert empty["summary"]["status"] == "NO_DATA"


def test_export_is_no_clobber_and_contains_no_remote_dependencies(tmp_path):
    output = tmp_path / "behind-the-wires.html"
    result = visualizer.export(output, scenario="normal")
    raw = output.read_bytes()
    assert result["new_acquisition"] is False and result["new_execution"] is False
    assert result["read_only"] is True and result["run_authorized"] is False
    assert b"https://" not in raw and b"http://" not in raw
    original = hashlib.sha256(raw).digest()
    with pytest.raises(FileExistsError):
        visualizer.export(output, scenario="empty")
    assert hashlib.sha256(output.read_bytes()).digest() == original


def test_script_embedding_cannot_be_terminated_by_untrusted_text():
    model = visualizer.synthetic_model("normal")
    model["events"][0]["rawText"] = "</script><script>alert(1)</script>"
    model["events"][0]["id"] = '"><img src=x onerror=alert(2)>'
    raw = visualizer.render(model)
    assert raw.count(b"</script>") == 2  # view-model and application script
    assert b"</script><script>alert" not in raw
    assert embedded(raw)["events"][0]["rawText"].startswith("</script>")
    assert b"function esc(v)" in raw and b"&amp;" in raw and b"&#39;" in raw


def test_symlinked_output_parent_cannot_write_inside_retained_run(tmp_path):
    retained = tmp_path / "retained"
    retained.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(retained, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        visualizer.export(alias / "projection.html", directory=retained)
    assert not (retained / "projection.html").exists()


def test_long_projection_uses_bounded_rendering_without_dropping_model_events():
    model = visualizer.synthetic_model("normal")
    template = deepcopy(model["events"][0])
    model["events"] = []
    for index in range(2000):
        row = deepcopy(template)
        row.update(id=f"long-{index:04}", index=index, value=float(index % 17))
        model["events"].append(row)
    model["summary"]["events"] = len(model["events"])
    model["rendering"]["retainedEventCount"] = len(model["events"])
    projected = embedded(visualizer.render(model))
    assert len(projected["events"]) == 2000
    assert projected["rendering"]["visibleWindow"] == 240
    assert projected["rendering"]["sourceDataAltered"] is False


def test_cli_exports_all_synthetic_states(tmp_path):
    for scenario in visualizer.SCENARIOS:
        output = tmp_path / f"{scenario}.html"
        completed = subprocess.run(
            [sys.executable, "-m", "gaugelink", "station", "visualize",
             "--demo-scenario", scenario, "--output", str(output)],
            capture_output=True, timeout=30,
        )
        assert completed.returncode == 0, completed.stderr.decode()
        result = json.loads(completed.stdout)
        assert result["status"] == "VISUALIZER_READY"
        assert embedded(output.read_bytes())["source"]["scenario"] == scenario


def test_exactly_one_source_is_required(tmp_path):
    with pytest.raises(ValueError, match="exactly one"):
        visualizer.export(tmp_path / "none.html")
    with pytest.raises(ValueError, match="exactly one"):
        visualizer.export(tmp_path / "both.html", directory=tmp_path, scenario="normal")

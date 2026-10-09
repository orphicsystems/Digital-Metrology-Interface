"""Configuration 001 application tests using genuine serial/NET execution.

PTY data is synthetic. The deliberate process-kill test injects failure only;
no successful acquisition, computation, or arithmetic verifier is stubbed.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

import pytest

pytest.importorskip("ciw", reason="Optional NCP package is not installed; installed NCP must provide the required Link APIs")
from ciw import link_contract as c, link_study as study, link_study_io as io
from ciw import link_measurement_io as exchange
from gaugelink import station, link_sdk, pinwheel

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Actual Linux PTY integration")


def snapshot(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


@pytest.fixture(scope="module")
def normal(tmp_path_factory):
    root = tmp_path_factory.mktemp("station-normal")/"run"
    outcome = station.demo(root)
    assert outcome["status"] == "COMPLETE"
    return root


@pytest.fixture
def copied(normal, tmp_path):
    return Path(shutil.copytree(normal, tmp_path/"copied"))


def inputs():
    profile = link_sdk.prepare_profile(device_id="station-test", instrument_id="synthetic-gauge",
        model="Mark-10 Series 5", serial="synthetic", reported_firmware="synthetic", hardware_revision="PTY",
        procedure=b"Test procedure\r\nExact original bytes\r\n", context=dict.fromkeys(c.CONTEXT_FIELDS))
    analysis = pinwheel.analysis_example(instance_id="station-test", expected_mean=2.03, target_uncertainty=.05)
    analysis["model"]["residual_limit"] = .05
    return profile, analysis


def run_fixture(tmp_path, profile_raw, analysis_raw, raw=station.DEMO_BYTES):
    import pty
    import termios
    master, slave = pty.openpty(); done = threading.Event(); errors = []
    def produce():
        try:
            deadline = time.monotonic()+8
            while termios.tcgetattr(slave)[3] & (termios.ICANON | termios.ECHO):
                if done.wait(.002): return
                if time.monotonic() > deadline: raise TimeoutError("test TTY readiness")
            for part in (raw[:1],raw[1:8],raw[8:]):
                if part: assert os.write(master,part)==len(part)
                if done.wait(.01): return
        except BaseException as exc: errors.append(exc)
    worker = threading.Thread(target=produce, daemon=True); worker.start()
    try:
        result = station.run(profile_raw,analysis_raw,os.ttyname(slave),tmp_path/"run",
                             allow_read=True,duration_s=.3,synthetic_fixture=raw)
        assert not errors
        return result
    finally:
        done.set(); worker.join(2); os.close(master); os.close(slave)
        assert not worker.is_alive()


def reseal(root):
    """Exercise semantic checks as well as accidental-byte-change detection."""
    manifest = c.loads((root/"station.json").read_bytes())
    manifest["files"] = station._inventory(root)
    manifest["manifest_id"] = c.content_identity({k:v for k,v in manifest.items() if k!="manifest_id"})
    (root/"station.json").write_bytes(c.bounded(manifest))


def test_complete_real_pty_to_native_dashplate(normal):
    value = station.inspect(normal)
    assert value["origin"] == "synthetic" and value["readings"] == 4
    assert value["mean"] == pytest.approx(2.03)
    assert value["received_bytes"] == len(station.DEMO_BYTES) and value["received_chunks"] >= 2
    assert value["bytes_transmitted"] == 0 and value["synthetic_fixture_match"] is True
    assert value["nominal_comparison"] == "WITHIN" and value["arithmetic_audit"] == "PASS"
    assert value["standard_uncertainty"] is None and value["inspection_qualification"] == "HELD"
    assert (normal/value["report"]).is_file()
    native = io.inspect(normal/"analysis/study")
    assert len(native["executions"]) == 4 and set(native["results"]) == set(study.OPS)
    bundle = exchange.load(normal/"analysis/measurements.json")
    assert len(bundle["measurements"]) == 8
    for row in bundle["measurements"]:
        assert row["time"]["acquisition_time"] is None
        assert row["metrology"]["uncertainty"]["status"] == "UNKNOWN"
        assert row["provenance"]["origin"] == "synthetic"
        assert row["provenance"]["execution_id"] != row["provenance"]["result_id"]


def test_exact_original_inputs_survive_canonical_acquisition(tmp_path):
    profile, analysis = inputs()
    p = (json.dumps(profile,indent=3)+"\r\n").encode()
    a = (json.dumps(analysis,indent=4)+"\r\n").encode()
    result = run_fixture(tmp_path,p,a)
    assert result["status"] == "COMPLETE"
    assert (tmp_path/"run/profile.json").read_bytes() == p
    assert (tmp_path/"run/analysis.json").read_bytes() == a
    assert (tmp_path/"run/analysis/analysis.json").read_bytes() == a
    assert link_sdk.validate_profile(c.loads(p))["procedure"]["sha256"] == c.bytes_ref(b"Test procedure\r\nExact original bytes\r\n")


def test_original_raw_restores_exactly(normal, tmp_path):
    before = snapshot(normal)
    result = station.restore_raw(normal,tmp_path/"received.bin")
    assert (tmp_path/"received.bin").read_bytes() == station.DEMO_BYTES
    assert result["new_execution"] is False and result["new_acquisition"] is False
    assert snapshot(normal) == before


def test_empty_session_is_retained_not_invented(tmp_path):
    result = station.demo(tmp_path/"empty", scenario="empty")
    assert result["status"] == "NO_DATA" and result["mean"] is None and result["readings"] is None
    assert result["received_bytes"] == 0 and result["synthetic_fixture_match"] is True
    assert not (tmp_path/"empty/capture/capture.json").exists()
    assert not (tmp_path/"empty/analysis").exists()
    assert station.restore_raw(tmp_path/"empty",tmp_path/"empty.bin")["bytes"] == 0
    assert (tmp_path/"empty.bin").read_bytes() == b""


def test_outside_nominal_limit_does_not_release_or_reject_a_part(tmp_path):
    result = station.demo(tmp_path/"outside", scenario="outside-limit")
    assert result["status"] == "COMPLETE" and result["nominal_comparison"] == "OUTSIDE"
    assert result["mean"] == pytest.approx(3.05) and result["inspection_qualification"] == "HELD"
    assert result["arithmetic_audit"] == "PASS"


def test_malformed_input_retains_all_bytes_without_a_prefix_mean(tmp_path):
    root = tmp_path/"malformed"
    result = station.demo(root, scenario="malformed")
    assert result["status"] == "ANALYSIS_INCOMPLETE" and result["mean"] is None
    assert result["synthetic_fixture_match"] is True and result["received_bytes"] == 24
    assert io.inspect(root/"analysis/study")["status"] == "incomplete"
    station.restore_raw(root,tmp_path/"malformed.bin")
    assert (tmp_path/"malformed.bin").read_bytes() == b"2.000 N\r\nNOT_A_READING\r\n"


def test_native_refused_computation_is_retained(tmp_path):
    profile, analysis = inputs(); analysis["calibration"]["input_range"] = [-1,1]
    result = run_fixture(tmp_path,c.bounded(profile),c.bounded(analysis))
    assert result["status"] == "ANALYSIS_INCOMPLETE" and result["mean"] is None
    native = io.inspect(tmp_path/"run/analysis/study")
    assert native["status"] != "completed"
    assert not (tmp_path/"run/analysis/measurements.json").exists()
    assert station.inspect(tmp_path/"run")["status"] == "ANALYSIS_INCOMPLETE"


def test_finish_and_inspect_do_not_add_execution_occurrences(normal):
    before = snapshot(normal)
    expected = station.inspect(normal)
    assert station.finish(normal) == expected
    assert station.inspect(normal) == expected
    reopened = station.report(normal)
    assert reopened["status"] == "REPORT_READY"
    assert reopened["report"] == str(normal/"analysis/dashplate.html")
    assert reopened["new_acquisition"] is False and reopened["new_execution"] is False
    assert reopened["read_only"] is True and reopened["run_authorized"] is False
    assert reopened["inspection_qualification"] == "HELD"
    assert reopened["physical_qualification"] == "NOT_ESTABLISHED"
    assert snapshot(normal) == before


def test_relocated_copy_is_independently_inspectable(copied):
    result = station.inspect(copied)
    assert result["status"] == "COMPLETE" and result["mean"] == pytest.approx(2.03)


def test_recover_after_final_manifest_interrupt_does_not_reexecute(copied):
    (copied/"station.json").unlink()
    before = snapshot(copied)
    original = io.inspect(copied/"analysis/study")
    result = station.finish(copied)
    assert result["status"] == "COMPLETE"
    assert io.inspect(copied/"analysis/study") == original
    assert {k:v for k,v in snapshot(copied).items() if k!="station.json"} == before


def test_hard_process_exit_after_closed_capture_then_finish(tmp_path):
    root = tmp_path/"interrupted"
    script = "from gaugelink import station,pinwheel; import os; " \
             "pinwheel.process=lambda *a,**k: os._exit(73); " \
             f"station.demo({str(root)!r})"
    result = subprocess.run([sys.executable,"-c",script],capture_output=True,timeout=30)
    assert result.returncode == 73, result.stderr.decode()
    assert (root/"capture/receipt.json").is_file() and not (root/"station.json").exists()
    capture_before = snapshot(root/"capture")
    result = station.finish(root)
    assert result["status"] == "COMPLETE" and result["readings"] == 4
    assert snapshot(root/"capture") == capture_before
    native = io.inspect(root/"analysis/study")
    assert len(native["executions"]) == 4


def test_missing_receipt_recovery_never_reacquires(copied,monkeypatch):
    (copied/"station.json").unlink(); (copied/"capture/receipt.json").unlink()
    def forbidden(*a,**k): raise AssertionError("Recovery must never reacquire a device")
    monkeypatch.setattr(link_sdk,"acquire",forbidden)
    with pytest.raises(OSError): station.finish(copied)


def test_incomplete_existing_analysis_is_not_overwritten(copied):
    (copied/"station.json").unlink(); (copied/"analysis/manifest.json").unlink()
    before = snapshot(copied)
    with pytest.raises(ValueError,match="Incomplete analysis retained"): station.finish(copied)
    assert snapshot(copied) == before


@pytest.mark.parametrize("duration",[True,0,-1,float("inf"),float("nan"),3601])
def test_invalid_duration_precedes_output_and_device_access(duration,tmp_path):
    profile, analysis = inputs()
    with pytest.raises(ValueError):
        station.run(c.bounded(profile),c.bounded(analysis),"/dev/not-a-device",tmp_path/"run",duration_s=duration,allow_read=True)
    assert not (tmp_path/"run").exists()


@pytest.mark.parametrize("field,value",[("target_uncertainty",0),("target_uncertainty",True),("schema","wrong"),("instance_id","")])
def test_bad_analysis_precedes_device_access(field,value,tmp_path):
    profile, analysis = inputs(); analysis[field] = value
    with pytest.raises(ValueError):
        station.run(c.bounded(profile),c.bounded(analysis),"/dev/not-a-device",tmp_path/"run",allow_read=True)
    assert not (tmp_path/"run").exists()


def test_no_consent_precedes_output_and_port(tmp_path):
    profile, analysis = inputs()
    with pytest.raises(PermissionError):
        station.run(c.bounded(profile),c.bounded(analysis),"/dev/not-a-device",tmp_path/"run")
    assert not (tmp_path/"run").exists()


@pytest.mark.parametrize("name",["profile.json","analysis.json","fixture.bin","capture/outbox.sqlite",
                                  "capture/receipt.json","analysis/dashplate.html","analysis/study/workspace.json"])
def test_inventory_detects_changed_retained_file(copied,name):
    p = copied/name; p.write_bytes(p.read_bytes()+b" ")
    with pytest.raises((ValueError,OSError)): station.inspect(copied)


def test_resealed_receipt_cannot_change_origin(copied):
    p = copied/"capture/receipt.json"; value = c.loads(p.read_bytes()); value["origin"] = "recorded"
    p.write_bytes(c.bounded(value)); reseal(copied)
    with pytest.raises(ValueError,match="origin"): station.inspect(copied)


def test_resealed_summary_cannot_change_native_mean(copied):
    p = copied/"station.json"; value = c.loads(p.read_bytes()); value["summary"]["mean"] = 42
    value["manifest_id"] = c.content_identity({k:v for k,v in value.items() if k!="manifest_id"})
    p.write_bytes(c.bounded(value))
    with pytest.raises(ValueError,match="summary"): station.inspect(copied)


def test_symlink_in_evidence_tree_is_rejected(copied,tmp_path):
    p = copied/"analysis/dashplate.html"; target = tmp_path/"outside.html"; p.rename(target); p.symlink_to(target)
    with pytest.raises(ValueError,match="symbolic"): station.inspect(copied)


def test_export_does_not_overwrite_existing_file(normal,tmp_path):
    output = tmp_path/"existing.bin"; output.write_bytes(b"keep")
    with pytest.raises(FileExistsError): station.restore_raw(normal,output)
    assert output.read_bytes() == b"keep"


def test_export_cannot_change_the_retained_run(copied):
    before = snapshot(copied)
    with pytest.raises(ValueError,match="outside"): station.restore_raw(copied,copied/"export.bin")
    assert snapshot(copied) == before


def test_demo_refuses_clobbering_an_existing_run(normal):
    before = snapshot(normal)
    with pytest.raises(FileExistsError): station.demo(normal)
    assert snapshot(normal) == before


def test_prepare_configuration_inputs_without_a_device(tmp_path):
    p, _ = inputs()
    result = station.prepare(output=tmp_path/"prepared",device_id="GL-001",instrument_id="GAUGE-001",
        serial="operator-selected-unit",reported_firmware="operator-reported",hardware_revision="prototype-1",
        procedure=b"Original procedure\r\n",context=dict.fromkeys(c.CONTEXT_FIELDS),
        expected_mean=5.,residual_limit=.1,target_uncertainty=.02)
    assert result["status"] == "PREPARED" and result["device_contact"] is False
    profile = c.loads((tmp_path/"prepared/profile.json").read_bytes())
    analysis = c.loads((tmp_path/"prepared/analysis.json").read_bytes())
    assert profile["procedure"]["sha256"] == c.bytes_ref(b"Original procedure\r\n")
    assert analysis["model"]["expected_mean"] == 5. and analysis["model"]["residual_limit"] == .1
    assert sorted(p.name for p in (tmp_path/"prepared").iterdir()) == ["analysis.json","profile.json"]


def test_cli_dispatch_help_and_inspection(normal):
    help_result = subprocess.run([sys.executable,"-m","gaugelink","--help"],capture_output=True,timeout=30)
    assert help_result.returncode == 0 and b"station" in help_result.stdout
    result = subprocess.run([sys.executable,"-m","gaugelink","station","inspect",str(normal)],capture_output=True,timeout=45)
    assert result.returncode == 0, result.stderr.decode()
    assert json.loads(result.stdout)["status"] == "COMPLETE"


def test_cli_malformed_run_is_a_nonzero_retained_outcome(tmp_path):
    result = subprocess.run([sys.executable,"-m","gaugelink","station","demo","--scenario","malformed",
        "--output-dir",str(tmp_path/"bad-cli")],capture_output=True,timeout=30)
    assert result.returncode == 2 and json.loads(result.stdout)["status"] == "ANALYSIS_INCOMPLETE"
    assert (tmp_path/"bad-cli/capture/outbox.sqlite").exists()


def test_network_is_not_used_by_station_demo(tmp_path,monkeypatch):
    import socket
    def network(*a,**k): raise AssertionError("Unexpected network contact")
    monkeypatch.setattr(socket,"create_connection",network)
    assert station.demo(tmp_path/"offline")["status"] == "COMPLETE"

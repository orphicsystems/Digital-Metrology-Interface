"""GaugeLink Configuration 001: acquire, analyse, and inspect one finite run.

This application composes link_sdk and pinwheel. NET still owns acquisition,
records, numerical operations, evidence, and the Dashplate. A station manifest
only inventories this application's files; it is not a new measurement schema.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
import stat
from pathlib import Path
import sys
import threading
import time
from typing import Any
import uuid

from . import link_sdk, pinwheel
from .cli import write_new

REQUEST_SCHEMA = "gaugelink.station-request.v1"
RUN_SCHEMA = "gaugelink.station-run.v1"
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
MAX_FILES = 256
DEMO_BYTES = b"2.000 N\r\n2.020 N\r\n2.040 N\r\n2.060 N\r\n"
INPUTS = ("profile.json", "analysis.json")
FINAL_STATES = {"COMPLETE", "NO_DATA", "ANALYSIS_INCOMPLETE", "ANALYSIS_ERROR"}


def _apis():
    return pinwheel._net()


def _save(path: Path, value: dict[str, Any]) -> None:
    c, *_ = _apis()
    write_new(path, c.bounded(value))
    os.chmod(path, 0o600)



def _binary(path: Path, *, limit: int) -> bytes:
    """Bounded regular-file read that also preserves explicitly empty artifacts."""
    *_, safe_path, _read_bytes = _apis()
    path = safe_path(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
            raise ValueError("Station artifact is non-regular or exceeds its byte budget")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        after = os.fstat(fd)
        if (len(raw) > limit or len(raw) != before.st_size
                or (before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                != (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise ValueError("Station artifact changed while being read")
        return raw
    finally:
        os.close(fd)

def _analysis(raw: bytes) -> dict[str, Any]:
    """Check capture-independent instructions before a port may be opened."""
    c, study, *_ = _apis()
    value = c.loads(raw, study.MAX_BYTES)
    c.keys(value, {"schema", "instance_id", "calibration", "model", "target_uncertainty", "candidates"})
    if value["schema"] != pinwheel.SCHEMA:
        raise ValueError("Unsupported analysis instructions")
    c.text(value["instance_id"])
    if c.finite(value["target_uncertainty"]) <= 0:
        raise ValueError("Require a positive uncertainty objective")
    cal = value["calibration"]
    c.keys(cal, {"gain", "offset", "input_range", "declaration", "joint_covariance"})
    c.finite(cal["gain"]); c.finite(cal["offset"])
    bounds = cal["input_range"]
    if type(bounds) is not list or len(bounds) != 2 or c.finite(bounds[0]) >= c.finite(bounds[1]):
        raise ValueError("Require an ordered finite input range")
    model = value["model"]
    c.keys(model, {"reference_kind", "expected_mean", "residual_limit"})
    if model["reference_kind"] != "declared_exact":
        raise ValueError("Use the existing declared-exact reference model")
    c.finite(model["expected_mean"])
    if c.finite(model["residual_limit"]) < 0:
        raise ValueError("Require a nonnegative nominal residual limit")
    # Binding a covariance, certificate, or candidate to the observed data is
    # left to NET's native validators after capture, not recreated here.
    return value


def _acquisition(value: dict[str, Any], *, cancelled=None) -> dict[str, Any]:
    """Validate station controls with the authoritative shared Link validator."""
    c, *_ = _apis()
    from ciw.link_serial import acquisition_limits
    c.keys(value, {"duration_s", "max_bytes", "max_chunks", "max_records", "idle_timeout_s"})
    c.integer(value["max_records"], minimum=1, maximum=32)
    return acquisition_limits(**value, cancelled=cancelled)


def prepare(*, output: str | Path, device_id: str, instrument_id: str,
            serial: str, reported_firmware: str, hardware_revision: str,
            procedure: bytes, context: dict[str, Any], expected_mean: float,
            residual_limit: float, target_uncertainty: float) -> dict[str, Any]:
    """Write the two existing native application inputs, with no device access."""
    c, _, _, _, _, _, _, _, safe_path, _ = _apis()
    profile = link_sdk.prepare_profile(device_id=device_id, instrument_id=instrument_id,
        model="Mark-10 Series 5", serial=serial, reported_firmware=reported_firmware,
        hardware_revision=hardware_revision, procedure=procedure, context=context)
    analysis = pinwheel.analysis_example(instance_id=device_id, expected_mean=expected_mean,
                                        target_uncertainty=target_uncertainty)
    analysis["model"]["residual_limit"] = residual_limit
    _analysis(c.bounded(analysis))
    root = safe_path(output); root.mkdir(parents=True, exist_ok=False, mode=0o700)
    _save(root/"profile.json", profile); _save(root/"analysis.json", analysis)
    return {"status": "PREPARED", "profile_id": profile["profile_id"], "directory": str(root),
            "device_contact": False, "configuration": "001-force-serial"}


def preflight(profile_raw: bytes, analysis_raw: bytes, port: str, *,
              duration_s: float = 10., max_bytes: int = 8192,
              max_chunks: int = 64, max_records: int = 32,
              idle_timeout_s: float | None = None) -> dict[str, Any]:
    """Check a prepared station and selected device node without opening it."""
    c, study, *_ = _apis()
    profile = c.loads(profile_raw, 65536)
    link_sdk.validate_profile(profile)
    _analysis(analysis_raw)
    acquisition = _acquisition({
        "duration_s": duration_s,
        "max_bytes": max_bytes,
        "max_chunks": max_chunks,
        "max_records": max_records,
        "idle_timeout_s": idle_timeout_s,
    })

    path = Path(port)
    blockers: list[str] = []
    checks = {
        "platform_linux": sys.platform == "linux",
        "profile_valid": True,
        "analysis_valid": True,
        "ncp_runtime_matches_profile": profile["net_runtime"] == study.runtime_identity(),
        "port_exists": False,
        "port_is_character_device": False,
        "port_readable_by_process": False,
        "port_is_not_symlink": False,
    }
    if not checks["platform_linux"]:
        blockers.append("LINUX_REQUIRED")
    if not checks["ncp_runtime_matches_profile"]:
        blockers.append("NCP_RUNTIME_CHANGED")

    try:
        node = path.lstat()
    except OSError:
        blockers.append("PORT_NOT_ACCESSIBLE")
    else:
        checks["port_exists"] = True
        checks["port_is_not_symlink"] = not stat.S_ISLNK(node.st_mode)
        checks["port_is_character_device"] = stat.S_ISCHR(node.st_mode)
        checks["port_readable_by_process"] = os.access(path, os.R_OK)
        if not checks["port_is_not_symlink"]:
            blockers.append("PORT_SYMLINK_REFUSED")
        if not checks["port_is_character_device"]:
            blockers.append("PORT_NOT_CHARACTER_DEVICE")
        if not checks["port_readable_by_process"]:
            blockers.append("PORT_NOT_READABLE")

    passed = not blockers
    return {
        "schema": "gaugelink.station-preflight.v1",
        "status": "PASS" if passed else "BLOCKED",
        "configuration": "001-force-serial",
        "profile_id": profile["profile_id"],
        "port": str(path),
        "acquisition": acquisition,
        "checks": checks,
        "blockers": blockers,
        "device_contact": False,
        "port_opened": False,
        "run_authorized": False,
        "electrical_compatibility": "NOT_ESTABLISHED",
        "physical_qualification": "NOT_ESTABLISHED",
    }


def _request(root: Path) -> tuple[dict[str, Any], dict[str, bytes]]:
    c, study, _, _, _, _, _, _, safe_path, read_bytes = _apis()
    root = safe_path(root)
    request = c.loads(read_bytes(root/"station-request.json", limit=65536), 65536)
    c.keys(request, {"schema", "run_id", "created_at", "application_ref", "mode", "duration_s",
                     "input_refs", "fixture_ref", "request_id"}
                     | ({"acquisition"} if "acquisition" in request else set()))
    if (request["schema"] != REQUEST_SCHEMA or request["mode"] not in {"recorded", "synthetic"}
            or request["request_id"] != c.content_identity({k:v for k,v in request.items() if k != "request_id"})):
        raise ValueError("Station request identity or mode changed")
    c.text(request["run_id"]); c.text(request["created_at"]); c.content_ref(request["application_ref"])
    if not 0 < c.finite(request["duration_s"]) <= 3600:
        raise ValueError("Invalid original duration")
    if "acquisition" in request:
        _acquisition(request["acquisition"])
        if not study._equal(request["duration_s"], request["acquisition"]["duration_s"]):
            raise ValueError("Station duration differs from selected acquisition bounds")
    c.keys(request["input_refs"], set(INPUTS))
    raws = {name: read_bytes(root/name, limit=study.MAX_BYTES) for name in INPUTS}
    if request["input_refs"] != {name:c.bytes_ref(raw) for name,raw in raws.items()}:
        raise ValueError("Original station inputs changed")
    link_sdk.validate_profile(c.loads(raws["profile.json"], 65536)); _analysis(raws["analysis.json"])
    if request["mode"] == "synthetic":
        fixture = _binary(root/"fixture.bin", limit=8192)
        if c.bytes_ref(fixture) != request["fixture_ref"]:
            raise ValueError("Synthetic fixture changed")
    elif request["fixture_ref"] is not None:
        raise ValueError("A recorded run cannot contain a synthetic fixture declaration")
    return request, raws


def _inventory(root: Path) -> dict[str, dict[str, Any]]:
    """Inventory a finished local directory, without opening its SQLite store."""
    c, _, _, _, _, _, _, _, safe_path, read_bytes = _apis()
    result: dict[str, dict[str, Any]] = {}
    total = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Station evidence cannot contain symbolic links")
        if path.is_dir():
            continue
        relative = path.relative_to(root).as_posix()
        if relative == "station.json":
            continue
        if len(result) >= MAX_FILES:
            raise ValueError("Station file budget exceeded")
        safe_path(path)
        # Preserve empty fixtures/sidecars without relaxing NET JSON readers.
        raw = _binary(path, limit=MAX_FILE_BYTES)
        total += len(raw)
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Station total byte budget exceeded")
        result[relative] = {"sha256": c.bytes_ref(raw), "bytes": len(raw)}
    return result


def _capture(root: Path, request: dict[str, Any], raws: dict[str, bytes]) -> dict[str, Any]:
    c, study, _, _, _, _, _, _, _, read_bytes = _apis()
    original = c.loads(raws["profile.json"], 65536)
    saved = c.loads(read_bytes(root/"capture/profile.json", limit=65536), 65536)
    if not study._equal(original, saved):
        raise ValueError("Acquisition does not belong to the exact selected profile")
    receipt = c.loads(read_bytes(root/"capture/receipt.json", limit=65536), 65536)
    c.keys(receipt, {"schema", "status", "boot_id", "manifest_ref", "journal_id", "chunks", "bytes", "origin", "transport",
        "device_node", "clock", "completeness", "bytes_transmitted", "limits", "terminal_settings_restore", "profile_id", "capture_available"}
        | ({"acquisition"} if "acquisition" in receipt else set()))
    link_sdk.validate_acquisition_receipt(receipt)
    if "acquisition" in request:
        actual = receipt.get("acquisition", {})
        if not study._equal(request["acquisition"], {k:v for k,v in actual.items() if k != "records"}):
            raise ValueError("Receipt differs from selected station acquisition bounds")
    elif "acquisition" in receipt and not study._equal(request["duration_s"], receipt["acquisition"]["duration_s"]):
        raise ValueError("Receipt differs from original station duration")
    c.integer(receipt["chunks"], maximum=128); c.integer(receipt["bytes"], maximum=8192)
    c.integer(receipt["bytes_transmitted"], maximum=0)
    c.text(receipt["boot_id"]); c.text(receipt["journal_id"])
    c.keys(receipt["device_node"], {"device", "inode", "rdev"})
    for value in receipt["device_node"].values():
        c.integer(value)
    if (receipt["schema"] != "ciw.link-serial-receipt.v1"
            or receipt["manifest_ref"] != c.content_identity(original["manifest"])
            or receipt["transport"] != "linux_tty_8n1_rx_only"
            or receipt["clock"] != "host_monotonic_chunk_receipt_not_sensor_sample"
            or receipt["completeness"] != "not_established" or not study._equal(receipt["limits"], c.LIMITS)
            or receipt["status"] not in {"DURATION_BOUND_REACHED", "DISCONNECTED_OR_READ_ERROR", "DISCONNECTED_OR_EOF", "SIZE_BOUND_REACHED", "RECORD_BOUND_REACHED", "IDLE_TIMEOUT", "CANCELLED"}
            or receipt["terminal_settings_restore"] not in {"RESTORED", "FAILED_OR_DISCONNECTED"}):
        raise ValueError("Invalid original serial receipt")
    if receipt["profile_id"] != original["profile_id"] or receipt["origin"] != request["mode"]:
        raise ValueError("Acquisition profile or origin changed")
    if receipt["capture_available"] is True:
        captured_raws = {name:read_bytes(root/"capture"/name, limit=study.MAX_BYTES) for name in pinwheel.FILES}
        pinwheel._source(captured_raws)
    elif (receipt["capture_available"] is not False or receipt["chunks"] != 0 or receipt["bytes"] != 0
          or (root/"capture/capture.json").exists()):
        raise ValueError("Empty acquisition cannot invent a capture")
    else:
        link_sdk.validate_acquisition_receipt(receipt, b"")
    return receipt


def _summary(root: Path, state: str, request: dict[str, Any], receipt: dict[str, Any]) -> dict[str, Any]:
    c, study, io, _, _, _, _, _, _, _ = _apis()
    result = {"status": state, "run_id": request["run_id"], "origin": request["mode"],
        "received_bytes": receipt["bytes"], "received_chunks": receipt["chunks"],
        "bytes_transmitted": receipt["bytes_transmitted"], "capture_termination": receipt["status"],
        "readings": None, "mean": None, "unit": "N", "standard_uncertainty": None,
        "nominal_comparison": None, "arithmetic_audit": None, "bundle_id": None,
        "report": None, "physical_qualification": "NOT_ESTABLISHED",
        "inspection_qualification": "HELD", "acquisition_completeness": "NOT_ESTABLISHED",
        "timestamp_basis": "HOST_RECEIPT_NOT_SENSOR_ACQUISITION",
        "synthetic_fixture_match": (_stream(root, receipt) == _binary(root/"fixture.bin", limit=8192)) if request["mode"] == "synthetic" else None}
    if state == "COMPLETE":
        review = pinwheel.inspect(root/"analysis")
        native = io.inspect(root/"analysis/study")
        model = native["results"][study.OPS[2]]["data"]
        audit = native["results"][study.OPS[3]]["data"]
        result.update(readings=model["count"], mean=model["mean"], unit=model["unit"],
            standard_uncertainty=model["standard_uncertainty"], nominal_comparison=model["nominal_comparison"],
            arithmetic_audit=audit["status"], bundle_id=review["bundle_id"], report="analysis/dashplate.html")
    elif state == "ANALYSIS_INCOMPLETE":
        native = io.inspect(root/"analysis/study")
        if native["status"] == "completed":
            raise ValueError("Completed native analysis cannot be relabelled incomplete")
    elif state == "ANALYSIS_ERROR":
        error = c.loads(_binary(root/"analysis-error.json", limit=8192), 8192)
        c.keys(error, {"stage", "error_type", "reason", "original_capture_retained"})
        if (error["stage"] != "ANALYSIS" or error["original_capture_retained"] is not True
                or type(error["reason"]) is not str or len(error["reason"]) > 2048):
            raise ValueError("Invalid retained analysis error")
        c.text(error["error_type"])
        if (root/"analysis/manifest.json").exists():
            raise ValueError("Completed analysis cannot be relabelled as an error")
    return result


def finish(directory: str | Path) -> dict[str, Any]:
    """Finish processing a closed capture. Never opens or reacquires a device.

    An interrupted completed analysis is reopened, not rerun. An incomplete
    analysis directory is retained rather than overwritten or silently retried.
    """
    c, _, _, _, _, _, _, _, safe_path, _ = _apis()
    root = safe_path(directory)
    if (root/"station.json").exists():
        return inspect(root)
    request, raws = _request(root)
    receipt = _capture(root, request, raws)
    state = "NO_DATA"
    if receipt["capture_available"]:
        if (root/"analysis/manifest.json").exists():
            pinwheel.inspect(root/"analysis")
            state = "COMPLETE"
        elif (root/"analysis").exists() or (root/"analysis-error.json").exists():
            raise ValueError("Incomplete analysis retained; choose a fresh pinwheel output for an explicit retry")
        else:
            try:
                outcome = pinwheel.process(root/"capture", raws["analysis.json"], root/"analysis")
                state = "COMPLETE" if outcome["status"] == "RETAINED_LOCAL_REVIEW" else "ANALYSIS_INCOMPLETE"
            except (ValueError, TypeError, KeyError, OSError, RuntimeError, OverflowError) as exc:
                _save(root/"analysis-error.json", {"stage": "ANALYSIS", "error_type": type(exc).__name__,
                      "reason": str(exc)[:2048], "original_capture_retained": True})
                state = "ANALYSIS_ERROR"
    summary = _summary(root, state, request, receipt)
    manifest = {"schema": RUN_SCHEMA, "request_id": request["request_id"], "summary": summary,
                "files": _inventory(root)}
    manifest["manifest_id"] = c.content_identity(manifest)
    _save(root/"station.json", manifest)
    return inspect(root)


def inspect(directory: str | Path) -> dict[str, Any]:
    """Validate original files and retained NET occurrences without new execution."""
    c, _, _, _, _, _, _, _, safe_path, read_bytes = _apis()
    root = safe_path(directory)
    request, raws = _request(root)
    manifest = c.loads(read_bytes(root/"station.json", limit=1024*1024), 1024*1024)
    c.keys(manifest, {"schema", "request_id", "summary", "files", "manifest_id"})
    if type(manifest["files"]) is not dict:
        raise ValueError("Invalid station file inventory")
    for row in manifest["files"].values():
        c.keys(row, {"sha256", "bytes"}); c.content_ref(row["sha256"]); c.integer(row["bytes"], maximum=MAX_FILE_BYTES)
    if (manifest["schema"] != RUN_SCHEMA or manifest["request_id"] != request["request_id"]
            or manifest["manifest_id"] != c.content_identity({k:v for k,v in manifest.items() if k != "manifest_id"})
            or manifest["files"] != _inventory(root)):
        raise ValueError("Station manifest or retained file inventory changed")
    state = manifest["summary"]["status"]
    if state not in FINAL_STATES:
        raise ValueError("Unknown station completion state")
    receipt = _capture(root, request, raws)
    if (state == "NO_DATA") != (receipt["capture_available"] is False):
        raise ValueError("Station state disagrees with its original acquisition")
    if state == "ANALYSIS_ERROR" and not (root/"analysis-error.json").is_file():
        raise ValueError("Missing retained analysis error")
    summary = _summary(root, state, request, receipt)
    if manifest["summary"] != summary:
        raise ValueError("Operator summary differs from retained NET evidence")
    # Derived diagnostics are deliberately outside the saved summary so legacy
    # runs retain their bytes and identities. COMPLETE describes native analysis,
    # not the health or completeness of the transport that produced its input.
    stop = receipt["status"]
    restored = receipt["terminal_settings_restore"]
    faults = []
    if stop in {"DISCONNECTED_OR_READ_ERROR", "DISCONNECTED_OR_EOF"}:
        faults.append(stop)
    if restored != "RESTORED":
        faults.append("TERMINAL_SETTINGS_NOT_RESTORED")
    health = {"status": "FAULT" if faults else "INTERRUPTED" if stop in {"CANCELLED", "IDLE_TIMEOUT"} else "BOUNDED_STOP",
              "terminal_settings_restore": restored, "faults": faults,
              "sample_completeness": "NOT_ESTABLISHED", "automatic_retry": False}
    from .calibration import applicability_from_spec
    spec = c.loads(raws["analysis.json"], 65536)
    profile = c.loads(raws["profile.json"], 65536)
    instrument = (profile.get("manifest") or {}).get("instrument_id") or profile.get("instrument_id")
    configuration = profile.get("profile_id")
    return {**summary, "manifest_id": manifest["manifest_id"], "directory": str(root),
            "transport_health": health,
            "calibration_applicability": applicability_from_spec(
                spec, instrument_id=instrument, configuration_id=configuration)}


def report(directory: str | Path) -> dict[str, Any]:
    """Locate an existing validated Dashplate without acquisition or execution."""
    result = inspect(directory)
    if result["status"] != "COMPLETE" or not result["report"]:
        raise ValueError("A completed retained analysis report is required")
    path = Path(result["directory"]) / result["report"]
    if not path.is_file() or path.is_symlink():
        raise ValueError("Retained report is unavailable or unsafe")
    return {
        "status": "REPORT_READY",
        "run_id": result["run_id"],
        "manifest_id": result["manifest_id"],
        "report": str(path),
        "new_acquisition": False,
        "new_execution": False,
        "read_only": True,
        "run_authorized": False,
        "inspection_qualification": result["inspection_qualification"],
        "physical_qualification": result["physical_qualification"],
    }


def run(profile_raw: bytes, analysis_raw: bytes, port: str, output: str | Path, *,
        duration_s: float = 10., allow_read: bool = False,
        synthetic_fixture: bytes | None = None, max_bytes: int = 8192,
        max_chunks: int = 64, max_records: int = 32,
        idle_timeout_s: float | None = None, cancelled=None) -> dict[str, Any]:
    """Acquire once and produce the native Dashplate. Synthetic input is PTY-only."""
    c, _, _, _, _, _, _, _, safe_path, _ = _apis()
    profile = c.loads(profile_raw, 65536)
    link_sdk.validate_profile(profile); _analysis(analysis_raw)
    if allow_read is not True:
        raise PermissionError("Explicit operator read approval is required")
    bounds = _acquisition(dict(duration_s=duration_s, max_bytes=max_bytes, max_chunks=max_chunks,
                               max_records=max_records, idle_timeout_s=idle_timeout_s), cancelled=cancelled)
    if synthetic_fixture is not None and (type(synthetic_fixture) is not bytes or len(synthetic_fixture) > 8192
                                         or not port.startswith("/dev/pts/")):
        raise ValueError("Synthetic mode requires bounded fixture bytes and a Linux PTY")
    root = safe_path(output)
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name,raw in zip(INPUTS, (profile_raw, analysis_raw)):
        write_new(root/name, raw); os.chmod(root/name, 0o600)
    request = {"schema": REQUEST_SCHEMA, "run_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(), "application_ref": c.bytes_ref(Path(__file__).read_bytes()),
        "mode": "synthetic" if synthetic_fixture is not None else "recorded", "duration_s": duration_s,
        "acquisition": bounds,
        "input_refs": {"profile.json": c.bytes_ref(profile_raw), "analysis.json": c.bytes_ref(analysis_raw)},
        "fixture_ref": None if synthetic_fixture is None else c.bytes_ref(synthetic_fixture)}
    request["request_id"] = c.content_identity(request)
    if synthetic_fixture is not None:
        write_new(root/"fixture.bin", synthetic_fixture); os.chmod(root/"fixture.bin", 0o600)
    _save(root/"station-request.json", request)
    link_sdk.acquire(profile, port, root/"capture", **bounds, allow_read=True,
                     allow_pty=synthetic_fixture is not None, cancelled=cancelled)
    return finish(root)


def _stream(root: Path, receipt: dict[str, Any]) -> bytes:
    c, study, _, _, _, _, gateway, _, _, read_bytes = _apis()
    raw = b""
    if receipt["capture_available"]:
        capture = c.loads(read_bytes(root/"capture/capture.json", limit=study.MAX_BYTES), study.MAX_BYTES)
        observations = gateway.validate_capture(capture)["observations"]
        if [row["sequence"] for row in observations] != list(range(len(observations))):
            raise ValueError("Cannot reconstruct a stream with missing/reordered chunks")
        raw = b"".join(c.unpack(row["raw"], c.MAX_RAW) for row in observations)
    if len(raw) != receipt["bytes"]:
        raise ValueError("Restored bytes differ from original receipt")
    return raw


def restore_raw(directory: str | Path, output: str | Path) -> dict[str, Any]:
    """Restore exact received bytes, not a reserialized decoded measurement."""
    c, study, _, _, _, _, gateway, _, safe_path, read_bytes = _apis()
    root = safe_path(directory)
    request, raws = _request(root); receipt = _capture(root, request, raws)
    if (root/"station.json").exists():
        inspect(root)
    raw = _stream(root, receipt)
    destination = safe_path(output)
    # Keep an output export out of the completed run's immutable inventory.
    if destination.absolute().is_relative_to(root.absolute()):
        raise ValueError("Choose a raw-export path outside the retained run")
    write_new(destination, raw); os.chmod(destination, 0o600)
    return {"status": "RESTORED", "bytes": len(raw), "sha256": c.bytes_ref(raw),
            "output": str(destination), "new_acquisition": False, "new_execution": False}


def demo(output: str | Path, *, scenario: str = "normal") -> dict[str, Any]:
    """Drive the genuine Linux TTY/SDK/NET path with an explicitly synthetic peer."""
    if sys.platform != "linux":
        raise RuntimeError("The PTY demonstration requires Linux; offline inspection remains available")
    import pty
    import termios
    fixtures = {"normal": DEMO_BYTES, "outside-limit": b"3.000 N\r\n3.100 N\r\n",
                "malformed": b"2.000 N\r\nNOT_A_READING\r\n", "empty": b""}
    if scenario not in fixtures:
        raise ValueError("Unknown demo scenario")
    raw = fixtures[scenario]
    c, *_ = _apis()
    profile = link_sdk.prepare_profile(device_id="GL-DEMO-001", instrument_id="SYNTHETIC-SERIES5",
        model="Mark-10 Series 5", serial="SIMULATED-NOT-A-PHYSICAL-UNIT", reported_firmware="not-applicable-synthetic",
        hardware_revision="linux-pty", procedure=b"GaugeLink Configuration 001 software demonstration. Synthetic force records; no physical instrument.\r\n",
        context={key:("DEMO-COUPON-001" if key == "sample_id" else None) for key in c.CONTEXT_FIELDS})
    analysis = pinwheel.analysis_example(instance_id="GL-DEMO-001", expected_mean=2.03, target_uncertainty=.05)
    analysis["model"]["residual_limit"] = .05
    master, slave = pty.openpty()
    stopped = threading.Event(); errors: list[BaseException] = []
    def produce() -> None:
        try:
            deadline = time.monotonic() + 10
            while termios.tcgetattr(slave)[3] & (termios.ICANON | termios.ECHO):
                if stopped.wait(.002):
                    return
                if time.monotonic() >= deadline:
                    raise TimeoutError("Synthetic peer did not observe TTY readiness")
            # Deliberately split a number, a unit, and a CRLF across reads.
            for chunk in (raw[:3], raw[3:8], raw[8:15], raw[15:]):
                if chunk:
                    view = memoryview(chunk)
                    while view:
                        written = os.write(master, view)
                        if written <= 0:
                            raise OSError("Synthetic peer write made no progress")
                        view = view[written:]
                if stopped.wait(.015):
                    return
        except BaseException as exc:
            errors.append(exc)
    producer = threading.Thread(target=produce, name="gaugelink-synthetic-peer", daemon=True)
    producer.start()
    try:
        result = run(c.bounded(profile), c.bounded(analysis), os.ttyname(slave), output,
                     duration_s=.30, allow_read=True, synthetic_fixture=raw)
        if errors:
            raise RuntimeError("Synthetic source failed") from errors[0]
        if result["synthetic_fixture_match"] is not True:
            raise RuntimeError("Synthetic source differed from received bytes; partial run retained")
        return result
    finally:
        stopped.set(); producer.join(timeout=2)
        os.close(master); os.close(slave)
        if producer.is_alive():
            raise RuntimeError("Synthetic source did not stop")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gaugelink station", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("demo", help="Run a real TTY/NET pipeline using synthetic force data")
    p.add_argument("--output-dir", required=True)
    p.add_argument("--scenario", choices=("normal", "outside-limit", "malformed", "empty"), default="normal")
    p = commands.add_parser("prepare", help="Prepare Configuration 001 inputs without opening hardware")
    for name in ("device-id", "instrument-id", "serial", "reported-firmware", "hardware-revision", "procedure", "context", "output-dir"):
        p.add_argument("--"+name, required=True)
    for name in ("expected-mean", "residual-limit", "target-uncertainty"):
        p.add_argument("--"+name, type=float, required=True)
    p = commands.add_parser("run", help="Capture an explicitly selected gauge and generate its native report")
    p.add_argument("profile"); p.add_argument("analysis"); p.add_argument("port")
    p.add_argument("--duration", type=float, default=10.)
    p.add_argument("--max-bytes", type=int, default=8192)
    p.add_argument("--max-chunks", type=int, default=64)
    p.add_argument("--max-records", type=int, default=32)
    p.add_argument("--idle-timeout", type=float)
    p.add_argument("--allow-read", action="store_true"); p.add_argument("--output-dir", required=True)
    p = commands.add_parser("preflight", help="Validate prepared inputs and a device node without opening it")
    p.add_argument("profile"); p.add_argument("analysis"); p.add_argument("port")
    p.add_argument("--duration", type=float, default=10.)
    p.add_argument("--max-bytes", type=int, default=8192)
    p.add_argument("--max-chunks", type=int, default=64)
    p.add_argument("--max-records", type=int, default=32)
    p.add_argument("--idle-timeout", type=float)
    for name in ("finish", "inspect", "report"):
        p = commands.add_parser(name); p.add_argument("directory")
    p = commands.add_parser("restore-raw"); p.add_argument("directory"); p.add_argument("--output", required=True)
    p = commands.add_parser("visualize", help="Export a local read-only GaugeLink workspace")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--run", help="Validated retained Station run")
    from .visualizer.model import SCENARIOS as VISUALIZER_SCENARIOS
    source.add_argument("--demo-scenario", choices=VISUALIZER_SCENARIOS,
                        help="Explicit deterministic synthetic demonstration")
    source.add_argument("--workspace", action="store_true",
                        help="Instrument workspace with every synthetic source")
    p.add_argument("--output", required=True)
    p = commands.add_parser("calibration", help="Offline measured-reference affine fit; does not run NCP correction")
    p.add_argument("calibration_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    try:
        if args.command == "visualize":
            from .visualizer import export
            result = export(args.output, directory=args.run, scenario=args.demo_scenario,
                            workspace=args.workspace)
        elif args.command == "calibration":
            from .calibration import main as calibration_main
            return calibration_main(args.calibration_args)
        else:
            c, study, _, _, _, _, _, _, _, read_bytes = _apis()
        if args.command == "demo":
            result = demo(args.output_dir, scenario=args.scenario)
        elif args.command == "prepare":
            result = prepare(output=args.output_dir, device_id=args.device_id, instrument_id=args.instrument_id,
                serial=args.serial, reported_firmware=args.reported_firmware, hardware_revision=args.hardware_revision,
                procedure=read_bytes(Path(args.procedure), limit=32768), context=c.loads(read_bytes(Path(args.context), limit=8192)),
                expected_mean=args.expected_mean, residual_limit=args.residual_limit, target_uncertainty=args.target_uncertainty)
        elif args.command == "run":
            result = run(read_bytes(Path(args.profile), limit=65536), read_bytes(Path(args.analysis), limit=study.MAX_BYTES),
                         args.port, args.output_dir, duration_s=args.duration, allow_read=args.allow_read,
                         max_bytes=args.max_bytes, max_chunks=args.max_chunks, max_records=args.max_records,
                         idle_timeout_s=args.idle_timeout)
        elif args.command == "preflight":
            result = preflight(read_bytes(Path(args.profile), limit=65536),
                               read_bytes(Path(args.analysis), limit=study.MAX_BYTES), args.port,
                               duration_s=args.duration, max_bytes=args.max_bytes,
                               max_chunks=args.max_chunks, max_records=args.max_records,
                               idle_timeout_s=args.idle_timeout)
        elif args.command == "restore-raw":
            result = restore_raw(args.directory, args.output)
        elif args.command == "report":
            result = report(args.directory)
        elif args.command == "visualize":
            pass
        else:
            result = finish(args.directory) if args.command == "finish" else inspect(args.directory)
        print(json.dumps(result, indent=2, allow_nan=False))
        incomplete = result["status"] in {"NO_DATA", "ANALYSIS_INCOMPLETE", "ANALYSIS_ERROR"}
        transport_problem = result.get("transport_health", {}).get("status") in {"FAULT", "INTERRUPTED"}
        blocked = result["status"] == "BLOCKED"
        return 2 if incomplete or transport_problem or blocked else 0
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, OverflowError) as exc:
        print(json.dumps({"status": "ERROR", "error_type": type(exc).__name__, "reason": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

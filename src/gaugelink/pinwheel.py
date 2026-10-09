"""Process an existing GaugeLink SDK capture through the installed NET pinwheel.

No port access, new acquisition, private-data transmission, calibration kernel,
scientific ledger or automatic hardware-improvement claim lives in this module.
Earlier SDK and core acquisition paths remain intact. This consumer is optional.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

from . import link_sdk

SCHEMA = "gaugelink.pinwheel-analysis.v1"
FILES = ("profile.json", "receipt.json", "capture.json")


def _net():
    try:
        from ciw import link_contract as c, link_study, link_study_io, link_measurements
        from ciw import link_measurement_io, link_pinwheel, link_gateway
        from ciw.link_store import Journal, safe_path
        from ciw.hardware_workflow import read_bytes
    except ImportError as exc:
        raise RuntimeError("Install the separately reviewed NET measurement/pinwheel package; no automatic install") from exc
    return c, link_study, link_study_io, link_measurements, link_measurement_io, link_pinwheel, link_gateway, Journal, safe_path, read_bytes


def analysis_example(*, instance_id, expected_mean, target_uncertainty):
    c, *_ = _net()
    c.text(instance_id); c.finite(expected_mean)
    if c.finite(target_uncertainty) <= 0:
        raise ValueError("Require a positive uncertainty objective")
    return {"schema": SCHEMA, "instance_id": instance_id,
        "calibration": {"gain": 1., "offset": 0., "input_range": [-1e6, 1e6],
                        "declaration": None, "joint_covariance": None},
        "model": {"reference_kind": "declared_exact", "expected_mean": expected_mean, "residual_limit": 0.},
        "target_uncertainty": target_uncertainty, "candidates": None}


def _source(raws):
    c, study, _, _, _, _, gateway, *_ = _net()
    profile = c.loads(raws["profile.json"], 65536)
    link_sdk.validate_profile(profile)
    receipt = c.loads(raws["receipt.json"], 65536)
    captured = c.loads(raws["capture.json"], study.MAX_BYTES)
    c.keys(receipt, {"schema", "status", "boot_id", "manifest_ref", "journal_id", "chunks", "bytes", "origin", "transport",
        "device_node", "clock", "completeness", "bytes_transmitted", "limits", "terminal_settings_restore", "profile_id", "capture_available"}
        | ({"acquisition"} if "acquisition" in receipt else set()))
    if receipt["status"] not in {"DURATION_BOUND_REACHED", "DISCONNECTED_OR_READ_ERROR", "DISCONNECTED_OR_EOF", "SIZE_BOUND_REACHED", "RECORD_BOUND_REACHED", "IDLE_TIMEOUT", "CANCELLED"}:
        raise ValueError("Unsupported retained serial termination status")
    if receipt["terminal_settings_restore"] not in {"RESTORED", "FAILED_OR_DISCONNECTED"}:
        raise ValueError("Unsupported terminal-restoration declaration")
    c.keys(receipt["device_node"], {"device", "inode", "rdev"})
    for value in receipt["device_node"].values(): c.integer(value)
    decoded = gateway.validate_capture(captured)
    if (receipt["schema"] != "ciw.link-serial-receipt.v1" or receipt["profile_id"] != profile["profile_id"]
            or receipt["capture_available"] is not True or receipt["boot_id"] != captured["boot_id"]
            or receipt["manifest_ref"] != c.content_identity(profile["manifest"])
            or receipt["journal_id"] != captured["gateway_id"]
            or not study._equal(captured["manifest"], profile["manifest"])
            or receipt["transport"] != "linux_tty_8n1_rx_only"
            or receipt["clock"] != "host_monotonic_chunk_receipt_not_sensor_sample"
            or receipt["completeness"] != "not_established" or receipt["bytes_transmitted"] != 0
            or not study._equal(receipt["limits"], c.LIMITS)):
        raise ValueError("SDK receipt/profile/capture binding is inconsistent")
    c.integer(receipt["bytes_transmitted"])
    observations = decoded["observations"]
    link_sdk.validate_acquisition_receipt(receipt,b''.join(c.unpack(row['raw'],65536) for row in observations))
    if (c.integer(receipt["chunks"]) != len(observations)
            or c.integer(receipt["bytes"]) != sum(len(c.unpack(row["raw"], 65536)) for row in observations)):
        raise ValueError("Capture byte/chunk count differs from its receipt")
    for row in observations:
        if (row["origin"] != receipt["origin"] or not study._equal(row["context"], profile["context"])
                or row["procedure_ref"] != profile["procedure"]["sha256"]):
            raise ValueError("Capture origin/context/procedure differs from original SDK profile")
    return profile, receipt, captured


def _request(spec, capture):
    c, study, *_ = _net()
    c.bounded(spec, study.MAX_BYTES)
    c.keys(spec, {"schema", "instance_id", "calibration", "model", "target_uncertainty", "candidates"})
    if spec["schema"] != SCHEMA:
        raise ValueError("Unsupported GaugeLink pinwheel analysis instructions")
    c.text(spec["instance_id"])
    if c.finite(spec["target_uncertainty"]) <= 0:
        raise ValueError("Require positive uncertainty objective")
    request = {"schema": study.SCHEMA, "capture": deepcopy(capture), "channel_id": "CH0",
               "calibration": deepcopy(spec["calibration"]), "model": deepcopy(spec["model"])}
    study.validate_request(request)
    return request


def process(directory, spec_raw, output):
    c, study, io, measurements, exchange, wheel, gateway, Journal, safe_path, read_bytes = _net()
    source = safe_path(directory)
    raws = {name: read_bytes(source/name, limit=study.MAX_BYTES) for name in FILES}
    profile, receipt, capture = _source(raws)
    # A read-only SQLite WAL connection may still create SHM/WAL sidecars.
    # Inspect a byte-stable, checkpointed temporary snapshot so the original
    # capture directory remains untouched. Active/pending WAL input refuses.
    database = source/"outbox.sqlite"
    wal = source/"outbox.sqlite-wal"
    def checkpointed():
        if wal.is_symlink() or (wal.exists() and wal.stat().st_size):
            raise ValueError("Finish/checkpoint the original acquisition before offline processing")
    checkpointed()
    database_bytes = read_bytes(database, limit=64*1024*1024)
    checkpointed()
    with tempfile.TemporaryDirectory(prefix="gaugelink-read-snapshot-") as temporary:
        copy = Path(temporary)/"outbox.sqlite"
        copy.write_bytes(database_bytes)
        with Journal(copy, read_only=True) as journal:
            expected = gateway.capture(journal, expected_manifest=profile["manifest"], boot_id=receipt["boot_id"])
    checkpointed()
    if read_bytes(database, limit=64*1024*1024) != database_bytes:
        raise ValueError("Original edge journal changed while its offline snapshot was inspected")
    if not study._equal(capture, expected):
        raise ValueError("Supplied capture differs from the original read-only edge journal")
    spec = c.loads(spec_raw, study.MAX_BYTES)
    request = _request(spec, capture)
    root = safe_path(output); root.mkdir(parents=True, exist_ok=False)
    (root/"source").mkdir()
    for name, raw in raws.items(): exchange._write(root/"source"/name, raw)
    exchange._write(root/"analysis.json", spec_raw)
    result = io.run(request, root/"study")
    if result["status"] != "completed":
        return {"status": "INCOMPLETE_RETAINED", "study": str(root/"study"), "physical_qualification": "NOT_ESTABLISHED"}
    bundle = measurements.build(root/"study")
    exchange.save(bundle, root/"measurements.json")
    plan = wheel.plan_for(bundle, instance_id=spec["instance_id"], max_standard_uncertainty=spec["target_uncertainty"], candidates=spec["candidates"])
    wheel.run(bundle, plan, root/"feedback")
    wheel.report(root/"feedback", root/"dashplate.html")
    manifest = {"schema": "gaugelink.pinwheel-run.v1", "application_ref": c.bytes_ref(Path(__file__).read_bytes()),
        "analysis_ref": c.bytes_ref(spec_raw), "source_refs": {name: c.bytes_ref(raw) for name, raw in raws.items()},
        "profile_id": profile["profile_id"], "bundle_id": bundle["bundle_id"], "plan_ref": c.content_identity(plan),
        "physical_qualification": "NOT_ESTABLISHED", "sharing": "NOT_PERFORMED", "journal_check": "LOCAL_BYTES_MATCHED_NOT_AUTHENTICATED"}
    exchange._write(root/"manifest.json", c.bounded(manifest))
    return inspect(root)


def inspect(directory):
    c, study, io, measurements, exchange, wheel, _, _, safe_path, read_bytes = _net()
    root = safe_path(directory)
    manifest = c.loads(read_bytes(root/"manifest.json", limit=65536),65536)
    c.keys(manifest, {"schema", "application_ref", "analysis_ref", "source_refs", "profile_id", "bundle_id", "plan_ref",
                      "physical_qualification", "sharing", "journal_check"})
    c.content_ref(manifest["application_ref"])
    if (manifest["schema"] != "gaugelink.pinwheel-run.v1" or manifest["physical_qualification"] != "NOT_ESTABLISHED"
            or manifest["sharing"] != "NOT_PERFORMED" or manifest["journal_check"] != "LOCAL_BYTES_MATCHED_NOT_AUTHENTICATED"):
        raise ValueError("Retained run cannot promote physical, sharing or authentication status")
    raws = {name: read_bytes(root/"source"/name, limit=study.MAX_BYTES) for name in FILES}
    profile, _, capture = _source(raws)
    raw = read_bytes(root/"analysis.json", limit=study.MAX_BYTES); spec = c.loads(raw,study.MAX_BYTES)
    request = _request(spec,capture)
    bundle = exchange.load(root/"measurements.json")
    actual, _, session, _ = io.read(root/"study")
    if (not study._equal(actual,request) or not study._equal(measurements.build(root/"study"),bundle)
            or manifest["profile_id"] != profile["profile_id"] or manifest["analysis_ref"] != c.bytes_ref(raw)
            or manifest["source_refs"] != {name:c.bytes_ref(value) for name,value in raws.items()}
            or manifest["bundle_id"] != bundle["bundle_id"]):
        raise ValueError("Private processing manifest differs from retained source or exact study")
    declared = wheel.plan_for(bundle, instance_id=spec["instance_id"], max_standard_uncertainty=spec["target_uncertainty"], candidates=spec["candidates"])
    reviewed_bundle, plan, _, _ = wheel.read(root/"feedback")
    if (not study._equal(bundle,reviewed_bundle) or not study._equal(declared,plan)
            or manifest["plan_ref"] != c.content_identity(plan)):
        raise ValueError("Feedback belongs to different measurements or instructions")
    return {"status": "RETAINED_LOCAL_REVIEW", "profile_id": profile["profile_id"], "bundle_id": bundle["bundle_id"],
            "feedback": wheel.inspect(root/"feedback"), "physical_qualification": "NOT_ESTABLISHED",
            "application_ref": manifest["application_ref"], "authentication": "NOT_ESTABLISHED", "sharing": "NOT_PERFORMED"}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    p=commands.add_parser("example")
    p.add_argument("--instance-id",required=True);p.add_argument("--expected-mean",required=True,type=float)
    p.add_argument("--target-uncertainty",required=True,type=float);p.add_argument("--output",required=True)
    p=commands.add_parser("process");p.add_argument("capture_directory");p.add_argument("analysis");p.add_argument("--output-dir",required=True)
    p=commands.add_parser("inspect");p.add_argument("directory")
    args=parser.parse_args(argv)
    try:
        c,study,_,_,exchange,*rest=_net();read_bytes=rest[-1]
        if args.command=="example":
            value=analysis_example(instance_id=args.instance_id,expected_mean=args.expected_mean,target_uncertainty=args.target_uncertainty)
            exchange._write(Path(args.output),c.bounded(value))
        elif args.command=="process":value=process(args.capture_directory,read_bytes(Path(args.analysis),limit=study.MAX_BYTES),args.output_dir)
        else:value=inspect(args.directory)
        print(json.dumps(value,indent=2,allow_nan=False));return 2 if value.get("status")=="INCOMPLETE_RETAINED" else 0
    except (ValueError,TypeError,KeyError,OSError,RuntimeError,OverflowError) as exc:
        print(json.dumps({"status":"REFUSED","reason":str(exc),"physical_qualification":"NOT_ESTABLISHED"}),file=sys.stderr);return 2


if __name__=="__main__":raise SystemExit(main())

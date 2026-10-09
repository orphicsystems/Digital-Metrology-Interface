"""Local core CLI, with explicit station dispatch for optional NET serial acquisition."""
from __future__ import annotations

import argparse
from importlib.resources import files
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from .contracts import MAX_BYTES, Refusal, canonical
from .journal import Journal


def read_bounded(path: str | Path) -> bytes:
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise Refusal("Input file must contain 1..1048576 bytes")
    return raw


def write_new(path: str | Path, raw: bytes) -> None:
    """Publish a complete file without overwriting an existing destination."""
    path = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".gaugelink-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        # Atomic no-clobber publication on a local filesystem.
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def emit(value: dict) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False))


def summary(manifest: dict, created: bool) -> dict:
    return {"capture_id": manifest["capture_id"], "created": created,
            "measurements": len(manifest["measurements"]), "connection": manifest["connection"],
            "data": manifest["data"], "qualification": manifest["qualification"]}


def main(argv: list[str] | None = None) -> int:
    selected = list(sys.argv[1:] if argv is None else argv)
    if selected and selected[0] == "station":
        from .station import main as station_main
        return station_main(selected[1:])
    if selected and selected[0] == "calibration":
        from .calibration import main as calibration_main
        return calibration_main(selected[1:])
    parser = argparse.ArgumentParser(prog="gaugelink", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("station", help="Optional NET-backed force-gauge acquisition and Dashplate")
    commands.add_parser("calibration", help="Offline measured-reference affine fit; does not run NCP correction")
    from .readiness import MARKETS, PROFILES, USES
    readiness = commands.add_parser("readiness", help="Offline product/market review; never authorizes release")
    readiness.add_argument("--market", choices=MARKETS, default="all")
    readiness.add_argument("--profile", choices=PROFILES, default="metrology")
    readiness.add_argument("--use", choices=USES, default="observation")
    readiness.add_argument("--output", help="Write the report to a new file; refuse overwrite")
    demo = commands.add_parser("demo", help="Capture packaged, explicitly simulated readings")
    demo.add_argument("--journal", required=True)
    capture = commands.add_parser("capture", help="Passively import a recording file")
    capture.add_argument("input")
    capture.add_argument("--context", required=True)
    capture.add_argument("--adapter", choices=["jsonl", "serial-replay"], default="jsonl")
    capture.add_argument("--journal", required=True)
    commands.add_parser("adapters", help="List concrete passive adapter contracts")
    for name in ("list", "verify"):
        item = commands.add_parser(name)
        item.add_argument("--journal", required=True)
    for name in ("show", "replay", "export"):
        item = commands.add_parser(name)
        item.add_argument("capture_id")
        item.add_argument("--journal", required=True)
        if name == "export":
            item.add_argument("--output", required=True)
            item.add_argument("--net-dataset", help="Use optional installed NET for the selected native export format")
            item.add_argument("--format", choices=("data-source", "artifact"), default="data-source",
                              help="Native NET format with --net-dataset; legacy data-source is the default")
    args = parser.parse_args(argv)
    try:
        if args.command == "export" and args.format == "artifact" and not args.net_dataset:
            raise Refusal("--format artifact requires an explicit --net-dataset")
        if args.command == "readiness":
            from .readiness import report
            value = report(market=args.market, profile=args.profile, use=args.use)
            if args.output:
                write_new(args.output, canonical(value) + b"\n")
            emit(value)
            # No combination of selections can become a green release gate.
            return 2
        if args.command == "adapters":
            from .adapters import ADAPTERS
            emit({"adapters": [{"id": adapter.adapter_id, "media_type": adapter.media_type,
                                "live_device_access": False} for adapter in ADAPTERS.values()]})
            return 0
        with Journal(args.journal, create=args.command in {"demo", "capture"}) as journal:
            if args.command == "demo":
                fixtures = files("gaugelink").joinpath("fixtures")
                result, created = journal.capture(fixtures.joinpath("readings.jsonl").read_bytes(),
                                                  fixtures.joinpath("context.json").read_bytes(), "gaugelink.jsonl.v1")
                emit(summary(result, created))
            elif args.command == "capture":
                adapter_id = "gaugelink.jsonl.v1" if args.adapter == "jsonl" else "gaugelink.serial-replay.v1"
                result, created = journal.capture(read_bounded(args.input), read_bounded(args.context), adapter_id)
                emit(summary(result, created))
            elif args.command == "list":
                emit({"captures": [summary(journal.load(key)["manifest"], False) for key in journal.ids()]})
            elif args.command == "verify":
                emit({"verified": [journal.replay(key) for key in journal.ids()]})
            elif args.command == "replay":
                emit(journal.replay(args.capture_id))
            elif args.command == "show":
                emit(journal.load(args.capture_id)["manifest"])
            elif args.command == "export":
                value = journal.load(args.capture_id)
                if args.net_dataset:
                    from .net_bridge import export_artifact, export_net
                    exporter = export_artifact if args.format == "artifact" else export_net
                    value = exporter(value, dataset_id=args.net_dataset)
                write_new(args.output, canonical(value) + b"\n")
                emit({"output": str(args.output), "schema": value["schema"], "qualification": "not_performed"})
        return 0
    except (Refusal, OSError, sqlite3.Error) as exc:
        print(f"gaugelink: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

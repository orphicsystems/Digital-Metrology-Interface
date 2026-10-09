"""An atomic local edge spool, separate from NET's retained investigation store."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from .adapters import adapter_for
from .contracts import MAX_BYTES, Refusal, assess, canonical, context, decode, digest, timestamp


SCHEMA = "gaugelink.capture.v1"


def derive(raw: bytes, context_raw: bytes, adapter_id: str, recorded_at: str) -> dict:
    if type(raw) is not bytes or type(context_raw) is not bytes:
        raise Refusal("Captures and contexts require exact bytes")
    timestamp(recorded_at)
    ctx = context(decode(context_raw))
    adapter = adapter_for(adapter_id)
    rows = adapter.parse(raw)
    basis = {"schema": SCHEMA, "adapter_id": adapter_id,
             "source_sha256": digest(raw), "context_sha256": digest(context_raw)}
    capture_id = digest(canonical(basis))
    records = []
    for index, row in enumerate(rows, start=1):
        decision, qualification = assess(row, ctx)
        measurement = {
            "schema": "gaugelink.measurement.v1", "capture_id": capture_id,
            "sequence": index, "reading": row, "device_id": ctx["device"]["id"],
            "source_id": ctx["source"]["id"], "clock_id": ctx["source"]["clock_id"],
            "semantics": ctx["source"]["semantics"],
            "inspection": decision, "qualification": qualification,
        }
        measurement["measurement_id"] = digest(canonical(measurement))
        records.append(measurement)
    manifest = {**basis, "capture_id": capture_id, "recorded_at": recorded_at,
                "source_byte_count": len(raw), "context_byte_count": len(context_raw),
                "media_type": adapter.media_type, "context": ctx, "measurements": records,
                "connection": "not_connected", "data": "available",
                "qualification": "unqualified", "software_version": "0.1.0"}
    manifest["manifest_sha256"] = digest(canonical(manifest))
    if len(canonical(manifest)) > MAX_BYTES:
        raise Refusal("Derived capture manifest exceeds 1 MiB; split the acquisition explicitly")
    return manifest


class Journal:
    def __init__(self, path: str | Path, *, create: bool = True):
        self.path = Path(path)
        if not create and not self.path.is_file():
            raise Refusal("Journal does not exist; capture or demo creates one")
        self.db = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        try:
            # Refuse unrelated databases before changing them.
            tables = {row[0] for row in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tables and tables != {"journal_meta", "captures"}:
                raise Refusal("Database is not a GaugeLink edge spool")
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("CREATE TABLE IF NOT EXISTS journal_meta (version INTEGER NOT NULL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS captures (capture_id TEXT PRIMARY KEY, source_id TEXT UNIQUE NOT NULL, raw BLOB NOT NULL, context_raw BLOB NOT NULL, manifest BLOB NOT NULL)")
            versions = self.db.execute("SELECT version FROM journal_meta").fetchall()
            if not versions:
                self.db.execute("INSERT INTO journal_meta VALUES (1)")
            elif versions != [(1,)]:
                raise Refusal("Unsupported journal schema version")
            self.db.execute("COMMIT")
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def capture(self, raw: bytes, context_raw: bytes, adapter_id: str,
                *, recorded_at: str | None = None) -> tuple[dict, bool]:
        manifest = derive(raw, context_raw, adapter_id,
                          recorded_at or datetime.now(timezone.utc).isoformat())
        source_id = manifest["context"]["source"]["id"]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            prior = self.db.execute("SELECT capture_id FROM captures WHERE source_id = ?", (source_id,)).fetchone()
            if prior:
                if prior[0] != manifest["capture_id"]:
                    raise Refusal("Source id already names a different capture or context; use a new explicit source id")
                original = self.load(prior[0])["manifest"]
                self.db.execute("COMMIT")
                return original, False
            self.db.execute("INSERT INTO captures VALUES (?, ?, ?, ?, ?)",
                            (manifest["capture_id"], source_id, raw, context_raw, canonical(manifest)))
            self.db.execute("COMMIT")
            return manifest, True
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def ids(self) -> list[str]:
        return [row[0] for row in self.db.execute("SELECT capture_id FROM captures ORDER BY capture_id")]

    def load(self, capture_id: str) -> dict:
        row = self.db.execute("SELECT source_id, raw, context_raw, manifest FROM captures WHERE capture_id = ?", (capture_id,)).fetchone()
        if row is None:
            raise Refusal("Capture not found")
        source_id, raw, context_raw, saved_raw = row
        saved = decode(saved_raw)
        if type(saved) is not dict or not {"adapter_id", "recorded_at"} <= set(saved):
            raise Refusal("Retained manifest is malformed")
        expected = derive(raw, context_raw, saved["adapter_id"], saved["recorded_at"])
        if (canonical(saved) != canonical(expected) or expected["capture_id"] != capture_id
                or expected["context"]["source"]["id"] != source_id):
            raise Refusal("Capture integrity or derivation mismatch")
        return {"schema": "gaugelink.evidence.v1", "manifest": saved,
                "raw_bytes_b64": base64.b64encode(raw).decode("ascii"),
                "context_bytes_b64": base64.b64encode(context_raw).decode("ascii")}

    def replay(self, capture_id: str) -> dict:
        # Validation re-derives every record from the retained original bytes.
        # This is decoding replay, never a new physical acquisition or NET execution.
        evidence = self.load(capture_id)
        return {"capture_id": capture_id, "replay": "verified",
                "measurement_ids": [r["measurement_id"] for r in evidence["manifest"]["measurements"]],
                "physical_acquisition": "not_performed", "qualification": "unqualified"}


def validate_evidence(value: dict) -> dict:
    from .contracts import keys
    keys(value, {"schema", "manifest", "raw_bytes_b64", "context_bytes_b64"})
    if value["schema"] != "gaugelink.evidence.v1":
        raise Refusal("Unsupported evidence schema")
    try:
        raws = []
        for field in ("raw_bytes_b64", "context_bytes_b64"):
            data = value[field]
            if type(data) is not str or len(data) > 4 * ((1048576 + 2) // 3):
                raise Refusal("Invalid retained byte encoding")
            raw = base64.b64decode(data, validate=True)
            if base64.b64encode(raw).decode("ascii") != data:
                raise Refusal("Noncanonical base64")
            raws.append(raw)
        manifest = value["manifest"]
        expected = derive(*raws, manifest["adapter_id"], manifest["recorded_at"])
        if canonical(expected) != canonical(manifest):
            raise Refusal("Exported evidence derivation mismatch")
    except (ValueError, TypeError, KeyError) as exc:
        raise Refusal(f"Invalid exported evidence: {exc}") from exc
    return value

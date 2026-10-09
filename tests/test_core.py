from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from importlib.resources import files
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from gaugelink.adapters import JsonLinesAdapter, SerialReplayAdapter
from gaugelink.cli import main, write_new
from gaugelink.contracts import Refusal, assess, canonical, context, decode, digest, number, reading
from gaugelink.journal import Journal, derive, validate_evidence

FIXTURE = files("gaugelink").joinpath("fixtures")
RAW = FIXTURE.joinpath("readings.jsonl").read_bytes()
CTX = FIXTURE.joinpath("context.json").read_bytes()
STAMP = "2026-10-05T12:30:00Z"
ADAPTER = "gaugelink.jsonl.v1"


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.ctx = decode(CTX)
        self.row = decode(RAW.splitlines()[0])

    def test_decimal_strings_preserve_reported_precision(self):
        for value in ("0", "-0.000", "10.0100", "1e-20", "1E+20"):
            item = {**self.row, "value": value}
            self.assertEqual(reading(item)["value"], value)

    def test_invalid_numbers_refused(self):
        for value in (True, 1, 1.25, "nan", "Infinity", "1e999999999999999999999999999999", "1e101", "1e-101", "+1", "01", ""):
            with self.subTest(value=value), self.assertRaises(Refusal):
                number(value)

    def test_json_duplicate_keys_nonfinite_and_malformed_refused(self):
        for value in (b'{"a":1,"a":2}', b'NaN', b'"\xff"', b'', b'{'):
            with self.subTest(value=value), self.assertRaises(Refusal):
                decode(value)

    def test_strict_fields_and_schema(self):
        for obj in ({**self.ctx, "extra": True}, {**self.ctx, "schema": "wrong"}, []):
            with self.assertRaises(Refusal):
                context(obj)
        with self.assertRaises(Refusal):
            reading({**self.row, "qualified": True})

    def test_clock_requires_offset(self):
        for stamp in ("2026-10-05T12:00:00", "bad", None):
            with self.assertRaises(Refusal):
                reading({**self.row, "observed_at": stamp})

    def test_no_implicit_unit_conversions(self):
        for quantity, unit in (("length", "kg"), ("mass", "mm"), ("length", "millimeters"), ("mystery", "mm")):
            with self.assertRaises(Refusal):
                reading({**self.row, "quantity": quantity, "unit": unit})
        self.ctx["inspection"]["unit"] = "m"
        comparison, qualification = assess(self.row, self.ctx)
        self.assertEqual(comparison["status"], "not_evaluated")
        self.assertIn("inspection_unit_mismatch", qualification["blockers"])

    def test_instrument_family_units(self):
        for quantity, unit in (("length", "in"), ("mass", "kg"), ("torque", "N.m"), ("force", "N"), ("temperature", "degC")):
            reading({**self.row, "quantity": quantity, "unit": unit})

    def test_calibration_unknown_remains_unknown(self):
        _, qualification = assess(self.row, self.ctx)
        self.assertEqual(qualification["calibration_state"], "unknown")
        self.assertIn("calibration_unknown", qualification["blockers"])
        self.assertIn("uncertainty_unknown", qualification["blockers"])
        self.assertEqual(qualification["status"], "unqualified")

    def test_expiry_and_future_calibration(self):
        self.ctx["calibration"] = {"status": "declared", "certificate_id": "unverified-certificate-1",
                                    "valid_from": "2026-01-01T00:00:00Z", "valid_until": "2026-10-05T12:00:00Z"}
        context(self.ctx)
        _, qualification = assess(self.row, self.ctx)
        self.assertEqual(qualification["calibration_state"], "expired")
        self.assertIn("calibration_expired", qualification["blockers"])
        self.assertIn("calibration_evidence_unverified", qualification["blockers"])
        self.ctx["calibration"]["valid_from"] = "2026-10-06T00:00:00Z"
        self.ctx["calibration"]["valid_until"] = "2027-01-01T00:00:00Z"
        self.assertEqual(assess(self.row, self.ctx)[1]["calibration_state"], "not_yet_valid")

    def test_valid_interval_is_never_physical_qualification(self):
        self.ctx["calibration"] = {"status": "declared", "certificate_id": "unverified-certificate-1",
                                    "valid_from": "2026-01-01T00:00:00Z", "valid_until": "2027-01-01T00:00:00Z"}
        self.row["uncertainty"] = {"expanded": "0.01", "unit": "mm", "coverage_factor": "2", "basis": "declared only"}
        context(self.ctx); reading(self.row)
        decision, qualification = assess(self.row, self.ctx)
        self.assertEqual(decision["status"], "within_limits")
        self.assertEqual(decision["acceptance"], "not_authorized")
        self.assertEqual(qualification["calibration_state"], "within_declared_interval")
        self.assertEqual(qualification["status"], "unqualified")

    def test_invalid_calibration_context(self):
        for status in ("valid", "qualified", None):
            self.ctx["calibration"]["status"] = status
            with self.assertRaises(Refusal):
                context(self.ctx)
        self.ctx = decode(CTX)
        self.ctx["calibration"]["certificate_id"] = "x"
        with self.assertRaises(Refusal):
            context(self.ctx)

    def test_invalid_uncertainty(self):
        baseline = {"expanded": "0.01", "unit": "mm", "coverage_factor": "2", "basis": "declaration"}
        for changes in ({"expanded": "-1"}, {"coverage_factor": "0"}, {"unit": "m"}, {"basis": ""}):
            self.row["uncertainty"] = {**baseline, **changes}
            with self.assertRaises(Refusal):
                reading(self.row)

    def test_nominal_decision_separate_from_qualification(self):
        manifest = derive(RAW, CTX, ADAPTER, STAMP)
        self.assertEqual([r["inspection"]["status"] for r in manifest["measurements"]],
                         ["within_limits", "outside_limits", "within_limits"])
        for row in manifest["measurements"]:
            self.assertEqual(row["qualification"]["status"], "unqualified")
            self.assertEqual(row["inspection"]["acceptance"], "not_authorized")
        self.assertIn("stability_unknown", manifest["measurements"][2]["qualification"]["blockers"])

    def test_boundary_inclusive_and_unknown_context(self):
        self.row["value"] = "9.95"
        self.assertEqual(assess(self.row, self.ctx)[0]["status"], "within_limits")
        self.ctx["part"]["lot"] = None
        self.ctx["procedure"]["revision"] = None
        self.row["stable"] = False
        blockers = assess(self.row, self.ctx)[1]["blockers"]
        self.assertTrue({"part_context_incomplete", "procedure_context_incomplete", "reading_unstable"} <= set(blockers))

    def test_serial_replay_is_documented_format_and_unknown_uncertainty(self):
        rows = SerialReplayAdapter().parse(FIXTURE.joinpath("serial-recording.csv").read_bytes())
        self.assertEqual(rows, JsonLinesAdapter().parse(RAW))
        for payload in (b"vendor,stuff\n1,2\n", b"", b"\xff", FIXTURE.joinpath("serial-recording.csv").read_bytes().replace(b"unknown", b"yes")):
            with self.assertRaises(Refusal):
                SerialReplayAdapter().parse(payload)

    def test_duplicate_records_and_blank_lines_refused(self):
        for raw in (RAW + RAW.splitlines()[0] + b"\n", RAW + b"\n", b"\n", RAW * 400):
            with self.assertRaises(Refusal):
                JsonLinesAdapter().parse(raw)

    def test_identities_bind_bytes_context_and_adapter(self):
        a = derive(RAW, CTX, ADAPTER, STAMP)
        b = derive(RAW, CTX + b"\n", ADAPTER, STAMP)
        c = derive(RAW, CTX, ADAPTER, "2026-10-05T12:31:00Z")
        self.assertNotEqual(a["capture_id"], b["capture_id"])
        self.assertEqual(a["capture_id"], c["capture_id"])
        self.assertEqual(a["measurements"], c["measurements"])
        self.assertNotEqual(a["manifest_sha256"], c["manifest_sha256"])
        self.assertNotEqual(a["measurements"][0]["measurement_id"], b["measurements"][0]["measurement_id"])


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "spool.sqlite3"
        with Journal(self.path) as journal:
            self.manifest, _ = journal.capture(RAW, CTX, ADAPTER, recorded_at=STAMP)
        self.capture_id = self.manifest["capture_id"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_retains_exact_bytes_and_replays_after_reopen(self):
        with Journal(self.path) as journal:
            evidence = journal.load(self.capture_id)
            self.assertEqual(base64.b64decode(evidence["raw_bytes_b64"]), RAW)
            self.assertEqual(base64.b64decode(evidence["context_bytes_b64"]), CTX)
            self.assertEqual(journal.replay(self.capture_id)["replay"], "verified")
            self.assertEqual(len(journal.replay(self.capture_id)["measurement_ids"]), 3)
            self.assertEqual(validate_evidence(evidence), evidence)

    def test_identical_capture_idempotent_and_keeps_original_retention_time(self):
        with Journal(self.path) as journal:
            manifest, created = journal.capture(RAW, CTX, ADAPTER, recorded_at="2026-11-01T00:00:00Z")
            self.assertFalse(created)
            self.assertEqual(manifest, self.manifest)
            self.assertEqual(journal.ids(), [self.capture_id])

    def test_same_source_id_different_content_refused(self):
        with Journal(self.path) as journal:
            for raw, ctx in ((RAW.replace(b"10.01", b"10.02"), CTX), (RAW, CTX + b"\n")):
                with self.assertRaises(Refusal):
                    journal.capture(raw, ctx, ADAPTER)
            self.assertEqual(journal.ids(), [self.capture_id])

    def test_atomic_batch_failure_and_recovery(self):
        ctx = decode(CTX); ctx["source"]["id"] = "next-capture"
        with Journal(self.path) as journal:
            with self.assertRaises(Refusal):
                journal.capture(RAW + b'{"partial":true}\n', canonical(ctx), ADAPTER)
            self.assertEqual(journal.ids(), [self.capture_id])
            # A failed SQL insertion must leave no half-written capture.
            journal.db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON captures BEGIN SELECT RAISE(ABORT, 'test failure'); END")
            with self.assertRaises(sqlite3.Error):
                journal.capture(RAW, canonical(ctx), ADAPTER)
            self.assertFalse(journal.db.in_transaction)
            self.assertEqual(journal.ids(), [self.capture_id])
            journal.db.execute("DROP TRIGGER fail_insert")
            journal.capture(RAW, canonical(ctx), ADAPTER)
            self.assertEqual(len(journal.ids()), 2)

    def test_concurrent_capture_is_idempotent(self):
        def acquire(_):
            with Journal(self.path) as journal:
                return journal.capture(RAW, CTX, ADAPTER)[1]
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(acquire, range(8))), [False] * 8)

    def test_tampering_raw_context_and_manifest_refused(self):
        for column in ("raw", "context_raw", "manifest"):
            with self.subTest(column=column):
                with Journal(self.path) as journal:
                    original = journal.db.execute(f"SELECT {column} FROM captures").fetchone()[0]
                    if column == "raw":
                        changed = original.replace(b"10.01", b"10.02")
                    elif column == "context_raw":
                        changed = original.replace(b"DEMO-SPACER", b"OTHER-PART")
                    else:
                        obj = decode(original)
                        obj["measurements"][0]["reading"]["value"] = "99"
                        # Even resealing the manifest cannot hide derivation mismatch.
                        obj.pop("manifest_sha256")
                        obj["manifest_sha256"] = digest(canonical(obj))
                        changed = canonical(obj)
                    journal.db.execute(f"UPDATE captures SET {column} = ?", (changed,))
                    with self.assertRaises(Refusal):
                        journal.load(self.capture_id)
                    journal.db.execute(f"UPDATE captures SET {column} = ?", (original,))

    def test_source_index_tampering_refused(self):
        with Journal(self.path) as journal:
            journal.db.execute("UPDATE captures SET source_id='altered'")
            with self.assertRaises(Refusal):
                journal.load(self.capture_id)

    def test_export_tampering_refused(self):
        with Journal(self.path) as journal:
            evidence = journal.load(self.capture_id)
        for change in ("raw", "record", "extra", "base64"):
            value = deepcopy(evidence)
            if change == "raw": value["raw_bytes_b64"] = base64.b64encode(RAW.replace(b"10.01", b"10.02")).decode()
            elif change == "record": value["manifest"]["measurements"][0]["qualification"]["status"] = "qualified"
            elif change == "extra": value["actuate"] = True
            else: value["raw_bytes_b64"] += "\n"
            with self.assertRaises(Refusal):
                validate_evidence(value)

    def test_unknown_journal_refused_without_change(self):
        path = Path(self.tmp.name) / "other.sqlite3"
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE user_data (value TEXT)"); conn.commit(); conn.close()
        with self.assertRaises(Refusal):
            Journal(path)
        conn = sqlite3.connect(path)
        self.assertEqual(conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), [("user_data",)])
        conn.close()

    def test_export_no_clobber_and_cleanup_on_failure(self):
        output = Path(self.tmp.name) / "evidence.json"
        write_new(output, b"first")
        with self.assertRaises(FileExistsError):
            write_new(output, b"second")
        self.assertEqual(output.read_bytes(), b"first")
        self.assertEqual(list(Path(self.tmp.name).glob(".gaugelink-*")), [])
        with patch("gaugelink.cli.os.link", side_effect=OSError("disk problem")):
            with self.assertRaises(OSError):
                write_new(output.parent / "not-written.json", b"data")
        self.assertFalse((output.parent / "not-written.json").exists())
        self.assertEqual(list(Path(self.tmp.name).glob(".gaugelink-*")), [])

    def test_cli_real_capture_verify_replay_export(self):
        with patch("sys.stdout"):
            self.assertEqual(main(["demo", "--journal", str(self.path)]), 0)
            self.assertEqual(main(["verify", "--journal", str(self.path)]), 0)
            self.assertEqual(main(["replay", self.capture_id, "--journal", str(self.path)]), 0)
            output = Path(self.tmp.name) / "evidence.json"
            self.assertEqual(main(["export", self.capture_id, "--journal", str(self.path), "--output", str(output)]), 0)
        validate_evidence(json.loads(output.read_text()))
        with patch("sys.stderr"):
            self.assertEqual(main(["export", self.capture_id, "--journal", str(self.path), "--output", str(output)]), 2)

    def test_read_command_does_not_create_missing_journal(self):
        path = Path(self.tmp.name) / "absent.sqlite3"
        with patch("sys.stderr"):
            self.assertEqual(main(["verify", "--journal", str(path)]), 2)
        self.assertFalse(path.exists())

    def test_retained_adapter_type_tampering_refused(self):
        with Journal(self.path) as journal:
            saved = decode(journal.db.execute("SELECT manifest FROM captures").fetchone()[0])
            saved["adapter_id"] = {}
            journal.db.execute("UPDATE captures SET manifest = ?", (canonical(saved),))
            with self.assertRaises(Refusal):
                journal.load(self.capture_id)

    def test_bad_capture_leaves_no_rows(self):
        path = Path(self.tmp.name) / "fresh.sqlite3"
        with Journal(path) as journal:
            with self.assertRaises(Refusal):
                journal.capture(b"malformed", CTX, ADAPTER)
            self.assertEqual(journal.ids(), [])


if __name__ == "__main__":
    unittest.main()

"""Optional integration with real installed NET, never a stubbed NET contract."""
from __future__ import annotations

import base64
from importlib.resources import files
from importlib.util import find_spec
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

from gaugelink.contracts import Refusal, canonical
from gaugelink.journal import Journal, validate_evidence
from gaugelink.net_bridge import export_net

NET_AVAILABLE = find_spec("ciw") is not None
PAIRED_NET_REQUIRED = os.environ.get("GAUGELINK_REQUIRE_PAIRED_NET") == "1"


def assert_byte_preserving_data_source(test, evidence):
    from ciw.control_contracts import validate_artifact
    from ciw.data_sources import descriptor, native_record

    source = export_net(evidence, dataset_id="gaugelink/test-001")
    native = native_record(source)
    test.assertEqual(source["schema"], "ciw.data-source.v1")
    test.assertEqual(source["data_family"], "artifact")
    test.assertEqual(native["schema"], "ciw.artifact.v1")
    payload = base64.b64decode("".join(native["metadata"]["payload_chunks"]), validate=True)
    validate_artifact(native, payload)
    test.assertEqual(payload, canonical(evidence))
    test.assertEqual(validate_evidence(json.loads(payload)), evidence)
    test.assertEqual(descriptor(source)["physical_validation"], "not_performed")
    test.assertEqual(descriptor(source)["state_admission"], "not_performed")
    test.assertEqual(native["metadata"]["physical_qualification"], "not_performed")


@unittest.skipUnless(NET_AVAILABLE, "Optional installed NET package unavailable")
class NetBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        fixture = files("gaugelink").joinpath("fixtures")
        with Journal(Path(self.tmp.name) / "spool.sqlite3") as journal:
            manifest, _ = journal.capture(fixture.joinpath("readings.jsonl").read_bytes(),
                                          fixture.joinpath("context.json").read_bytes(), "gaugelink.jsonl.v1")
            self.evidence = journal.load(manifest["capture_id"])

    def tearDown(self):
        self.tmp.cleanup()

    def test_real_net_build_validate_and_recover_exact_payload(self):
        if find_spec("ciw.data_sources") is None:
            with self.assertRaisesRegex(Refusal, "data_sources"):
                export_net(self.evidence, dataset_id="gaugelink/test-001")
            return
        assert_byte_preserving_data_source(self, self.evidence)

    @unittest.skipUnless(PAIRED_NET_REQUIRED, "Exact paired-NCP integration profile only")
    def test_paired_profile_requires_data_sources_and_exact_roundtrip(self):
        self.assertIsNotNone(find_spec("ciw.data_sources"),
                             "Paired GaugeLink/NCP profile requires ciw.data_sources")
        assert_byte_preserving_data_source(self, self.evidence)

    def test_native_artifact_roundtrip_preserves_exact_evidence(self):
        from ciw.control_contracts import validate_artifact
        from gaugelink.net_bridge import export_artifact
        native = export_artifact(self.evidence, dataset_id="gaugelink/artifact-001")
        self.assertEqual(native["schema"], "ciw.artifact.v1")
        payload = base64.b64decode("".join(native["metadata"]["payload_chunks"]), validate=True)
        validate_artifact(native, payload)
        self.assertEqual(payload, canonical(self.evidence))
        self.assertEqual(validate_evidence(json.loads(payload)), self.evidence)
        self.assertEqual(native["metadata"]["state_admission"], "not_performed")
        self.assertEqual(native["metadata"]["physical_qualification"], "not_performed")
        with self.assertRaises(ValueError):
            validate_artifact(native, payload + b" ")

    def test_native_artifact_refuses_modified_evidence(self):
        from gaugelink.net_bridge import export_artifact
        self.evidence["manifest"]["measurements"][0]["reading"]["value"] = "42"
        with self.assertRaises(Refusal):
            export_artifact(self.evidence, dataset_id="gaugelink/artifact-001")

    def test_cli_explicit_native_artifact_export_and_no_clobber(self):
        journal = Path(self.tmp.name) / "spool.sqlite3"
        before = journal.read_bytes()
        destination = Path(self.tmp.name) / "artifact.json"
        command = [sys.executable, "-I", "-m", "gaugelink", "export",
                   self.evidence["manifest"]["capture_id"], "--journal", str(journal),
                   "--net-dataset", "gaugelink/cli", "--format", "artifact", "--output", str(destination)]
        first = subprocess.run(command, capture_output=True, timeout=30)
        self.assertEqual(first.returncode, 0, first.stderr.decode())
        raw = destination.read_bytes()
        self.assertEqual(json.loads(raw)["schema"], "ciw.artifact.v1")
        second = subprocess.run(command, capture_output=True, timeout=30)
        self.assertEqual(second.returncode, 2)
        self.assertEqual(destination.read_bytes(), raw)
        self.assertEqual(journal.read_bytes(), before)

    def test_artifact_format_requires_explicit_net_dataset(self):
        from gaugelink.cli import main
        destination = Path(self.tmp.name) / "refused.json"
        self.assertEqual(main(["export", self.evidence["manifest"]["capture_id"],
                        "--journal", str(Path(self.tmp.name) / "spool.sqlite3"),
                        "--format", "artifact", "--output", str(destination)]), 2)
        self.assertFalse(destination.exists())

    def test_modified_gaugelink_payload_refused_before_net_export(self):
        self.evidence["manifest"]["measurements"][0]["reading"]["value"] = "42"
        with self.assertRaises(Refusal):
            export_net(self.evidence, dataset_id="gaugelink/test-001")


@unittest.skipIf(NET_AVAILABLE, "Checks clean core-only installation")
class NoNetTests(unittest.TestCase):
    def test_missing_net_is_explicit(self):
        fixture = files("gaugelink").joinpath("fixtures")
        with tempfile.TemporaryDirectory() as tmp:
            with Journal(Path(tmp) / "spool.sqlite3") as journal:
                manifest, _ = journal.capture(fixture.joinpath("readings.jsonl").read_bytes(),
                                              fixture.joinpath("context.json").read_bytes(), "gaugelink.jsonl.v1")
                with self.assertRaisesRegex(Refusal, "installed NET package"):
                    export_net(journal.load(manifest["capture_id"]), dataset_id="test")

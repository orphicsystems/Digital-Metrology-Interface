"""Optional integration with real installed NET, never a stubbed NET contract."""
from __future__ import annotations

import base64
from importlib.resources import files
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from gaugelink.contracts import Refusal, canonical
from gaugelink.journal import Journal, validate_evidence
from gaugelink.net_bridge import export_net

NET_AVAILABLE = find_spec("ciw") is not None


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
        from ciw.control_contracts import validate_artifact
        from ciw.data_sources import descriptor, native_record
        source = export_net(self.evidence, dataset_id="gaugelink/test-001")
        native = native_record(source)
        self.assertEqual(source["schema"], "ciw.data-source.v1")
        self.assertEqual(source["data_family"], "artifact")
        self.assertEqual(native["schema"], "ciw.artifact.v1")
        payload = base64.b64decode("".join(native["metadata"]["payload_chunks"]), validate=True)
        validate_artifact(native, payload)
        self.assertEqual(payload, canonical(self.evidence))
        self.assertEqual(validate_evidence(json.loads(payload)), self.evidence)
        self.assertEqual(descriptor(source)["physical_validation"], "not_performed")
        self.assertEqual(descriptor(source)["state_admission"], "not_performed")
        self.assertEqual(native["metadata"]["physical_qualification"], "not_performed")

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

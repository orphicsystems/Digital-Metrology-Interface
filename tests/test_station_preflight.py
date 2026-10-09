"""Non-contact station preflight checks."""
import json
import os
from pathlib import Path

import pytest

from gaugelink import station


class Contracts:
    @staticmethod
    def loads(raw, limit):
        assert len(raw) <= limit
        return json.loads(raw)


class Study:
    @staticmethod
    def runtime_identity():
        return {"commit": "paired-ncp"}


def configured(monkeypatch, *, runtime=None):
    monkeypatch.setattr(station, "_apis", lambda: (Contracts, Study))
    monkeypatch.setattr(station.link_sdk, "validate_profile", lambda profile: profile)
    monkeypatch.setattr(station, "_analysis", lambda raw: json.loads(raw))
    monkeypatch.setattr(station, "_acquisition", lambda value: value)
    profile = {
        "profile_id": "sha256:prepared-profile",
        "net_runtime": {"commit": runtime or "paired-ncp"},
    }
    return json.dumps(profile).encode(), b'{"schema":"analysis"}'


def test_preflight_passes_without_opening_character_device(monkeypatch):
    profile, analysis = configured(monkeypatch)

    def refuse_open(*args, **kwargs):
        raise AssertionError("preflight must not open the selected port")

    monkeypatch.setattr(os, "open", refuse_open)
    result = station.preflight(profile, analysis, "/dev/null", duration_s=5,
                               max_bytes=1024, max_chunks=8, max_records=4,
                               idle_timeout_s=1)

    assert result["status"] == "PASS"
    assert result["blockers"] == []
    assert result["checks"]["port_is_character_device"] is True
    assert result["acquisition"] == {
        "duration_s": 5,
        "max_bytes": 1024,
        "max_chunks": 8,
        "max_records": 4,
        "idle_timeout_s": 1,
    }
    assert result["device_contact"] is False
    assert result["port_opened"] is False
    assert result["run_authorized"] is False
    assert result["physical_qualification"] == "NOT_ESTABLISHED"


def test_preflight_blocks_regular_file(monkeypatch, tmp_path):
    profile, analysis = configured(monkeypatch)
    path = tmp_path / "not-a-device"
    path.write_bytes(b"2.000 N\r\n")

    result = station.preflight(profile, analysis, str(path))

    assert result["status"] == "BLOCKED"
    assert result["blockers"] == ["PORT_NOT_CHARACTER_DEVICE"]
    assert result["checks"]["port_exists"] is True
    assert result["checks"]["port_is_character_device"] is False


def test_preflight_blocks_changed_ncp_and_symlink(monkeypatch, tmp_path):
    profile, analysis = configured(monkeypatch, runtime="different-ncp")
    path = tmp_path / "linked-device"
    path.symlink_to(Path("/dev/null"))

    result = station.preflight(profile, analysis, str(path))

    assert result["status"] == "BLOCKED"
    assert result["blockers"] == [
        "NCP_RUNTIME_CHANGED",
        "PORT_SYMLINK_REFUSED",
        "PORT_NOT_CHARACTER_DEVICE",
    ]
    assert result["checks"]["ncp_runtime_matches_profile"] is False
    assert result["checks"]["port_is_not_symlink"] is False


def test_preflight_refuses_invalid_bounds_before_port_check(monkeypatch):
    profile, analysis = configured(monkeypatch)

    def refuse_bounds(value):
        raise ValueError("invalid acquisition bounds")

    monkeypatch.setattr(station, "_acquisition", refuse_bounds)
    with pytest.raises(ValueError, match="invalid acquisition bounds"):
        station.preflight(profile, analysis, "/path/that/must/not/be-inspected",
                          max_records=0)


def test_report_reopen_is_read_only_and_grants_no_authority(monkeypatch, tmp_path):
    dashplate = tmp_path / "analysis" / "dashplate.html"
    dashplate.parent.mkdir()
    dashplate.write_text("<html>retained report</html>", encoding="utf-8")
    retained = {
        "status": "COMPLETE",
        "run_id": "run-001",
        "manifest_id": "sha256:manifest",
        "directory": str(tmp_path),
        "report": "analysis/dashplate.html",
        "inspection_qualification": "HELD",
        "physical_qualification": "NOT_ESTABLISHED",
    }
    monkeypatch.setattr(station, "inspect", lambda directory: retained)

    def refuse_open(*args, **kwargs):
        raise AssertionError("report reopen must not open a device")

    monkeypatch.setattr(os, "open", refuse_open)
    result = station.report(tmp_path)

    assert result["status"] == "REPORT_READY"
    assert result["report"] == str(dashplate)
    assert result["new_acquisition"] is False
    assert result["new_execution"] is False
    assert result["read_only"] is True
    assert result["run_authorized"] is False


def test_report_reopen_refuses_incomplete_analysis(monkeypatch, tmp_path):
    monkeypatch.setattr(station, "inspect", lambda directory: {
        "status": "ANALYSIS_INCOMPLETE",
        "report": None,
    })
    with pytest.raises(ValueError, match="completed retained analysis"):
        station.report(tmp_path)

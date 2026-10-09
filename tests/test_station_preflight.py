"""Non-contact station preflight checks."""
import json
import os
from pathlib import Path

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
    result = station.preflight(profile, analysis, "/dev/null")

    assert result["status"] == "PASS"
    assert result["blockers"] == []
    assert result["checks"]["port_is_character_device"] is True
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

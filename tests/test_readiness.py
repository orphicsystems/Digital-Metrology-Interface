"""Product-scope checks, not tests of electrical or regulatory conformity."""
import json
from itertools import product

import pytest

from gaugelink.cli import main


def test_default_report_retains_unknown_hardware_and_no_release(capsys):
    assert main(["readiness"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["product"] == "GaugeLink"
    assert result["status"] == "ASSESSMENT_REQUIRED"
    assert result["market"] == "all"
    assert result["profile"]["id"] == "metrology"
    assert result["certification"] == "NOT_ESTABLISHED"
    assert result["release_authorized"] is False
    assert all(v is None for v in result["installed_hardware"].values())
    assert result["clock_synchronization"] == "NOT_ESTABLISHED"
    assert result["catalog_sha256"].startswith("sha256:")


@pytest.mark.parametrize("market,profile,use", product(
    ["ca", "us", "eu", "gb", "ni"],
    ["metrology", "field", "machine", "thermal"],
    ["observation", "control", "safety", "hazardous_location"],
))
def test_no_selection_promotes_authority_or_qualification(market, profile, use):
    from gaugelink.readiness import report
    result = report(market=market, profile=profile, use=use)
    expected = ("UNSUPPORTED_USE" if use != "observation" else
                "ASSESSMENT_REQUIRED" if profile == "metrology" else "PROFILE_NOT_IMPLEMENTED")
    assert result["status"] == expected
    assert result["release_authorized"] is False
    assert result["certification"] == "NOT_ESTABLISHED"
    assert result["control_authority"] == "NONE"
    assert result["requirements"]
    assert all(r["assessment"] == "NOT_ASSESSED" for r in result["requirements"])
    assert all(market in r["markets"] for r in result["requirements"])


@pytest.mark.parametrize("args", [
    ["--market", "uk"], ["--profile", "modbus"], ["--use", "actuate"],
    ["--certified"], ["--hardware", "approved"],
])
def test_unrecognized_or_self_certifying_inputs_are_refused(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["readiness", *args])
    assert exc.value.code == 2
    assert not capsys.readouterr().out


def test_eu_and_gb_and_ni_remain_distinct():
    from gaugelink.readiness import report
    ids = {m: {r["id"] for r in report(market=m)["requirements"]} for m in ["eu", "gb", "ni"]}
    assert "EU-CRA" in ids["eu"]
    assert "EU-CRA" not in ids["gb"]
    assert "GB-MARKET" in ids["gb"]
    assert "NI-MARKET" in ids["ni"]
    assert "GB-MARKET" not in ids["ni"]


def test_export_is_same_report_and_refuses_overwrite(tmp_path, capsys):
    path = tmp_path / "readiness.json"
    assert main(["readiness", "--output", str(path)]) == 2
    result = json.loads(capsys.readouterr().out)
    original = path.read_bytes()
    assert json.loads(original) == result
    assert main(["readiness", "--profile", "thermal", "--output", str(path)]) == 2
    assert path.read_bytes() == original
    assert capsys.readouterr().err
    assert list(tmp_path.iterdir()) == [path]


def test_report_is_repeatable_and_does_not_reuse_mutated_results():
    from gaugelink.readiness import report
    original = report()
    changed = report()
    changed["profile"]["implementation"] = "CERTIFIED"
    changed["requirements"][0]["assessment"] = "PASS"
    assert report() == original


@pytest.mark.parametrize("kwargs", [{"market": "unknown"}, {"profile": "unknown"}, {"use": "unknown"}])
def test_api_refuses_unknown_scope(kwargs):
    from gaugelink.readiness import report
    with pytest.raises(ValueError):
        report(**kwargs)


def test_planned_profiles_do_not_advertise_installed_drivers():
    from gaugelink.readiness import report
    for profile in ["field", "machine", "thermal"]:
        result = report(profile=profile)
        assert result["profile"]["implemented_adapters"] == []
        assert result["profile"]["missing_evidence"]

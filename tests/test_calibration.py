"""Offline measured-reference contract and affine-fit tests. NCP is not executed."""
from __future__ import annotations

from copy import deepcopy
from importlib.resources import files
from pathlib import Path

import pytest

from gaugelink import calibration
from gaugelink.contracts import Refusal, decode
from gaugelink.pinwheel import SCHEMA as ANALYSIS_SCHEMA


def sample() -> dict:
    return decode(files("gaugelink").joinpath("fixtures/measured-reference-sample.json").read_bytes())


def analysis_spec() -> dict:
    return {
        "schema": ANALYSIS_SCHEMA,
        "instance_id": "synthetic-series5",
        "calibration": {"gain": 1.0, "offset": 0.0, "input_range": [-1e6, 1e6],
                        "declaration": None, "joint_covariance": None},
        "model": {"reference_kind": "declared_exact", "expected_mean": 2.03, "residual_limit": 0.05},
        "target_uncertainty": 0.05,
        "candidates": None,
    }


def test_dataset_requires_indicated_and_measured_reference_pairs():
    dataset = sample()
    calibration.validate_dataset(dataset)
    scalar = {
        "schema": calibration.DATASET_SCHEMA,
        "quantity": "force",
        "unit": "N",
        "instrument_id": "synthetic-series5",
        "configuration_id": "001-force-serial",
        "software": calibration.SOFTWARE,
        "source": "operator_supplied",
        "physical_qualification": "NOT_ESTABLISHED",
        "observations": [{"expected_mean": "2.03"}],
    }
    with pytest.raises(Refusal, match="Expected exactly these fields"):
        calibration.validate_dataset(scalar)


def test_affine_fit_recovers_coefficients_and_reports_hysteresis(tmp_path):
    profile = calibration.fit(sample(), withheld_cycles=["C"], min_span=0.5)
    assert profile["status"] == "VALIDATED"
    assert profile["correction_applied"] is False
    assert profile["physical_qualification"] == "NOT_ESTABLISHED"
    assert profile["ncp_calibration"]["joint_covariance"] is None
    assert abs(profile["ncp_calibration"]["gain"] - 1.01) < 0.02
    assert abs(profile["ncp_calibration"]["offset"] - 0.04) < 0.05
    assert profile["hysteresis"]["corrected"] is False
    assert profile["hysteresis"]["status"] == "REPORTED"
    assert profile["hysteresis"]["peak_difference"] is not None
    assert profile["exclusions"] == [{"observation_id": "B-X-out",
                                     "reason": "outside intended operating demonstration"}]
    assert "C" in profile["validation"]["withheld_cycles"]
    assert profile["residual_plot_svg"].startswith("<svg")
    assert profile["exact_input_assumption"] is True
    dest = tmp_path / "profile.json"
    dest.write_bytes(__import__("gaugelink.contracts", fromlist=["canonical"]).canonical(profile))
    check = calibration.inspect_applicability(
        profile, instrument_id="synthetic-series5", configuration_id="001-force-serial",
        indicated="2.020")
    assert check["applicable"] is True
    assert check["status"] == "APPLICABLE"


def test_insufficient_span_refuses_validation():
    tiny = sample()
    for row in tiny["observations"]:
        if not row["excluded"]:
            row["indicated"] = "2.000" if row["indicated"] != "2.000" else "2.010"
    refused = calibration.fit(tiny, withheld_cycles=["C"], min_span=2.0)
    assert refused["status"] == "REFUSED"
    assert any("span" in reason.lower() for reason in refused["reasons"])


def test_applicability_refuses_wrong_instrument_and_out_of_range():
    profile = calibration.fit(sample(), withheld_cycles=["C"])
    wrong = calibration.inspect_applicability(
        profile, instrument_id="other-gauge", configuration_id="001-force-serial", indicated="2.0")
    assert wrong["applicable"] is False
    assert wrong["status"] == "REFUSED"
    outside = calibration.inspect_applicability(
        profile, instrument_id="synthetic-series5", configuration_id="001-force-serial",
        indicated="40.0")
    assert outside["applicable"] is False
    assert any("outside" in reason.lower() for reason in outside["reasons"])


def test_apply_writes_ncp_fields_and_refuses_unvalidated_profiles():
    profile = calibration.fit(sample(), withheld_cycles=["C"])
    updated = calibration.apply_to_analysis(analysis_spec(), profile)
    assert updated["calibration"]["gain"] == profile["ncp_calibration"]["gain"]
    assert updated["calibration"]["offset"] == profile["ncp_calibration"]["offset"]
    assert updated["calibration"]["joint_covariance"] is None
    assert updated["model"]["reference_kind"] == "declared_exact"
    refused = deepcopy(profile)
    refused["status"] = "NOT_VALIDATED"
    with pytest.raises(Refusal, match="not validated"):
        calibration.apply_to_analysis(analysis_spec(), refused)


def test_identity_default_is_visible_without_a_profile():
    view = calibration.applicability_from_spec(analysis_spec())
    assert view["status"] == "IDENTITY_DEFAULT"
    assert "unknown" in view["reasons"][0].lower()


def test_cli_fit_inspect_and_apply(tmp_path):
    dataset = files("gaugelink").joinpath("fixtures/measured-reference-sample.json")
    profile_path = tmp_path / "profile.json"
    analysis_path = tmp_path / "analysis.json"
    applied = tmp_path / "applied.json"
    analysis_path.write_bytes(__import__("gaugelink.contracts", fromlist=["canonical"]).canonical(analysis_spec()))
    assert calibration.main(["fit", str(dataset), "--output", str(profile_path),
                             "--withhold-cycle", "C"]) == 0
    assert profile_path.is_file()
    assert calibration.main(["inspect", str(profile_path),
                             "--instrument-id", "synthetic-series5",
                             "--configuration-id", "001-force-serial",
                             "--indicated", "2.020"]) == 0
    assert calibration.main(["apply", str(profile_path), str(analysis_path),
                             "--output", str(applied)]) == 0
    bound = decode(applied.read_bytes())
    assert bound["calibration"]["declaration"]["kind"] == calibration.PROFILE_SCHEMA

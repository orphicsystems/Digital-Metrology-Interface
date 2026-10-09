"""Offline measured-reference affine fit for the existing NCP correction fields.

This module does not apply affine correction, propagate observation covariance,
run arithmetic audits, or refresh stale certificates. Those remain NCP
responsibilities. Station still defaults to identity correction with unknown
covariance until a validated profile is explicitly applied.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from . import __version__
from .cli import emit, read_bounded, write_new
from .contracts import Refusal, canonical, decode, keys, number, quantity_unit, text

DATASET_SCHEMA = "gaugelink.measured-reference.v1"
PROFILE_SCHEMA = "gaugelink.calibration-profile.v1"
SOFTWARE = "gaugelink.calibration"
DIRECTIONS = {"loading", "unloading", "unknown"}
MIN_POINTS = 3
DEFAULT_MIN_SPAN = 0.5
GAIN_FOLD_LIMIT = 0.05
CONDITION_LIMIT = 1e8
UNCERTAINTY_KEYS = {"expanded", "unit", "coverage_factor", "basis"}
CONDITION_KEYS = {"temperature", "fixture", "notes"}
OBSERVATION_KEYS = {
    "observation_id", "indicated", "reference", "unit",
    "indicated_uncertainty", "reference_uncertainty", "correlation",
    "instrument_id", "configuration_id", "run_id", "load_cycle",
    "loading_direction", "conditions", "excluded", "exclusion_reason",
}


def _finite(value: float, label: str) -> float:
    if type(value) is not float or not math.isfinite(value):
        raise Refusal(f"{label} must be a finite number")
    return value


def _uncertainty(value: Any, unit: str) -> dict[str, Any] | None:
    if value is None:
        return None
    keys(value, UNCERTAINTY_KEYS)
    if value["unit"] != unit:
        raise Refusal("Uncertainty must use the observation unit")
    if number(value["expanded"]) < 0 or number(value["coverage_factor"]) <= 0:
        raise Refusal("Require nonnegative uncertainty and a positive coverage factor")
    text(value["basis"])
    return value


def _conditions(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    keys(value, CONDITION_KEYS)
    for item in value.values():
        text(item, nullable=True)
    return value


def _observation(row: Any, *, instrument_id: str, configuration_id: str, unit: str) -> dict[str, Any]:
    keys(row, OBSERVATION_KEYS)
    text(row["observation_id"])
    text(row["instrument_id"])
    text(row["configuration_id"])
    text(row["run_id"])
    text(row["load_cycle"])
    if row["instrument_id"] != instrument_id or row["configuration_id"] != configuration_id:
        raise Refusal("Every observation must match the dataset instrument and configuration")
    if row["unit"] != unit:
        raise Refusal("Every observation must use the dataset unit")
    quantity_unit("force", row["unit"])
    number(row["indicated"])
    number(row["reference"])
    _uncertainty(row["indicated_uncertainty"], unit)
    _uncertainty(row["reference_uncertainty"], unit)
    if row["correlation"] is not None:
        corr = number(row["correlation"])
        if not (-1 <= corr <= 1):
            raise Refusal("Correlation must be inside [-1, 1]")
    if row["loading_direction"] not in DIRECTIONS:
        raise Refusal("loading_direction must be loading, unloading, or unknown")
    _conditions(row["conditions"])
    if type(row["excluded"]) is not bool:
        raise Refusal("excluded must be true or false")
    if row["excluded"]:
        text(row["exclusion_reason"])
    elif row["exclusion_reason"] is not None:
        raise Refusal("Included observations cannot carry an exclusion reason")
    return row


def validate_dataset(value: Any) -> dict[str, Any]:
    """Accept indicated/reference pairs. A declared-exact scalar is not enough."""
    keys(value, {"schema", "quantity", "unit", "instrument_id", "configuration_id",
                 "software", "source", "physical_qualification", "observations"})
    if value["schema"] != DATASET_SCHEMA:
        raise Refusal("Unsupported measured-reference schema")
    if value["quantity"] != "force":
        raise Refusal("Only force pairs are accepted in this contract")
    quantity_unit(value["quantity"], value["unit"])
    text(value["instrument_id"])
    text(value["configuration_id"])
    if value["software"] != SOFTWARE:
        raise Refusal("Dataset software identity must be gaugelink.calibration")
    if value["source"] not in {"synthetic_software_fixture", "operator_supplied"}:
        raise Refusal("Declare synthetic_software_fixture or operator_supplied")
    if value["physical_qualification"] != "NOT_ESTABLISHED":
        raise Refusal("A software fit cannot establish physical qualification")
    rows = value["observations"]
    if type(rows) is not list or not rows:
        raise Refusal("Require at least one measured-reference observation")
    seen: set[str] = set()
    for row in rows:
        _observation(row, instrument_id=value["instrument_id"],
                     configuration_id=value["configuration_id"], unit=value["unit"])
        if row["observation_id"] in seen:
            raise Refusal("Observation identifiers must be unique")
        seen.add(row["observation_id"])
    return value


def _included(dataset: dict[str, Any], withheld: set[str]) -> list[dict[str, Any]]:
    return [row for row in dataset["observations"]
            if row["excluded"] is False and row["load_cycle"] not in withheld]


def _design(rows: list[dict[str, Any]]) -> tuple[list[tuple[float, float]], float, float]:
    points = [(float(number(row["indicated"])), float(number(row["reference"]))) for row in rows]
    xs = [x for x, _ in points]
    span = max(xs) - min(xs)
    return points, min(xs), max(xs)


def _invert2(a00: float, a01: float, a11: float) -> list[list[float]]:
    det = a00 * a11 - a01 * a01
    if not math.isfinite(det) or abs(det) < 1e-18:
        raise Refusal("Unstable affine fit: the design matrix is singular")
    return [[a11 / det, -a01 / det], [-a01 / det, a00 / det]]


def _condition(a00: float, a01: float, a11: float) -> float:
    # 2x2 symmetric eigenvalues for a crude condition estimate.
    mean = (a00 + a11) / 2
    gap = math.sqrt(max(0.0, ((a00 - a11) / 2) ** 2 + a01 ** 2))
    lo, hi = abs(mean - gap), abs(mean + gap)
    if lo < 1e-18:
        return math.inf
    return hi / lo


def _weights(rows: list[dict[str, Any]]) -> list[float] | None:
    if any(row["reference_uncertainty"] is None for row in rows):
        return None
    weights = []
    for row in rows:
        unc = row["reference_uncertainty"]
        sigma = float(number(unc["expanded"])) / float(number(unc["coverage_factor"]))
        if sigma <= 0:
            raise Refusal("Weighted fits require a positive reference standard uncertainty")
        weights.append(1.0 / (sigma * sigma))
    return weights


def _affine(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if len(rows) < MIN_POINTS:
        raise Refusal(f"Affine fit requires at least {MIN_POINTS} included observations")
    points, lo, hi = _design(rows)
    weights = _weights(rows)
    s0 = s1 = s2 = t0 = t1 = 0.0
    for (x, y), w in zip(points, weights or [1.0] * len(points)):
        s0 += w
        s1 += w * x
        s2 += w * x * x
        t0 += w * y
        t1 += w * x * y
    cond = _condition(s0, s1, s2)
    if cond > CONDITION_LIMIT:
        raise Refusal("Unstable affine fit: the indicated values do not support a two-parameter estimate")
    inv = _invert2(s0, s1, s2)
    offset = inv[0][0] * t0 + inv[0][1] * t1
    gain = inv[1][0] * t0 + inv[1][1] * t1
    _finite(offset, "offset")
    _finite(gain, "gain")
    residuals = [y - (gain * x + offset) for x, y in points]
    dof = len(points) - 2
    sse = sum((w * r * r) for r, w in zip(residuals, weights or [1.0] * len(points)))
    sigma2 = sse / dof
    cov = [[sigma2 * inv[0][0], sigma2 * inv[0][1]], [sigma2 * inv[1][0], sigma2 * inv[1][1]]]
    return {
        "gain": gain, "offset": offset, "low": lo, "high": hi, "span": hi - lo,
        "residuals": residuals, "covariance": cov, "weighted": weights is not None,
        "condition": cond, "count": len(points),
    }


def _hysteresis(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Report loading/unloading differences. Do not correct them."""
    by_cycle: dict[str, dict[str, list[tuple[float, float]]]] = {}
    for row in rows:
        if row["loading_direction"] not in {"loading", "unloading"}:
            continue
        x = float(number(row["indicated"]))
        y = float(number(row["reference"]))
        by_cycle.setdefault(row["load_cycle"], {}).setdefault(row["loading_direction"], []).append((x, y))
    differences: list[float] = []
    for sides in by_cycle.values():
        loading = sides.get("loading", [])
        unloading = sides.get("unloading", [])
        if not loading or not unloading:
            continue
        span = max(x for x, _ in loading + unloading) - min(x for x, _ in loading + unloading)
        tol = max(0.02, 0.05 * span) if span else 0.02
        for ux, uy in unloading:
            matches = [(lx, ly) for lx, ly in loading if abs(lx - ux) <= tol]
            if not matches:
                continue
            lx, ly = min(matches, key=lambda item: abs(item[0] - ux))
            differences.append((uy - ux) - (ly - lx))
    peak = max((abs(item) for item in differences), default=None)
    return {
        "status": "REPORTED" if differences else "NOT_ESTABLISHED",
        "corrected": False,
        "matched_pairs": len(differences),
        "peak_difference": peak,
        "note": "Hysteresis is reported from raw loading/unloading pairs and is not absorbed into the affine correction",
    }


def _zero_drift(rows: list[dict[str, Any]], residuals: list[float]) -> dict[str, Any]:
    xs = [float(number(row["indicated"])) for row in rows]
    span = (max(xs) - min(xs)) if xs else 0.0
    threshold = max(0.05, 0.05 * span)
    by_cycle: dict[str, list[float]] = {}
    for row, residual in zip(rows, residuals):
        if abs(float(number(row["indicated"]))) <= threshold:
            by_cycle.setdefault(row["load_cycle"], []).append(residual)
    means = {cycle: sum(items) / len(items) for cycle, items in by_cycle.items() if items}
    spread = (max(means.values()) - min(means.values())) if len(means) >= 2 else None
    return {
        "status": "REPORTED" if spread is not None else "NOT_ESTABLISHED",
        "cycle_means": means,
        "spread": spread,
        "threshold_indicated": threshold,
    }


def _loc_o(dataset: dict[str, Any], withheld: set[str]) -> list[dict[str, Any]]:
    cycles = sorted({row["load_cycle"] for row in _included(dataset, withheld)})
    folds = []
    for cycle in cycles:
        train = _included(dataset, withheld | {cycle})
        test = [row for row in dataset["observations"]
                if row["excluded"] is False and row["load_cycle"] == cycle]
        if len(train) < MIN_POINTS or not test:
            continue
        fit = _affine(train)
        errors = []
        for row in test:
            x = float(number(row["indicated"]))
            y = float(number(row["reference"]))
            errors.append(y - (fit["gain"] * x + fit["offset"]))
        folds.append({
            "withheld_cycle": cycle,
            "gain": fit["gain"],
            "offset": fit["offset"],
            "count": len(test),
            "rms": math.sqrt(sum(item * item for item in errors) / len(errors)),
            "max_abs": max(abs(item) for item in errors),
        })
    return folds


def _residual_plot(rows: list[dict[str, Any]], residuals: list[float]) -> str:
    xs = [float(number(row["indicated"])) for row in rows]
    if not xs:
        return ""
    lo, hi = min(xs), max(xs)
    rlo, rhi = min(residuals), max(residuals)
    if lo == hi:
        lo -= 0.5
        hi += 0.5
    if rlo == rhi:
        rlo -= 0.05
        rhi += 0.05
    width, height, pad = 480, 220, 28

    def px(x: float) -> float:
        return pad + (x - lo) * ((width - 2 * pad) / (hi - lo))

    def py(r: float) -> float:
        return height - pad - (r - rlo) * ((height - 2 * pad) / (rhi - rlo))

    dots = "".join(
        f'<circle cx="{px(x):.2f}" cy="{py(r):.2f}" r="3" fill="#1a1d1b"/>'
        for x, r in zip(xs, residuals)
    )
    axis = (f'<line x1="{pad}" y1="{py(0):.2f}" x2="{width - pad}" y2="{py(0):.2f}" '
            f'stroke="#6b736c" stroke-width="1"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" aria-label="Affine residuals">'
            f'{axis}{dots}</svg>')


def fit(dataset: dict[str, Any], *, withheld_cycles: list[str] | None = None,
        min_span: float = DEFAULT_MIN_SPAN) -> dict[str, Any]:
    """Estimate gain/offset for NCP. Validation withholds whole load cycles."""
    validate_dataset(dataset)
    withheld = set(withheld_cycles or [])
    known = {row["load_cycle"] for row in dataset["observations"]}
    missing = withheld - known
    if missing:
        raise Refusal(f"Unknown withheld load cycle: {sorted(missing)[0]}")
    rows = _included(dataset, withheld)
    reasons: list[str] = []
    try:
        estimate = _affine(rows)
    except Refusal as exc:
        reasons.append(str(exc))
        estimate = None
    if estimate is not None and estimate["span"] < min_span:
        reasons.append("Insufficient indicated span for an affine force correction")
        estimate = None
    folds = _loc_o(dataset, withheld)
    if estimate is not None and folds:
        gains = [fold["gain"] for fold in folds]
        if max(gains) - min(gains) > GAIN_FOLD_LIMIT:
            reasons.append("Unstable affine fit across withheld load cycles")
    hysteresis = _hysteresis(rows)
    zero = _zero_drift(rows, estimate["residuals"] if estimate else [])
    indicated_unused = any(row["indicated_uncertainty"] is not None for row in rows)
    status = "REFUSED" if reasons else "VALIDATED" if folds or withheld else "NOT_VALIDATED"
    if estimate is None:
        status = "REFUSED"
    if status == "VALIDATED" and len({row["load_cycle"] for row in rows}) < 2 and not withheld:
        status = "NOT_VALIDATED"
        reasons.append("Withhold at least one load cycle or supply two cycles before claiming validation")
    residuals = []
    if estimate is not None:
        for row, residual in zip(rows, estimate["residuals"]):
            x = float(number(row["indicated"]))
            residuals.append({
                "observation_id": row["observation_id"],
                "indicated": row["indicated"],
                "reference": row["reference"],
                "predicted": gain_offset_predict(estimate["gain"], estimate["offset"], x),
                "residual": residual,
                "load_cycle": row["load_cycle"],
                "loading_direction": row["loading_direction"],
            })
    ncp = None
    if estimate is not None:
        ncp = {
            "gain": estimate["gain"],
            "offset": estimate["offset"],
            "input_range": [estimate["low"], estimate["high"]],
            "declaration": {
                "kind": PROFILE_SCHEMA,
                "software": SOFTWARE,
                "software_version": __version__,
                "exact_input_assumption": True,
                "indicated_error_used": False,
                "weighted_by_reference_uncertainty": estimate["weighted"],
                "joint_observation_covariance": "NOT_BOUND",
                "hysteresis_corrected": False,
                "physical_qualification": "NOT_ESTABLISHED",
                "instrument_id": dataset["instrument_id"],
                "configuration_id": dataset["configuration_id"],
                "validated_range": [estimate["low"], estimate["high"]],
                "profile_status": status,
                "coefficient_order": ["offset", "gain"],
                "coefficient_covariance": estimate["covariance"],
            },
            "joint_covariance": None,
        }
    profile = {
        "schema": PROFILE_SCHEMA,
        "status": status,
        "instrument_id": dataset["instrument_id"],
        "configuration_id": dataset["configuration_id"],
        "quantity": "force",
        "unit": dataset["unit"],
        "validated_range": [estimate["low"], estimate["high"]] if estimate else None,
        "ncp_calibration": ncp,
        "reasons": reasons,
        "exact_input_assumption": True,
        "indicated_error_not_used_in_fit": indicated_unused,
        "hysteresis": hysteresis,
        "zero_drift": zero,
        "validation": {
            "withheld_cycles": sorted(withheld),
            "folds": folds,
            "min_span": min_span,
        },
        "exclusions": [{"observation_id": row["observation_id"], "reason": row["exclusion_reason"]}
                       for row in dataset["observations"] if row["excluded"]],
        "residuals": residuals,
        "residual_plot_svg": _residual_plot(rows, estimate["residuals"]) if estimate else "",
        "source": dataset["source"],
        "physical_qualification": "NOT_ESTABLISHED",
        "correction_applied": False,
        "software": SOFTWARE,
        "software_version": __version__,
    }
    return profile


def gain_offset_predict(gain: float, offset: float, indicated: float) -> float:
    return gain * indicated + offset


def inspect_applicability(profile: dict[str, Any], *, instrument_id: str,
                          configuration_id: str, indicated: str | None = None) -> dict[str, Any]:
    """Operator check: match, range, and explicit refusal outside the domain."""
    if type(profile) is not dict or profile.get("schema") != PROFILE_SCHEMA:
        raise Refusal("Unsupported calibration profile")
    for field in ("status", "instrument_id", "configuration_id", "physical_qualification"):
        if field not in profile:
            raise Refusal("Calibration profile is missing applicability fields")
    reasons: list[str] = []
    instrument_match = profile.get("instrument_id") == instrument_id
    configuration_match = profile.get("configuration_id") == configuration_id
    if not instrument_match:
        reasons.append("Instrument identity does not match the calibration profile")
    if not configuration_match:
        reasons.append("Configuration identity does not match the calibration profile")
    if profile.get("status") != "VALIDATED":
        reasons.append(f"Profile status is {profile.get('status')}")
    if profile.get("physical_qualification") != "NOT_ESTABLISHED":
        reasons.append("A software profile cannot assert physical qualification")
    in_range = None
    if indicated is not None:
        value = float(number(indicated))
        bounds = profile.get("validated_range")
        if type(bounds) is not list or len(bounds) != 2:
            reasons.append("Profile has no validated indicated range")
            in_range = False
        elif not (bounds[0] <= value <= bounds[1]):
            reasons.append("Indicated force is outside the validated range")
            in_range = False
        else:
            in_range = True
    applicable = not reasons
    return {
        "schema": "gaugelink.calibration-applicability.v1",
        "applicable": applicable,
        "status": "APPLICABLE" if applicable else "REFUSED",
        "profile_status": profile.get("status"),
        "instrument_match": instrument_match,
        "configuration_match": configuration_match,
        "validated_range": profile.get("validated_range"),
        "indicated_in_range": in_range,
        "reasons": reasons,
        "hysteresis_corrected": False,
        "physical_qualification": "NOT_ESTABLISHED",
        "correction_applied": False,
    }


def applicability_from_spec(spec: dict[str, Any], *, instrument_id: str | None = None,
                            configuration_id: str | None = None,
                            indicated: str | None = None) -> dict[str, Any]:
    """Read NCP calibration fields without executing correction."""
    cal = spec.get("calibration") if type(spec) is dict else None
    if type(cal) is not dict:
        return {
            "status": "UNKNOWN",
            "instrumentMatch": None,
            "validatedRange": None,
            "reasons": ["No calibration record is bound"],
        }
    gain, offset = cal.get("gain"), cal.get("offset")
    identity = gain == 1 and offset == 0 and cal.get("joint_covariance") is None
    declaration = cal.get("declaration")
    if type(declaration) is dict and declaration.get("kind") == PROFILE_SCHEMA:
        profile = {
            "schema": PROFILE_SCHEMA,
            "status": declaration.get("profile_status"),
            "instrument_id": declaration.get("instrument_id"),
            "configuration_id": declaration.get("configuration_id"),
            "validated_range": declaration.get("validated_range"),
            "physical_qualification": declaration.get("physical_qualification", "NOT_ESTABLISHED"),
        }
        check = inspect_applicability(
            profile,
            instrument_id=instrument_id or declaration.get("instrument_id") or "",
            configuration_id=configuration_id or declaration.get("configuration_id") or "",
            indicated=indicated,
        )
        return {
            "status": check["status"],
            "instrumentMatch": check["instrument_match"],
            "validatedRange": check["validated_range"],
            "reasons": check["reasons"],
        }
    if identity:
        return {
            "status": "IDENTITY_DEFAULT",
            "instrumentMatch": None,
            "validatedRange": cal.get("input_range"),
            "reasons": ["Station default identity correction; covariance unknown"],
        }
    return {
        "status": "DECLARED",
        "instrumentMatch": None,
        "validatedRange": cal.get("input_range"),
        "reasons": ["Coefficients were supplied without a measured-reference validation record"],
    }


def apply_to_analysis(spec: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Copy validated coefficients into the existing NCP calibration object."""
    if profile.get("schema") != PROFILE_SCHEMA:
        raise Refusal("Unsupported calibration profile")
    if profile.get("status") != "VALIDATED" or profile.get("ncp_calibration") is None:
        raise Refusal("Refuse to apply a profile that is not validated")
    if profile.get("correction_applied") is not False:
        raise Refusal("This workflow cannot mark correction as already applied")
    keys(spec, {"schema", "instance_id", "calibration", "model", "target_uncertainty", "candidates"})
    cal = spec["calibration"]
    keys(cal, {"gain", "offset", "input_range", "declaration", "joint_covariance"})
    updated = dict(spec)
    updated["calibration"] = dict(profile["ncp_calibration"])
    return updated


def identity_applicability() -> dict[str, Any]:
    return {
        "status": "IDENTITY_DEFAULT",
        "instrumentMatch": None,
        "validatedRange": None,
        "reasons": ["Station default identity correction; covariance unknown"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gaugelink calibration", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fit_cmd = commands.add_parser("fit", help="Estimate affine coefficients from measured-reference pairs")
    fit_cmd.add_argument("dataset")
    fit_cmd.add_argument("--output", required=True)
    fit_cmd.add_argument("--withhold-cycle", action="append", default=[])
    fit_cmd.add_argument("--min-span", type=float, default=DEFAULT_MIN_SPAN)
    inspect_cmd = commands.add_parser("inspect", help="Report profile applicability without applying correction")
    inspect_cmd.add_argument("profile")
    inspect_cmd.add_argument("--instrument-id", required=True)
    inspect_cmd.add_argument("--configuration-id", required=True)
    inspect_cmd.add_argument("--indicated")
    apply_cmd = commands.add_parser("apply", help="Write validated coefficients into an analysis document")
    apply_cmd.add_argument("profile")
    apply_cmd.add_argument("analysis")
    apply_cmd.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "fit":
            profile = fit(decode(read_bounded(args.dataset)),
                          withheld_cycles=list(args.withhold_cycle), min_span=args.min_span)
            write_new(args.output, canonical(profile) + b"\n")
            emit({"status": profile["status"], "output": args.output,
                  "physical_qualification": "NOT_ESTABLISHED", "correction_applied": False})
            return 0 if profile["status"] == "VALIDATED" else 2
        profile = decode(read_bounded(args.profile))
        if args.command == "inspect":
            emit(inspect_applicability(profile, instrument_id=args.instrument_id,
                                       configuration_id=args.configuration_id, indicated=args.indicated))
            return 0
        updated = apply_to_analysis(decode(read_bounded(args.analysis)), profile)
        write_new(args.output, canonical(updated) + b"\n")
        emit({"status": "APPLIED", "output": args.output, "correction_applied": False,
              "physical_qualification": "NOT_ESTABLISHED"})
        return 0
    except (Refusal, ValueError, OSError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "REFUSED", "reason": str(exc),
                          "physical_qualification": "NOT_ESTABLISHED"}), flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

"""Strict, versioned edge contracts. Decimal strings retain reported precision."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

MAX_BYTES = 1024 * 1024
MAX_RECORDS = 1000
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
UNITS = {
    "length": {"mm", "m", "um", "in"},
    "mass": {"g", "kg"},
    "force": {"N", "kN"},
    "torque": {"N.m", "N.cm", "lbf.in", "lbf.ft"},
    "temperature": {"degC", "K"},
}


class Refusal(ValueError):
    """The capture is not supported or its retained evidence is inconsistent."""


def canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise Refusal("Require finite UTF-8 JSON") from exc


def digest(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _pairs(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refusal(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def decode(raw: bytes) -> Any:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise Refusal("Require 1..1048576 bytes")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_constant=lambda _: (_ for _ in ()).throw(Refusal("Nonfinite JSON")))
        canonical(result)
        return result
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise Refusal(f"Invalid bounded JSON: {exc}") from exc


def keys(value: Any, expected: set[str]) -> None:
    if type(value) is not dict or set(value) != expected:
        raise Refusal(f"Expected exactly these fields: {', '.join(sorted(expected))}")


def text(value: Any, *, nullable: bool = False) -> None:
    if value is None and nullable:
        return
    if type(value) is not str or not value.strip() or len(value) > 256:
        raise Refusal("Require nonempty text of at most 256 characters")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise Refusal("Control characters are not allowed in identifiers/text")


def number(value: Any) -> Decimal:
    if type(value) is not str or len(value) > 64 or NUMBER.fullmatch(value) is None:
        raise Refusal("Numbers must be finite decimal strings, never floats or booleans")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise Refusal("Invalid decimal exponent") from exc
    if not result.is_finite() or (result and not Decimal("1e-100") <= abs(result) <= Decimal("1e100")):
        raise Refusal("Decimal magnitude outside supported range")
    return result


def timestamp(value: Any) -> datetime:
    text(value)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise Refusal("Invalid ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise Refusal("Timestamps require an explicit UTC offset")
    return parsed.astimezone(timezone.utc)


def quantity_unit(quantity: Any, unit: Any) -> None:
    if type(quantity) is not str or quantity not in UNITS:
        raise Refusal("Unsupported quantity; add and test an explicit adapter contract")
    if type(unit) is not str or unit not in UNITS[quantity]:
        raise Refusal(f"Unsupported or dimensionally incompatible unit for {quantity}")


def context(value: dict) -> dict:
    keys(value, {"schema", "device", "part", "procedure", "calibration", "source", "inspection"})
    if value["schema"] != "gaugelink.context.v1":
        raise Refusal("Unsupported context schema")
    keys(value["device"], {"id", "manufacturer", "model", "serial"})
    for key, item in value["device"].items():
        text(item, nullable=key != "id")
    keys(value["part"], {"number", "revision", "lot"})
    keys(value["procedure"], {"id", "revision"})
    for item in [*value["part"].values(), *value["procedure"].values()]:
        text(item, nullable=True)
    cal = value["calibration"]
    keys(cal, {"status", "certificate_id", "valid_from", "valid_until"})
    if cal["status"] == "unknown":
        if any(cal[key] is not None for key in ("certificate_id", "valid_from", "valid_until")):
            raise Refusal("Unknown calibration cannot assert certificate metadata")
    elif cal["status"] == "declared":
        text(cal["certificate_id"])
        if timestamp(cal["valid_from"]) >= timestamp(cal["valid_until"]):
            raise Refusal("Calibration interval must be increasing")
    else:
        raise Refusal("Calibration status must be unknown or declared")
    keys(value["source"], {"id", "semantics", "clock_id"})
    text(value["source"]["id"])
    text(value["source"]["clock_id"])
    if value["source"]["semantics"] not in ("observed", "simulated"):
        raise Refusal("Declare observed or simulated source semantics")
    spec = value["inspection"]
    if spec is not None:
        keys(spec, {"quantity", "unit", "lower", "upper", "rule"})
        quantity_unit(spec["quantity"], spec["unit"])
        if number(spec["lower"]) > number(spec["upper"]) or spec["rule"] != "nominal-inclusive":
            raise Refusal("Require ordered limits and nominal-inclusive rule")
    return value


def reading(value: dict) -> dict:
    keys(value, {"record_id", "observed_at", "quantity", "value", "unit", "uncertainty", "stable"})
    text(value["record_id"])
    timestamp(value["observed_at"])
    quantity_unit(value["quantity"], value["unit"])
    number(value["value"])
    if value["stable"] is not None and type(value["stable"]) is not bool:
        raise Refusal("Stability must be true, false, or explicitly null")
    unc = value["uncertainty"]
    if unc is not None:
        keys(unc, {"expanded", "unit", "coverage_factor", "basis"})
        if unc["unit"] != value["unit"]:
            raise Refusal("Uncertainty must use the measurement's exact unit; no implicit conversion")
        if number(unc["expanded"]) < 0 or number(unc["coverage_factor"]) <= 0:
            raise Refusal("Require nonnegative uncertainty and positive coverage factor")
        text(unc["basis"])
    return value


def assess(item: dict, ctx: dict) -> tuple[dict, dict]:
    """Nominal comparisons and qualification are intentionally separate records."""
    blockers = ["physical_adapter_unverified", "inspection_release_not_implemented"]
    if ctx["source"]["semantics"] == "simulated":
        blockers.append("simulated_source")
    if item["uncertainty"] is None:
        blockers.append("uncertainty_unknown")
    if item["stable"] is not True:
        blockers.append("stability_unknown" if item["stable"] is None else "reading_unstable")
    if any(v is None for v in ctx["part"].values()):
        blockers.append("part_context_incomplete")
    if any(v is None for v in ctx["procedure"].values()):
        blockers.append("procedure_context_incomplete")
    cal = ctx["calibration"]
    calibration_state = "unknown"
    if cal["status"] == "unknown":
        blockers.append("calibration_unknown")
    else:
        moment = timestamp(item["observed_at"])
        calibration_state = ("not_yet_valid" if moment < timestamp(cal["valid_from"]) else
                             "expired" if moment >= timestamp(cal["valid_until"]) else "within_declared_interval")
        blockers.append("calibration_evidence_unverified")
        if calibration_state != "within_declared_interval":
            blockers.append("calibration_" + calibration_state)
    decision = {"status": "not_evaluated", "reason": "no_limits", "rule": None,
                "acceptance": "not_authorized"}
    spec = ctx["inspection"]
    if spec is not None:
        if (spec["quantity"], spec["unit"]) != (item["quantity"], item["unit"]):
            decision["reason"] = "quantity_or_unit_mismatch"
            blockers.append("inspection_unit_mismatch")
        else:
            within = number(spec["lower"]) <= number(item["value"]) <= number(spec["upper"])
            decision.update(status="within_limits" if within else "outside_limits", reason="nominal_value_only",
                            rule=spec["rule"])
    qualification = {"status": "unqualified", "calibration_state": calibration_state, "blockers": blockers}
    return decision, qualification

"""Offline product-scope review. This module cannot qualify or release equipment."""
from hashlib import sha256
from importlib.resources import files
import json


MARKETS = ("all", "ca", "us", "eu", "gb", "ni")
PROFILES = ("metrology", "field", "machine", "thermal")
USES = ("observation", "control", "safety", "hazardous_location")


def report(*, market: str = "all", profile: str = "metrology", use: str = "observation") -> dict:
    """Select review requirements; no hardware discovery, I/O, or evidence promotion.

    The catalog is a dated engineering assessment, not a source of runtime
    capabilities. Selecting a planned profile never loads or enables a driver.
    Every invocation returns independent data. No user assertions can close gaps.
    """
    if market not in MARKETS or profile not in PROFILES or use not in USES:
        raise ValueError("Unknown GaugeLink market, profile, or intended use")
    raw = files("gaugelink").joinpath("product.json").read_bytes()
    catalog = json.loads(raw)
    status = ("UNSUPPORTED_USE" if use != "observation" else
              "ASSESSMENT_REQUIRED" if profile == "metrology" else "PROFILE_NOT_IMPLEMENTED")
    requirements = [
        {**item, "assessment": "NOT_ASSESSED"} for item in catalog["requirements"]
        if (market == "all" or market in item["markets"])
        and (profile in item["profiles"])
    ]
    return {
        "product": "GaugeLink", "report_kind": "product_readiness_review",
        "reviewed_on": catalog["reviewed_on"], "catalog_sha256": "sha256:" + sha256(raw).hexdigest(),
        "status": status, "market": market, "use": use,
        "profile": {"id": profile, **catalog["profiles"][profile]},
        "certification": "NOT_ESTABLISHED", "release_authorized": False,
        "control_authority": "NONE", "clock_synchronization": "NOT_ESTABLISHED",
        "installed_hardware": dict.fromkeys(catalog["unknown_hardware"]),
        "boundary": catalog["boundary"], "use_restriction": catalog["uses"][use],
        "open_release_evidence": catalog["open_release_evidence"],
        "requirements": requirements,
        "limitations": [
            "Dated applicability screening; recheck official sources and the final supplied configuration before release.",
            "A selected profile is not an implemented driver or hardware compatibility claim.",
            "No physical unit, electrical safety, EMC, radio, calibration or installed-chain test is established.",
            "This report neither enforces installation restrictions nor grants runtime authority.",
            "Catalog hashes identify bytes, not authenticity, legal conformity or certification.",
        ],
    }

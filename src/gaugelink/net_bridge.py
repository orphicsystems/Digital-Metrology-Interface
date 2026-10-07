"""Optional public NET API seam. NET owns its schemas, hashing and validation."""
from __future__ import annotations

import base64
from importlib.metadata import PackageNotFoundError, version

from .contracts import Refusal, canonical, text
from .journal import validate_evidence


def export_artifact(evidence: dict, *, dataset_id: str) -> dict:
    """Return a native ciw.artifact.v1 with its exact recoverable evidence payload.

    Scalar GaugeLink uncertainty is not silently converted to NET covariance.
    The entire native GaugeLink record is retained as an artifact instead.
    """
    validate_evidence(evidence)
    text(dataset_id)
    try:
        from ciw.control_contracts import artifact, validate_artifact
        net_version = version("computational-instrumentation-workbench")
    except (ImportError, PackageNotFoundError) as exc:
        raise Refusal("Artifact export requires an installed NET package with public control_contracts APIs; install NET separately") from exc
    payload = canonical(evidence)
    encoded = base64.b64encode(payload).decode("ascii")
    native = artifact(payload, media_type="application/vnd.notation.gaugelink.evidence+json",
                      producer="notations-gaugelink/0.1.0", experiment_id=dataset_id,
                      metadata={"capture_id": evidence["manifest"]["capture_id"],
                                "payload_encoding": "base64-chunks-v1",
                                "payload_chunks": [encoded[i:i + 32768] for i in range(0, len(encoded), 32768)],
                                "net_package_version": net_version,
                                "physical_qualification": "not_performed",
                                "state_admission": "not_performed"})
    validate_artifact(native, payload)
    return native


def export_net(evidence: dict, *, dataset_id: str) -> dict:
    """Preserve the legacy ciw.data-source.v1 wrapper contract; never change format implicitly."""
    validate_evidence(evidence)
    text(dataset_id)
    try:
        from ciw.data_sources import retain_record
    except ImportError as exc:
        raise Refusal("NET export requires an installed NET package with public data_sources APIs; "
                      "select --format artifact for native artifact export, or install the compatible wrapper separately") from exc
    native = export_artifact(evidence, dataset_id=dataset_id)
    return retain_record(native, dataset_id=dataset_id, revision=1, parent_source_id=None,
                         recorded_at=evidence["manifest"]["recorded_at"], data_family="artifact")

# GaugeLink original core architecture

Historical dependency-free core design. The current product consolidates four
observational profiles under GaugeLink; see [UNIFIED_LINK](UNIFIED_LINK.md),
[Station](STATION.md) and [market readiness](COMPLIANCE_READINESS.md). The Station
path already uses the shared Link runtime. The original `ciw.data_sources` bridge
described below was unavailable in an earlier tested Link dependency. That result
is retained as historical compatibility evidence; it is not acceptable for the
exact paired GaugeLink/NCP integration profile. The paired profile now requires
`ciw.data_sources` and an exact byte-preserving evidence round-trip.


## Ownership

GaugeLink is the unified observational Link product; this section describes its original metrology file-import core. The first implementation is a small offline capture boundary:

- `adapters.py`: strict passive file acquisition and serial-recording replay.
- `contracts.py`: explicit measurement/context fields, units, calibration declarations, and bounded nominal comparisons.
- `journal.py`: a local atomic edge spool retaining original bytes and complete derivation context; it is not NET's investigation store.
- `cli.py`: inspect, verify, replay, and export without network or device commands.
- `net_bridge.py`: an optional call-through to public NET APIs, with no copied NET implementation.

The buffer uses one SQLite row per atomic capture. Original input and context bytes are BLOBs; the derived manifest is stored alongside them. Reads verify the record by complete re-derivation. Export publishes a complete file using a same-directory temporary file and a no-clobber hard link. This requires a filesystem with normal SQLite locking and hard-link support; unsupported exports fail rather than silently degrade. For this v0, use a local filesystem, not a synchronized or network-mounted database directory.

## NET interface contract

Historical bridge reference: [NET commit bbbfd9b01c1f398ff4513330c8d858d2fbb0a241](https://github.com/atomtrapping/Notations-Engineering-Terminal/tree/bbbfd9b01c1f398ff4513330c8d858d2fbb0a241), which was proposed in draft PR #200 when the original core was written. Preserve that reference as the provenance of the original API seam; it is not the current paired dependency. The integrated profile pins NCP commit `d242abd94f55dc415f1919a22dcddca337fa9485` from NCP PR #224, as recorded in the [installed dependency qualification](LINK_SBC_DEVELOPER_KIT.md#installed-dependency-qualification).

Public interfaces used:

- [`ciw.control_contracts.artifact` and `validate_artifact`](https://github.com/atomtrapping/Notations-Engineering-Terminal/blob/bbbfd9b01c1f398ff4513330c8d858d2fbb0a241/src/ciw/control_contracts.py)
- [`ciw.data_sources.retain_record`](https://github.com/atomtrapping/Notations-Engineering-Terminal/blob/bbbfd9b01c1f398ff4513330c8d858d2fbb0a241/src/ciw/data_sources.py)

The GaugeLink evidence payload includes a fully revalidated manifest and base64-encoded original input/context bytes. The bridge supplies those payload bytes to NET's artifact builder, and validates the artifact against those exact bytes. The artifact metadata retains the payload as ordered base64 chunks (`payload_encoding: base64-chunks-v1`), allowing recovery without an external file path. Chunking respects NET's bounded metadata strings.

With `--format artifact`, GaugeLink returns the existing `ciw.artifact.v1` directly after native validation. This uses no data-source wrapper and retains the same complete payload. The default legacy export requires `ciw.data_sources`: NET then retains the artifact as `ciw.data-source.v1`, family `artifact`, revision 1, with no parent source. NET's own builders create its canonical hashes and seals. GaugeLink SHA256 identifiers are separate and are never asserted to equal NET content identities. NET's package version is retained for traceability; package version alone is not a source revision pin.

Compatibility checks for a core-only installation or an older NET installation
retain the explicit missing-module refusal. The pinned paired qualification is a
different profile: missing `ciw.data_sources`, a changed payload byte, or changed
physical-validation/state-admission authority fails that profile. An expected
compatibility refusal cannot satisfy paired integration.

The artifact handoff is deliberately lossless. It does not project decimal values into binary floats, convert scalar expanded uncertainty into covariance, or infer a measurement frame. A future observation-stream projection needs explicit, tested mapping and preservation evidence before it can replace this handoff.

A native data-source envelope is evidence ingress only. It does not authenticate a source, verify calibration, admit controller state, execute a work order, or establish a physical inspection result. GaugeLink performs no network synchronization in this release.

## Connection, data, and qualification

The v0 connection state is always `not_connected`, because the shipped adapters read recordings. Data can be `available` while qualification remains `unqualified`. Nominal comparisons use `within_limits`, `outside_limits`, or `not_evaluated`; acceptance is always `not_authorized`.

Calibration expiry is checked at the declared acquisition timestamp. The current time does not rewrite a historic measurement's declared interval. Certificate authenticity, accredited scope, drift, environmental suitability, and procedure approval remain outside v0.

## Future boundaries

The public Notation Link SDK should own shared NET handoff mechanics. Domain-specific adapters, instrument profiles and interpretation context belong to GaugeLink profiles. GaugeLink must not become a fork of NET or introduce separate evidence engines for the planned profiles.

Dashplate should present the same records and state distinctions. A UI action cannot create device authority; future control requires an independently authorized and qualified command boundary. No such boundary is included here.

## Threat and reliability limits

SHA256 checks catch content mismatch and stale derivations. They do not prevent an attacker with full filesystem access from replacing originals and re-deriving every hash. The buffer is unsigned and unencrypted. No credential handling, authentication, remote ingestion, arbitrary adapter loading, synchronization, retention policy, multi-user access control, or power-loss qualification is provided. Database durability relies on SQLite and the local filesystem; backups remain the operator's responsibility.

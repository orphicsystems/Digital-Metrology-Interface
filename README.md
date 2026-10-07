# GaugeLink

**Keep the instrument, connect the measurement.**

One configurable observational Link product for metrology, field evidence, machine observations and thermal/environmental evidence, using the existing shared Link runtime and NCP.

GaugeLink is an industrial tooling and instrumentation product family. Its purpose is to make complex work repeatable, measurable, and scalable while preserving the instruments that already work. Quality control is the first application: a measurement should arrive with enough context to understand where it came from, what it describes, and which decisions it can support.

The architecture is instrument-neutral. Calipers, torque tools, balances, indicators, test stands, and future instruments can each enter through explicit adapters. Support for a quantity in the software contract does not establish compatibility with a physical instrument.

## Product family

| Product | Intended role | Current status |
| --- | --- | --- |
| **GaugeLink One** | Initial handheld and desktop bridge | Software capture foundation; hardware unqualified |
| **GaugeLink Station** | Bench interface | Bounded software acquisition and NCP demonstration; hardware unqualified |
| **GaugeLink Mobile** | Shop-floor interface | Planned |
| **GaugeLink Hub** | Multi-instrument interface | Planned |
| **Dashplate** | Operator-facing interface | Planned; CLI available today |
| **NET** | Evidence, computation, provenance, and workflow | Optional public-API evidence export implemented |

GaugeLink now unifies the original GaugeLink, FieldLink, MachineLink and ThermalLink/ThermoLink roles as **four profiles of one product**. One, Station, Mobile and Hub are form factors, not separate runtimes. The metrology profile is the implemented starting point; field, machine and thermal adapters remain planned. See [the unified architecture](docs/UNIFIED_LINK.md).

The shared Link runtime owns acquisition/retention mechanics. NCP owns evidence workflows and scientific analysis; existing Kernel/MCP paths retain their safeguards. All profiles remain observational. A machine interface does not grant permission to issue commands, and host timestamps do not establish synchronized measurements.

## Market readiness

[Build and verification evidence](docs/COMPLIANCE_INCREMENT.md) records this local increment. The [Canada, US, EU and UK assessment](docs/COMPLIANCE_READINESS.md) separates binding regimes, candidate standards, engineering requirements and unresolved evidence. Hardware, electrical safety, EMC/radio, calibration and certification remain **unestablished**. Great Britain and Northern Ireland have separate routes.

```sh
gaugelink readiness --market all --profile metrology
gaugelink readiness --market eu --profile machine --output readiness.json
```

This offline report exits **2** for every current selection because release is unestablished; an exported report is not an approval. Planned profiles and unsupported control/safety/hazardous-location uses remain explicit. It needs no NET installation, opens no ports, and refuses to overwrite an export. The packaged [product catalog](src/gaugelink/product.json) records the dated scope and source links.

The [reference design and test plan](docs/REFERENCE_DESIGN_AND_TEST_PLAN.md) adds
a proposed receive-only cable, candidate components, ten native NCP simulation
cases and the safety/EMC worksheet. [Fresh verification](docs/SAFETY_EMC_INCREMENT.md)
records the Station fault-reporting fix and installed-package results. All physical
measurements remain absent; simulated PASS is limited to the declared model.

## What runs today

This v0 foundation is an installable, offline-first Python package with no runtime dependencies for its core workflow.

- Import the documented GaugeLink JSON-lines format or replay a documented GaugeLink CSV recording.
- Retain the exact source bytes and exact context bytes in an atomic local SQLite capture buffer.
- Connect each measurement to device identity, source identity, acquisition clock, part/revision/lot, and procedure/revision.
- Preserve reported decimal strings and units without implicit conversion.
- Keep calibration declarations, missing uncertainty, source semantics, and stability explicit.
- Compare a nominal value with declared inclusive limits separately from qualification and acceptance.
- Reopen and verify a capture by re-deriving its measurements from the retained originals.
- Export a self-contained evidence file, or use an installed NET package to produce a native NET data-source artifact.

The original dependency-free core below imports files. The optional [Station path](docs/STATION.md) now implements bounded receive-only acquisition through the existing Link runtime for one Mark-10 Series 5 force-text subset (numeric-plus-N, CRLF, real-time, normal polarity, 9600/8N1). It preserves native raw evidence and calls existing NCP operations. See [acquisition evidence](docs/ACQUISITION_INCREMENT.md) and [Station bounds evidence](docs/STATION_BOUNDS_INCREMENT.md) for exact dependencies, limits and remaining defects.

The [installed dependency qualification](docs/LINK_SBC_DEVELOPER_KIT.md#installed-dependency-qualification) identifies the current coherent NCP commit, paired wheels and software verification limits.

The packaged examples are synthetic; no physical gauge or electrical compatibility is established. There are no device commands, zeroing, calibration actions, machine actuation or inspection-release authority. Every core measurement remains **unqualified**, including a reading nominally within limits. Native artifact export uses the installed NCP `control_contracts` API. The preserved legacy data-source format separately requires `ciw.data_sources`; installations without that wrapper refuse it explicitly.

## Quickstart

Requires Python 3.11 or newer. From the repository root, on Linux or macOS:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
mkdir -p results

gaugelink adapters
gaugelink demo --journal results/demo.sqlite3
gaugelink list --journal results/demo.sqlite3
gaugelink verify --journal results/demo.sqlite3
```

The demo retains three simulated length readings in millimeters. Their nominal comparisons are `within_limits`, `outside_limits`, and `within_limits`. Calibration and uncertainty are unknown; the last reading's stability is also unknown. The result keeps these states separate:

```json
{
  "connection": "not_connected",
  "data": "available",
  "qualification": "unqualified"
}
```

Run the demo again against the same buffer: it returns the original capture with `created: false`, without adding duplicate measurements. Use the returned capture ID for inspection, replay, and export:

```sh
gaugelink show CAPTURE_ID --journal results/demo.sqlite3
gaugelink replay CAPTURE_ID --journal results/demo.sqlite3
gaugelink export CAPTURE_ID --journal results/demo.sqlite3 \
  --output results/evidence.json
```

Replace `CAPTURE_ID` with the full `sha256:...` value. Export refuses to overwrite an existing file. Replay verifies decoding and retained evidence; it does not take another physical measurement.

### Import a recording

```sh
gaugelink capture src/gaugelink/fixtures/readings.jsonl \
  --context src/gaugelink/fixtures/context.json \
  --journal results/jsonl.sqlite3

gaugelink capture src/gaugelink/fixtures/serial-recording.csv \
  --adapter serial-replay \
  --context src/gaugelink/fixtures/context.json \
  --journal results/replay.sqlite3
```

The CSV is GaugeLink's own replay format, not a claimed manufacturer wire protocol. Copy and edit a context file for each real source; do not relabel the packaged simulated fixture as observed. A source ID names exactly one original byte capture and context. Reusing it for changed content is refused.

See [the acquisition contract](docs/ACQUISITION.md) for fields, supported units, limits, and adapter behavior.

## Where GaugeLink ends and NET begins

```text
Instrument or existing recording
    -> explicit GaugeLink adapter
    -> original capture + measurement context + local buffer
    -> self-contained evidence
    -> NET native artifact / data-source ingress
    -> retained engineering investigation and workflow
```

GaugeLink owns passive instrument-side acquisition, interpretation, and a recoverable edge buffer. NET owns downstream evidence, computation, provenance, and workflow. GaugeLink does not copy NET's engine, investigation store, canonical hashing, or admission logic.

The optional bridge calls installed public NET APIs. NET creates and validates its own artifact and data-source envelope. The complete GaugeLink evidence is carried as an artifact payload, including the original bytes. Scalar expanded uncertainty is not fabricated into NET covariance, and unknown uncertainty is not converted into zero.

```sh
# With a compatible NET package installed separately in this environment:
gaugelink export CAPTURE_ID --journal results/demo.sqlite3 \
  --net-dataset gaugelink/demo-001 --format artifact --output results/net-artifact.json
```

The explicit `--format artifact` emits `ciw.artifact.v1` and retains the exact evidence payload. Omitting `--format` preserves the legacy `ciw.data-source.v1` wrapper with the `artifact` family, which requires the separate `ciw.data_sources` API. It does not contact a NET service, admit state, create a manufacturing decision, or qualify a device. This historical core bridge referenced the NET API in [draft PR #200](https://github.com/atomtrapping/Notations-Engineering-Terminal/pull/200), pinned in [architecture notes](docs/ARCHITECTURE.md); older NET installations without that API are refused clearly.

## Evidence and inspection boundaries

A capture hash identifies retained content. It does not authenticate a device, certify a timestamp, or establish an unbroken calibration chain. Someone who can replace all bytes and hashes can rewrite an unsigned local record. Protect and back up the buffer; this release does not provide encryption, signing, synchronization, or regulated record retention.

A nominal comparison answers whether the reported value lies between declared bounds in the exact same unit. It does not apply uncertainty guard bands or authorize acceptance. Calibration dates describe a declared interval at acquisition time; certificate identity and dates remain unverified evidence. Production acceptance requires a qualified instrument and adapter, an approved procedure and decision rule, appropriate uncertainty, trusted calibration evidence, and authorized review.

## Development

```sh
mkdir -p .work/tmp
TMPDIR="$PWD/.work/tmp" PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src tests
```

Tests exercise real parsers and SQLite transactions: unknown and expired calibration, missing uncertainty, dimensional mismatch, exact-byte retention, duplicate rejection, concurrent idempotency, re-derivation after reopen, modified evidence refusal, failed-write rollback, and atomic no-clobber export. A separate optional integration test exercises the installed NET APIs when present. Test fixtures and passing software checks do not establish physical qualification.

## Next milestones

1. Qualify one read-only physical adapter against a documented instrument protocol and retained bench captures.
2. Extend the implemented public Link SDK seam with reviewed domain profiles, without duplicating its runtime or moving private profiles into public repositories.
3. Add a Dashplate operator view with large, legible measurements and separate connection, data, calibration, and qualification states.
4. Add explicit calibration-evidence verification, approved decision rules, and a reviewed release workflow.
5. Extend from One to Station, Mobile, and Hub using the same capture and evidence contracts.

Dashplate's intended visual language combines Game Boy clarity, restrained Y2K instrumentation, and laboratory rigor. Pixel treatment belongs in headings and identity; measurements, units, and uncertainty must stay easy to read. A visual button must never grant machine authority.

## Repository and licensing

This repository is private. No software license is granted by this foundation. NET and any future dependencies retain their own license terms; importing a public interface does not assign that dependency's license to this repository.

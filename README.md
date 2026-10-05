# Notation GaugeLink

**Keep the instrument, connect the measurement.**

A retrofit measurement interface that connects existing gauges and instruments to part, process, calibration, and inspection records.

GaugeLink is an industrial tooling and instrumentation product family. Its purpose is to make complex work repeatable, measurable, and scalable while preserving the instruments that already work. Quality control is the first application: a measurement should arrive with enough context to understand where it came from, what it describes, and which decisions it can support.

The architecture is instrument-neutral. Calipers, torque tools, balances, indicators, test stands, and future instruments can each enter through explicit adapters. Support for a quantity in the software contract does not establish compatibility with a physical instrument.

## Product family

| Product | Intended role | Current status |
| --- | --- | --- |
| **GaugeLink One** | Initial handheld and desktop bridge | Software capture foundation; hardware unqualified |
| **GaugeLink Station** | Bench interface | Planned |
| **GaugeLink Mobile** | Shop-floor interface | Planned |
| **GaugeLink Hub** | Multi-instrument interface | Planned |
| **Dashplate** | Operator-facing interface | Planned; CLI available today |
| **NET** | Evidence, computation, provenance, and workflow | Optional public-API evidence export implemented |

GaugeLink belongs to the broader Notation Link family alongside MachineLink, ThermalLink, and FieldLink. The shared direction is one evidence interface with domain-specific acquisition and context. GaugeLink's implementation and instrument profiles remain in this private repository.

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

There is no live serial-port acquisition, manufacturer protocol implementation, hardware connection, device command, zeroing, calibration action, machine actuation, or inspection-release authority in this release. The packaged examples are simulated. Every v0 measurement remains **unqualified**, including a reading that is nominally within limits.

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
  --net-dataset gaugelink/demo-001 --output results/net-source.json
```

This emits `ciw.data-source.v1` with the `artifact` family. It does not contact a NET service, admit state, create a manufacturing decision, or qualify a device. The referenced NET API is currently on [draft PR #200](https://github.com/atomtrapping/Notations-Engineering-Terminal/pull/200), pinned in [architecture notes](docs/ARCHITECTURE.md); older NET installations without that API are refused clearly.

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
2. Connect the public Notation Link SDK seam without moving private GaugeLink profiles into public repositories.
3. Add a Dashplate operator view with large, legible measurements and separate connection, data, calibration, and qualification states.
4. Add explicit calibration-evidence verification, approved decision rules, and a reviewed release workflow.
5. Extend from One to Station, Mobile, and Hub using the same capture and evidence contracts.

Dashplate's intended visual language combines Game Boy clarity, restrained Y2K instrumentation, and laboratory rigor. Pixel treatment belongs in headings and identity; measurements, units, and uncertainty must stay easy to read. A visual button must never grant machine authority.

## Repository and licensing

This repository is private. No software license is granted by this foundation. NET and any future dependencies retain their own license terms; importing a public interface does not assign that dependency's license to this repository.

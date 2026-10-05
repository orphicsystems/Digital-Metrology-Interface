# Acquisition contract v1

The two shipped adapters are passive file decoders. Neither enumerates devices, opens a serial port, nor sends commands. The Python `Adapter` protocol defines `adapter_id`, `media_type`, and `parse(raw: bytes) -> list[dict]`. New physical adapters need a documented protocol, explicit transport implementation, fault behavior, and qualification evidence before claiming compatibility.

## JSON-lines readings

`gaugelink.jsonl.v1` consumes UTF-8 JSON objects, one per line. Every object must have exactly these fields:

```json
{
  "record_id": "reading-001",
  "observed_at": "2026-10-05T12:00:00Z",
  "quantity": "length",
  "value": "10.0100",
  "unit": "mm",
  "uncertainty": null,
  "stable": true
}
```

- `record_id` is unique within the capture. Identical timestamps are allowed for distinct records; identity is not inferred from time.
- `observed_at` is declared acquisition time with an explicit UTC offset. `source.clock_id` names its clock. GaugeLink's separate `recorded_at` is local retention time. Neither clock is independently verified.
- `value` is a finite decimal string, preserving displayed precision. Floats, booleans, NaN, Infinity, leading plus signs, and implicit unit conversions are rejected. Nonzero magnitudes must be between `1e-100` and `1e100`.
- `stable` is `true`, `false`, or `null` when unknown. A declaration does not prove physical settling.
- `uncertainty` is explicitly `null` when unknown. An available declaration has exactly `expanded`, `unit`, `coverage_factor`, and `basis`; the first and third are decimal strings, the unit must exactly match the reading, and basis is descriptive text. Expanded uncertainty must be nonnegative and coverage factor positive. This is a declaration, not an evaluated uncertainty budget.

Supported quantity/unit spellings:

| Quantity | Units |
| --- | --- |
| length | mm, m, um, in |
| mass | g, kg |
| force | N, kN |
| torque | N.m, N.cm, lbf.in, lbf.ft |
| temperature | degC, K |

These names establish shape and dimension compatibility only. No physical sensor driver is implied. Values and uncertainty keep their original unit; conversion belongs to a separately explicit operation.

## Serial-recording replay

`gaugelink.serial-replay.v1` consumes this exact UTF-8 CSV header:

```csv
record_id,observed_at,quantity,value,unit,stable
reading-001,2026-10-05T12:00:00Z,length,10.01,mm,true
```

The stability token is `true`, `false`, or `unknown`. Uncertainty is always unknown in this bounded CSV profile. Use the JSON-lines format to retain a supplied uncertainty declaration. This CSV is a GaugeLink interchange recording, not an implementation of Mitutoyo, Mahr, RS-232 instrument commands, USB HID, or another vendor protocol.

## Capture context

Use `src/gaugelink/fixtures/context.json` as the complete schema example. All top-level fields and nested keys are required; unknown fields are refused.

- `device.id` is required. Manufacturer, model, and serial may explicitly be null.
- `part` retains number, revision, and lot. `procedure` retains ID and revision. Null values remain unknown and block qualification.
- `source.id` names one original capture plus interpretation context. `source.semantics` must explicitly be `observed` or `simulated`. The examples are simulated. `source.clock_id` identifies the acquisition clock.
- `calibration.status` is `unknown` or `declared`. Unknown requires null certificate ID, valid-from, and valid-until. Declared requires a certificate ID and ordered, offset-aware timestamps. The interval is half-open: valid-from is included, valid-until is excluded. A declared interval is never certificate verification.
- `inspection` is null or an explicit quantity/unit/lower/upper/rule object. Only `nominal-inclusive` is implemented. A quantity or unit mismatch is retained as `not_evaluated`; no conversion is attempted.

## Bounds, failure, and identity

Each input file and context is limited to 1 MiB. A capture contains 1–1000 records, and its derived manifest must also fit in 1 MiB. Text identifiers are limited to 256 characters and cannot contain control characters. Split larger acquisitions into explicitly identified batches.

Parsing, all contract validation, and derivation complete before a capture row is inserted. Invalid or duplicate readings reject the whole batch; there is no silent partial success. SQLite transaction failure rolls back the capture. Repeating identical original bytes, context bytes, and adapter identity with the same source ID returns the existing capture and original retention time. Reusing a source ID with changed bytes or context is refused.

The capture ID binds original-byte digest, exact-context-byte digest, adapter identity, and schema. Measurement IDs bind the capture and ordered derived record, including separate comparison and qualification results. A manifest digest covers the retained manifest. These are GaugeLink content identifiers, not NET canonical identifiers, signatures, or authenticated device identities.

`replay` re-decodes and re-derives from the stored originals, then compares the whole manifest. It does not open a device, create new readings, change the original capture, or execute a NET workflow.

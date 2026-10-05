# Notations GaugeLink

**Keep the instrument, connect the measurement.**

A retrofit measurement interface that connects existing gauges and instruments to part, process, calibration, and inspection records.

GaugeLink is an industrial tooling and instrumentation product family. Its purpose is to make complex work repeatable, measurable, and scalable while preserving the instruments that already work. Quality control is the first application; the architecture is intended to support calipers, torque tools, balances, indicators, test stands, and future instruments through explicit adapters.

## Product family

- **GaugeLink One:** the initial handheld and desktop bridge.
- **GaugeLink Station:** a planned bench interface.
- **GaugeLink Mobile:** a planned shop-floor interface.
- **GaugeLink Hub:** a planned multi-instrument interface.
- **Dashplate:** the operator-facing interface, with clear measurements and separate connection, data, and qualification states.
- **NET:** the underlying evidence, computation, provenance, and workflow foundation.

GaugeLink owns instrument-side acquisition and a local capture buffer. NET owns downstream engineering evidence and workflow. Connecting a device, receiving data, comparing a value with limits, and qualifying an inspection are distinct events.

## Foundation in progress

The first software slice is an offline-first capture core and command-line workflow: retain original captures, identify devices and measurements, attach part/revision/lot/procedure context, expose unknown calibration and uncertainty, replay records, and export evidence for NET.

The initial supported sources will be explicitly documented fixture files and serial-recording replay. Physical protocol compatibility, calibration validity, inspection qualification, live device control, and production readiness require separate implementation and evidence. No hardware compatibility is claimed by this repository's initial bootstrap.

## Development principles

- Keep original bytes and the context used to interpret them.
- Preserve quantity meaning, units, timestamps, provenance, and missing information.
- Separate measurement records, nominal limit comparisons, and qualification.
- Keep device commands and machine authority outside passive acquisition.
- Use legible numeric text and restrained retro-digital cues in future Dashplate work.
- Keep this repository private. No software license is granted by this initial bootstrap.

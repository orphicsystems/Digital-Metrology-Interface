# Digital Metrology Interface

Read-only instrument acquisition and retained measurement context.

Developed by **Notation Systems Inc.**

[Development status](#development-status) · [System boundary](#system-boundary) · [Software evaluation](#software-evaluation) · [Technical assessment](#technical-assessment) · [Integration](#integration)

## Purpose and intended use

**GaugeLink** is a configurable measurement-interface project for receiving readings from supported instruments and retaining the source data, instrument configuration, and engineering context needed for subsequent analysis.

The first hardware configuration under development is a low-voltage, wired interface to an existing force gauge for supervised benchtop engineering work. It is intended for observation and recording, not machine actuation, a safety function, medical use, or vehicle installation. Exact hardware compatibility and the supplied-product configuration remain to be established.

Component inspection, polymer-part investigations, laboratory measurements, and manufacturing studies are intended applications. Suitability for any one of these applications depends on the instrument, interface, fixture, procedure, environment, uncertainty requirements, and decision rule—not on connectivity alone.

<a id="foundation-in-progress"></a>

## Development status

**Repository review: 7 October 2026.** The default branch and the executable development work are different review objects.

| Reference | What is available |
| --- | --- |
| [`main` baseline `d5466a6`](https://github.com/atomtrapping/Notations-GaugeLink/commit/d5466a6e58ddf699e4992da24cf5f68036f9bf79) | This repository overview. The reviewed default branch does not contain the Python implementation or an installable package. |
| [Draft station PR #5](https://github.com/atomtrapping/Notations-GaugeLink/pull/5), reviewed head `7cd95b0` | Finite-run preparation, acquisition orchestration, existing NCP/NET analysis, local Dashplate reporting, retained inspection, and raw-byte restoration, building on the earlier capture core and Link adapter. |
| [Configuration 001 station guide at the reviewed revision](https://github.com/atomtrapping/Notations-GaugeLink/blob/7cd95b0a76a2b729c3d19496337d6c918b1bc7b6/docs/STATION.md) | Commands, source format, retained-file layout, recovery semantics, and package/dependency qualification procedure. |

The station development record describes executed software tests and Linux pseudo-terminal demonstrations with **synthetic force records**. Those are not observations from a physical gauge. Its integrated verification used a retained local NCP/NET candidate and an explicitly identified development dependency environment; the unchanged exact-pin release gate remained blocked. It is not evidence of a released, combined-qualified product.

A working acquisition implementation in a draft branch should not be described as absent. Equally, its presence does not make it available from `main` or establish electrical compatibility, instrument calibration, product safety, EMC performance, or inspection qualification.

<a id="development-principles"></a>

## System boundary

```text
Supported instrument output / identified recording
                       |
                       v
GaugeLink profile + explicit acquisition configuration
                       |
                       v
Original bytes + context + bounded local retention
                       |
                       v
Existing Link / NCP native interface
                       |
                       v
Registered analysis + retained results + separate review
                       |
                       v
CLI / local Dashplate / supported downstream agent interface
```

| Element | Responsibility |
| --- | --- |
| **Instrument and fixture** | Establish the physical measurement arrangement. The instrument produces indicated readings; the fixture, mounting, environment, and procedure remain part of the measurement problem. |
| **GaugeLink profile** | Define the supported output subset, parsing rules, acquisition settings, and required context. A software profile is not evidence of electrical compatibility. |
| **Capture path** | Retain original received bytes and interpretation context; expose incomplete, malformed, or absent data rather than silently manufacturing a valid reading. |
| **Shared Link runtime** | Supply common acquisition/retention infrastructure used by the integrated product path. GaugeLink consumes this substrate rather than replacing NCP's execution or evidence systems. |
| **NCP scientific operations** | Perform explicitly selected correction, model computation, covariance handling where supported, and separate numerical review. These responsibilities do not move into the instrument adapter. |
| **Operator presentation** | Distinguish connection, data availability, analysis outcome, and qualification. Dashplate displays retained results; it does not authorize equipment operation or part release. |

The earlier dependency-free capture core and its local buffer remain a separate supported development path. Its own JSON-lines and CSV replay formats must not be confused with a manufacturer's wire protocol or with the shared Link transport.

## Initial instrument profile

The reviewed **Configuration 001** is a narrow Mark-10 Series 5 text-output profile: numeric values with `N` units, CRLF framing, normal signed real-time output, and declared 9600-baud/8N1 serial settings. These are the software profile's settings, not a claim that every Series 5 instrument, cable, firmware revision, or USB/serial adapter is supported.

The integrated capture command uses an explicitly selected port, finite acquisition duration, and an explicit read grant. It adds no polling, tare, zeroing, calibration command, automatic reconnect, or machine actuation. Software receive-only behavior does not establish electrical isolation, pin compatibility, or absence of control-line effects in an assembled interface.

Preserve host receipt timestamps as host receipt timestamps; they are not instrument acquisition times. Unknown uncertainty remains unknown. Repeated equal readings are not necessarily duplicates, and retained byte counts do not establish that every physical sample reached the host.

## Software evaluation

The following commands apply to the reviewed **development implementation**, not to the overview-only default branch. Use Linux, the selected GaugeLink revision, and the explicitly compatible NCP/NET package identified in the [station guide](https://github.com/atomtrapping/Notations-GaugeLink/blob/7cd95b0a76a2b729c3d19496337d6c918b1bc7b6/docs/STATION.md). Do not assume that installing the NCP default branch supplies the station's dependency closure.

```sh
python -m gaugelink station demo --output-dir station-demo
python -m gaugelink station inspect station-demo
python -m gaugelink station restore-raw station-demo --output received.bin
```

The demo sends synthetic records through a Linux pseudo-terminal and the existing receive-only transport/Link/NCP path. Review `station-demo/analysis/dashplate.html`, the retained capture, and the restored bytes together. Use fresh output paths.

The documented scenarios also include an outside-limit result, malformed input, and no data. A complete analysis may retain an out-of-limit result. Malformed or empty input must remain visible without becoming a fabricated measurement. The station guide documents exit codes and the files expected for each outcome.

Recovery after a closed capture must reuse that capture rather than reopen the instrument. Repeated inspection of completed analysis must not create another scientific execution. An explicitly requested analysis retry uses a fresh output destination and fresh native execution occurrences. These are software lifecycle properties, not additional physical experiments.

## Technical assessment

An institutional evaluation, customer trial, or integration review should identify the exact article and intended use before interpreting software results as evidence about a physical system.

| Review area | Required configuration or evidence |
| --- | --- |
| **Supplied article** | Gauge model/capacity and serial, reported firmware, interface board and revision, cable/pinout, host, power supply, enclosure, and any radio capability. Distinguish included items from external equipment. |
| **Electrical interface** | Voltage levels, grounding/isolation strategy, connectors, protection, power behavior, and relevant host/interface effects. Establish compatibility before connecting hardware. |
| **Acquisition fidelity** | Original readings/bytes, parser behavior, framing, timing origin, interruptions, detected errors, and the limits of completeness/corruption detection. |
| **Measurement performance** | Reference method and calibration evidence, range, resolution, repeatability, environmental conditions, fixture effects, and a suitable uncertainty budget. |
| **Decision support** | Part/revision/lot, procedure, predeclared limits and decision rule, qualified review, and explicit disposition authority. |
| **Safety and EMC** | Intended jurisdiction, applicable standards and editions as determined through scope review, test configuration, performance criteria, and actual assessment reports. Software fault injection is not an EMC or safety test. |
| **Installation and reproducibility** | Exact source/package identities, dependency closure, host platform, retained records, recovery behavior, and results from the actual integrated installation. |

The product definition may be used for pre-compliance discussion of the IEC 61010 and IEC 61326 families; this is a scope-review topic, not a statement of applicability or conformity. This README makes no certification or accredited-calibration claim and does not represent a laboratory's endorsement.

Connection, valid decoding, a nominal tolerance comparison, numerical verification, metrological qualification, and product conformity are separate outcomes. Neither a passing arithmetic audit nor a report marked complete authorizes release of a part or instrument.

## Integration

[Notations Control Protocol](https://github.com/atomtrapping/Notations-Control-Protocol) is the downstream engineering environment. Integrators should identify the producer and consumer revisions together, use their existing native interfaces, and verify at least one normal and one refused/insufficient-evidence journey through the actual installed pair.

Retain source bytes, declared instrument identity, acquisition settings, procedure, and available part/revision/material-lot/fixture context. Keep measured, simulated, replayed, and derived information distinguishable. Corrections and representation changes must retain their source references and remain explicit computational operations.

A polymer enclosure, instrument mount, or test fixture is a separately specified physical component. Its material, geometry, manufacturing revision, and relevant environmental/mechanical behavior need their own design and validation records; the acquisition software does not establish those properties.

Agent access belongs to the existing downstream MCP boundary. An agent can inspect permitted retained information or request an explicitly authorized operation; neither the request nor the interface grants device-control, calibration, disclosure, or disposition authority.

<a id="product-family"></a>

## Development direction

The next physical milestone is one documented and characterized read-only instrument/interface configuration with retained bench evidence. Additional instrument adapters, original sensor modules, and broader measurement workflows require their own requirements and validation.

The earlier One, Station, Mobile, and Hub names describe form-factor/workflow directions, not a released hardware catalogue. The station software path is implemented in the cited draft; it must not be conflated with a qualified bench product. Additional instruments and form factors should extend the shared contracts rather than introduce parallel runtimes.

## Repository access and licensing

This repository is private. No software licence is granted by this README. Existing licences and any valid written permissions remain controlling; NCP and other dependencies retain their own terms.

Retained captures and reports can contain customer, process, or instrument information. A local record or content hash is not an encryption, authenticity, or confidentiality guarantee. Review access, retention, and disclosure permissions before sharing data or exposing it through a service or agent interface.

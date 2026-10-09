# GaugeLink: one observational product, four profiles

Decision recorded 2026-10-07 from the user's recovered architecture and naming
direction. GaugeLink is the unified product name. FieldLink, MachineLink and
ThermalLink/ThermoLink are historical profile names, not separate runtime or
product projects. One, Station, Mobile and Hub describe possible form factors;
they do not define independent data architectures.

```text
Metrology       Field         Machine        Thermal/environment
     \            |              |                /
      +------ GaugeLink explicit profiles -------+
                             |
                existing common Link runtime
           acquisition / configuration / identity
             original bytes / timing / retention
                             |
                            NCP
             evidence / investigation / computation
                inspection / reporting / review
                             |
                  existing Kernel + MCP facade
```

This is a product consolidation, not a claim that a single port, board or cable
can connect safely to every instrument. Hardware variants need explicit ratings,
connector/pinout definitions, isolation and configuration-specific qualification.
No automatic protocol detection, arbitrary driver loading or shared universal
measurement schema is introduced.

## Implemented and planned profiles

The packaged [product catalog](../src/gaugelink/product.json) is the current
machine-readable scope inventory; `gaugelink readiness --profile PROFILE`
exposes it offline. It is planning metadata, not an executable adapter registry.

| Profile | Current implementation | Evidence to preserve when extending it |
| --- | --- | --- |
| `metrology` | Core file imports; Series 5 force-text subset via shared Link/Station, software tested only | Raw bytes, exact instrument/settings declarations, calibration references, part/procedure and timing provenance |
| `field` | Planned; no GNSS, laser or image adapter implemented | Position and its quality, CRS/datum/axis order/units/height reference, asset, image originals, instrument and distinct source/host times |
| `machine` | Planned; no Modbus, RS-485, PLC/CNC or DAQ adapter implemented | Documented protocol/register map, scaling/endian, sequence/quality, source/configuration identity and source/host time |
| `thermal` | Planned; no thermal-camera or environmental adapter implemented | Native radiometric data, environment, location/asset, method parameters and calibration; preserve rendered images as distinct derived views |

The existing `GaugeLink` persona and all saved profile/capture identifiers remain
unchanged. Renaming a product must not invalidate retained evidence. Future
profile implementation must map through the existing Link/NCP contracts with
their owners; planned metadata above is not proof those contracts already carry
all spatial or radiometric fields. Extend an authoritative native contract only
when needed and reviewed, rather than creating a parallel envelope.

## Authority and timing

All profiles observe. NCP receives evidence and performs scientific computation;
it does not gain machine-command authority by receiving a Link observation.
GaugeLink cannot tare, reset, set a temperature, move a machine, start a laser,
acknowledge an alarm, write PLC registers or act as a safety function.

The current Series 5 transport is genuinely receive-only at the tested software
boundary. Many protocols described as "read-only", including Modbus register
reads, still transmit requests on the wire. Such a profile needs a separately
reviewed and explicitly authorized request path, address/function/rate allowlist,
loading analysis and tests proving no command writes. It cannot reuse the
current receive-only label. No such path is implemented or authorized here.

"Synchronized observations" is a future requirement, not current capability.
Host receipt time is not sample time. GNSS presence alone would not establish
the timing of a separate measurement. Preserve original clocks and unknown
latency/uncertainty; NCP must not silently align streams or assume independent
samples. Repeated equal readings remain separate records when they have separate
transport identity.

## Admission criteria for the next adapter

1. Freeze one instrument, protocol subset and supplied electrical interface.
   Use official vendor documentation and record unresolved facts.
2. Review its data-only authority, acquisition bounds, source timing and failure
   behavior with the shared Link owner. For request-based reads, stop at the
   design boundary until the separate transmit authority is approved.
3. Supply retained valid, malformed/interrupted and insufficient-context fixtures.
   Keep synthetic origin explicit and preserve rejected bytes.
4. Map instrument/context into existing NCP operations. NCP owns correction,
   transformation, uncertainty, synchronization and decision rules.
5. Prove source-to-wheel identity, installed consumer compatibility, bounded
   behavior and no unintended writes. Then perform separately authorized physical
   validation on the identified chain.
6. Reopen the [market assessment](COMPLIANCE_READINESS.md) for new ports, cables,
   radio, laser, battery, environment, safety reliance or supplied components.

First implementation priority remains the force-gauge chain's real-device and
electrical qualification. The catalog makes the expansion coherent without
pretending the three planned profiles have been built. The original sensor-board
and polymer-component research workloads remain separate approved work.

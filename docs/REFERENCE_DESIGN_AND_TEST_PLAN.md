# GaugeLink reference design and simulated verification

Design revision **GL-RX-CANDIDATE-1**, 2026-10-07. User confirmed that no unit is
assembled and authorized local prototype/NCP/MCP simulation. This package completes
the current reference interconnect and software test preparation. It is not a
manufacturing release, finished component-level electrical design or IEC certificate.
Unresolved component integration and laboratory decisions are listed explicitly.

## Implementable boundary

One supervised, ordinary-location, indoor metrology variant; local evidence storage;
external low-voltage supply; no actuation or protective function. The first interface
is the supported Mark-10 Series 5 scalar text subset. Field, machine and thermal
remain profiles of the same GaugeLink architecture, with separate future adapters
and assessments. Do not apply this force-gauge cable to their connectors.

```mermaid
flowchart LR
    G[Proposed Series 5 gauge] -->|HD15 contact 4 to DB9 contact 2| C[Two-conductor RX cable]
    C --> A[Proposed isolated USB RS-232 adapter]
    A -->|USB via OTG| P[Proposed Pi Zero 2 W]
    S[External 5 V supply] --> P
    P --> L[Existing shared Link retention]
    L --> N[Existing NCP analysis and read-only MCP]
```

The second conductor is signal return. USB between host and adapter remains a
bidirectional protocol; removing the gauge-side transmit conductor is the proposed
physical command boundary. Host GPIO never connects to RS-232. No new MCU/AFE PCB,
battery pack or radio integration is designed here.

## Candidate bill of materials and design decisions

All entries are **proposed**, with actual manufacturer records, serials, revisions,
calibrations and supplier approvals unestablished. Do not use this table as an
installed inventory or a purchasing authorization.

| Ref | Qty | Proposed selection | Integration decision / remaining evidence |
| --- | --- | --- | --- |
| HOST1 | 1 | Raspberry Pi Zero 2 W, matching existing local enclosure model | Linux/ARM, kernel and USB driver qualification outstanding; fitted radio remains in regulatory scope review |
| PSU1 | 1 | Official Raspberry Pi 12.5 W micro-USB supply, destination-specific plug variant | Exact ordering code and approvals to be frozen; power enters PWR IN only; obtain supply documentation and assess final assembly |
| IF1 | 1 | Moxa UPort 1150I, externally mounted | Candidate USB-to-RS-232 isolation interface; mode must be RS232 and retained in configuration review; ARM driver compatibility unverified |
| USB1 | 1 set | Micro-USB OTG host adapter plus USB A-to-B cable | Proposed total length <=0.5 m; freeze part numbers, shielding and current capability; no Y cable or unreviewed powered hub |
| CAB1 | 1 | Custom HD15 male to DB9 female two-conductor receive cable | Proposed length 0.5 m, stranded pair; exact connector/contact/wire/backshell materials and retention unresolved; contact drawing below is authoritative for this candidate |
| ENC1 | 1 set | Existing `hardware/enclosure.py` base/lid/cable keeper | Pi-only geometry candidate. IF1 stays outside; no enclosure/IP/flame/temperature/strain-relief rating |
| MEDIA1 | 1 | microSD, capacity/endurance to be selected against retention workload | Freeze storage image and media ID; power-loss and full-disk validation needed |
| INST1 | external | Compatible Mark-10 Series 5 force gauge | Exact capacity, model, firmware, serial, calibration, procedure and actual output settings unknown |

The Pi publisher recommends its micro-USB supply and documents the board;
these are supplier design inputs, not GaugeLink qualification.
[Pi product page](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/),
[power guidance](https://www.raspberrypi.com/documentation/computers/getting-started.html),
[board drawing](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-product-brief.pdf).

IF1 supplier values: 5 VDC, 260 mA, 52 x 80 x 22 mm, 0–55 degrees C and advertised
2 kV optical isolation. Its 22 mm height already exceeds the existing enclosure's
20 mm outer body height: internal mounting is rejected. The listed isolation value
does not establish working voltage, creepage, reinforced insulation, measurement
category or a complete protective barrier. Obtain the relevant construction/report
conditions before assigning any such rating. Final host power margin, inrush and
temperature remain unmeasured. [Moxa product data](https://www.moxa.com/en/products/industrial-edge-connectivity/usb-to-serial-converters-usb-hubs/usb-to-serial-converters/uport-1100-series/uport-1150i).

## CAB1 interconnect and grounding review

These are contact numbers, **not** an assembly-side drawing. Before manufacture,
create a connector-specific mating/solder view with keyed orientation and verify
it against the purchased connectors. No stock fully populated serial cable is
substitutable without a new review.

| Net | Gauge HD15 | Adapter DB9 | Purpose |
| --- | --- | --- | --- |
| DATA_RX | 4, output | 2, RS232 input | Gauge to receiver only |
| SIGNAL_RETURN | 1 | 5 | Isolated serial-side return |
| Unpopulated | Every other contact | Every other contact | No command, handshake, trigger, analog or power connection |

Gauge contact 3 is an input and contact 5 carries +12 V; neither is populated.
Source: [Series 5 manual, section 9.5 / printed page 20](https://mark-10.com/downloads/product-downloads/manualSeries5.pdf).
Adapter contact 2 changes function in RS422/4-wire RS485 mode. RS232 selection is
a required setup condition; the application does not send configuration commands.
Source: [Moxa manual, section 3 / PDF page 42](https://www.moxa.com/Moxa/media/PDIM/S100000385/moxa-uport-1000-series-manual-9.0.pdf).

The ideal model leaves shells, shield and host ground unconnected. This is an
explicit model assumption, not proof of internal bonding. Resolve the actual
connector-shell/USB-shield path and a documented shield termination design with
the isolation and EMC review. Do not add a bond across the isolation boundary
merely to improve an emissions result. Maintain separation from external high
energy circuits; this candidate is not a CAT-rated electrical measurement input.

Proposed trial environment: dry, indoor, supervised bench, 10–35 degrees C,
noncondensing, altitude <=2000 m, no exposed hazardous-live connections. These are
conservative *trial restrictions*, not tested product ratings or an IEC classification.
The assessor must establish pollution degree, overvoltage/working-voltage assumptions,
insulation construction and actual port energy from the complete configuration.

## Local simulations and what they establish

`hardware/reference-rx-cable.json` is a small design fixture; it does not introduce a
new measurement schema. `scripts/check_reference_design.py` evaluates ideal conductor
connectivity and supplies synthetic counts to the existing `ciw.hardware-request.v1`.
The existing NCP `hardware.assess.v1` owns comparisons and native evidence records.

| Case | Required NCP result | Reason |
| --- | --- | --- |
| Nominal two-wire cable | PASS | No declared ideal-topology violations |
| Added transmit conductor | FAIL | Command path and forbidden contacts |
| +12 V-to-data short | FAIL | Power contact reaches data net |
| Signal-to-return short | FAIL | Data and return share a conductive path |
| Shield/host-ground bypass | FAIL | Cross-domain conductive bridge |
| Open data conductor | FAIL | Missing data path |
| Open return conductor | FAIL | Missing return path |
| Wrong interface mode | FAIL | Receive-only assumption invalid |
| Swapped contacts | FAIL | Intended data and return paths absent |
| Missing physical evidence | INDETERMINATE | No safety, EMC, measured continuity or installed-configuration observations |

Each run retains original request bytes, model content identity, source=`synthetic`,
individual checks, HTML, read-only inspection and replay with fresh occurrence IDs.
No circuit simulator, field solver or empirical component model is claimed. The
graph has no impedance, leakage, voltage, timing, thermal or radiation behavior;
it cannot predict safety margins or IEC immunity/emissions performance. The existing
NCP hardware workflow compares imported observations. Its provider catalog
distinguishes capability declarations from executable provider bindings; neither
a declaration nor this ideal conductor model supplies a physical test result.

The separate Station fault tests use the actual shared receiver, journal and NCP
analysis with a controlled Windows OS seam. They cover bounded stop, restoration
failure, EOF, I/O failure, idle timeout and cancellation. Inspection exposes
`transport_health`; CLI returns 2 for FAULT/INTERRUPTED even when native analysis
completed. It preserves original evidence and does not retry or reopen a device.
The installed three-case acquisition demonstration also exercises read-only MCP,
refuses execution and restores exact bytes. Neither test applies physical EMC stress.

## Safety and EMC test preparation

IEC 61010-1 and IEC 61326-1 are the primary candidate families for this intended
measurement product. National adoptions, particulars and legal routes remain
conditional on supplied boundary and market. IEC publication alone does not
establish the European harmonised or GB designated edition.

Public catalog input: [IEC 61010-1](https://webstore.iec.ch/en/publication/4279),
[IEC 61326-1:2020](https://webstore.iec.ch/en/publication/62793).
The Commission's dated EMC summary lists EN 61326-1:2013. The legally relevant OJ
communication and amending decisions must be read together; a newer IEC/EN edition
must not silently replace a listed edition in a conformity claim.
[Commission EMC references](https://single-market-economy.ec.europa.eu/single-market/goods/european-standards/harmonised-standards/electromagnetic-compatibility-emc_en).

The 2023/2723 LVD decision includes EN 61010-1:2010 with A1:2019 and its corrigendum.
The LVD summary page warns it is not maintained from April 2025. A later EUR-Lex
consolidation dated 2026-04-30 was located, but its English body was inaccessible
in this review; final current-edition checking remains open. No presumption of
conformity is claimed. [Commission LVD references](https://single-market-economy.ec.europa.eu/single-market/goods/european-standards/harmonised-standards/low-voltage-lvd_en),
[dated EUR-Lex consolidation](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02023D2723-20260430).
Only public metadata/legal listings were used; no restricted normative test clauses
or numeric IEC test levels were synthesized. Canada/US/GB/NI routes remain in
[the market applicability file](COMPLIANCE_READINESS.md).

Prepare one configuration-controlled DUT file before testing: final BOM/revisions,
port/net drawings, material evidence, supply reports, radio state/antenna, firmware,
OS/driver/package identities, label/instructions draft and intended installations.
Identify worst-case supported cable lengths, supply/host loads and active ports.
For the current candidate the gauge and USB adapter remain separate units; assess
the complete supplied combination and representative peripheral arrangement.

| ID | Prepared verification | Instrumentation / acceptance decision still needed |
| --- | --- | --- |
| P01 | De-energized connector continuity, unintended contact paths and shield/ground mapping | Approved fixture/procedure, actual contact drawings, meter identity; compare against reviewed interconnect |
| P02 | Supply/USB budget, startup, normal and fault heating, accessible energy | Frozen PSU and loads; measured rail/current/temperature; assessor-selected normal/single-fault conditions and limits |
| P03 | Insulation/barrier and protective construction review | Supplier reports, working voltages, spacing/materials, insulation type; assessor selects applicable tests and levels |
| P04 | Mechanical handling, cable retention, accessible parts, enclosure material/ventilation | Final construction, intended environment and assessor-selected conditions; existing CAD checks establish geometry only |
| E01 | Conducted/radiated emissions of representative complete configuration | Lab defines class, ports, bandwidth/detectors, setup, limits and measurement uncertainty |
| E02 | ESD immunity at accessible locations | Lab selects points, polarities, application count/level and required performance criterion |
| E03 | Radiated/conducted RF immunity | Lab selects ports, frequencies, modulation, dwell, level and criterion; independently monitor gauge source and stored observations |
| E04 | EFT/burst and surge where applicable to selected ports/installations | Lab decides applicability, coupling/decoupling and levels; no improvised injection into low-voltage hardware |
| E05 | Supply interruptions/voltage disturbances and other applicable immunity phenomena | Lab selects applicable DC/AC test methods; power-loss retention, stop/restart state and no automatic reacquisition monitored |
| F01 | Exact output and time/force comparison against independent reference | Actual gauge capacity/settings, traceability and uncertainty budget; NCP computes, GaugeLink retains source |

The reusable worksheet is `hardware/test-preparation.csv`. Every physical result
starts NOT_RUN with empty measurement, limit and report fields. Empty fields must
not be interpreted as zero, exemption or pass. This is intake/test preparation,
not a clause-complete certification test program; the assessor supplies that program.

Proposed software observations throughout immunity tests: exact received-byte
retention; visible refusal of malformed records; no device commands; termination
and restoration status; explicit operator restart after fault; preserved prior
valid evidence without claiming it describes the interruption. Compare against
an independent reference stream because a corrupted but syntactically valid scalar
can escape the parser. Source sequencing/checksums are absent; complete loss/corruption
detection and numeric accuracy under stress are not established. Trial capture
settings should include explicit duration/byte/record bounds and idle timeout;
the laboratory must agree allowable degradation and recovery per phenomenon.

Any change to cable, connector bonding, adapter mode, PSU, host, enclosure, radio,
software/driver or use environment triggers configuration revision and an affected
test review. Future field/thermal/machine adapters need their own source retention,
parser/transport fixtures, electrical restrictions and standards scope assessment.

## Reproduce locally

Use the isolated installed environment and exact NET wheel in the increment report.
Run into a new directory; originals are never overwritten:

```text
python -I scripts/check_reference_design.py --net-wheel PATH_TO_RETAINED_NET_WHEEL --output-dir NEW_OUTPUT_DIRECTORY
```

Open a case's `report.html`; use existing `net hardware inspect CASE/run` and
`net hardware replay CASE/run --output-dir NEW_REPLAY_DIRECTORY`. A nominal ideal
topology PASS is not permission to mark the product compliant. The missing-physical
case must remain INDETERMINATE until actual evidence is supplied through a separate,
truthfully identified investigation. CSA intake remains prepared and unsent.

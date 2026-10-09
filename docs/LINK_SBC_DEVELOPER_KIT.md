# GaugeLink One SBC developer-kit candidate

This additive application uses the separately installed public NET Link SDK.
The earlier GaugeLink v0 CLI, records and journal remain unchanged. The new path
uses NET's existing Link Journal rather than copying its implementation or
creating a second buffer. This repository and these product designs stay private.
No licence is added, and private repository status does not waive upstream
licence obligations. Review the actual combined distribution before shipment.

## What is executable

`python -m gaugelink.link_sdk prepare` creates an exact host-reviewed profile:
bridge/device identity, instrument identity and operator-reported firmware,
original procedure bytes, part/lot/procedure context and the installed NET
implementation fingerprint. A profile cannot grant physical qualification.
`capture` requires explicit read approval and uses the public Linux TTY receiver.
Changed application/SDK bytes require preparation and review of a new profile.

The first narrow application is the documented Mark-10 Series 5 numeric output
with `N` units, CRLF termination, normal signed polarity, real-time mode and
9600 baud / 8N1. It is not the gauge's full command language. The operator must
verify the actual settings on the instrument and arrange output at a complete
message boundary. The code does not query configuration, zero the gauge, start
a test, change units, energize a fixture or send any gauge command bytes.
Operator-declared serial/firmware/settings are not device authentication.

The manufacturer's [Series 5 guide](https://mark-10.com/downloads/product-downloads/manualSeries5.pdf)
sections 9.1, 9.2 and 9.7 describe serial setup, DATA-key transmission and data
formatting. Only that documented output subset informs this profile. Linux
USB-chipset support, electrical wiring, each gauge capacity/firmware and real
measurement behavior remain unqualified. No manufacturer endorsement is implied.

```sh
python -m gaugelink.link_sdk prepare --device-id GL-DEV-001 \
  --instrument-id GAUGE-001 --serial OPERATOR-RECORDED-SERIAL \
  --reported-firmware OPERATOR-RECORDED-VERSION --hardware-revision sbc-prototype \
  --procedure procedure.txt --context context.json --output profile.json

python -m gaugelink.link_sdk capture profile.json /dev/ttyUSB0 \
  --duration 10 --idle-timeout 2 --max-bytes 8192 --max-chunks 64 \
  --max-records 32 --allow-read --output-dir capture-001
```

The acquisition-integrity increment requires the separately reviewed shared Link
`acquisition_limits`/bounded receiver patch identified in
[the verification note](ACQUISITION_INCREMENT.md). Older Link packages fail the
dependency check explicitly. Duration is in (0, 3600] seconds, bytes 1..8192,
chunks 1..128 (default 64), and CRLF records 1..32 (default 32). Optional idle
timeout is in (0, 3600] seconds; its default is disabled, leaving duration as the
timeout. The first reached bound ends reception. A record counter counts CRLF
delimiters, including malformed records, rather than accepted force readings.
No bytes following the selected record/byte boundary are read and discarded.
With a record limit enabled, reads may be smaller than the shared 256-byte ceiling;
fragmentation can reach the chunk budget before the record budget.

The Python API additionally accepts a host-owned `cancelled` callable returning a
boolean. Cancellation and Ctrl-C during polling/read return `CANCELLED`; an idle
timeout returns `IDLE_TIMEOUT`; reaching the delimiter limit returns
`RECORD_BOUND_REACHED`. Existing duration, size, EOF and read-error outcomes stay
distinct. Committed incomplete suffixes stay raw. Receipt `acquisition` records
the selected limits and delimiter count; it is additive to the native serial
receipt, not hardware attestation. Older receipts remain inspectable.

Polling checks cancellation at intervals no longer than 0.1 seconds; OS scheduling,
read/SQLite latency and cleanup are additional. This is not a real-time deadline
guarantee. Interrupting initialization or a database commit can leave a partial
job without a final receipt; retained files must be inspected, not reacquired by
automatic retry. Terminal restoration failure is reported. Receive-only means
no application TX/poll/reset/tare/calibration commands, not electrical isolation.

`context.json` uses the existing NET Link CONTEXT_FIELDS, each explicitly null
when unknown. No identifiers are invented. All destinations must be new. The
result contains profile.json, outbox.sqlite and receipt.json; capture.json is
created only when at least one observation was retained. An empty recording
retains its receipt and does not manufacture a measurement. A capture error
may leave an incomplete job with its committed prefix, never an automatic retry.

The public `net link sync` performs explicit local cache-to-cache delivery.
`net link study` then consumes the original capture with a supplied, reviewed
calibration/model request. It decodes original bytes, applies declared affine
corrections with full joint covariance, runs the mean model and an independent
arithmetic audit through the existing NET DAG/Session. Its existing MCP service
allows read-only inspection; there is no new agent or physical authority.

## Reference assembly, not a released electrical design

Use an existing Linux computer first. The compact enclosure candidate targets
Raspberry Pi Zero 2 W as an optional SBC, not a custom MCU board. ARM execution
has not been tested. The public Link v1 C codec is not a complete MCU firmware
image and must not be described as flashed firmware.

| Item | Candidate role | Qualification required |
| --- | --- | --- |
| Pi Zero 2 W and suitable microSD | SBC host with persistent local storage | OS/runtime/ARM, storage power-loss and sustained capture tests |
| Approved external regulated 5 V supply | Supply the SBC through its power port | Actual cable/current/temperature and installation suitability |
| Micro-USB OTG host adapter | Connect the selected USB serial adapter | USB enumeration and power budget on the actual SBC |
| Documented instrument cable and isolated USB-to-RS-232 interface | Receive the gauge's output | Pinout, voltage, isolation, protection, chipset and RX-only wiring review |
| Serviceable printed enclosure and hardware | Hold the SBC and protect handling | Fit, tolerances, cable retention, ventilation and temperature tests |
| Gauge, appropriate fixture and independent reference | Bench validation | Applicable procedure, range, uncertainty and calibration evidence |

The Pi publisher's [product brief](https://datasheets.raspberrypi.com/rpizero2/raspberry-pi-zero-2-w-product-brief.pdf)
provides a 65 x 30 mm outline and mounting drawing (page 4). The board uses
micro-USB, not USB-C. Its supply/ventilation warnings remain applicable; this
assembly does not inherit an enclosure rating or new safety certification.
A custom USB-C/battery/AFE PCB is deliberately NOT delivered by this candidate.

Proposed interconnect:

```
Gauge's documented data output
        -> reviewed OEM cable / RX-only isolation boundary
        -> selected USB serial receiver
        -> USB OTG host port on SBC

Approved external supply -> SBC power input
SBC -> microSD local Link outbox -> explicit NET import/sync
```

Do not connect RS-232 levels to MCU GPIO. No high voltage, motor drive, force
actuator or battery-pack modification is part of this prototype. USB connection
and TTY open/configuration can affect control lines even though the application
sends zero command bytes. The interface must be checked independently before
connecting an instrument. The drawing is a block-level interconnect requirement,
not a component-level protection schematic or certification report.

## Enclosure generation

```sh
python -m pip install cadquery==2.8.0 trimesh
python hardware/enclosure.py --output-dir enclosure-candidate
```

The authoring model generates base/lid/cable-keeper STEP and STL files and a
geometry receipt. Body 90 x 52 x 20 mm; wall/floor 2.4 mm; board mounting centres
58 x 23 mm derived from the publisher drawing. Hole clearances, cable opening,
standoffs, material, fastening and print tolerances are prototype assumptions.
The cable keeper is a separate bench accessory, not a tested strain-relief
assembly. The checks establish valid solids, positive volume, watertight meshes
and no base/lid overlap at the proposed lid position only. They do not prove fit,
print strength, thermal performance, ingress protection, flame or drop ratings.

## Acceptance before an external developer receives hardware

Retain evidence for the exact board/OS, power supply, adapter/cable, gauge/model/
firmware, output settings and procedure. Check electrical levels and unintended
line effects; compare original bytes to independently observed gauge output;
exercise disconnect and storage/power loss; characterize timing and sample-loss
limits; check enclosure fit/temperature; compare against an appropriate traceable
reference and establish an uncertainty budget. Then assess the intended use and
legal/product obligations separately. Until those checks pass, status is an
executable software kit plus unqualified assembly/CAD candidate, not a shippable
or calibrated instrument.

## Current product and bench status (7 October 2026)

The supplied artifact in this increment is local software, a synthetic fixture
corpus, dependency patches/wheels and inspection evidence for supervised use.
No assembled GaugeLink unit is established. Installed gauge model/capacity/serial/
firmware, cable/adapter, board, supply, enclosure and radio configuration are all
UNKNOWN. Earlier Pi/enclosure drawings are proposed candidates only. Software
profile `radio: NOT_USED` describes this application's lack of a radio path; it
does not attest to radio hardware being absent from an actual installation.
Low-voltage intent is a product boundary, not a verified electrical rating.

The current official [Mark-10 Series 5 guide](https://mark-10.com/downloads/product-downloads/manualSeries5.pdf),
sections 9.1, 9.1.2, 9.4, 9.6 and 9.7 (printed pages 17â€“22), supports
8N1, numeric-plus-unit output, positive compression/negative tension and CRLF
responses. It states that the plus sign is omitted; the explicit plus in the
synthetic corpus tests inherited Notation grammar compatibility only. Section
9.7 gives a 1.724 N example and capacity-dependent decimal precision. The
documentation describes DATA-key output as well as commands; this receiver
sends none of those commands. Section 5 describes an OVER display indication;
an exact serial overload encoding is not established here. OVER and other
status-like bytes therefore remain retained, refused nonnumeric material.

Before physical work, identify the exact article and operating envelope; review
the real pinout, signal levels, grounding, protection and any control-line effect
at open/close; document the external supply and cable; then plan independent
reference force comparison, range/polarity/zero/drift/repeatability, overload
behavior, timing and loss characterization. Establish the reference method,
uncertainty budget and traceability from actual records. Enclosure fit, strain
relief, thermal behavior, EMC and safety require separate physical assessments.
Software fault injection in this repository establishes none of those results.

**CSA Group technical intake draft â€” not sent.** Proposed product: supervised,
receive-only measurement interface with an external low-voltage supply and an
operator-selected force-gauge connection. Intended deliverables: configuration
inventory, interconnect/block diagram, firmware/software identity, operating
limits, risk assessment and bench evidence for the exact assembled article.
Open intake items: supplied-product boundary (software vs assembled unit), exact
components/cables/power/radio, use environment and markets, and applicable test
program selected with the assessor. No certification, accredited calibration,
test level or normative-clause satisfaction is claimed. No restricted standards
content was ingested and no external contact was made.

## Installed dependency qualification

The integrated dependency is `atomtrapping/Notations-Control-Protocol` commit
`d242abd94f55dc415f1919a22dcddca337fa9485`. All three native GaugeLink workflows pin
that same commit. Build and install GaugeLink and NCP as one reviewed pair; the
shared package version `0.1.0` alone does not identify a compatible implementation.
Missing required Link modules fail the installed gate. The paired profile explicitly
requires `ciw.data_sources`; it exports a native data-source envelope, recovers the
embedded artifact, validates it, and compares the recovered payload with the canonical
GaugeLink evidence bytes. The receipt records the payload hash and confirms that
physical validation and state admission remain `not_performed`.

The paired NCP package includes the native typed-data owner. Measurement
attachment preserves the same live Workbench and its configured provider bindings,
capacity reservations, original bytes and source dependency graph. Invalid or
interrupted batches roll back. The NCP provisioner materializes the exact eleven
calibrated/identified-design roles plus the separate five-role calibrated-window
profile; its installed gate rejects skipped cases and incomplete package inventories.
See the [native data profile](https://github.com/atomtrapping/Notations-Control-Protocol/blob/d242abd94f55dc415f1919a22dcddca337fa9485/docs/RETAINED_DATA_PROFILE.md)
and [provider preparation](https://github.com/atomtrapping/Notations-Control-Protocol/blob/d242abd94f55dc415f1919a22dcddca337fa9485/docs/provisioned-link-profiles.md).

Qualification uses complementary installed environments. The Linux full suite
requires its genuine PTY/TTY cases; its one absent-NCP case runs separately in an
environment where NCP is actually absent. The core workflow explicitly checks
that one case executed without a skip. Older or NCP-free compatibility checks may
accept the documented missing-`data_sources` refusal; the paired profile cannot.
The acquisition qualifier runs its 194
required cases and three labelled synthetic acquisition/analysis/replay/MCP
journeys. Full-suite and acquisition counts overlap and are not added together.
The ten ideal-wire design cases preserve nominal, injected-fault and absent-
physical-evidence outcomes.

Synthetic PTY producers wait for actual receive-only termios settings before
writing and keep the master open through bounded capture completion. Fixed
startup delays had allowed the default line discipline to transform early CR
bytes or remove the PTY before open under concurrent load. Test producer failures
propagate, both descriptors are closed, and explicit disconnect tests remain in
the station suite. No receive-only runtime or parser requirement is relaxed.

Retain both wheel identities with the qualification receipts. The selected NCP
wheel contains 468 runtime members and the GaugeLink wheel contains 22; source,
installed and wheel bytes are compared before and after qualification:

- GaugeLink wheel SHA256: `8a90daa1ee69e5311c88bb7687ef8874e148d4147d7648588e6622dd4348b9a1`.
- NCP wheel SHA256: `1b369aab7acb0dd4db2f31810b297cd1dcbaed1a87d51b9a414633c950045c0d`.

Use new output directories and the exact wheel files:

```text
python -I scripts/check_acquisition_installed.py --net-wheel PATH_TO_NCP_WHEEL --product-wheel PATH_TO_GAUGELINK_WHEEL --output-dir NEW_ACQUISITION_DIRECTORY
python -I scripts/check_reference_design.py --net-wheel PATH_TO_NCP_WHEEL --output-dir NEW_DESIGN_DIRECTORY
```

Local results and hosted CI are recorded separately; a hosted job without a
runner or executed steps is not a test pass. Raw local corpus and audit receipts
are excluded from source publication. These software and modelling checks do
not identify a physical assembly or establish calibration, safety/EMC conformity
or product certification.

On 9 October 2026, the GitHub check-run annotations for the consolidated branch
stated: `The job was not started because an Actions budget is preventing further
use.` The affected jobs retained `runner_id=0`, empty step lists and zero billable
runtime. This establishes an account/repository budget gate rather than a source,
workflow-assertion or test failure. No budget or credential setting was changed;
hosted qualification remains held while local checks continue separately. The
[paired-profile check record](../validation/paired-profile-checks.json) separately
records the NCP-free suite, an archived-main compatibility pass, the deliberate
strict-profile failure for that older package, and the still-unexecuted exact pair.

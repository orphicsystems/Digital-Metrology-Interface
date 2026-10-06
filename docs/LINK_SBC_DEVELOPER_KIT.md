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
  --duration 10 --allow-read --output-dir capture-001
```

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

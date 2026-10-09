# GaugeLink Station â€” Configuration 001

GaugeLink Station connects the existing private SDK acquisition and NET pinwheel
analysis into one finite-run application. It writes a native Dashplate and a
compact operator summary. It does not introduce another sensor driver, decoder,
measurement record, journal, calibration implementation, numerical operation,
network service, or evidence ledger.

## Run the software demonstrator

Use Linux and an explicitly installed compatible NET package with its dependencies.
The dependency-free original GaugeLink core remains usable without NET.

```sh
python -m gaugelink station demo --output-dir station-demo
python -m gaugelink station inspect station-demo
python -m gaugelink station restore-raw station-demo --output received.bin
```

Open `station-demo/analysis/dashplate.html` in a browser. It is NET's existing
self-contained local report; no server, account, cloud upload or external request
is required. The console summary points to this file. Inspection does not create
another computational execution. Original core `demo`, `capture`, `verify`,
`replay` and `export`, as well as the existing SDK, pinwheel and reference commands,
remain available. `gaugelink station --help` lists the new commands.

### GaugeLink replay workspace

Export the synchronized logical data-flow view to a new file outside the retained
run, then open it directly in a browser:

```sh
python -m gaugelink station visualize --run station-demo \
  --output gaugelink.html
```

The command first validates the Station manifest and native NCP evidence. It does
not reacquire, reconnect, transmit, rerun analysis, or modify the source run. The
self-contained output links retained host-receipt timing, original byte chunks,
decoded readings and completed analysis only where those links can be established;
ambiguous byte-to-reading spans are explicitly marked unresolved. It is a local
inspection projection, not another evidence store or electrical/wire simulation.
The current page is a neutral functional workspace. Its data, replay, selection,
journeys, and component contracts are independent of the later visual design; see
[the visualizer foundation](VISUALIZER_FOUNDATION.md) and
[the design handoff](VISUALIZER_DESIGN_HANDOFF.md). Figma frames are not
established and are not required to finish these journeys. The inspect view
projects the retained dependency graph from events, the correction profile,
unbound covariance, analysis links, the arithmetic audit, and declared claims.
Selecting a reading highlights that neighborhood. Asking what a correction-profile
change would affect names those downstream results; it does not rerun NCP or
propagate covariance. Provenance stays separate from physical coupling and from
statistical similarity. Spectral connectivity is checked only on known-graph
fixtures and a withheld synthetic multi-channel experiment. A vanishing second
Laplacian eigenvalue means the abstract graph is disconnected, including isolated
nodes and also disconnected groups. It is not applied to one scalar force channel.

The deterministic UI demonstrations do not require NCP and remain unmistakably
synthetic. `--workspace` opens every source in one page:

```sh
python -m gaugelink station visualize --workspace --output workspace.html
python -m gaugelink station visualize --demo-scenario normal --output normal.html
python -m gaugelink station visualize --demo-scenario malformed --output malformed.html
python -m gaugelink station visualize --demo-scenario interrupted --output interrupted.html
python -m gaugelink station visualize --demo-scenario empty --output empty.html
python -m gaugelink station visualize --demo-scenario recovered --output recovered.html
python -m gaugelink station visualize --demo-scenario stale --output stale.html
python -m gaugelink station visualize --demo-scenario out-of-range --output out-of-range.html
```

Playback timing is illustrative and separate from recorded host receipt ticks.
Missing sensor timestamps, calibration references and uncertainty remain unknown.
All variants report physical qualification as `NOT_ESTABLISHED`.

The demonstration drives a genuine Linux pseudo-terminal (PTY), the existing
receive-only serial transport, DeviceRuntime, Link journal, native projection,
Session, four scalar operations, measurement review and pinwheel. The synthetic
peer deliberately fragments numbers, units and CRLF boundaries. Its bytes are:

```text
2.000 N\r\n2.020 N\r\n2.040 N\r\n2.060 N\r\n
```

These are four readings and 36 bytes, with a nominal mean of 2.03 N. The exact
received stream is compared with the retained fixture. A successful arithmetic
audit is a software calculation check, not an empirical calibration. Synthetic
origin remains explicit throughout the existing NET records. The demo is not a
physical force-gauge, cable, electrical, clock or hardware-in-the-loop test.

## One explicit instrument acquisition

`prepare` binds operator-supplied identifiers and the exact procedure bytes to the
existing Configuration 001 profile. That profile is the inherited narrow Mark-10
Series 5, numeric-plus-N, CRLF, real-time, normal-signed, 9600-baud/8N1 configuration.
Verify the actual instrument, its settings and the reviewed receive-only interface
before using the physical command. The application does not discover or reconfigure
instruments and does not authenticate an operator's firmware or serial declaration.

```sh
python -m gaugelink station prepare \
  --device-id GL-001 --instrument-id FORCE-GAUGE-001 \
  --serial ACTUAL-SERIAL --reported-firmware ACTUAL-FIRMWARE \
  --hardware-revision ACTUAL-INTERFACE-REVISION \
  --procedure approved-procedure.txt --context context.json \
  --expected-mean 2.03 --residual-limit 0.05 --target-uncertainty 0.05 \
  --output-dir configuration-001

python -m gaugelink station preflight \
  configuration-001/profile.json configuration-001/analysis.json /dev/ttyUSB0 \
  --duration 10 --max-bytes 8192 --max-chunks 64 --max-records 32 \
  --idle-timeout 2

python -m gaugelink station run \
  configuration-001/profile.json configuration-001/analysis.json /dev/ttyUSB0 \
  --duration 10 --max-bytes 8192 --max-chunks 64 --max-records 32 \
  --idle-timeout 2 --allow-read --output-dir investigation-001
```

The numbers above are software examples, not acceptance limits for a customer part.
Supply the existing NET context fields, preserving unknown entries as null. Use the
reviewed procedure and predeclared model/uncertainty objective for the investigation.
The default analysis is explicitly identity correction with unknown covariance and
no certificate; missing uncertainty is not replaced with a sensor specification.
The existing pinwheel analysis input can instead carry an explicitly supplied native
uncertainty budget. NET validates its binding to the capture.

A measured-reference dataset can estimate those same `gain` / `offset` /
`input_range` fields without running NCP correction, covariance propagation, or
arithmetic audit:

```sh
python -m gaugelink calibration fit measured-reference.json \
  --withhold-cycle C --output calibration-profile.json
python -m gaugelink calibration inspect calibration-profile.json \
  --instrument-id DEVICE --configuration-id 001-force-serial --indicated 2.020
python -m gaugelink calibration apply calibration-profile.json \
  configuration-001/analysis.json --output configuration-001/analysis-fitted.json
```

The contract requires indicated force, measured reference force, unit, instrument
and configuration identity, run/load-cycle, loading direction, and optional
uncertainty/correlation/conditions. A declared-exact scalar is not sufficient.
Validation withholds whole load cycles, reports hysteresis without correcting it,
and refuses insufficient span, singular designs, and unstable cycle-to-cycle
gains. `inspect` and the visualizer provenance panel show profile status, identity
match, validated range, and an explicit refusal outside that domain. Applying a
profile copies coefficients into the existing analysis object; `joint_covariance`
stays unbound. Physical accuracy still requires actual gauge/reference
observations. The packaged fixture is a software demonstration only.

The physical command requires explicit `--allow-read`, opens only the selected port,
uses the original bounded capture implementation, and then closes acquisition before
processing. No write, polling, zeroing, tare, reconnect, machine action or background
acquisition is added. A real command is provided but was not executed against actual
hardware in this increment. PTY acceptance is confined to the explicit synthetic API
and demonstrator, not exposed by the physical `run` command.

`preflight` validates the prepared profile and analysis, verifies that the installed
NCP runtime still matches the profile, and checks that the selected path is a readable
Linux character device rather than a symbolic link. It validates and reports the same
bounded-acquisition fields accepted by `run`; the operator should review those values
before separately supplying `--allow-read` to `run`. It does not open the path or
contact the instrument, and a preflight result grants no authority by itself. A
passing preflight is only a software/configuration check:
it does not authorize `run` or establish the cable pinout, voltage levels, isolation,
calibration, electrical compatibility, sample completeness, safety or EMC performance.

## Operator workflow

1. Use `prepare` to select Configuration 001, bind the procedure and context, and
   retain the declared instrument identifiers without device contact.
2. Use `preflight` with the intended port and acquisition bounds. Review its JSON;
   `PASS` still reports `run_authorized: false`.
3. If the physical setup and procedure have been separately approved, repeat those
   bounds with `run` and explicitly add `--allow-read`. Acquisition is finite and
   closes before analysis starts.
4. Use `inspect` to review the retained result, then use `report` to obtain the
   validated path to `analysis/dashplate.html`:
   `python -m gaugelink station report investigation-001`.
   These commands validate retained evidence without reacquisition or new execution;
   report output explicitly retains `run_authorized: false`.
5. Use `finish` only for recovery after a closed capture. It reuses the retained
   capture and does not reopen the instrument. Use `restore-raw` to export the exact
   received byte stream to a new path outside the retained run.

## Selected acquisition bounds

The station API and CLI forward the same controls to the shared Link receiver.
Defaults are duration 10 s, 8192 bytes, 64 chunks, 32 CRLF delimiters and no idle
timeout. Accepted bounds are duration (0, 3600] s, 1..8192 bytes, 1..128 chunks,
1..32 delimiters and an optional idle timeout in (0, 3600] s. The first reached
bound ends reception. A delimiter is not proof of a valid reading, and a chunk
limit can stop in the middle of a record. Every received byte remains retained.

The Python API also accepts a host-owned boolean cancellation callback through
**cancelled**. The callback is never serialized or loaded from retained data.
Ctrl-C while the receiver is polling or reading retains the committed prefix.
The receiver polls at up to 0.1 s intervals; storage, scheduling and cleanup time
are additional, so these settings do not establish a hard real-time deadline.

New station requests retain the selected controls in an additive **acquisition**
field. Inspection and recovery compare them with the original receiver receipt.
A recomputed file inventory cannot hide contradictory limits or record counts
in an empty capture. Old requests without this field remain readable, preserving
their original identities; missing historical settings are not manufactured.
The underlying request/capture schemas and numerical operations remain unchanged.

## Outcomes and retained files

`COMPLETE` means the requested software analysis completed. It does not mean the
instrument or inspection is qualified. The summary exposes the native mean, count,
unit, nominal comparison and arithmetic audit. Physical qualification and capture
completeness remain unestablished; inspection remains HELD. Host receipt timestamps
are never represented as sensor acquisition timestamps. Unknown standard uncertainty
remains null. A nominal outside-limit result is not an automatic part release or
rejection.

`NO_DATA` retains the request, profile, journal and empty receipt without inventing
a capture. `ANALYSIS_INCOMPLETE` retains native refused operations, including a
malformed or interrupted scalar stream. `ANALYSIS_ERROR` retains the original
capture and a bounded error record for failures outside that native operation;
a malformed suffix cannot silently produce an analysis from only the surviving prefix. Non-complete outcomes
exit with status 2. Inspection also derives `transport_health` from the original
receipt: disconnect/read error or failed terminal restoration is `FAULT`; idle
timeout/cancellation is `INTERRUPTED`; an ordinary selected bound is `BOUNDED_STOP`.
FAULT/INTERRUPTED exit 2 even when native analysis is COMPLETE. Sample completeness
remains unestablished in every case. Successful preparation/export and complete
analysis with a bounded stop exit 0. This derived view does not rewrite old summaries
or trigger automatic retry/reacquisition.

```text
station-request.json       Application occurrence; exact input references
profile.json               Original selected profile bytes
analysis.json              Original selected analysis bytes
fixture.bin                Explicit synthetic input; demo only
capture/                   Original SDK profile, receipt, capture and Link journal
analysis/source/           Original input records retained by the existing consumer
analysis/study/            Existing native Session, executions and results
analysis/measurements.json Existing NET measurement bundle
analysis/feedback/         Existing pinwheel review and arithmetic audit
analysis/dashplate.html    Existing NET local report
analysis/manifest.json     Existing consumer completion manifest
station.json               Last-written application inventory and derived summary
```

Some analysis files are deliberately absent for empty, refused or malformed inputs.
The station request and manifest are bounded application records, not replacement
measurement schemas. They preserve separate content, acquisition and execution
identities. File hashes detect inconsistency; they are not signatures, source
attestations or a formal verification identity. The directory remains local and
potentially sensitive, not an approved public export.

## Recovery without reacquisition

```sh
python -m gaugelink station finish interrupted-run
python -m gaugelink station inspect completed-run
python -m gaugelink station restore-raw completed-run --output original-stream.bin
```

If the process terminates after a closed capture and before analysis starts, `finish`
processes that exact capture without reopening the port. If analysis finished but the
station manifest was not written, `finish` inspects the existing analysis rather than
creating new execution occurrences. Repeated finishing or inspection of a completed
run is read-only. A relocated complete directory remains independently inspectable.

A missing acquisition receipt or partially written analysis directory is not silently
repaired by reacquisition or overwrite. Retain that evidence. An explicit analysis
retry may use the existing `gaugelink.pinwheel process` command with the original
capture and a fresh output directory. Its computation receives fresh native execution
identities. A corrupted or live pending-WAL journal is not treated as a finished capture.

Raw export concatenates the retained chunks in original sequence, preserving every
received byte, rather than serializing decoded values. It requires a new output path
outside the retained run. Existing outputs are never overwritten. Inventory validation
also rejects symbolic links, unexpected files and changed reports or evidence.

## Executable demonstrations and qualification

```sh
python -m gaugelink station demo --scenario outside-limit --output-dir outside
python -m gaugelink station demo --scenario malformed --output-dir malformed
python -m gaugelink station demo --scenario empty --output-dir empty
```

The new tests run the actual transport and NET computation, including a child process
that exits abruptly after closing capture, then recovery in a separate occurrence.
They cover byte restoration, fragmented framing, original JSON formatting, changed
files and summaries, relocation, no-clobber, missing consent, invalid instructions,
empty/malformed input and refusal of analysis outside declared input range.

The installed qualifier checks source/wheel/install byte equality for the complete
product package and wheel/install equality for the NET package. It copies only tests
into a separate directory and disables source-path/plugin fallback. The ordinary
core-only suite is verified separately with NET absent. Strict dependency pins are the
default gate; `--allow-host-dependencies` permits explicitly labelled development
verification without claiming pinned-release qualification.

```sh
python scripts/check_station_installed.py \
  --product-wheel /absolute/path/notations_gaugelink-0.1.0-py3-none-any.whl \
  --net-wheel /absolute/path/computational_instrumentation_workbench-0.1.0-py3-none-any.whl \
  --output-dir /absolute/path/new-qualification
```

This increment changes no NET source, old SDK/core contracts, dependency pins, license,
visibility or existing branch. The tested NET consolidated wheel is a retained local
candidate, not a published package release or full-monorepo regression. The build
report identifies it by SHA256 and local source identity. Actual gauge/interface/SBC,
calibration and uncertainty, hardware timing, electrical design and safety/EMC testing
remain physical engineering work; they are not inferred from software success.

The [7 October acquisition increment](ACQUISITION_INCREMENT.md) adds selected
receive bounds and retains malformed decoding as a native NCP refusal. Its
portable installed demonstration uses an explicitly labelled OS seam because
the available Windows host cannot run the Linux PTY backend. It does not
supersede the separate Linux PTY qualification requirement above.

# GaugeLink design simulation and fault visibility increment

Publication note: this is the 2026-10-07 verification snapshot. Original logs,
receipts, archives and review patches are retained locally; `validation/` and
`.work/` references identify nonpublic evidence, not files in this publication.
`LOCAL_VALIDATION_ROOT` replaces the private workstation directory; substitute
a short local path when reproducing commands. Statements about uncommitted
work or no publication describe the original verification session.

2026-10-07. Local, uncommitted candidate. **192 installed tests plus 19 subtests
passed; ten native NCP design cases matched their expected outcomes.** Physical
IEC 61010/61326 conformity, certification and release remain unestablished.

The user confirmed no assembled unit exists and selected local prototype files
and NCP/MCP for simulation. The Drive hardware workflow and provider catalog were
read to reconcile available capabilities. No connected circuit/EMC solver named
Proto MCP was found; the existing NCP hardware workflow compares imported numeric
observations. No substitute physics results or hardware identities were invented.

## Delivered behavior

Station previously returned CLI success after some transport faults if the retained
readings supported completed native analysis. `station.inspect` now derives
`transport_health` from the validated original receipt, and the CLI exits 2 on
disconnect/read error, terminal-restoration failure, idle timeout or cancellation.
Completed analysis remains available without hiding the transport problem.
Saved summary formats and native evidence IDs are unchanged; inspection/finish
do not rewrite originals or reacquire. Sample completeness remains unknown.

The [reference design and test plan](REFERENCE_DESIGN_AND_TEST_PLAN.md) adds:

- A concrete proposed COTS chain and two-net receive cable with contact-level
  pinout, external-adapter mounting decision and explicit component/bonding gaps.
- An executable ideal-wire graph with eight injected wiring/mode faults, retained
  using existing NCP hardware request, Session, assessment, report and replay APIs.
- A separate missing-physical-evidence case that remains INDETERMINATE.
- A reusable physical-test worksheet, safety/EMC port/test preparation and dated
  source/edition limitations for the already mapped Canada/US/EU/GB/NI markets.

No new Link transport, observation schema, scientific/calibration engine, MCP
server, physical acquisition or device command was added. Existing CAD source was
reviewed; its geometry generator was not rerun and no thermal/EMC CAD claim is made.

## Identity and changed paths

Repository `Notations-GaugeLink`, branch
`codex/gaugelink-acquisition-integrity-20261007`, unchanged HEAD:
`7cd95b0a76a2b729c3d19496337d6c918b1bc7b6`.
Pre-increment staged tree: `76029384fa76534eee3818125fd30a6da6cc4d39`.
The final staged-tree and reversible incremental/aggregate patch hashes are in
`.work/safety-emc-20261007/review.json`. No commit, merge, push or deployment.

Runtime change: `src/gaugelink/station.py`.
Verification changes: `tests/test_station_health.py`,
`scripts/check_acquisition_installed.py`, `scripts/check_reference_design.py`.
Design artifacts: `hardware/reference-rx-cable.json`, `hardware/test-preparation.csv`.
Documentation: this report, reference design, README, STATION and COMPLIANCE_READINESS.
Retained evidence: `validation/safety-emc-20261007/`.

New wheel: `.work/safety-emc-20261007/wheels/notations_gaugelink-0.1.0-py3-none-any.whl`.
SHA256: `9ef315e3aa485475cd0df47a5cad4d4d09833ff96dda8e9cccbc9758f0983e0b`.
All 22 GaugeLink package files match source, wheel and isolated installation.

Unchanged NET/Link dependency: base `28644a197f82ca1c5169fd210516a2c9e8aa6dab`
plus the previously coordinated `src/ciw/link_serial.py` patch, SHA256
`dd081e9a46468c03e0e615e1c4839b09136616b392c6e06216ffbb01b43e99ab`.
Wheel: `.work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl`,
SHA256 `c8795e89d7e1f7c31b943d57fdfdfbdbae6589b6b3ad09296b84382dafed0527`.
Fresh comparison: all 439 native package files match source/wheel/installation.

Native study fingerprint:
`ac13893515a07e0db69c116f9b570f914da65613948da07237fa49209a37be7c`.
Native hardware fingerprint:
`c505abb377c86f7aa51b677c74d046e91a392a6fee737759f28561990baba87c`.

## Fresh verification

Windows x64, Python 3.12.14; installed environment:
`LOCAL_VALIDATION_ROOT/gl-safety-emc-20261007-env`.
Principal dependency pins: numpy 2.4.3, cryptography 46.0.0, websockets 16.0,
pytest 9.0.2. Full distribution inventory is retained in `verification.json`.

| Gate | Result | Evidence |
| --- | --- | --- |
| Baseline Station bounds | 23 passed, 90.08 s | `baseline.xml` |
| New fault regression before fix | 6 failed as expected, missing transport health | `red.xml` |
| New fault regression after fix | 6 passed, 146.34 s | `green.xml` |
| Isolated installed affected suites | 192 passed +19 subtests, 310.32 s; no skips/errors/failures | `installed.xml`, `installed-tests.log` |
| Installed acquisition/native consumers | All three golden fixtures, original raw bytes, distinct replay occurrences, read-only MCP and refused execution | `installed-summary.json` |
| Ideal-wire NCP design runs | Nominal PASS; eight expected FAIL; absent physical evidence INDETERMINATE | `design-simulation-summary.json` |
| Real installed `net hardware inspect` CLI | Exit 0 / 2 / 3 for nominal / injected fault / absent evidence; no provider execution | `native-cli.json` |
| Source integrity and syntax | Native source matches retained wheel; compileall and source/design/docs whitespace checks pass | `verification.json` |

Source commands from GaugeLink root:

```text
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_station_bounds.py --junitxml=validation/safety-emc-20261007/baseline.xml
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_station_health.py --tb=short --junitxml=validation/safety-emc-20261007/green.xml
uv build --offline --no-build-isolation --python .venv/Scripts/python.exe --wheel --out-dir .work/safety-emc-20261007/wheels .
```

The red run used the same fault-test command with `red.xml` before the fix.
Use the installed environment's Python for these commands, and fresh output paths:

```text
python -I scripts/check_acquisition_installed.py --product-wheel .work/safety-emc-20261007/wheels/notations_gaugelink-0.1.0-py3-none-any.whl --net-wheel .work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl --output-dir LOCAL_VALIDATION_ROOT/gl-safety-emc-20261007
python -I scripts/check_reference_design.py --net-wheel .work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl --output-dir LOCAL_VALIDATION_ROOT/gl-reference-design-20261007
```

Captured Windows logs retain original whitespace; the all-staged whitespace
check flags those verbatim logs. Source, tests, scripts, design and documentation
pass their scoped whitespace check; raw evidence is not reformatted.

The installed harness disables source-path and plugin fallback and verifies
complete installed package inventories. It invokes real native computations;
only the serial OS interface is simulated. The wiring harness models ideal
conductors, not electronics, thermal behavior or EMC fields.

The design evidence archive retains all 141 files byte-for-byte, including exact
requests, models, native workspaces, results, replay and HTML. Archive SHA256:
`93fc8be46e3ac4e3e858adb2fd29d2072297740987ebd856dafa7999fe842c13`.
The file inventory is `design-simulation-archive.json`. Extract to a fresh short
path: native recording names exceed Windows MAX_PATH in this deeply nested checkout.
The original complete runs remain in the local validation directory identified above.

Model fixture SHA256:
`5e940379d0cda3ec8a1dcbc41cf63f03e6de17e05e2bbb774c25fe99612c87ac`.
Every simulation request has a separate digest and native configuration/evidence/
execution/result identities in the summary. All source observations are synthetic.

The three acquisition raw fixtures are unchanged:

| Synthetic fixture | Bytes | SHA256 |
| --- | --- | --- |
| Valid | 38 | `ed2d4ae0c0f1860910e4e95fc538c44bb52974de5dc607c0a87956728058833c` |
| Interrupted | 17 | `9e5b509c319d7e0171b562904326245f0df0d9c2b76818f7050793a19bf2af64` |
| Insufficient context | 18 | `44aa652a57fea108181025ce29bbc1c2652d84007593fb81c81df7f6b1dff69a` |

## Qualification and handoff limits

Parser/core, simulated transport, native NCP replay and MCP evidence passed within
the stated scope. Actual device capture, Linux PTY/ARM execution, analog simulation,
physical safety/EMC/radio, installed calibration and production acceptance were not
performed. The earlier broader product run still has 2 failures, 15 errors and
44 skips from the historical missing `ciw.data_sources` and Windows PTY/termios
dependencies; that broader suite was not rerun or represented as fixed here.

Current supported acquisition remains Series 5 numeric-plus-N/CRLF, 9600/8N1,
normal-polarity real-time subset. Duration >0..3600 s; bytes 1..8192; chunks 1..128;
CRLF records 1..32; optional idle timeout >0..3600 s. Defaults remain 10 s,
8192 bytes, 64 chunks, 32 records and no idle timeout. No queries or tare/reset.

NCP/Kernel require no contract migration. The native hardware operation consumed
these synthetic cases without modification. Consumers should display transport
health alongside analysis completion; neither is a physical-release decision.
The previously authorized handoff goes to the existing local task
“Build integrated NCP Workflow”; no external lab or supplier is contacted.

Remaining design closures: exact supply/cable/connector/media parts and reports,
actual shield/ground construction, Pi driver/power integration and final enclosure
materials. Physical test levels and performance criteria require the selected
standard editions and qualified assessment. The next bounded increment is a
reviewed manufacturing/interconnect drawing and configured Linux/ARM test image,
followed by separately authorized physical measurements when a unit exists.

Skills applied across this continuation: test-driven development, debugging/error
recovery, API/interface design, golden-master compatibility, security hardening,
code verification and regulatory applicability. The source-linked reference plan
distinguishes published supplier facts, proposed choices and absent measurements.

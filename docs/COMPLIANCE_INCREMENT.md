# Unified GaugeLink / compliance-readiness increment

Publication note: this is the 2026-10-07 verification snapshot. Original logs,
receipts, archives and review patches are retained locally; `validation/` and
`.work/` references identify nonpublic evidence, not files in this publication.
`LOCAL_VALIDATION_ROOT` replaces the private workstation directory; substitute
a short local path when reproducing commands. Statements about uncommitted
work or no publication describe the original verification session.

2026-10-07. Local, uncommitted candidate. Software verification passed for the
affected paths; certification and physical release remain **NOT ESTABLISHED**.

## Delivered behavior

- Consolidated GaugeLink, FieldLink, MachineLink and ThermalLink/ThermoLink into
  one GaugeLink product definition with metrology/field/machine/thermal profiles.
  The last three are explicitly planned, with no implemented adapters claimed.
- Added a packaged, dated product catalog with 16 conditional market/standard
  review rows and seven evidence gates. Markets cover Canada, US, EU, GB and NI.
- Added `gaugelink readiness` and API `gaugelink.readiness.report`. This offline
  report needs no NET, opens no port and cannot grant authority or qualification.
  All current selections return release=false; CLI exits2 even when report
  generation succeeds. Optional export is atomic and refuses overwrite.
- Corrected the README's obsolete no-live-acquisition statement and documented
  the implemented Station path and the historical optional bridge dependency gap.
- Prepared the sourced [applicability/risk/test/intake package](COMPLIANCE_READINESS.md)
  and [profile architecture](UNIFIED_LINK.md). CSA intake remains unsent.

No new acquisition driver, native measurement schema, correction/calibration
engine, controller, network service or MCP server was created. Existing profile
and evidence identities are unchanged. The new catalog is planning metadata,
not runtime capability admission or an installation interlock.

## Source and artifact identity

Repository: `Notations-GaugeLink`; branch
`codex/gaugelink-acquisition-integrity-20261007`; unchanged HEAD:
`7cd95b0a76a2b729c3d19496337d6c918b1bc7b6`.

Predecessor staged tree retained before this increment:
`c1dba71857e425b2413912e85cd7bceb8b47c177`.
The new incremental and aggregate patches, hashes and reverse-application checks
are recorded in `.work/compliance-20261007/review.json` beside the patches.
No commit, merge, push, publication or deployment was performed.

New product wheel:
`.work/compliance-20261007/wheels/notations_gaugelink-0.1.0-py3-none-any.whl`

SHA256: `15fe0ef1d2651db6d7e0e26017fbe701b64a81ed2ba1931a1092c3d456ab1bf0`.
All22 GaugeLink package files match source, wheel and isolated installation.
Catalog SHA256:
`b45e88a46c0fbe10bb4e814b4e5d8550f548d91df7a5fe3f1739fdb628dde6cd`.

The shared Link/NCP consumer is unchanged from the acquisition increment:
NET base `28644a197f82ca1c5169fd210516a2c9e8aa6dab` plus the coordinated receiver
patch (`dd081e9a46468c03e0e615e1c4839b09136616b392c6e06216ffbb01b43e99ab`).
Wheel SHA256:
`c8795e89d7e1f7c31b943d57fdfdfbdbae6589b6b3ad09296b84382dafed0527`.
All439 package files match source, wheel and isolated installation. Native study
runtime fingerprint:
`ac13893515a07e0db69c116f9b570f914da65613948da07237fa49209a37be7c`.

Changed code/configuration: `src/gaugelink/cli.py`, new `readiness.py` and
`product.json`, `pyproject.toml`. Changed verification: new
`tests/test_readiness.py`, extended `scripts/check_acquisition_installed.py`.
Documentation: README, ARCHITECTURE, UNIFIED_LINK, COMPLIANCE_READINESS and this
note. New retained evidence: `validation/compliance-20261007/`.

## Fresh verification

Windows11 x64, Python3.12.14. Core readiness was separately installed in
`LOCAL_VALIDATION_ROOT/gl-readiness-20261007-env`:
its sole installed distribution is GaugeLink; `ciw` is absent. Four actual
`gaugelink.exe readiness` exports retained the expected held/planned/unsupported
states and exit2. Receipt: `core-only-cli.json` in the evidence directory.

Source commands from the GaugeLink root:

```sh
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_core.py --junitxml=validation/compliance-20261007/baseline.xml
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_readiness.py --junitxml=validation/compliance-20261007/red.xml
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_readiness.py tests/test_core.py --junitxml=validation/compliance-20261007/final-core.xml
uv build --offline --no-build-isolation --python .venv/Scripts/python.exe --wheel --out-dir .work/compliance-20261007/wheels .
```

Baseline:31 passed plus19 subtests. Expected red:88 failed/5 passed because the
command/module did not exist. Green:124 passed plus19 subtests; final source rerun
the same, zero failures/errors/skips. Compileall and whitespace checks passed.

Installed environment:
`LOCAL_VALIDATION_ROOT/gl-compliance-20261007-env`.
Exact principal dependencies: numpy2.4.3, cryptography46.0.0, websockets16.0,
pytest9.0.2. The installed harness commands and timestamps are retained in
`validation/compliance-20261007/installed-summary.json`.

```sh
python -I scripts/check_acquisition_installed.py \
  --product-wheel .work/compliance-20261007/wheels/notations_gaugelink-0.1.0-py3-none-any.whl \
  --net-wheel .work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl \
  --output-dir LOCAL_VALIDATION_ROOT/gl-compliance-20261007
```

Use the installed environment's Python above; output directory must be new.
Harness runs outside source paths with isolated imports and plugin autoload off.
**186 tests passed +19 subtests in159.01s**, zero failures/errors/skips. It then
checked all three native fixture flows, exact raw restoration, distinct replay
occurrences and read-only MCP. Overall `PASS_SOFTWARE_SEAM_ONLY`.

| Retained synthetic case | Raw SHA256 | Native outcome |
| --- | --- | --- |
| Valid,38 bytes | `ed2d4ae0c0f1860910e4e95fc538c44bb52974de5dc607c0a87956728058833c` | Four readings; NCP mean0.03125N; uncertainty unknown, inspection HELD |
| Interrupted,17 bytes | `9e5b509c319d7e0171b562904326245f0df0d9c2b76818f7050793a19bf2af64` | Rejected/incomplete bytes retained; no mean or accepted readings |
| Insufficient context,18 bytes | `44aa652a57fea108181025ce29bbc1c2652d84007593fb81c81df7f6b1dff69a` | Two equal readings retained separately; NCP mean1N; uncertainty unknown, inspection HELD |

## Limits and handoff

Parser/core checks and a controlled Windows OS seam passed. No physical serial
device, Linux PTY, electrical, EMC, radio, environmental, installed calibration or
accredited test was performed. Hardware identities remain unknown. Software
receive-only does not establish electrical non-interference or isolation.

The previous broader product run remains129 passed,2 failures,44 skips,15 errors
plus19 subtests, from missing `ciw.data_sources` and Windows PTY/termios support.
This increment reran the affected installed/core/acquisition suites, not that
entire broader suite, and does not close those pre-existing blockers.

NCP and Kernel/MCP need no contract migration for this increment. The newly
consolidated product direction should guide future adapter admission: preserve
existing records and authority, and coordinate any native spatial/radiometric
contract extension. Separate Modbus read requests from true receive-only wire
behavior. No changes to the concurrently developed broader NCP candidate are
claimed qualified by these tests.

Next bounded engineering increment: freeze and review the first real force-gauge
electrical chain and perform its separately authorized physical validation.
Future domain adapters need their own implementation, fixtures and qualification.
Skills applied here: regulatory-applicability-analyst, test-driven-development,
API/interface boundaries, golden comparisons, security hardening and code
verification. Sources, confidence and unresolved legal details are in the
applicability package; no restricted normative clauses were synthesized.

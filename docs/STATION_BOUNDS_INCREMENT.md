# GaugeLink station acquisition controls — 7 October 2026

Publication note: this is the 2026-10-07 verification snapshot. Original logs,
receipts, archives and review patches are retained locally; `validation/` and
`.work/` references identify nonpublic evidence, not files in this publication.
`LOCAL_VALIDATION_ROOT` replaces the private workstation directory; substitute
a short local path when reproducing commands. Statements about uncommitted
work or no publication describe the original verification session.

The station application now exposes and retains the same bounded acquisition
controls as its shared-Link SDK. Inspection rejects contradictory selected bounds
and impossible record counts in empty captures. Software acceptance passes for
this increment; overall release and physical qualification remain partial.

## Source and ownership

- Repository: atomtrapping/Notations-GaugeLink, local branch
  `codex/gaugelink-acquisition-integrity-20261007`.
- Unchanged HEAD/base: `7cd95b0a76a2b729c3d19496337d6c918b1bc7b6`.
- Exact prior staged tree: `295b27c4885b90334a383fb1ffee2688f7021f70`.
- Predecessor review patch remains unchanged at
  `.work/acquisition-evidence/final-review.patch`, SHA256
  `ea670fd3bf999800862e2a10496c85706a06a9be5e647fcbd8e05d40b92c5f56`.
- Current incremental and aggregate patches, with SHA256 sidecars, are in
  `.work/station-bounds-20261007/`. The incremental patch applies to that prior
  staged tree; the aggregate patch applies to the unchanged base.

Only GaugeLink's station, installed qualifier, tests and documentation changed in
this continuation. The prior shared receiver patch is unchanged. NCP's active
integration work and its ncp7/ncp8 candidates were preserved. No separate runtime,
numerical operations, measurement authority or MCP server was added.

## Reproduced defects and delivered behavior

The SDK accepted byte, chunk, record, idle and cancellation controls, but the
station API and command exposed only duration. Station inspection checked a
receipt's internal bounds without binding them to the original station selection.
An empty capture could declare a nonzero CRLF count, even after its file inventory
was recomputed. The new tests reproduced 22 failures before implementation.

Changes:

- `src/gaugelink/station.py`: validates all controls through the authoritative
  shared Link validator before creating output or opening the port; forwards the
  controls and host cancellation to the SDK; retains selected bounds in the
  existing station request; compares request and receipt during finish, inspection
  and raw export; validates empty captures against an empty byte stream.
- `tests/test_station_bounds.py`: 23 cases covering actual shared receiver and
  NCP execution through the deterministic OS seam, invalid configuration,
  cancellation, exact retained prefixes, resealed inconsistent receipts, legacy
  inspection and CLI argument handling. Successful capture or science is not mocked.
- `scripts/check_acquisition_installed.py`: runs both acquisition and station
  suites outside source import paths, records both test-file hashes and per-command
  time budgets; the enlarged suite has a finite 600-second timeout.
- `docs/STATION.md`: command usage, exact limits, cancellation and compatibility.

The profile remains the existing Mark-10 Series 5 numeric/N/CRLF subset at
9600 baud and 8N1. Defaults: 10 s, 8192 bytes, 64 chunks, 32 delimiters, no idle
timeout. Bounds: duration (0,3600] s, bytes 1..8192, chunks 1..128, delimiters
1..32, optional idle timeout (0,3600] s. A delimiter is not a validated reading.
The first reached bound stops reception; a partial record remains raw evidence.

The host callback is neither serialized nor recovered from data. Unknown timing,
uncertainty, configuration and instrument facts remain unknown. The nominal
0.1-second receiver polling interval is not a hard real-time deadline.

Old station requests without acquisition selections remain readable. A real
synthetic empty record produced by the untouched predecessor installation was
inspected by the new installed CLI; all original files and the manifest identity
remained unchanged. New requests require the updated reader. Compatibility is
not authentication: consistently replacing an entire unsigned record is outside
what these consistency checks can detect.

## Fresh verification

Windows 11 / x64 CPython 3.12.14. Isolated installation:
`LOCAL_VALIDATION_ROOT/glsb-20261007-env`.
No dependency pin was relaxed. Direct pins: NumPy 2.4.3, cryptography 46.0.0,
websockets 16.0 and pytest 9.0.2. Build and installation used cached artifacts
with uv's offline mode.

| Check | Result |
|---|---|
| Fresh predecessor acquisition baseline | 39 passed, 74.25 s |
| New regressions before implementation | 22 failed, 1 passed, 6.88 s |
| Focused station suite after fix | 23 passed, 143.29 s |
| Full product source suite | 129 passed, 2 failed, 44 skipped, 15 errors; 19 subtests passed, 235.64 s |
| New isolated installed acquisition + station suites | 62 passed, no failures/errors/skips, 210.97 s |
| Installed three-case CLI/NCP/replay/MCP journey | PASS_SOFTWARE_SEAM_ONLY |
| Actual predecessor record read by new installed CLI | NO_DATA retained; same manifest and file hashes |
| Combined NCP source-reader handoff | Three commands passed; zero new scientific executions; producer files unchanged |
| Source/wheel/install identities | 20 GaugeLink and 439 Link package files matched; 440 installed combined-NCP files matched its recorded inventory |
| Python compilation, code/docs whitespace, patch applicability | Passed |

The full suite's two failures and 15 setup errors have the same identities as the
prior product result: one unavailable `ciw.data_sources` bridge and Linux PTY
imports on Windows. Its 44 skips remain the Linux tests and alternate dependency
absence case. No failing gate was disabled. The new 23 cases recur in source and
installed runs and are not additional unique cases each time.

Commands run from the product root:

```powershell
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_acquisition.py
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_station_bounds.py
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests
uv build --offline --no-build-isolation --python .venv/Scripts/python.exe --wheel --out-dir .work/station-bounds-20261007/wheels .
& LOCAL_VALIDATION_ROOT/glsb-20261007-env/Scripts/python.exe -I scripts/check_acquisition_installed.py --product-wheel .work/station-bounds-20261007/wheels/notations_gaugelink-0.1.0-py3-none-any.whl --net-wheel .work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl --output-dir LOCAL_VALIDATION_ROOT/glsb-20261007
.venv/Scripts/python.exe .work/station-bounds-20261007/verify_artifacts.py
```

Use a fresh output directory for a rerun; existing evidence is not overwritten.
Baseline/red/green/full logs and XML are in `.work/station-bounds-20261007/`.
Installed output and command logs are in
`LOCAL_VALIDATION_ROOT/glsb-20261007`.
Selected verbatim evidence is retained under
`validation/station-bounds-20261007/`, including the installed summary and
`identity-and-consumer.json` with full package hashes and source-reader commands.

## Exact dependency and evidence identities

- New GaugeLink wheel SHA256:
  `6012daed40a9f10871d91ca53d35bf8769dee8f8dfccd124f2c7a6c7f181309c`.
- Unchanged producer Link base:
  `28644a197f82ca1c5169fd210516a2c9e8aa6dab`; shared receiver patch:
  `dd081e9a46468c03e0e615e1c4839b09136616b392c6e06216ffbb01b43e99ab`.
- Producer Link wheel SHA256:
  `c8795e89d7e1f7c31b943d57fdfdfbdbae6589b6b3ad09296b84382dafed0527`.
- Separately installed combined NCP consumer base:
  `26ffb9c06dec36c2357300b581fff7f415a1d1a0`; wheel SHA256:
  `15915d3ac973e5019727f731b731b712b16610bde950b9f6ef6b5de51f5bdb3a`.

All three fixtures remain synthetic. Their raw SHA256 values are unchanged:

| Case | Raw SHA256 | Native outcome |
|---|---|---|
| valid | ed2d4ae0c0f1860910e4e95fc538c44bb52974de5dc607c0a87956728058833c | Four readings; mean 0.03125 N; arithmetic PASS; uncertainty unknown; HELD |
| interrupted | 9e5b509c319d7e0171b562904326245f0df0d9c2b76818f7050793a19bf2af64 | Full malformed prefix/suffix retained; native refusal; no mean |
| insufficient-context | 44aa652a57fea108181025ce29bbc1c2652d84007593fb81c81df7f6b1dff69a | Two equal readings; mean 1 N; context null; uncertainty unknown; nominal OUTSIDE; HELD |

Fresh requests have their own host receipt and execution identities; they are not
claimed identical to the previous processing occurrences. Replay retains original
origin and bytes while creating distinct executions. The existing producer MCP
path permits inspection and refuses execution. The combined NCP source reader
inspected the new requests without dispatch or source mutation; this does not
claim a new full combined engineering run against the active ncp8 candidate.

## Remaining boundary

Real Linux PTY testing remains unavailable locally: WSL lists only stopped
docker-desktop, and Docker's Linux engine pipe is absent. No service was started.
This is controlled OS-seam evidence, not PTY, device, electrical, calibration or
safety/EMC qualification. Installed gauge/cable/board/supply/enclosure/radio facts
remain unknown. The existing product/bench and unsent CSA intake notes still apply.

The next bounded integration gate is adoption of the authoritative shared receiver
patch into the agreed NCP dependency, followed by the same cases on a real Linux
PTY and coordinated CI pins. Publication, merge, hardware operation and external
contact were not performed. Skills applied in this continuation: debugging and
error recovery, and test-driven development; the prior ownership and golden
fixture practices were preserved.

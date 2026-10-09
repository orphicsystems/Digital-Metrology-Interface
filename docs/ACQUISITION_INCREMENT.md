# GaugeLink bounded acquisition — 7 October 2026

Publication note: this is the 2026-10-07 verification snapshot. Original logs,
receipts, archives and review patches are retained locally; `validation/` and
`.work/` references identify nonpublic evidence, not files in this publication.
`LOCAL_VALIDATION_ROOT` replaces the private workstation directory; substitute
a short local path when reproducing commands. Statements about uncommitted
work or no publication describe the original verification session.

The bounded software increment is implemented and exercised with installed wheels.
Overall release/physical qualification remains **PARTIAL**. The new 39-case suite
passes without skips, and all three installed fixture journeys pass. Broader suites
retain the failures and skipped gates listed below. No merge, push, deployment,
visibility change, external contact, purchase or physical equipment operation occurred.

## Reconciled source and ownership

The open Engineering directory is a NET export, without Git metadata or the Link
modules required by GaugeLink. No existing work or process was replaced. A new
private checkout was created at `work/gaugelink` beneath that export. No applicable
repository AGENTS.md exists in either selected feature tree; the supplied user
instructions apply. This task had no earlier completed implementation turns.

| Item | Exact identity |
|---|---|
| Product repository | `https://github.com/atomtrapping/Notations-GaugeLink` (private) |
| Local branch | `codex/gaugelink-acquisition-integrity-20261007` |
| Base / unchanged HEAD | `7cd95b0a76a2b729c3d19496337d6c918b1bc7b6`, draft PR5 |
| Observed main | `d5466a6e58ddf699e4992da24cf5f68036f9bf79` |
| Merge base with main | `91423f7404614f35090a1880880ff622273347bf` |
| Implementation patch SHA256 | `ea16d459814cea7e275812277d047fd2992a95bf8edeeb922bd1f23e37ae62fe` |
| Shared Link/NCP repository | `https://github.com/atomtrapping/Notations-Engineering-Terminal` |
| Dependency base | `28644a197f82ca1c5169fd210516a2c9e8aa6dab`, PR211 |
| Local dependency branch | `codex/gaugelink-shared-bounds-20261007` |
| Shared patch SHA256 | `dd081e9a46468c03e0e615e1c4839b09136616b392c6e06216ffbb01b43e99ab` |

Open draft PRs 1–5 were read before selecting PR5. The stacked base refs are
8466737b (foundation), 8ec158c6 (SDK), 4884b503 (consumer), 26835b37
(references), and 7cd95b0a (station). None was advanced. Prior reports of Linux
PTY success and consolidated dependency wheels are historical evidence only.
The new checkouts started clean; all final modifications belong to this increment.
Running Codex/NCP/Kernel processes were left running.

The implementation patch is at `../.work/acquisition-evidence/gaugelink.patch`;
its stated hash covers code, tests, fixtures, product documentation and the embedded
shared patch, before this final verification note/evidence summaries were added.
The complete final staged review is also saved as `../.work/acquisition-evidence/final-review.patch`
with its SHA256 sidecar; it includes this report and verbatim validation artifacts.
The actual tested package bytes are independently identified by wheel hashes and
the per-file source inventory, so platform checkout line endings cannot masquerade
as identical installed artifacts. Changes remain local and uncommitted.

`link_sdk._sdk` imports the existing Link contract, serial receiver, Authority,
Journal/safe_path, gateway capture, scalar study and native file helpers. Only
`ciw/link_serial.py` changes in the dependency, coordinated with the active NCP
owner. Its exact patch is retained at
`validation/acquisition-20261007/shared-link.patch` (local-only receipt: `validation/acquisition-20261007/shared-link.patch`).
NCP owns all correction, covariance, mean/model, arithmetic audit, measurement
views and scientific decisions. Kernel/MCP owns native safeguards and agent access.

## Delivered behavior and changed paths

- `src/gaugelink/link_sdk.py`: forwards explicit byte/chunk/record/duration/idle
  bounds and host cancellation, exposes CLI bounds, checks optional native receipt
  metadata and retains the original profile/receipt/capture. Missing extended SDK
  support refuses explicitly instead of downloading code.
- Shared `src/ciw/link_serial.py`: bounded CRLF counting across reads, no record
  overread, idle timeout, cancellation/Ctrl-C during polling/read, and selected
  bounds in the existing serial receipt. Initialization/cleanup remain in this one
  authoritative receiver. No second transport or new instrument commands.
- `src/gaugelink/pinwheel.py`: validates structural analysis inputs, then lets the
  existing NCP decode operation record malformed/incomplete rejection. A failed
  prefix cannot become a successful mean. Native refused executions and exact
  source bytes now survive in the analysis directory.
- `src/gaugelink/station.py` and `tests/test_station.py`: accept the additive
  receipt and termination outcomes; malformed input is `ANALYSIS_INCOMPLETE` with
  an inspectable native refusal. Historical error records remain supported.
- `tests/test_acquisition.py`, packaged `fixtures/acquisition-corpus.json`, and
  `scripts/check_acquisition_installed.py`: golden fixtures, deterministic OS seam,
  installed CLI/NCP/MCP/replay demonstration and package-byte verification.
- `.gitattributes`: retained fixture/license and validation bytes do not undergo newline
  translation. The original fixture bytes were restored from Git blobs unchanged;
  the baseline publisher-license hash mismatch now passes.
- `docs/LINK_SBC_DEVELOPER_KIT.md` and `docs/STATION.md`: limits, supplied-product
  boundary, exact unknown hardware status and separate bench/CSA intake draft.

## Supported profile and limits

Software configuration: **Mark-10 Series 5 text subset**, numeric value plus exact
`N`, CRLF, normal polarity, real-time mode, 9600 baud/8N1, one opaque CH0 channel.
This is not evidence of an installed Series 5 gauge, capacity or compatible cable.
The [current manufacturer guide](https://mark-10.com/downloads/product-downloads/manualSeries5.pdf)
was consulted at sections 9.1/9.1.2/9.4/9.6/9.7, printed pages 17–22. Physical
status and the narrower interpretation of overload information are documented in
[the product/bench note](LINK_SBC_DEVELOPER_KIT.md#current-product-and-bench-status-7-october-2026).

| Control | Default | Admitted bound |
|---|---|---|
| Duration | 10 s | finite (0, 3600] s |
| Received bytes | 8192 | integer 1..8192 |
| Raw chunks | 64 | integer 1..128 |
| CRLF delimiters | 32 | integer 1..32 in GaugeLink |
| Idle timeout | disabled | optional finite (0, 3600] s |
| One serial read | at most 256 bytes | additionally limited by remaining bytes and delimiters |
| Scalar study | 1..32 complete lines | at most 128 bytes/line and 8192 bytes/stream |

Whichever acquisition bound is reached first stops reception. Delimiters are not
valid-reading counts. Fragmentation can exhaust the chunk budget sooner. The
inherited Notation scalar grammar admits signed decimals, including explicit plus;
the manufacturer says its plus sign is omitted, so the plus fixture is a software
compatibility case. Original lexical precision stays in raw bytes; the existing
decoder produces binary64 values. Its finite numerical bound of 1e100 is a parser
limit, **not** a force range. Actual instrument range/resolution remain unknown.

Unsupported units, exponent/comma forms, non-ASCII, OVER/status-like tokens and
incomplete endings refuse without repair. No drop detection without source sequence,
or detection of every syntactically valid corruption, is claimed. Link sequence
numbers identify host-retained chunks, not a gauge-generated sample counter.
Equal readings are separate occurrences. Receipt ticks remain exact integers,
including >2^53; acquired_at, synchronization and clock uncertainty are not invented.
Context/procedure/device/channel references and raw-record quality fields remain
inside the existing retained contract. This receiver originates no device quality
flags that it cannot observe. Derived views are not an independent source of them.

Read-only tests constrain OS open flags, disable echo/software flow control, allow
only TTY exclusivity/configuration restoration, forbid data writes, and cover
initialization and restoration errors. These are software-seam results. They do
not establish electrical isolation, control-line behavior or Linux driver behavior.

## Installed demonstration

Retained output: `LOCAL_VALIDATION_ROOT/gl-20261007`.
Each case contains original.bin, restored.bin, capture/profile/receipt/journal,
analysis/study/request.json, native workspace/executions, and replay. Valid cases
also contain the existing measurement bundle, feedback and offline Dashplate.
The machine-readable installed summary (local-only receipt: `validation/acquisition-20261007/installed-summary.json`)
contains exact commands, runtime fingerprint, package identities and outcomes.

| Synthetic case | Raw bytes / SHA256 | Observed result |
|---|---|---|
| valid | 38 / `ed2d4ae0c0f1860910e4e95fc538c44bb52974de5dc607c0a87956728058833c` | Four readings, indicated values 0.125, -0.25, 0.125, 0.125 N; native identity-corrected mean 0.03125 N; arithmetic PASS; uncertainty null, inspection HELD |
| interrupted | 17 / `9e5b509c319d7e0171b562904326245f0df0d9c2b76818f7050793a19bf2af64` | Valid prefix plus OVER and incomplete suffix retained; one refused decode occurrence; no accepted scalar result or mean |
| insufficient-context | 18 / `44aa652a57fea108181025ce29bbc1c2652d84007593fb81c81df7f6b1dff69a` | Two equal indicated readings retained separately; native mean 1 N; all component context null; uncertainty null and HELD; nominal comparison OUTSIDE against the retained 0.03125 N target |

These are newly authored synthetic fixtures. No captured physical data is used.
The first two scenarios have explicitly synthetic part revision/lot/fixture IDs and
a retained procedure; material is unknown and the polymer compression scenario is
not a validated physical method. The third deliberately has no component context.
An arithmetic success does not resolve those missing facts. The malformed native
inspection summary has origin null because decoding failed; its original capture
and request still explicitly retain synthetic origin. The summary does not relabel it.

Replay preserves original evidence identity and exact source bytes, while every
reprocessing occurrence has new execution IDs. All three actual existing stdio
MCP paths allowed net_inspect and refused net_execute. No MCP server was added.
For a refused analysis use the existing NCP reader:

```sh
python -m ciw.link_study_cli inspect PATH/analysis/study
```

## Fresh verification and artifacts

Host: Windows 11 build 26200, x64 CPython 3.12.14 (MSC 1944). Exact installed pins:
NumPy 2.4.3, cryptography 46.0.0, websockets 16.0, pytest 9.0.2. Source tests use
the explicit GaugeLink pyproject to avoid inheriting the outer NET export's
`pythonpath=src`. Final packages are noneditable in sibling `gaugelink-installed-env`.

| Check | Observed result |
|---|---|
| Initial run with inherited outer pytest root | 2 failed, 33 passed, 5 skipped; root misconfiguration and fixture translation recorded |
| Correct-root original product baseline | 3 failed, 66 passed, 44 skipped, 15 errors; 19 subtests passed |
| Failing regression before implementation | 17 failed, 1 passed |
| Initial focused green | 33 passed, 2 Linux skips |
| First golden corpus suite | 36 passed |
| Final source product suite | 106 passed, 2 failed, 44 skipped, 15 errors; 19 subtests passed |
| Final shared Link/study/measurements/pinwheel | 343 passed, 2 failed, 29 skipped, 602.39 s |
| Unchanged shared receiver permission reproductions | Same two failures on Windows; 72 deselected |
| Final installed acquisition suite | 39 passed, zero failures/skips, 112.96 s |
| Installed three-case CLI/NCP/replay/stdio-MCP | PASS_SOFTWARE_SEAM_ONLY |
| Installed NCP owner's consumer journey | 33 commands passed; three expected unresolved/refused outcomes |
| Independently repeated installed NCP source inspection | Three commands passed, zero new scientific executions; exact raw bytes and producer files unchanged |
| Kernel/MCP owner's source-assembly compatibility | Six checks passed: three cases at two protocol versions; original session/execution/result IDs retained |
| Source / wheel / installation identity | All 20 GaugeLink and 439 NET package files matched |
| Compilation; code/docs whitespace; reverse patch applicability | Passed |

The 39 new cases are repeated across source/installed runs, not additional unique
cases. The installed qualifier's first long-path run passed its tests but failed
creating a pinwheel occurrence file (WinError 3). The same code/wheels passed at
the shorter path above. The failed directory and log remain intact.

Product failures: the pinned PR211 dependency does not contain the separate
`ciw.data_sources` bridge; inherited pinwheel tests attempt Linux PTY imports on
Windows (one failure plus 15 setup errors). Both occur in the original baseline.
The remaining 44 product skips are Linux station/SDK tests plus the alternate
core-only dependency-absence case. The shared suite's two failures expect
PermissionError but the unchanged Linux-only driver rejects Windows first.
Its 29 skips cover 28 native-C codec cases without the required compiler/source
test setup and one actual Linux PTY test. No failed gate was disabled or waived.

Commands, relative to the GaugeLink root unless stated:

```powershell
.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests
.venv/Scripts/python.exe -m pytest -c pyproject.toml -q tests/test_acquisition.py
# In work/gaugelink-net:
../../.venv/Scripts/python.exe -m pytest -c pyproject.toml -o pythonpath= -q tests/test_link.py tests/test_link_study.py tests/test_link_measurements.py tests/test_link_pinwheel.py
# Back in GaugeLink; the baseline helper loads exact git-show bytes, no working-tree mutation:
.venv/Scripts/python.exe .work/acquisition-evidence/check_baseline_permissions.py
uv build --python .venv/Scripts/python.exe --wheel --out-dir .work/acquisition-evidence/wheels/product .
uv build --python .venv/Scripts/python.exe --wheel --out-dir .work/acquisition-evidence/wheels/net ./work/gaugelink-net
../gaugelink-installed-env/Scripts/python.exe -I scripts/check_acquisition_installed.py --product-wheel .work/acquisition-evidence/wheels/product/notations_gaugelink-0.1.0-py3-none-any.whl --net-wheel .work/acquisition-evidence/wheels/net/computational_instrumentation_workbench-0.1.0-py3-none-any.whl --output-dir LOCAL_VALIDATION_ROOT/gl-20261007
.venv/Scripts/python.exe -m compileall -q src tests scripts
git diff --cached --check -- . ':(exclude)validation/**'
git -C work/gaugelink-net apply --reverse --check ../../validation/acquisition-20261007/shared-link.patch
```

Choose a new output directory on rerun. The installed-environment dependency
installation is explicit; the qualifier performs none. The shared patch must be
applied to the exact base before building NET. The retained XML contains verbatim
traceback whitespace, and unified-patch context lines contain significant spaces.
Whitespace checking is applied to code/docs; evidence is preserved byte-for-byte
and the patch itself is checked by Git application, not rewritten for formatting.

- GaugeLink wheel SHA256: `55e14104409a2195750d8094856e40b0a8097e9c8481f9db442ba926855caf13`.
- NET wheel SHA256: `c8795e89d7e1f7c31b943d57fdfdfbdbae6589b6b3ad09296b84382dafed0527`.
- Shared runtime fingerprint: `ac13893515a07e0db69c116f9b570f914da65613948da07237fa49209a37be7c`.
- Full logs, wheels, baseline helper, implementation patch and per-file source
  inventory: `../.work/acquisition-evidence/`. `evidence-index.json` hashes the
  retained logs/artifacts; `source-identity.json` records complete package files.
- Retained candidate evidence copies: `../validation/acquisition-20261007/`
  contains baseline/red/green/final JUnit records, installed summary and shared patch.
  They are local review artifacts, not evidence of publication or a released package.

## Remaining gates and handoff

Parser/contract and controlled transport-seam evidence pass for the new increment.
Real Linux PTY, real-device capture, electrical, physical, calibration and safety/EMC
qualification have **not** been performed in this task. Docker's Linux backend was
unavailable and WSL exposed only docker-desktop. No host service was started.
All hardware identities remain unknown. See the product/bench note for the unsent
CSA intake draft and missing reference tests.

The unchanged hosted workflows still pin earlier, unpatched NET candidates.
They need coordinated dependency adoption before this increment can be published
as CI-qualified. No hosted green check or full NET-monorepo/ARM qualification is
claimed. Windows long output paths are an additional observed limitation.

NCP's installed source-inspection candidate completed 33 console commands against
the exact three native requests: inspect source before computation, refuse a stale
request reference and missing compute grant, compile/run with an explicit grant,
inspect/next, legacy alias parity, restore and reopen source. Native review outcomes
were `EVIDENCE_REQUIRED` (valid), `ANALYSIS_UNRESOLVED` (interrupted, no result IDs),
and `REQUIREMENTS_NOT_MET` (insufficient context, arithmetic PASS but nominal FAIL).
The owner's first harness incorrectly expected EVIDENCE_REQUIRED for that last
case; only the assertion was corrected, and its failed log remains retained.
All physical and independent-evidence obligations remain unresolved.

That separate consumer uses base `26ffb9c06dec36c2357300b581fff7f415a1d1a0`,
NCP patch `8e59253edc0a38755d5f5ecb4e70d2928b6509abba7e95f31e5b117dfc8117b7`,
and wheel `51aff61af2c3caeb14446cbbd730db6964e5f348c0538d4c2789b3907b301270`.
Its 440 package files were independently rechecked against the installed files and
wheel. GaugeLink also independently repeated all three read-only source commands,
verified original/copied request equality, raw bytes and unchanged producer file
snapshots. Exact commands, dependency identity and retained owner-report hashes are
in cross-consumer verification (local-only receipt: `validation/acquisition-20261007/cross-consumer-verification.json`).
The helper is `.work/acquisition-evidence/verify_owner_handoff.py`; it performs no
scientific computation. This consumer wheel does not include the receiver patch.

The Kernel/MCP owner also supplied six subprocess checks against those native
outcomes at protocols 2025-11-25 and 2025-06-18: no grants or recomputation, with
original session/execution/result IDs preserved. This is explicitly **source-assembly
compatibility**, not an installed combined wheel. The copied
MCP report (local-only receipt: `validation/acquisition-20261007/mcp-owner-report.json`) records the
four exact owner file hashes and scope. Its main-based catalog/runtime-identity
safeguard patch is not included in either installed wheel above. Coordinated adoption
and a combined installed qualification remain necessary.

Next bounded increment: adopt the authoritative shared receiver patch in the
agreed NCP dependency, update its CI pin, and run the same timeout/cancel/record
bound cases through a genuine Linux PTY before a separately approved physical
bench session. Keep inspection before computation and all raw/refusal evidence.

Skills applied: agent-skills/test-driven-development (observed red then minimal
fix); engineering-suite-build/api-and-interface-design (additive native receipt,
bounded typed inputs and legacy receipt compatibility); vibe-coding/vibe-compatibility
golden-master recipe (reviewed semantic golden fields plus raw/identity assertions);
engineering-suite-review/security-and-hardening (untrusted bytes, bounded input,
no executable payload or TX); codex-engineering-guardrails/code-verification
(exact source/artifact identity, baseline classifications and separate evidence gates).
No delegated subagents or unrelated hardware/EMC/debugging claims were introduced.

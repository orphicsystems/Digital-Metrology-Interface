# GaugeLink capture to NET feedback review

The optional `gaugelink.pinwheel` consumer closes the application sequence from a
finished [SDK acquisition](LINK_SBC_DEVELOPER_KIT.md) to the existing NET scalar
study, measurement bundle, uncertainty-improvement proposal, arithmetic audit and
five-blade offline Dashplate. It does not create another device protocol, journal,
calibration algorithm, model registry, authority service or fleet-learning system.

## Use with a completed, explicitly selected acquisition

```sh
python -m gaugelink.pinwheel example --instance-id local-lab \
  --expected-mean 2 --target-uncertainty 0.05 --output analysis.json
python -m gaugelink.pinwheel process sdk-capture analysis.json --output-dir processed
python -m gaugelink.pinwheel inspect processed
```

`example` declares an identity correction, an exact comparison reference, no
calibration certificate and UNKNOWN covariance. It is not a calibration. Review
the analysis input range and reference for the actual procedure. Supply a full
native ordered joint covariance only when the evidence supports it; unknown does
not become zero or a sensor specification guessed by the application.

The consumer calls the installed NET APIs. It performs no port access, auto-
reconnect, network request, polling, zeroing, flashing or output command.
The earlier SDK/core CLI and their contracts are unchanged. Original instrument
settings and IDs remain operator declarations, not authenticated hardware facts.

## Original source integrity

Processing requires `profile.json`, `receipt.json`, `capture.json` and the
original closed Link outbox. Exact manifest, boot, procedure, context, byte/chunk
counts and origin are checked. A pending nonempty WAL refuses. A bounded (64 MiB)
checkpointed database snapshot is read in a temporary directory and compared
with the original again. This prevents even SQLite read-only SHM/WAL bookkeeping
from appearing in the original source directory. Concurrent capture is unsupported;
stop/checkpoint acquisition first. Byte matching does not authenticate a device.

The three original JSON files and exact analysis bytes are retained in the
output. Original study and measurement occurrences are preserved by NET. A
content-bound processing manifest is written last. Numerical refusals leave
inspectable partial study records, not fabricated success or a physical release.

Subsequent `inspect` requires only retained output, not the old device/cache.
It verifies the original profile/procedure, analysis, study, measurement bundle
and exact proposal. It never reopens a port or grants historical permission.
Use `net link pinwheel restore-source processed/feedback --output-dir recovered`
to recover the original study and `net link pinwheel mcp processed/feedback` for
existing read-only MCP access.

## Feedback semantics

NET retains the full correlated input covariance, signed cross-terms and separate
hypothetical `D Sigma D` scenarios. A better individual sensor can worsen total
uncertainty by removing error cancellation. An already-met numerical objective
produces no required augmentation. Missing covariance produces no ranked proposal.
No scenario is presented as measured improvement, automatic sensor placement,
dollar ROI, physical model validation or a customer-data contribution.

The five UI areas share the same original source. **Verified Physical State** is
a target with **NOT_ESTABLISHED** status, not a new ledger or certification.
Augment/Measure/Translate reuse existing evidence; Understand adds scoped
counterfactual arithmetic; Operationalize produces a human-reviewable experiment
proposal. No deployment, new physical acquisition, machine authority, model
training or cross-customer aggregation is performed.

## Packaging and remaining gates

The private product imports a separately installed reviewed NET wheel. It does
not copy NET code. Repository privacy and existing license terms are unchanged;
privacy alone does not settle the license obligations of a combined release.

The installation checker requires both complete installed packages, compares
wheel/source bytes, runs actual SDK/feedback tests outside the checkout, and
runs the original core demo/retry/verify paths. Physical gauge/cable/board,
calibration reference, acquisition completeness/timing, fit/power/thermal, ARM,
full-repository regression and production qualification remain separate. The
native typed-data Workbench owner is integrated and checked by the paired NCP
[provisioned profile gate](https://github.com/atomtrapping/Notations-Control-Protocol/blob/d242abd94f55dc415f1919a22dcddca337fa9485/docs/provisioned-link-profiles.md).

## Explicit private-repository CI gate

The manual `pinwheel.yml` workflow checks this package against exact NCP commit
`d242abd94f55dc415f1919a22dcddca337fa9485` in
`atomtrapping/Notations-Control-Protocol`. The SDK and reference workflows use
the same revision. Both repositories are
private, so a maintainer must provision a narrowly scoped read-only
`GAUGELINK_NET_READ_TOKEN` and explicitly dispatch the workflow. No token was
created or checked by this increment; absent access fails the preflight. No
public mirror, unauthenticated checkout fallback or automatic workflow dispatch
is introduced. The existing ordinary core workflow remains core-only, now
installing its actual pytest dependency and using pytest discovery; optional
NET tests are not misrepresented as passing when NET is absent.

The complete installed-pair qualification and remaining platform/physical limits
are recorded in the [developer-kit dependency note](LINK_SBC_DEVELOPER_KIT.md#installed-dependency-qualification).

The paired NCP revision includes scoped knowledge/evidence/shared-work profiles
and Windows retained-path/publication repairs. Discovery, citations and candidate
submissions do not grant acquisition, native execution or inspection acceptance
authority. See the
[shared system acceptance](https://github.com/atomtrapping/Notations-Control-Protocol/blob/d242abd94f55dc415f1919a22dcddca337fa9485/docs/GAUGELINK_SYSTEM_ACCEPTANCE.md)
and [system coherence](https://github.com/atomtrapping/Notations-Control-Protocol/blob/d242abd94f55dc415f1919a22dcddca337fa9485/docs/NCP_SYSTEM_COHERENCE.md)
notes for the tested boundaries and remaining qualification limits.

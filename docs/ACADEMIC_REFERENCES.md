# GaugeLink institutional reference integration

GaugeLink can now prepare and review **published reference data** using the
installed NET Link reference APIs. This optional application does not add a
numerical model, scientific ledger, hardware adapter or source-download service.
The ordinary core remains usable without NET; catalogue inspection is offline.

## Acquired and integrated

**NIST Pontius**: the complete original Dataplot file, 40 observations, exact
publisher Git blob `62e5292ae7798d61e18da8ef6cc8b9e41337b4e5`. Evaluates NIST's
published quadratic coefficients and residual statistic. Units, acquisition
time and joint measurement covariance are unspecified. The data is **not** a
force-gauge calibration certificate, and this increment performs no model fit.

**PTB / Helsinki MH44**: 17 selected frequency rows and the original 12-column
header from Weber, Wilkens and Eichstädt's hydrophone reference tutorial,
[DOI 10.5281/zenodo.10079801](https://doi.org/10.5281/zenodo.10079801).
Source lines 1–18 of `MW_MH44ReIm.csv` at commit
`2de078bd09a58ed4063d2a6b477a94310a6e1039` were LF-reserialized; the complete CSV
is not included or hash-verified. The native pointwise real/imaginary covariance
and its signed cross term enter NET's existing uncertainty transport. There is
no whole-spectrum independence assumption and no deconvolution reproduction.

The packaged JSON fixtures retain source bytes separately from interpretations.
`academic-reference-catalog.json` contains scope, origins, hashes, source URLs,
DOIs and experiment split-group labels. These labels do not constitute a trained
model or train/test split. Runtime profiles are fixed in installed NET code;
metadata cannot select executable code or an arbitrary input path.

## Four separately catalogued candidates

| Source | Why retained in the catalogue | Status |
|---|---|---|
| UCI / ZeMA hydraulic rig, DOI `10.24432/C5CW21` | 2,205 60-second cycles with pressure, flow, temperature and condition targets; CC BY 4.0 | Metadata reviewed; archive download failed; no sensor arrays acquired or integrated |
| IFDS / SIMODS AD-EnKF, DOI `10.1137/21M1434477` | Peer-reviewed filtering/dynamics-learning method, official institutional index and authors' `ymchen0/torchEnKF` code | Method/code reference, not measured data; no algorithm reproduction or license conclusion |
| TU Graz multiline TRL, DOI `10.3217/gvzyw-1ea97` | RF measurement/calibration data with accompanying computational work | Metadata only; archive and rights not qualified |
| PTB PyDynamic | Established dynamic-measurement uncertainty research software | Metadata only; not installed, vendored or executed |

UCI and the corresponding Zenodo hydraulic archive are aliases for one experiment,
not independent validation sets. Its vibration field is sampled at 1 Hz and
must not be relabelled as a high-frequency accelerometer waveform. Future splitting
must respect cycle/experiment identity; no random row split was performed here.

## Usage

Install the reviewed NET branch separately, then this package:

```sh
python -m gaugelink.references catalog
python -m gaugelink.references run nist-pontius --output-dir nist-review
python -m gaugelink.references run ptb-mh44-first17 --output-dir mh44-review
python -m gaugelink.references inspect nist-review
python -m gaugelink.references report mh44-review --output mh44.html
python -m gaugelink.references export mh44-review --output-dir mh44-export
python -m gaugelink.references replay nist-review --output-dir nist-replay
python -m gaugelink.references mcp mh44-review
```

These operate offline without ports, radios, customer uploads or instrument
commands. Every output destination must be new.

An existing validated `notations.measurement-bundle.v1` can carry a separately
stored **supporting-reference** relation:

```sh
python -m gaugelink.references attach measurements.json mh44-review \
  --purpose method_research --output reference-attachment.json
python -m gaugelink.references inspect-attachment reference-attachment.json \
  measurements.json mh44-review
```

The relation binds the exact original measurement IDs and reference execution /
result occurrences. A replay with equal source data but different occurrences
cannot be substituted. Attachment does not mutate measurements, uncertainty,
calibration, models, qualification or the original investigation. It cannot
claim that a hydrophone calibration applies to a force gauge.

## Rights and evidence boundaries

`fixtures/reference-rights.json` retains the exact NIST notice and identifies
the packaged plaintext `reference-GPL-3.0.txt`, matching the academic repository's
license blob. NIST declares
NIST-PD. The academic source has a repository GPL notice; a separate data-specific
grant was not established. Keep the attribution, selection description and
rights record with exports. No proprietary code is relicensed and no blanket
training permission is inferred. No paywalled article text or upstream algorithm
code is included.

Peer review or institutional custody improves source accountability, not physical
calibration authority for our instrument. The reference numerical audits prove
scoped mapping/arithmetic, not current measurement truth or a complete reproduction
of a SIMODS paper. New device evidence and independent calibration still belong
in the existing GaugeLink/NET investigation path.

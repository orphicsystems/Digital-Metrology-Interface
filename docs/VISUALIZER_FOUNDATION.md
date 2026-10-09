# GaugeLink visualizer foundation

This is the presentation-independent core for the GaugeLink–NCP visualizer.
The exported page is a Figma-mapped instrument workspace. Replay, selection,
and evidence stay presentation-independent. The authorized frames are
`2:68` (visual language) and `8:15` (component mapping) in
`vpN4lHkZGumNajkwex7H8V`.

The design package, token map, glossary, and remaining Figma checklist live in
[the design handoff](VISUALIZER_DESIGN_HANDOFF.md).

## Run

```sh
python -m gaugelink station visualize --workspace --output workspace.html
python -m gaugelink station visualize --demo-scenario normal --output normal.html
python -m gaugelink station visualize --demo-scenario recovered --output recovered.html
python -m gaugelink station visualize --demo-scenario stale --output stale.html
python -m gaugelink station visualize --demo-scenario out-of-range --output out-of-range.html
python -m gaugelink station visualize --run station-demo --output retained.html
```

`--workspace` embeds every synthetic source in one page so the operator can
open a source, inspect a reading, trace its retained dependency neighborhood,
compare profiles, diagnose a fault, and export identifiers. `--run` requires the compatible NCP package because it
validates retained Station and NCP records. The demonstrations do not. Open
the HTML file directly. Playback, selection, inspection, compare, and export
do not acquire, reconnect, transmit, or authorize anything.

## Separation

| Module | Responsibility |
| --- | --- |
| `gaugelink.visualizer.model` | Retained/synthetic projection, schema validation, provenance and diagnostics |
| `gaugelink.visualizer.graph` | Retained dependency-graph projection, selection neighborhood, and calibration review impact |
| `gaugelink.visualizer.spectral` | Known-graph Laplacian fixtures and a bounded statistical-similarity experiment |
| `gaugelink.visualizer.workspace` | Catalog, journeys, compare, export, and source switching |
| `gaugelink.visualizer.replay` | Illustrative playback index, zoom window, and synchronized selection |
| `gaugelink/visualizer/replay.js` | The same playback, compare, export, and graph-selection contract for the browser |
| `gaugelink.visualizer.shell` | Figma instrument HTML shell and replaceable tokens |

The shell reads a validated workspace. It does not calculate means, uncertainty,
calibration, or electrical behavior. Display precision is never copied into
instrument resolution. A failed retained source stays unavailable; synthetic
fixtures are not substituted for it.

## Journeys and components

`component_inventory()` is the stable inventory. The workspace journeys are
`inspect`, `compare`, `diagnose`, and `export`.

- `source-selector` labels each source as `REPLAY` or `SIMULATION`. Live is
  unsupported.
- `health-strip` shows transport, data quality, analysis validity, and physical
  qualification as separate fields.
- `primary-measurement` shows the original token, unit, quantity, and
  uncertainty. Unknown uncertainty stays unknown.
- `measurement-trace` and `event-timeline` write the shared selection.
- `correction-profile` and `provenance` follow that selection, including
  out-of-range refusal.
- `dependency-graph` projects the retained computational neighborhood. Selecting
  a measurement shows its raw source, correction profile, covariance, analysis,
  and downstream claims. Highlighting a correction-profile change names exactly
  the retained results that need review. The walk does not recompute values or
  covariance. Provenance, physical coupling, and statistical similarity stay
  separate; a single force channel does not grow a spatial sensor graph.
- `compare-panel` shows declared fields only. It does not compute accuracy.
- `evidence-export` downloads identifiers for the selected event or current
  source. It is not a second evidence ledger.
- `acquisition-hold` keeps capture, reconnect, and transmit disabled.

Explicit fixture states are `normal`, `empty`, `malformed`, `interrupted`,
`recovered`, `stale`, and `out-of-range`. Sample payloads are in
`src/gaugelink/fixtures/visualizer-samples.json`. Known-graph connectivity
fixtures live in `src/gaugelink/fixtures/known-graphs.json`. A vanishing second
Laplacian eigenvalue means the abstract graph is disconnected — isolated nodes
or two or more nonempty groups. That diagnostic is not applied to the force
channel, does not identify calibration or a physical fault, and is checked only
against those fixtures plus a withheld synthetic multi-channel experiment.

## Design tokens

The instrument shell uses only these semantic tokens: `color-canvas`, `color-surface`,
`color-inset`, `color-text`, `color-muted`, `color-line`, `color-accent`,
`color-warning`, `color-danger`, `color-ok`, `color-focus`, `font-body`,
`font-title`, `font-data`, `space-1`, `space-2`, `space-3`, `radius`,
`size-focus`, and `motion-duration`. Status text remains present when color is
removed. Figma variables in `vpN4lHkZGumNajkwex7H8V` are assigned to these
names. Replay and selection code still contain no color literals. Display faces
are named SIL OFL families with system fallbacks; the export does not fetch fonts.

## Agent-context gap

The current code already keeps three representations distinct:

| Representation | Current location | Gap |
| --- | --- | --- |
| Retained original evidence | Station capture, raw bytes, original numeric token when NCP records one | The active NCP decoder does not currently supply the original lexical token, so retained projections label it unknown |
| Typed analysis record | Existing NCP study result and measurement bundle | No second analysis engine is added |
| Compressed agent context | Not generated | A stored hash is not treated as replayable content |

The visualizer shows the agent path as evidence availability, then explicitly
`NOT_RECORDED` proposal/checks and `NOT_AUTHORIZED` execution. A confidence value
cannot authorize an action. Projecting real NET Agent Protocol requests, grants,
budgets, and fresh-versus-same-attempt replay requires the exact NCP record
schema, which is not available in this workspace. GaugeLink PR #7 remains at
`b09b6d267063361fbcc34016ba126ec6a660c1fd`. NCP PR #224 was not readable with
the current credentials.

# Behind the Wires functional foundation

This is the presentation-independent core for the GaugeLink–NCP visualizer.
The exported page is a neutral test shell, not the final branded interface.
The instrument-console visual language lives in Figma and in
`docs/behind-the-wires-console.html`. Mapping that shell onto these tokens must
not change record access, replay, selection, or scientific meaning.

- Figma: [Behind the Wires Console](https://www.figma.com/design/vpN4lHkZGumNajkwex7H8V/Behind-the-Wires-Console?node-id=2-68)

## Run

```sh
python -m gaugelink station visualize --demo-scenario normal --output normal.html
python -m gaugelink station visualize --demo-scenario malformed --output malformed.html
python -m gaugelink station visualize --demo-scenario interrupted --output interrupted.html
python -m gaugelink station visualize --demo-scenario empty --output empty.html
python -m gaugelink station visualize --run station-demo --output retained.html
```

`--run` requires the compatible NCP package because it validates retained Station
and NCP records. The four demonstrations do not. Open the HTML file directly.
Playback, selection, inspection, and export do not acquire, reconnect, transmit,
or authorize anything.

## Separation

| Module | Responsibility |
| --- | --- |
| `gaugelink.visualizer.model` | Retained/synthetic projection, schema validation, provenance and diagnostics |
| `gaugelink.visualizer.replay` | Illustrative playback index, zoom window, and synchronized selection |
| `gaugelink/visualizer/replay.js` | The same playback contract for the browser |
| `gaugelink.visualizer.shell` | Neutral HTML test shell and replaceable tokens |

The shell reads a validated view model. It does not calculate means, uncertainty,
calibration, or electrical behavior. Display precision is never copied into
instrument resolution.

## Components and states

`component_inventory()` returns the stable component identifiers:

- `run-metadata`
- `measurement-trace`
- `processing-map`
- `evidence-inspector`
- `provenance`
- `diagnostic-timeline`
- `agent-use`

Each component declares the model fields it reads. Only trace, evidence, and
diagnostics write the shared selection index. Processing, provenance, and agent
views follow that selection.

Explicit states are `loading`, `ready`, `empty`, `malformed`, `interrupted`,
`recovered`, `analysis-unavailable`, `unsupported`, and `agent-not-recorded`.
Sample payloads for the four demonstrations are in
`src/gaugelink/fixtures/visualizer-samples.json`.

## Design tokens

The test shell uses only these semantic tokens: `color-canvas`, `color-surface`,
`color-text`, `color-muted`, `color-line`, `color-accent`, `color-warning`,
`color-danger`, `color-ok`, `font-body`, `font-data`, `space-1`, `space-2`,
and `radius`. Status text remains present when color is removed. The final
Figma theme should assign these tokens rather than adding color literals to
the replay or selection code.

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

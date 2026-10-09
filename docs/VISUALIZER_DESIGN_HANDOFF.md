# GaugeLink visualizer design handoff

This is the component and token package for the authorized Figma instrument
shell. Replay, selection, and evidence contracts stay presentation-independent.

## Authorization status

| Item | Status |
| --- | --- |
| Figma file | `vpN4lHkZGumNajkwex7H8V` |
| Visual language frame | `2:68` `GaugeLink Console` |
| Workspace mapping frame | `8:15` `GaugeLink Workspace` |
| Design version | `instrument-console-v1` |
| Licensed display fonts | Orbitron, IBM Plex Mono, and Space Grotesk are SIL OFL 1.1; named in CSS, not bundled, not fetched |

The owner authorized this file. `component_inventory()["figma"]` and
`workspace["figma"]` must keep these identifiers. Do not invent a second file
or treat an attached community kit as the instrument language.

[GaugeLink Console](https://www.figma.com/design/vpN4lHkZGumNajkwex7H8V?node-id=2-68)
is the visual source. [GaugeLink Workspace](https://www.figma.com/design/vpN4lHkZGumNajkwex7H8V?node-id=8-15)
maps every inventory component, including the retained dependency graph.

## Journeys

Users must still complete these paths after the instrument tokens are applied.

| Journey | Goal |
| --- | --- |
| Inspect | Open a source, read separated health, inspect a reading, and trace its retained dependency neighborhood |
| Compare | Compare two sources or correction profiles without computing accuracy |
| Diagnose | Investigate a fault or recovery without granting authority |
| Export | Download projection identifiers with an explicit scope |

Live capture is labelled unsupported. Acquisition, reconnect, and transmit stay
visually and technically distinct and disabled.

## Component inventory

`gaugelink.visualizer.component_inventory()` is the machine-readable source.
Each component lists anatomy, properties, variants, and states.

| Code id | Figma-facing name | Writes selection? |
| --- | --- | --- |
| `source-selector` | Source selector | Source only |
| `journey-nav` | Journey navigation | Journey only |
| `health-strip` | Health strip | No |
| `run-metadata` | Run metadata | No |
| `primary-measurement` | Primary measurement | No |
| `measurement-trace` | Measurement trace | Yes |
| `event-timeline` | Event timeline | Yes |
| `processing-map` | Processing map | No |
| `dependency-graph` | Dependency graph | Graph focus only |
| `evidence-inspector` | Evidence inspector | Yes |
| `correction-profile` | Correction profile | No |
| `provenance` | Provenance | No |
| `diagnostic-timeline` | Diagnostic timeline | Yes |
| `compare-panel` | Compare panel | Compare source |
| `evidence-export` | Evidence export | Export scope |
| `acquisition-hold` | Acquisition hold | No |
| `agent-use` | Agent use | No |

Selection in trace, timeline, evidence, or diagnostics must update the others.
Journey changes preserve the selected event.

## Tokens

The functional shell uses only semantic tokens. Assign Figma variables to these
names rather than adding color literals to replay or selection code.

| Token | Role |
| --- | --- |
| `color-canvas` | Page ground |
| `color-surface` | Panel fill |
| `color-inset` | Inset display and hold surfaces |
| `color-text` | Primary text |
| `color-muted` | Secondary text |
| `color-line` | Borders |
| `color-accent` | Selection |
| `color-warning` | Degraded or unknown status |
| `color-danger` | Fault or refusal |
| `color-ok` | Accepted or available |
| `color-focus` | Keyboard focus |
| `font-body` | UI copy |
| `font-title` | Headings |
| `font-data` | Numerals and bytes |
| `space-1` / `space-2` / `space-3` | Tight, panel, and section spacing |
| `radius` | Panel corner |
| `size-focus` | Focus outline width |
| `motion-duration` | Illustrative playback interval |

The instrument shell names Orbitron, IBM Plex Mono, and Space Grotesk under SIL
OFL 1.1 and falls back to the system stack. Font files are not bundled and are
not fetched, so the exported page stays offline. Do not purchase fonts or
upload private files to new services.

## Fixtures

`src/gaugelink/fixtures/visualizer-samples.json` is lock-stepped to
`synthetic_model()`:

| Fixture | What it shows |
| --- | --- |
| `normal` | Complete synthetic series |
| `empty` | Explicit no-data state |
| `malformed` | Rejected token, analysis unavailable |
| `interrupted` | Transport fault and a recovered trailing reading |
| `recovered` | Completed run with a recovered indication |
| `stale` | Referenced but unvalidated correction profile |
| `out-of-range` | Declared range 1–4 N with 8 N and 9 N refused |

Known-graph fixtures in `src/gaugelink/fixtures/known-graphs.json` check Laplacian
connectivity only. `two-groups` is the counterexample: λ₂ is zero without any
isolated node. Those fixtures are not a force-channel view.

A green transport chip must not be readable as calibration or certification.
Physical qualification remains `NOT_ESTABLISHED` in every fixture.

## Responsive behavior

| Width | Behavior |
| --- | --- |
| ≥ 700 px | Four-column health and metadata |
| < 700 px | Single-column health, metadata, and definition lists |
| 360 px | Minimum readable width; wrap controls; keep numerals on one line if possible |

Trace rendering is windowed (`visibleWindow` 240). Windowing must not drop
events from the retained model.

## Glossary

| Term | Meaning |
| --- | --- |
| Source | A retained run or synthetic demonstration already loaded in the page |
| Replay | Inspection of a retained Station run; not live |
| Simulation | Deterministic synthetic fixture |
| Live | Unsupported in this inspection shell |
| Indication | Original numeric token of the selected event |
| Uncertainty | Declared analysis uncertainty; unknown stays unknown |
| Validated range | Indicated-force domain on a correction profile |
| Physical qualification | Independent of transport health |
| Export | Projection identifiers, not a new evidence ledger |
| Dependency graph | Retained computational edges from raw source to result and claim |
| Review impact | Downstream retained results if the correction profile changes |
| Physical coupling | Not established by the provenance graph |
| Statistical similarity | Not used for a single scalar force channel |

## Established visual direction

The authorized frames are a purpose-built digital instrument: pale technical
canvas `#e6ece3`, dark inset displays, Orbitron titles, IBM Plex Mono numerals,
and pill-radius panels. The analog scale on `2:68` is visual chrome for the
primary readout. It is not a live instrument and does not move a needle from
playback. Do not add unrelated cyberpunk effects or treat community UI kits as
this language.

## Checklist for the Figma shell

- [x] Authorized file key and node ids are recorded
- [x] Design version is recorded in `component_inventory()["figma"]`
- [x] Every token above has a Figma variable
- [x] Every component above is present on `8:15`
- [x] Fonts are license-verified SIL OFL faces, named only, not bundled or fetched
- [x] Implementation screenshots are compared at desktop and 360–400 px
- [x] Numerical tests remain separate from visual regression
- [x] Acquisition controls stay disabled in the inspection shell
- [x] No synthetic substitution after a retained-source failure

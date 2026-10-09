# GaugeLink visualizer design handoff

This is the component and token package for a later Figma-led shell. It is not
an approved design, and it does not authorize a branded implementation.

## Authorization status

| Item | Status |
| --- | --- |
| Figma file | `NOT_ESTABLISHED` |
| Approved frames | `NOT_ESTABLISHED` |
| Design version | `NOT_ESTABLISHED` |
| Licensed display fonts | Not bundled in the functional shell |

Do not invent a Figma file, node id, or library. A subscription does not grant
an authorized frame. When the owner and CL supply exact file and node
references, inspect those frames and map them onto the components below. Record
the design version used and resolve any inconsistency explicitly.

A historical console sketch may exist from earlier exploration. It is not an
authorized implementation source for this workspace.

## Journeys

Users must complete these paths in the functional shell before visual design
replaces the tokens.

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

The current shell uses the system UI stack and `ui-monospace`. Do not bundle
Orbitron, IBM Plex Mono, or other display faces until a license is verified.
Do not purchase fonts or upload private files to new services.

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

## Provisional visual direction

Target a purpose-built digital instrument with Y2K-influenced display
typography, precise numerals, modular panels, and purposeful motion. Until the
owner's reference image and approved frames can be inspected, treat palette,
radius, and display faces as provisional. Do not default to a generic SaaS
card grid, ornamental gauges, or unrelated cyberpunk effects.

## Checklist before implementing a Figma shell

- [ ] Authorized file key and node ids are supplied by the owner or CL
- [ ] Design version is recorded in `component_inventory()["figma"]`
- [ ] Every token above has a Figma variable
- [ ] Every component above has anatomy, variants, and the listed states
- [ ] Fonts are license-verified before bundling
- [ ] Implementation screenshots are compared at desktop and 360–400 px
- [ ] Numerical tests remain separate from visual regression
- [ ] Acquisition controls stay disabled in the inspection shell
- [ ] No synthetic substitution after a retained-source failure

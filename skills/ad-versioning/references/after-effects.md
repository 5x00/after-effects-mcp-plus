# Editing in After Effects

Every video and carousel edit is built in the person's After Effects, through the **After Effects MCP Plus** connector (https://github.com/5x00/after-effects-mcp-plus, a modified version of DaxPerera/after-effects-mcp with footage editing added). The skill plans, then drives AE. It does not render: it leaves an organised project with everything queued, and the person renders.

Contents: Setup · Checking the connection · How a build runs · The builder · Reviewing in AE · What the build makes · Hand-off · Troubleshooting · Tool reference

---

## Setup (once, on the computer that runs After Effects)

The connector ships as a Claude plugin, together with this skill.

1. Install Node.js 18+ (it must be on PATH).
2. Install the plugin: in the Claude app, Plugins page > **Add > Add marketplace** > `5x00/after-effects-mcp-plus`, then install **After Effects MCP Plus**. In Claude Code: `/plugin install after-effects-mcp-plus --marketplace 5x00/after-effects-mcp-plus`. This starts the MCP server; there's no config file to edit. (Manual alternative: clone the repo and add `{"mcpServers": {"after-effects": {"command": "node", "args": ["<repo>\\dist\\server.mjs"]}}}` to the desktop app's config.)
3. Install the After Effects panel, which a plugin can't do: copy `dist/scripts/mcp-bridge-auto.jsx` from the repo into `C:\Program Files\Adobe\Adobe After Effects <version>\Support Files\Scripts\ScriptUI Panels\` (needs admin rights), or run `node install-bridge.js` from a clone in a terminal opened as Administrator.
4. In After Effects: **Edit > Preferences > Scripting & Expressions > Allow Scripts to Write Files and Access Network** on, then restart AE.
5. Install the brand's fonts on that computer (the files in the brand kit's `fonts/`). AE can only use installed fonts.

Each session: open After Effects with a project (a new one is fine), open **Window > mcp-bridge-auto.jsx** (the floating "MCP Bridge Auto (Plus)" window) and keep **Auto-run commands** ticked. Close any modal dialog in AE: while one is open, AE can't run commands.

## Checking the connection

The connector's tools appear under its server name (`after-effects` from the plugin; in a cloud session they're proxied through the connected computer, so their names carry a `remote-devices` prefix). Look for `import-files`, `place-clip` and `batch`.

Before planning anything that depends on AE, call `list-project-items`. A list (even empty) means AE is connected. An error that says the command wasn't picked up means the panel isn't open or auto-run is off: ask the person to open it, then try again once.

If the tools aren't there at all, the connector isn't installed: give the person the setup above and stop at the plans (they're still useful, and the build is a few minutes once AE is connected). Don't fall back to rendering the edit with ffmpeg unless the person says to.

## How a build runs

For each deliverable, after its plan is approved:

1. **Imports.** `python3 scripts/ae_build.py <plan or carousel.json> imports --device-root "<project folder as AE sees it>"` writes `ae/import.json` beside the spec. Call `import-files` with exactly those arguments. Save the tool's full answer to `ae/items.json` (it carries the item ids, sizes and durations the next step needs). Files already in the project are reused, so importing again is harmless. If `paths` is empty (a plan that only nests existing comps), skip this.
2. **Steps.** `python3 scripts/ae_build.py <spec> steps --device-root "<…>" --items <spec dir>/ae/items.json [--brand-device-dir "<brand kit as AE sees it>"] [--save "<…>\_social\<name>.aep"]` writes `ae/steps_01.json`, `steps_02.json` … plus `ae/outline.md` and `ae/summary.json`. It first runs the cut check (`cutcheck.py`, against `_social/analysis/` and `_social/shot_log.json`; override with `--analysis` / `--shot-log`) and stops on any FAIL unless `--force`. It also replays the steps against a model of the comps, so a wrong layer reference fails here rather than in AE.
3. **Fonts.** `summary.json` → `fonts` lists the PostScript names the text uses. Call `find-fonts` with each family (for example "DM Sans"). If a face is missing, ask the person to install it from the brand kit's `fonts/` before building: AE would otherwise substitute a default font.
4. **Build.** Call `batch` once per steps file, in order, passing the file's list as `steps`. Each call is one undo step in AE. Read each answer: `"errors": 0` means every step worked; otherwise the failing step's message says what was wrong (usually a property name or a font). Fix the spec or the step and rerun only what's needed: `get-comp-info` shows what exists.
5. **Review** (below), adjust with the individual tools, then `save-project`.

`--device-root` is the folder the spec's sources are relative to, written the way the AE computer sees it (for example `E:\Work\Client\Project`). When you work on staged copies in a cloud workspace, the specs still describe the person's real folder; outputs queued in AE go under that same root (`_social/...`).

## The builder

`ae_build.py` reads the same plan and carousel formats as the ffmpeg renderers (`references/plan-schema.md`), so planning doesn't change. How each part becomes AE:

| plan | in After Effects |
|---|---|
| a video plan | comp `<Name>` (size from the platform preset; fps from the plan, else the preset) in the folder *Social · Deliverables* |
| beats | one layer per shot, trimmed with source in-point, timeline start, duration and speed (time stretch). Shots made of several layers (wipe, fill, stack, a dimmed shot) are nested as `<Name> · beat NN` in *Social · Parts* |
| `crop` / `native` | scaled to cover, offset toward `x`/`y` |
| `pan`, `zoom` + `animate` | Position / Scale keyframes |
| `fill` | blurred cover copy + dark solid + the whole frame on top |
| `fit` | brand-dark solid + the whole frame |
| `stack` | brand solid + panels; a `panels` list is cover-cropped per cell with masks, a `src2` pair keeps its shape |
| `wipe` | the before shot on top of the after shot, with an animated Linear Wipe |
| `dim` | a brand-dark solid at that opacity |
| `transition` | fade/dissolve = Opacity keys on the incoming shot; `fadeblack`/`fadewhite` = a colour solid dipping in and out; wipes/slides = Linear Wipe on the incoming shot; anything else becomes a dissolve (noted) |
| text cues | one text layer per cue (a stack is one layer with a line per style), brand fonts by PostScript name, `*emphasis*` as its own run in the emphasis face and accent colour, case and tracking from `video.json`, fades as Opacity keys. Labels get a brand panel: a shape layer tied to the text by expressions, so editing the words resizes the panel |
| text on footage | a soft Drop Shadow (the outline the brand uses on footage), except on slides with a `scrim` |
| `scrim` (slides; `scrims` in video plans) | a feathered brand-dark solid at the top and/or bottom, behind text |
| `end_card`, `watermark` | brand solid, logo (needs a PNG in the kit and `--brand-device-dir`), CTA and handle |
| `audio.music` | the track on the timeline with its level and a fade-out (loudness isn't normalised: check meters) |
| clean version | everything except the text is nested as `<Name> (clean)`, and the text sits above it in `<Name>`; both are queued |
| carousel slides | one comp per slide, `<Name> NN <slide>`, 1 frame long for still slides; video slides can hold several shots (`beats`) |
| `{"comp": "<comp name>", "dur": …}` beat | an existing comp nested as a shot, e.g. carousel slides cut together into a LinkedIn video |
| `overlays` (slides) | full-frame PNGs above the picture (a Carousel Studio overlay, a hand-drawn mark) |
| outputs | Render Queue items with output paths under `--device-root`: H.264 for videos (`H.264 - Match Render Settings - 15 Mbps`), and `--still-template` (default `PNG Sequence`) for still slides |

Use `--name` to set a comp name prefix ("IG Reel", "LinkedIn 4x5"); comp names must be unique in the project, so give each deliverable its own.

## Reviewing in AE

Don't hand over a build you haven't looked at. For each comp, call `save-frame` at a few times (the first frame, each text cue, each transition midpoint, a wipe at its midpoint) into a scratch folder under `_social/<platform>/ae/review/`, then view those PNGs (stage them if they're on the person's computer). Check:

- the crop keeps the subject (adjust `Transform>Position` with `set-property`, or fix `x` in the plan and rebuild that beat)
- wipes travel in the intended direction (if reversed, change `Wipe Angle` by 180 with `set-property` on `Effects>Linear Wipe>Wipe Angle`)
- text uses the brand faces (a generic sans means a font didn't resolve), sits in the quiet area, inside safe zones, and the label panels hug their text
- nothing is left on screen by accident (an overlong layer, a solid in the wrong place)

`get-comp-info` gives every layer's in/out, source and effects when something needs inspecting.

### Lessons from real builds

- **Match the comp frame rate to the footage** (set `"fps"` in the spec). The platform preset's 30 fps over 24 fps sources makes judder; social platforms take 24 fps fine.
- **`save-frame` writes in the background**: wait a few seconds before reading the PNGs.
- **Don't dissolve between slides that carry different text** (e.g. carousel slides nested into a LinkedIn video): two headlines cross mid-transition. Cut between them instead.
- **Kickers at the top of a footage slide need their own band** (`scrim` with `"side": "both"`): bright skies and ceilings swallow small caps.
- **Rebuilding a comp in place**: `setCompositionProperties` with a new `duration` (1.2.2+ also stretches the work area to match), `deleteLayer` until it's empty, then the builder's steps without `createComp`. Queue items are added with `replace: true` (1.2.2+), which drops that comp's earlier unrendered items instead of duplicating them.
- **A second version goes in its own folder**: `--folder "Social · v2"` (with new comp names via `--name` or `ae_name`) keeps the earlier build untouched; nested parts go in `Social · v2 · Parts`.
- **Still slides need a PNG output module.** If the Render Queue answer says the `PNG Sequence` template wasn't applied, that AE has no such template: tell the person to set those items to PNG (or use Composition > Save Frame As), or pass `--still-template` with a template they have.
- **Non-ASCII text (·, →, accents) needs connector 1.2.1 or later**: older versions could read the command file in the system code page and turn it into mojibake. If it happens, fix the layer's Source Text with an expression built from `String.fromCharCode`, and update the plugin and the panel.
- **Brand fonts must be installed before building**: `find-fonts` returning nothing for a family means it isn't installed, and AE would substitute silently.

## What the build makes

```
After Effects project
  Social · Footage        imported sources (reused across deliverables)
  Social · Deliverables   IG Reel, IG Reel (clean), IG Carousel 01 hook …, LinkedIn 4x5 …
  Social · Parts          nested shots (wipes, fills, stacks)
  Render Queue            every deliverable, with output paths, not rendered
<spec dir>/ae/            import.json, items.json, steps_NN.json, outline.md, summary.json (the build record)
```

`outline.md` is the readable version of the build (each comp's layers with times, effects and animation). Show it to the person when they ask what was built, and keep it with the plans.

## Hand-off

The person renders. Tell them: the project is saved at `<path>.aep`, the Render Queue holds N items with their output paths, and they press **Render** (or **Queue in AME**). If `add-to-render-queue` reported that a template doesn't exist in their AE (its answer lists the ones that do), say which items need their output module set. Mention anything left for a human touch (a hand-drawn emphasis mark, music choice, a cover frame from `cover_at`).

After they render, run `qc.py` on the exported files to check them against the platform specs, and assemble any PDF document (LinkedIn) from the rendered stills with `carousel.py` or img2pdf.

## Troubleshooting

| symptom | fix |
|---|---|
| "did not pick up the command" | the panel isn't open, auto-run is off, or a dialog is open in AE |
| "took the command but did not answer" | AE is busy (a big import, a dialog it opened); wait, then check with `get-comp-info` / `list-project-items` before re-running anything, so nothing is built twice |
| `Property '…' not found` | AE in another language uses different display names; switch the path to match names (`ADBE Transform Group>ADBE Opacity`). The error lists the available children |
| text in the wrong font | the font isn't installed on the AE computer, or its PostScript name differs; `find-fonts` shows the real names |
| per-word styling missing (emphasis word in the body font) | AE older than 24.3 can't style runs separately; the answer carries a warning. Update AE, or split the emphasised word into its own text layer |
| a step failed mid-batch | the batch stops at the first error and earlier steps stay done (one undo step). Fix and run the remaining steps as a new batch |
| a template isn't found | use one from `availableTemplates` in the answer, or leave it for the person to set |

## Tool reference (After Effects MCP Plus)

| tool | use |
|---|---|
| `import-files` | import sources (`paths`, `folderName`, `sequence`) |
| `list-project-items` | what's in the project; the connection check |
| `create-comp` | a comp (`name`, `width`, `height`, `frameRate`, `duration`, `folderName`) |
| `place-clip` | a trimmed clip: `itemId`/`itemName`, `startTime`, `sourceIn`, `duration`, `speed`, `fit` + `focusX`/`focusY`, or explicit `scale`/`position` |
| `set-layer-timing` | `startTime`, `inPoint`, `outPoint`, `stretch` |
| `precompose-layers`, `reorder-layer`, `move-items-to-folder` | structure |
| `set-property` | any property by path: value, eased keyframes, expression |
| `add-effect` | effect by match name with settings |
| `create-styled-text` | text from styled runs, anchored by a box corner/edge/centre |
| `find-fonts` | installed fonts and their PostScript names |
| `save-frame` | a PNG of one frame, for review |
| `add-to-render-queue` | queue with output path and template (no rendering) |
| `save-project` | save / save as |
| `batch` | many steps in one call and one undo step; step commands use the bridge names (`placeClip`, `createStyledText`, `setPropertyValue`, …) plus the original `createSolidLayer`, `createShapeLayer`, `setLayerMask` |

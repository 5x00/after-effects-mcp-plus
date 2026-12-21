---
name: work-showcase-social
description: Turns a folder of project footage or images (finals, stills, BTS, viewport captures, render passes, screen recordings) into platform-native, on-brand social posts that showcase the work (Instagram Reels and carousels, video or image, plus LinkedIn and X posts). Edits are built in the user's Adobe After Effects through the After Effects MCP Plus connector, leaving an organised project with renders queued. On-screen text follows the brand kit shared with Carousel Studio, and captions are written per platform. Handles technical showcases (explaining the pipeline to non-technical viewers), visual showcases and aspect-ratio optimisation. Use whenever the user points at footage, renders or a project folder and wants social content, cutdowns, reels, carousels, breakdowns, BTS posts, versions for each platform or a portfolio post, even if they don't name every platform.
---

# Work Showcase → Social

One folder of project media goes in. A set of posts comes out, each built for its platform and dressed in the brand. The key idea: **every platform gets its own edit with its own job**, not the same cut resized. A Reel has to stop a thumb in one second; a LinkedIn post has to earn a peer's respect in sixty; a carousel has to make someone swipe to the end. The media is shared, the story is not.

**The edit happens in After Effects, not here.** This skill inventories the media, finds the story, plans each deliverable, and then builds the edits in the person's After Effects through the After Effects MCP Plus connector: comps, trimmed and framed shots, transitions, brand text, a clean version, all queued in the Render Queue. The person renders. Read `references/after-effects.md` before the first build in a session.

The person using this is usually a creator showing their own work (CG, AI visuals, motion, product renders) to win clients, peers and followers. Write and cut in their voice: first person, specific, confident, no hype words.

## Scripts

The heavy lifting is done by scripts in `scripts/`, so every run renders the same way:

| script | does |
|---|---|
| `inventory.py <folder>` | probes every file, reports whether the project is **video, images or mixed** and which deliverables fit, makes timestamped contact sheets in `_social/sheets/`, flags issues and likely matched pairs |
| `brand.py find / show / init / fonts / video-init / specimen` | finds the Carousel Studio workspace, inspects or creates brand kits, previews brand text on the project's own footage |
| `ae_build.py <spec> imports / steps` | turns a plan or carousel spec into the connector's `import-files` arguments and `batch` steps for After Effects, checks them against a model of the comps, and writes a readable outline of the build |
| `render_video.py <plan.json> --stills` | a quick storyboard of a plan (one frame per beat with its brand text), for planning only |
| `qc.py --platform <preset> <files or folder>` | checks the person's rendered exports against platform specs and saves review frames |
| `render_video.py`, `carousel.py`, `cs_layers.mjs`, `cs_video_slide.py` | the ffmpeg renderers. **Fallback only**, when the person explicitly asks for an edit without After Effects. `carousel.py` also assembles a LinkedIn PDF from rendered stills |

They need Python 3.8+ and ffmpeg/ffprobe on PATH, and use only the standard library (plus img2pdf or Pillow for PDFs). Platform sizes, durations and safe zones live in `scripts/presets.json`. `references/plan-schema.md` documents the plan and carousel formats; `ae_build.py` reads the same formats.

**Run them where the media is.** If you reach the footage through a separate shell on another machine (for example, a connected computer), copy the `scripts/` and `assets/` folders there first, into `_social/.tools/` inside the footage folder, and run them from there, rather than moving gigabytes of footage. Without a shell there, stage copies of what the scripts need (contact sheets need the media; `ae_build.py` needs only the specs, the brand kit and the import answer). The brand kit has to be reachable from the same place. If a script fails because of something it doesn't handle, say so and work around that step by hand, and mention the gap so the script can be improved.

## What you need before starting

1. **Folder**: the path to the project media.
2. **Brief**: what the project is, who it was for, what tools/pipeline were used, what was hard or new, and any numbers (render time, shots, time saved, number of variations).
3. **Mode**: `technical`, `visual`, `optimize`, or `mixed`. Default to `mixed` when unsaid: visual-led for Instagram and X, technical-led for LinkedIn. That split usually matches the audiences.
4. **Platforms**: default to everything the content type supports (see Step 1).
5. **Brand**: which brand kit to use (see "Brand" below). Default to the workspace's active brand.
6. **After Effects**: open on the person's computer with a project, the bridge panel open (Window > mcp-bridge-auto.jsx, auto-run on), and the connector visible in this session. Check this early (see "Step 0"), because it's the one thing the person has to do on their side.
7. **Optional**: a music track, a CTA, and **whether the client can be named** (NDA work is common, so never put a client name on screen or in copy unless the brief says it is fine).

If key parts of the brief are missing, ask once, with up to four short questions, ideally as multiple choice. The brief is what makes technical captions accurate, so it's worth one question. If the person isn't around to answer, make the most reasonable reading, write your assumptions at the top of `strategy.md`, and carry on.

Save the brief as `_social/brief.md` so later reruns reuse it.

## Ground rules

- **Never modify, move or rename source media.** Everything you make goes in `_social/` inside the project folder (or in another output folder the person names).
- **Look before you classify.** File names lie (`final_v3_REAL.mp4` is often a playblast). View the contact sheets.
- **Plan, then build.** Write a plan per deliverable before touching After Effects. If the person is present, show a compact summary (with the storyboards from `render_video.py --stills`) and let them redirect; if they've said "just do it", build straight away.
- **Edit in After Effects; don't render.** Every edit is built in AE through the connector and left queued. Rendering is the person's step. Never encode the edit yourself with ffmpeg unless they ask for that explicitly.
- **Text is earned, and always on-brand.** Decide per beat and per slide whether text is needed (see "Text: whether, and how"). When it is, it comes from the brand's styles, never ad-hoc fonts or colours.
- **Design for sound off.** When text carries the message, it's burned in; audio is a bonus.
- **Always include a clean version** of every video with text (the `(clean)` comp, queued beside the main one), so text can be added natively in-app.
- **Leave the AE project tidy.** Footage, deliverables and nested parts in their folders, layers named, nothing stray. It's the person's working file from here on.

## Brand

The skill uses the **same brand kits as Carousel Studio**, so a brand set up once works in both. Read `references/brand.md` for the details. In short:

1. **Find it.** Run `python3 scripts/brand.py find --near "<folder>"`. It looks for the Carousel Studio workspace (`$CAROUSEL_STUDIO_HOME`, `./carousel-studio`, a `carousel-studio/` folder beside or above the project, `~/carousel-studio`) and lists the brands and how ready each is. If the person keeps the workspace elsewhere, ask for the path and pass `--workspace`.
2. **Use an existing brand.** Read its `brand.md` and `design-language.md`, and run `brand.py show` to see exactly what the renderers will use: fonts, the light/dark/accent colours, type scale, margins, logo, handle and closing CTA.
3. **Translate it for video, once.** Carousel Studio kits describe static slides. If the brand has no `video.json`, run `brand.py video-init`, then edit `video.json` to match `design-language.md`: text alignment, label panel colour, kicker/meta case and tracking, end card, watermark. Then run `brand.py specimen --frame <a clip from this project>` and show the person the specimen sheet. Saving `video.json` changes the shared brand kit, so get their OK on the look first.
4. **No brand yet?** If Carousel Studio is installed, set the brand up with it (its brand setup interview), then do step 3. If not, run `brand.py init --brand <slug>` and follow the setup in `references/brand.md`: it writes the same kit format, so Carousel Studio can use it later.
5. **No brand wanted** (a quick, neutral version): leave `brand` out of the plans. The scripts fall back to neutral white text with a soft outline.

Every plan and carousel spec then names the brand (`"brand": "<slug>"`), and all text, the end card and the watermark follow it.

## Step 0: Check After Effects

Look for the After Effects MCP Plus tools (`import-files`, `place-clip`, `batch`; in a cloud session they're proxied through the connected computer). If they're there, call `list-project-items`: an answer means AE and the bridge panel are running. If the call says the command wasn't picked up, ask the person to open Window > mcp-bridge-auto.jsx with auto-run on, and close any dialog in AE.

If the tools aren't in the session, the connector isn't installed. Give the person the setup in `references/after-effects.md` (it takes a few minutes), and carry on with Steps 1–3 meanwhile: the plans don't need AE. Build once it's connected.

## Step 1: Inventory the media and route by content type

1. Check that `ffmpeg` and `ffprobe` exist, and install them if they don't.
2. Run `python3 scripts/inventory.py "<folder>"`. Add `--scenes` when clips are long edits with cuts inside them. It writes `_social/inventory.md` (length, resolution, fps, codec, audio and flags for every file), timestamped contact sheets, a sheet of all images, and the **content type**.
3. **Route by content type.** This decides which deliverables exist at all:

   | content | make | don't make |
   |---|---|---|
   | **images only** | IG carousel (images), LinkedIn multi-image post or PDF document, X multi-image post (2–4 images) or a thread | Reels or any video: stills don't make a Reel |
   | **video** (with or without images) | IG Reel, **video carousel** for IG (slides are short clips; images can sit between them), LinkedIn video (plus an optional PDF breakdown from frames), X video or multi-video post | — |

   Platforms that can't take video in a multi-slide post (LinkedIn multi-image, the PDF document) get frames or images, never video slides; the scripts refuse a video slide there. Details per platform are in `references/platforms.md`.
4. View every contact sheet. The timestamps on the thumbnails are what you'll use for `in` and `at` points.
5. Classify each file by **role**. The inventory's guess comes from file names only, so confirm it by eye:
   - `HERO`: final graded render or finished visual
   - `VIEWPORT`: DCC viewport, blockout, clay, wireframe, playblast
   - `PASSES`: render passes/AOVs, depth, normals, masks, cryptomatte, ControlNet inputs
   - `PROCESS`: screen recordings of node graphs, UI, ComfyUI, scripts, timelines
   - `BTS`: camera or phone footage of the making-of
   - `COMPARE`: before/after or plate-vs-final pairs
   - `STILL`: images, boards, references
6. **Find matched pairs**: the same shot or image in several states (viewport → passes → final, clay → final). The inventory lists candidates; confirm by eye. They're the most valuable thing in the folder for technical content, because one wipe or comparison explains the whole craft.
7. Write `_social/shot_log.md`, a table of usable moments with: file, in–out (or "still"), role, what's visible, quality 1–5, the **money frame**, motion direction, where the subject sits (left/centre/right, top/bottom), and **where the frame is quiet** (the empty area where text could sit without covering the work).
8. Flag problems early: watermarks, visible client logos under NDA, low resolution, mixed frame rates, too little HERO material for the chosen mode. If the media can't support the requested mode (for example, `technical` with no viewport, passes or process material), say so and propose what it can support.

## Step 2: Find the story

Read `references/modes.md` for the mode's full playbook. In short:

- **Visual**: lead with the money frame; sequence for contrast and motion continuity; little or no text; let the hero shot breathe.
- **Technical**: the *reveal ladder*. Show the result, then peel it back layer by layer. Pair every technical beat with a **visible change** and, when the change isn't self-explanatory, a **plain-language label**. One idea per beat. Translate jargon.
- **Optimize**: no re-edit. Reframe, trim to platform limits, encode; add text or an end card only if asked.

Write `_social/strategy.md`:
- **The one thing**: one sentence the viewer should walk away with.
- **Audience and angle for each platform.**
- **Hook options**: 2–3 candidates, each with the shot it uses and whether it needs a line of text.
- **Assumptions**: anything you inferred.

## Text: whether, and how

Text on a showcase competes with the work. Add it only when it does a job the picture can't do alone:

- **Yes:** a hook claim or question the visuals can't make by themselves ("None of this was filmed"); naming a technical layer the viewer can't identify (technical mode: "Depth pass"); a number that changes how the work reads ("4× faster backplates"); context the post needs (client or brief, when cleared); the closing CTA.
- **No:** when the frame already says it; on the hero shot's best moment; when the only quiet area in the frame is the subject itself; when the caption already says it; repeating what a label said a beat earlier; decorative words ("Stunning visuals").

Defaults that usually hold: a **visual** Reel has a hook line or none at all; a **technical** Reel labels each layer and nothing more; a **LinkedIn** video carries short captions because autoplay is muted; a **visual** carousel has text on the first and last slides only; a **technical** carousel has one idea per slide in text. Record the decision per beat or slide in `plan.md` ("text: none, the wipe explains itself"), so it's visible and reviewable.

When text is used, it comes from the brand: pick the style for the job (`hook`, `label`, `caption`, `title`, `headline`/`key` stacks on text slides, `small`, `counter`, `meta`), mark at most one emphasised word per line with `*asterisks*` (rendered in the brand's emphasis: italic heading face and accent colour), keep within the brand's voice (`brand.md`: words to use and avoid), and place it where the shot log says the frame is quiet. Never introduce a font, colour or treatment that isn't in the kit.

## Step 3: Plan each deliverable

Read `references/platforms.md` for specs, structures and copy rules.

- **Videos**: write `_social/<platform>/plan.json` (format in `references/plan-schema.md`): `brand`, beats (source, in point, duration, framing, speed, transition), text cues, audio, cover frame, end card.
- **Carousels**: write `_social/<platform>/carousel.json`. Slides are `still`, `compare`, `video` (video carousels), `text` (brand surface or a darkened frame), `cta` (the brand's closing slide) or `file` (a ready-made image, such as a slide rendered by Carousel Studio). `"header": true` puts the brand's handle and a slide counter in the same spot on every slide, as Carousel Studio does.
- **Video carousels**: each video slide is a short, self-contained clip (3–8 s) that reads on its own and loops cleanly; it can be one shot or a few (`beats` inside the slide). Order them like a story (hook → process → result), and use stills or brand text slides between clips where a pause helps. Full-bleed footage with the text over a `scrim` keeps the work big; keep each slide to a kicker, a headline and at most one support line.

Alongside each plan, keep a short human-readable `plan.md`: one line per beat or slide with its **job** (hook / context / proof / reveal / payoff / CTA), its text decision, and why it's there. That's what you show the person when asking for a go-ahead.

Framing modes: `crop` (subject-aware, with `x` from the shot log), `pan`, `zoom`, `fill` (blurred background, for when a crop would ruin a wide composition), `fit`, `native`, `stack` (two shots as a comparison, or 2–4 synced `panels` in a grid), and `wipe` (animated reveal between matched shots).

Pacing: let shots breathe. On a showcase, about 2–3 s per shot reads well (a hook can be quicker); a new cut every second feels rushed and hides the work.

Rules that apply to every platform:
- **Open on a strong frame, never black, a logo or a slow fade.** The first 1–1.5 s decides everything.
- **No two platforms get the same cut.** Change the length, the order, the opening and the amount of text.
- **Reframe with intent.** Use the subject position from the shot log; never blindly centre-crop. If 9:16 loses the shot, use `fill` or `stack`.
- **On-screen text**: about 6–8 words per card at most, held for at least ~1 s plus ~0.3 s per word.
- **Cut on action**, and keep motion direction consistent across cuts unless the break is intentional.
- **End on a payoff or a loop point.** On Reels, skip the end card so the loop works; on LinkedIn and X, a brief brand end card (`"end_card": true`) is good.

## Step 4: Build in After Effects

Follow `references/after-effects.md` ("How a build runs"). Per deliverable:

1. **Preview the plan** (optional but cheap): `python3 scripts/render_video.py _social/<platform>/plan.json --stills` gives one frame per beat with its brand text. Take its warnings seriously: edit length outside the platform range, text on screen too briefly to read, text running past the end. It's a storyboard, not the edit.
2. **Import**: `ae_build.py <spec> imports --device-root "<project folder as AE sees it>"`, then `import-files` with `ae/import.json`; save the answer as `ae/items.json`.
3. **Generate steps**: `ae_build.py <spec> steps --device-root … --items …/ae/items.json --name "<comp name>"`. It refuses to write steps that don't add up. Check the brand fonts it lists with `find-fonts`.
4. **Build**: one `batch` call per `ae/steps_NN.json`, in order. Read each answer's error count.
5. **Review** with `save-frame` stills, fix with the individual tools (`set-property`, `set-layer-timing`, `reorder-layer`), and `save-project` (into `_social/`, e.g. `<project> social.aep`).

Notes that apply to every build:
- **Audio**: a music track in the plan goes on the timeline with its level and fade; say that loudness should be checked on AE's meters. With no track, say in the README that trending audio is added in the Instagram app. Keep source audio (`"audio": true` on a beat) only when it carries meaning (BTS talk, satisfying UI sounds).
- **Carousels** become one comp per slide; video slides can hold several shots (`beats`), with a `scrim` behind text and the header or counter on every slide. Still slides are one-frame comps queued as images.
- **Deliverables can share work**: a LinkedIn or X video can nest the carousel's slide comps as shots (`{"comp": "<name>", "dur": …}` beats), so one fix updates both.
- **Type-heavy slides through Carousel Studio (optional).** If a slide is mainly designed type (a hook with no strong frame, an explainer, the CTA), design it in Carousel Studio with a frame exported from this project, and bring its PNG in as a `file` slide, or its transparent overlay layer (`scripts/cs_layers.mjs`) as `overlays` on a video slide.
- **LinkedIn document**: the PDF is assembled after the person renders the still slides (`carousel.py` can combine them, or img2pdf).

## Step 5: Write the copy

For each platform, write `_social/<platform>/caption.md` following the copy rules in `references/platforms.md` and the brand's voice in `brand.md`. Each one contains:
- a hook line (it must work as the only line someone reads)
- the body, CTA (the brand's closing CTA where it fits), hashtags (the right number for the platform), and alt text for every image or slide
- for X, an optional thread (one beat per post, each with its own clip or still)

Credit collaborators and agencies when the brief names them. Name the client only when cleared.

## Step 6: Check the output

- **Before hand-off, in AE**: view `save-frame` stills of every comp at its key moments (first frame, each text cue, transitions, wipes). Check for: badly cropped shots, wipes going the wrong way, text covering the subject or outside safe zones, spelling, and anything off-brand (a substituted font, a colour that isn't in the kit). Fix in AE; don't hand over a known problem.
- **After the person renders**: run `python3 scripts/qc.py --platform <preset> <file>` on each export, and with the folder for carousels. It checks size, codec, pixel format, frame rate, duration limits, slide count, audio, black frames and loudness, and exits non-zero on any FAIL. View the review frames it saves in `qc/`.

## Output layout

```
<project folder>/_social/
  brief.md  shot_log.md  strategy.md  README.md  inventory.md  inventory.json  sheets/
  <project> social.aep    the After Effects project (Social · Footage / Deliverables / Parts, Render Queue filled)
  ig-reel/      plan.json  plan.md  caption.md  ae/ (import, items, steps, outline)   ← renders land here
  ig-carousel/  carousel.json  plan.md  caption.md  ae/                             ← 01_hook.mp4 … NN_cta.png
  linkedin/     plan.json  plan.md  post.md  ae/                                     ← linkedin_4x5.mp4, breakdown.pdf
  x/            plan(s).json  plan.md  post.md  ae/                                  ← x_….mp4 or images
```

`README.md` lists every deliverable with its platform, duration or slide count, aspect ratio, its comp name in AE, its queued output path, the brand used, and posting notes (for example, "add trending audio in-app" or "upload the .srt on LinkedIn"; `render_video.py` can write the `.srt` from the plan's text cues).

## Finishing

Tell the person, briefly: the content type and which deliverables that allowed, what was built for each platform (one line each, with its comp name), the brand used and where text was added or left out, the hook you chose and why, any assumptions or footage gaps, where the project is saved, and that the Render Queue is ready for them to render (plus any item whose output template needs setting). Then the one thing they need to do at upload time. Don't recap every step.

---
name: work-showcase-social
description: Turns a folder of project footage or images (finals, stills, BTS, viewport captures, render passes, screen recordings) into on-brand Instagram Reels, Instagram carousels and LinkedIn posts that showcase the work. Scripts measure shots, motion, speech and music; Claude reviews frame strips, logs cut points and AI morphing, and every cut is checked for a reason. Edits are built in the user's After Effects through the After Effects MCP Plus connector, with renders queued. Text follows the Carousel Studio brand kit. Use whenever the user points at footage, renders or a project folder and wants social content, reels, carousels, breakdowns, BTS or portfolio posts, even if they don't name every format.
---

# Work Showcase → Social

One folder of project media goes in. Three posts come out: an **Instagram Reel, an Instagram carousel and a LinkedIn post**, each built for its format and dressed in the brand. Two ideas carry the skill:

- **Every format gets its own edit with its own job**, not the same cut resized. A Reel has to stop a thumb in one second; a carousel has to make someone swipe to the end; a LinkedIn post has to earn a peer's respect. The media is shared, the story is not. `references/content-guide.md` is the guide to structuring each one: follow it (it's meant to be edited into your own house rules).
- **Every cut has a reason you can point to.** Cuts feel random when they're placed by the clock. So scripts measure the footage (shots, motion, speech, music), Claude looks at frame strips of every shot and logs what happens and where to cut, and a checker refuses plans whose cuts run across hidden source cuts, land mid-word or show AI morphing. See `references/shot-review.md`.

**The edit happens in After Effects, not here.** This skill inventories the media, finds the story, plans each deliverable, and then builds the edits in the person's After Effects through the After Effects MCP Plus connector: comps, trimmed and framed shots, transitions, brand text, a clean version, all queued in the Render Queue. The person renders. Read `references/after-effects.md` before the first build in a session.

The person using this is usually a creator showing their own work (CG, AI visuals, motion, product renders) to win clients, peers and followers. Write and cut in their voice: first person, specific, confident, no hype words.

## Scripts

The heavy lifting is done by scripts in `scripts/`, so every run renders the same way:

| script | does |
|---|---|
| `inventory.py <folder>` | probes every file, reports whether the project is **video, images or mixed** and which deliverables fit, makes timestamped contact sheets in `_social/sheets/`, flags issues and likely matched pairs |
| `analyze.py <folder or files>` | per clip: shot boundaries (PySceneDetect, checked frame by frame), motion (where movement starts, peaks and settles; camera direction), warp hints for AI clips, music beats and energy (librosa), silences (FFmpeg), word timestamps (Whisper), and in/out candidates with reasons. Writes `_social/analysis/` |
| `setup_speech.py [--check]` | one-time speech setup: installs faster-whisper, downloads the Whisper model, checks it and saves the choice for `analyze.py` |
| `strips.py <analysis.json> coarse / dense / auto` | timestamped frame strips to look at: one row per shot first, then every frame around shot changes, warp hints or chosen times |
| `cutcheck.py <spec>` | checks a plan or carousel against the analysis and the shot log: every cut's reason, and FAIL/WARN findings (internal source cuts, mid-word cuts, logged flaws, holds, motion across cuts, jump cuts, lengths). `ae_build.py` runs it too |
| `brand.py find / show / init / fonts / video-init / specimen` | finds the Carousel Studio workspace, inspects or creates brand kits, previews brand text on the project's own footage |
| `ae_build.py <spec> imports / steps` | turns a plan or carousel spec into the connector's `import-files` arguments and `batch` steps for After Effects, checks them against a model of the comps, and writes a readable outline of the build |
| `render_video.py <plan.json> --stills` | a quick storyboard of a plan (one frame per beat with its brand text), for planning only |
| `qc.py --platform <preset> <files or folder>` | checks the person's rendered exports against platform specs and saves review frames |
| `render_video.py`, `carousel.py`, `cs_layers.mjs`, `cs_video_slide.py` | the ffmpeg renderers. **Fallback only**, when the person explicitly asks for an edit without After Effects. `carousel.py` also assembles a LinkedIn PDF from rendered stills |

They need Python 3.8+ and ffmpeg/ffprobe on PATH. Most use only the standard library (plus img2pdf or Pillow for PDFs); the analysis wants `numpy`, `opencv-python-headless`, `scenedetect`, `librosa` and `Pillow` (each one missing just switches that measurement off, with a warning). For speech, run `python3 scripts/setup_speech.py` once: it installs faster-whisper, downloads the model and checks it. Platform sizes, durations and safe zones live in `scripts/presets.json`. `references/plan-schema.md` documents the plan and carousel formats; `ae_build.py` reads the same formats.

**Run them where the media is.** If you reach the footage through a separate shell on another machine (for example, a connected computer), copy the `scripts/` and `assets/` folders there first, into `_social/.tools/` inside the footage folder, and run them from there, rather than moving gigabytes of footage. Without a shell there, stage copies of what the scripts need (contact sheets need the media; `ae_build.py` needs only the specs, the brand kit and the import answer). The brand kit has to be reachable from the same place. If a script fails because of something it doesn't handle, say so and work around that step by hand, and mention the gap so the script can be improved.

## What you need before starting

1. **Folder**: the path to the project media.
2. **Brief**: what the project is, who it was for, what tools/pipeline were used, what was hard or new, and any numbers (render time, shots, time saved, number of variations).
3. **Mode**: `technical`, `visual`, `optimize`, or `mixed`. Default to `mixed` when unsaid: visual-led for Instagram, technical-led for LinkedIn. That split usually matches the audiences.
4. **Formats**: default to all three the content type supports (see Step 1).
5. **Brand**: which brand kit to use (see "Brand" below). Default to the workspace's active brand.
6. **After Effects**: open on the person's computer with a project, the bridge panel open (Window > mcp-bridge-auto.jsx, auto-run on), and the connector visible in this session. Check this early (see "Step 0"), because it's the one thing the person has to do on their side.
7. **Optional**: a music track, a CTA, and **whether the client can be named** (NDA work is common, so never put a client name on screen or in copy unless the brief says it is fine).

If key parts of the brief are missing, ask once, with up to four short questions, ideally as multiple choice. The brief is what makes technical captions accurate, so it's worth one question. If the person isn't around to answer, make the most reasonable reading, write your assumptions at the top of `strategy.md`, and carry on.

Save the brief as `_social/brief.md` so later reruns reuse it.

## Ground rules

- **Never modify, move or rename source media.** Everything you make goes in `_social/` inside the project folder (or in another output folder the person names).
- **Look before you classify, and before you cut.** File names lie (`final_v3_REAL.mp4` is often a playblast). View the contact sheets, then the strips of every shot you might use.
- **Every cut needs a reason**: an action completes, a camera move settles, a phrase ends, the music changes, the shot log's best in/out. If there's no reason, hold. Run `cutcheck.py` on every plan.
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

If the tools aren't in the session, the connector isn't installed. Give the person the setup in `references/after-effects.md` (it takes a few minutes), and carry on with Steps 1–4 meanwhile: the plans don't need AE. Build once it's connected.

## Step 1: Inventory the media and route by content type

1. Check that `ffmpeg` and `ffprobe` exist, and install them if they don't.
2. Run `python3 scripts/inventory.py "<folder>"`. Add `--scenes` when clips are long edits with cuts inside them. It writes `_social/inventory.md` (length, resolution, fps, codec, audio and flags for every file), timestamped contact sheets, a sheet of all images, and the **content type**.
3. **Route by content type.** This decides which deliverables exist at all:

   | content | make | don't make |
   |---|---|---|
   | **images only** | IG carousel (images); LinkedIn post with a PDF document or 1–4 images | a Reel: stills don't make a Reel |
   | **video** (with or without images) | IG Reel; IG carousel of video slides (6–10 s each); LinkedIn post with video, or a PDF / images made from frames | — |

   Choose the LinkedIn media by what the post explains: video when motion or process is the point, a PDF when the explanation has steps, images when the finished visual speaks for itself. LinkedIn documents and image posts can't hold video. Details in `references/platforms.md`.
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
7. Flag problems early: watermarks, visible client logos under NDA, low resolution, mixed frame rates, too little HERO material for the chosen mode. If the media can't support the requested mode (for example, `technical` with no viewport, passes or process material), say so and propose what it can support.

## Step 2: Measure the footage and review every shot

Read `references/shot-review.md`. Skip this step only for an images-only project.

1. **Measure**: `python3 scripts/analyze.py "<folder>"` (add `--speech off` when there's no dialogue; on a first run with speech, the Whisper model downloads). Read each `_social/analysis/<name>.md`: its shots, `shot_notes`, motion events, warp hints and cut candidates.
2. **Look, coarse first**: `strips.py <analysis.json> coarse` for every clip you might use, and view the sheets. Note per shot what happens, the framing, where the subject sits and moves, the quiet area, and anything wrong.
3. **Then dense where it matters**: `strips.py <analysis.json> auto` (every frame around each shot change and warp hint), and `dense --at <t>` around any point you're thinking of cutting on. Choose exact frames: just after movement starts, as an action completes, the last clean frame before a flaw.
4. **AI-generated clips**: look for morphing, warping, drift, popping, flicker and text or logos turning to mush, and log each with its range so the edit cuts around it. A warp hint that proves to be clean fast motion needs no entry.
5. **Write the shot log**: `_social/shot_log.json` (format in `references/shot-review.md`: what, framing, subject position, motion, quiet area, best in/out, money frame, quality, role, flaws) and a readable `shot_log.md`. This is what plans cite and what `cutcheck.py` checks against.

## Step 3: Find the story

Read `references/modes.md` for the mode's full playbook. In short:

- **Visual**: lead with the money frame; sequence for contrast and motion continuity; little or no text; let the hero shot breathe.
- **Technical**: the *reveal ladder*. Show the result, then peel it back layer by layer. Pair every technical beat with a **visible change** and, when the change isn't self-explanatory, a **plain-language label**. One idea per beat. Translate jargon.
- **Optimize**: no re-edit. Reframe, trim to platform limits, encode; add text or an end card only if asked.

Write `_social/strategy.md`:
- **The one thing**: one sentence the viewer should walk away with.
- **Audience and angle for each format** (Reel, carousel, LinkedIn).
- **Hook options**: 2–3 candidates, each with the shot it uses and whether it needs a line of text.
- **Assumptions**: anything you inferred.

## Text: whether, and how

Text on a showcase competes with the work. Add it only when it does a job the picture can't do alone:

- **Yes:** a hook claim or question the visuals can't make by themselves ("None of this was filmed"); naming a technical layer the viewer can't identify (technical mode: "Depth pass"); a number that changes how the work reads ("4× faster backplates"); context the post needs (client or brief, when cleared); the closing CTA.
- **No:** when the frame already says it; on the hero shot's best moment; when the only quiet area in the frame is the subject itself; when the caption already says it; repeating what a label said a beat earlier; decorative words ("Stunning visuals").

Defaults that usually hold: a **visual** Reel has a hook line or none at all; a **technical** Reel labels each layer and nothing more; a **LinkedIn** video carries short captions because autoplay is muted; a **visual** carousel has text on the first and last slides only; a **technical** carousel has one idea per slide in text. Record the decision per beat or slide in `plan.md` ("text: none, the wipe explains itself"), so it's visible and reviewable.

When text is used, it comes from the brand: pick the style for the job (`hook`, `label`, `caption`, `title`, `headline`/`key` stacks on text slides, `small`, `counter`, `meta`), mark at most one emphasised word per line with `*asterisks*` (rendered in the brand's emphasis: italic heading face and accent colour), keep within the brand's voice (`brand.md`: words to use and avoid), and place it where the shot log says the frame is quiet. Never introduce a font, colour or treatment that isn't in the kit.

## Step 4: Plan each deliverable

Read `references/content-guide.md` (structure and cutting for each format) and `references/platforms.md` (delivery specs and copy).

- **Videos**: write `_social/<platform>/plan.json` (format in `references/plan-schema.md`): `brand`, beats (source, in point, duration, framing, speed, transition), text cues, audio, cover frame, end card.
- **Carousels**: write `_social/<platform>/carousel.json`. Slides are `still`, `compare`, `video` (video carousels), `text` (brand surface or a darkened frame), `cta` (the brand's closing slide) or `file` (a ready-made image, such as a slide rendered by Carousel Studio). `"header": true` puts the brand's handle and a slide counter in the same spot on every slide, as Carousel Studio does.
- **Video carousels**: every slide is a **video, 6–10 s** depending on the clip and its cuts (a stretch of the footage can run across its own cuts), starting on a strong frame, ending on a cut or settled moment, and looping cleanly. Comparison slides (`compare`) are video too: give them `in` and `dur`. 5–8 slides: the cover (strongest frame), a second hook that works without the cover, one step per middle slide, and the close (hero, one CTA, logo). Full-bleed footage with text over a `scrim`, in the same position and size on every slide, about 20 words at most. Comparisons (before / wireframe / final) hold identical framing.
- **LinkedIn video**: a slower re-edit of the Reel, 30–90 s: result in the first 3 s, process shots added, each stage labelled (blockout, render, final), technical shots held 3–6 s and labels up long enough to read twice.

Choose every in and out point from the shot log and the analysis's candidates, not from round numbers, and give a beat a `"why"` when its reason isn't one the check can see. Then run `python3 scripts/cutcheck.py _social/<format>/plan.json` and fix every FAIL; fix each WARN or answer it in the plan (`burst`, `transition_why`, `allow`). Its `cutcheck.md` lists every cut with its reasons.

Alongside each plan, keep a short human-readable `plan.md`: one line per beat or slide with its **job** (hook / context / development / payoff / CTA), why it starts and ends where it does, its text decision, and what it adds that the previous beat didn't. That's what you show the person when asking for a go-ahead.

Framing modes: `crop` (subject-aware, with `x` from the shot log), `pan`, `zoom`, `fill` (blurred background, for when a crop would ruin a wide composition), `fit`, `native`, `stack` (two shots as a comparison, or 2–4 synced `panels` in a grid), and `wipe` (animated reveal between matched shots).

Rules for every format (the full set is in `content-guide.md`):
- **One point per post, result first.** Open on the strongest shot already in motion: never black, a logo, a title card or a fade-in.
- **Hold most shots 1.5–3 s, hero shots 3–5 s**; under 1 s only for a deliberate burst. Each shot adds something new.
- **Cut for a reason**, enter just after movement starts, and on AI clips cut before warping or drift.
- **Carry motion across cuts** (direction, speed, shape), and change framing clearly between neighbouring shots.
- **Never cut mid-word**; leave a few frames of breath around each phrase.
- **Hard cuts by default.** A transition only when it explains something (a wipe from viewport to final).
- **Recompose for each format around the subject.** If the crop loses the subject, use another shot (or `fill` / `stack`).
- **On-screen text** only when it says something the picture can't: one short thought, held at least ~1 s plus ~0.3 s per word (on LinkedIn, long enough to read twice).
- **End on the payoff**: the hero shot held longest. On Reels, logo/CTA over it or a match to the first frame so it loops; on LinkedIn a brief brand end card (`"end_card": true`) is fine.
- **Frame rate**: build at the footage's rate (often 24 fps) and note that the guide's delivery rate is 30; see `platforms.md`.

## Step 5: Build in After Effects

Follow `references/after-effects.md` ("How a build runs"). Per deliverable:

1. **Preview the plan** (optional but cheap): `python3 scripts/render_video.py _social/<platform>/plan.json --stills` gives one frame per beat with its brand text. Take its warnings seriously: edit length outside the platform range, text on screen too briefly to read, text running past the end. It's a storyboard, not the edit.
2. **Import**: `ae_build.py <spec> imports --device-root "<project folder as AE sees it>"`, then `import-files` with `ae/import.json`; save the answer as `ae/items.json`.
3. **Generate steps**: `ae_build.py <spec> steps --device-root … --items …/ae/items.json --name "<comp name>"`. It runs the cut check first and stops on any FAIL (`--force` only after deciding a flagged cut is intended), and refuses to write steps that don't add up. Check the brand fonts it lists with `find-fonts`.
4. **Build**: one `batch` call per `ae/steps_NN.json`, in order. Read each answer's error count.
5. **Review** with `save-frame` stills, fix with the individual tools (`set-property`, `set-layer-timing`, `reorder-layer`), and `save-project` (into `_social/`, e.g. `<project> social.aep`).

Notes that apply to every build:
- **Audio**: a music track in the plan goes on the timeline with its level and fade; say that loudness should be checked on AE's meters. With no track, say in the README that trending audio is added in the Instagram app. Keep source audio (`"audio": true` on a beat) only when it carries meaning (BTS talk, satisfying UI sounds).
- **Carousels** become one comp per slide, with a `scrim` behind text and the header or counter on every slide. Still slides are one-frame comps queued as images.
- **Deliverables can share work**: the LinkedIn video can nest carousel slide comps as shots (`{"comp": "<name>", "dur": …}` beats), so one fix updates both. It still needs its own slower pacing and stage labels, so don't just chain the slides.
- **Type-heavy slides through Carousel Studio (optional).** If a slide is mainly designed type (a hook with no strong frame, an explainer, the CTA), design it in Carousel Studio with a frame exported from this project, and bring its PNG in as a `file` slide, or its transparent overlay layer (`scripts/cs_layers.mjs`) as `overlays` on a video slide.
- **LinkedIn document**: the PDF is assembled after the person renders the still slides (`carousel.py` can combine them, or img2pdf).

## Step 6: Write the copy

Follow the copy rules in `references/platforms.md` and the brand's voice in `brand.md`:
- **Reel and carousel** (`caption.md` each): a hook line that works alone, 1–3 lines of context, a soft CTA (the brand's closing CTA where it fits), 3–5 specific hashtags, and alt text for every slide.
- **LinkedIn** (`post.md`): 800–1,500 characters in short paragraphs: an opening line of 140 characters or fewer (the result, the problem or a surprising constraint), context in 1–2 sentences, 3–5 short points (approach, tools, one trade-off or failure), the result with a real number, and one specific question or takeaway plus credits.

Credit collaborators and agencies when the brief names them. Name the client only when cleared.

## Step 7: Check the output

- **Before hand-off, in AE**: view `save-frame` stills of every comp at its key moments (first frame, each text cue, transitions, wipes). Check for: badly cropped shots, wipes going the wrong way, text covering the subject or outside safe zones, spelling, and anything off-brand (a substituted font, a colour that isn't in the kit). Fix in AE; don't hand over a known problem.
- **After the person renders**: run `python3 scripts/qc.py --platform <preset> <file>` on each export, and with the folder for carousels. It checks size, codec, pixel format, frame rate, duration limits, slide count, audio, black frames and loudness, and exits non-zero on any FAIL. View the review frames it saves in `qc/`.

## Output layout

```
<project folder>/_social/
  brief.md  strategy.md  README.md  inventory.md  inventory.json  sheets/
  analysis/     <clip>.json/.md/_timeline.png, index.json     (analyze.py)
  strips/       <clip>/coarse_NN.jpg, dense_….jpg            (strips.py)
  shot_log.json  shot_log.md                                 (Claude's review)
  <project> social.aep    the After Effects project (Social · Footage / Deliverables / Parts, Render Queue filled)
  ig-reel/      plan.json  plan.md  cutcheck.md  caption.md  ae/   ← renders land here
  ig-carousel/  carousel.json  plan.md  cutcheck.md  caption.md  ae/   ← 01_cover.mp4 … NN_close.png
  linkedin/     plan.json  plan.md  cutcheck.md  post.md  ae/       ← linkedin_4x5.mp4, or breakdown.pdf / images
```

`README.md` lists every deliverable with its platform, duration or slide count, aspect ratio, its comp name in AE, its queued output path, the brand used, and posting notes (for example, "add trending audio in-app" or "upload the .srt on LinkedIn"; `render_video.py` can write the `.srt` from the plan's text cues).

## Finishing

Tell the person, briefly: the content type and which deliverables that allowed, what was built for each format (one line each, with its comp name), any flaws you cut around, the brand used and where text was added or left out, the hook you chose and why, any assumptions or footage gaps, where the project is saved, and that the Render Queue is ready for them to render (plus any item whose output template needs setting). Then the one thing they need to do at upload time. Don't recap every step.

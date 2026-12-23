---
name: ad-versioning
description: Cuts one master ad or brand video into a matrix of versions for performance marketing, such as 6 s bumpers, 10-15 s and 20-30 s cut-downs and a full-length re-cut, each with different hooks, message orders, placements (9x16, 4x5, 1x1, 16x9), word-synced captions and CTA end cards. Uses Whisper speech timing so cuts land between spoken lines, checks every cut, and builds each version in the user's After Effects through the After Effects MCP Plus connector. Use whenever someone wants cut-downs, ad variations, A/B test versions, bumpers, shorter versions or placement versions of a video, even if they don't say "versioning".
---

# Ad versioning

One master video goes in. A set of ad versions comes out, built to be tested against each other: different lengths, different openings, different message orders, every placement, with captions and CTA end cards, named so a result in an ads manager maps straight back to its edit. Edits are built in After Effects and left queued; the person renders.

Two ideas carry the skill:

- **Every version is its own edit with one job.** A bumper says one thing; a 15 s cut makes one argument. Versions are built from whole shots and whole spoken lines, never the master trimmed until it fits. `references/ad-guide.md` holds the rules: tiers, hooks, message orders, sound, captions, CTAs, placements, naming. Follow it; it's meant to be edited into your own house style.
- **Every cut has a reason, and none lands mid-word.** Scripts measure the footage (shots, motion, speech, music), Claude reviews frame strips and the spoken lines, and a checker refuses versions that cut a word, run across a hidden cut or break a tier's length.

## Scripts

| script | does |
|---|---|
| `setup_speech.py [--check]` | one-time speech setup: installs faster-whisper, downloads the Whisper model, checks it, saves the choice for `analyze.py` |
| `analyze.py <files>` | shots (checked frame by frame), motion events and camera direction, AI warp hints, music beats and energy, silences, **word timestamps and spoken lines**, in/out candidates with reasons → `_social/analysis/` |
| `strips.py <analysis.json> coarse / dense / auto` | timestamped frame strips to look at, coarse per shot, then every frame where it matters |
| `versions.py lines <analysis.json>` | every spoken line and shot with times: the raw material for versions |
| `versions.py expand <versions.json>` | one plan per version × placement, reframed, with word-synced captions and CTA end cards; runs the cut check on each; writes `matrix.md` |
| `cutcheck.py <plan.json>` | per-cut reasons; FAIL on mid-word cuts, internal source cuts, logged flaws, a bumper over 6 s; WARN on mid-line cuts, short holds, no brand moment, lengths outside the tier |
| `ae_build.py <plan.json> imports / steps` | the connector's import and build steps for one plan, checked against a model of the comps |
| `render_video.py <plan.json> --stills` | a quick storyboard of a plan (one frame per beat with its text) |
| `qc.py --platform <preset> <files>` | checks rendered files against the placement's specs |

Python 3.8+ and ffmpeg/ffprobe on PATH. The analysis wants `numpy`, `opencv-python-headless`, `scenedetect`, `librosa` and `Pillow` (`pip install -r scripts/requirements.txt`); a missing one switches that measurement off with a warning. Sizes, safe zones and tier rules live in `scripts/presets.json`. If the media is on another machine reached through a separate shell, copy `scripts/` there and run them beside the footage.

## What you need before starting

1. **The master**: the finished ad (and its stems, if they exist: dialogue, music, effects).
2. **Brief**: product, offer, audience, the campaign's goal, the CTAs to test, mandatory elements (legal supers, claims, logo rules), and whether the client can be named on screen.
3. **The matrix scope**: which tiers (6 s, 10–15 s, 20–30 s, full re-cut), which placements, and what's being tested (hooks, message order, CTA). Defaults: all four tiers the master can honestly support, 2 hooks per tier, `9x16` and `4x5`, one CTA.
4. **Campaign code** for names (e.g. `SPRING`).
5. **Brand kit** (Carousel Studio format; `brand.py` finds or creates one) for captions, supers and end cards.
6. **After Effects** open with the bridge panel (Window > mcp-bridge-auto.jsx, auto-run on) and the connector in the session. See `references/after-effects.md`.

Ask for what's missing in one go, up to four short questions. If nobody's there to answer, take the defaults and list your assumptions at the top of `ad_map.md`.

## Step 0: Check the tools

- **Speech**: `python3 scripts/setup_speech.py --check`. If it isn't ready and the master has dialogue or voice-over, run `python3 scripts/setup_speech.py` (it installs faster-whisper and downloads the `small` model, about 0.5 GB, once). Where the model can't download (Hugging Face blocked), say so: the person can run the script on their own machine with `--model-dir` and connect that folder, or allow huggingface.co for the session. Without speech, ask the person for the line times and say that mid-line checks are off.
- **After Effects**: call `list-project-items`; if it doesn't answer, ask the person to open the bridge panel with auto-run on.

## Step 1: Measure and review the master

Follow `references/shot-review.md`:

1. `python3 scripts/analyze.py "<master>"` (speech on).
2. `strips.py coarse`, then `auto` and `dense --at` where it matters. Log every shot in `_social/shot_log.json`: what happens, framing, subject position, motion, best in/out, the money frame, flaws (AI morphing included) and `role`.
3. **Check the transcript**: names, product terms and numbers are where recognition errs. Correct `speech.words` in the analysis JSON before captions are made from it.

## Step 2: Map the ad

Run `python3 scripts/versions.py lines _social/analysis/<master>.json --shot-log _social/shot_log.json` and write `_social/ad_map.md`:

- **Lines**: every spoken line with its time and what it does (hook, benefit, proof, CTA, brand line).
- **Moments**: the payoff, the product's best moments, the strongest hook candidates, proof, brand/logo shots, the music's hits and button.
- **Mandatories**: supers, claims and logos that must survive in every version, and how long each needs on screen.
- **What the master can support**: which tiers make honest edits (a 20 s master has no 30 s version).

## Step 3: Design the matrix

Read `references/ad-guide.md`. Then write `_social/versions.json` (format in `references/versions-schema.md`):

- Per tier, the edits worth testing: 2–3 hooks with the same body, and message orders where the brief tests them. Change one variable between versions meant to be compared.
- Build beats from the shot log's best in/out points and whole spoken lines; give a beat a `why` when its reason isn't visible to the check, `"brand": true` when the product and brand are on screen, and `"audio": true` where its own sound plays.
- Bumpers: one idea, 6 s at most including the end card.
- Placements and CTAs multiply the edits: choose them on purpose (see "The matrix" in the guide).

## Step 4: Expand, check and show

1. `python3 scripts/versions.py expand _social/versions.json`. Fix every FAIL and answer every WARN (a better cut point, a `why`, `allow`), then expand again.
2. Look at storyboards of a few versions: `python3 scripts/render_video.py <plan.json> --stills`. Check crops in every placement (the subject inside the frame, captions and supers clear of the safe zones).
3. Show the person `matrix.md` (what each version tests) and the storyboards before building, and confirm the count if it's more than about 24 deliverables.

## Step 5: Build in After Effects

Follow `references/after-effects.md`. All versions share the master, so import once:

1. `ae_build.py <any plan> imports --device-root "<project folder as AE sees it>"`, call `import-files`, save the answer as `items.json` (reuse it for every plan).
2. For each plan: `ae_build.py <plan> steps --device-root … --items items.json --folder "Ads · <campaign>"`, then one `batch` call per steps file. Each version gets a main comp (with captions and supers) and a `(clean)` comp, queued to `_social/ads/<campaign>/renders/`.
3. Review with `save-frame` on a sample of versions in every placement (first frame, a caption, the end card), fix, and `save-project`.

## Step 6: Hand over

Tell the person, briefly: how many versions per tier and placement, what each set tests, any version the master couldn't support, transcript fixes you made, flaws you cut around, and that the Render Queue is ready. `matrix.md` is the handover sheet: one row per deliverable with its tier, hook, order, CTA, placement, length and check result. After rendering, `qc.py --platform ad-9x16 <files>` checks the exports.

## Optional: a reference library

If the person keeps a library of ads that work (a CSV or sheet of hooks, structures, pacing and lengths, with dates and platforms), read it before Step 3 and use it as patterns to adapt, not templates to copy; skip entries old enough to be stale. Note in `ad_map.md` which patterns shaped which versions, so test results can feed back into the library.

## Ground rules

- Never modify the master or other source media; everything goes in `_social/`.
- Never alter claims, prices, legal supers or mandatory brand assets; keep them on screen long enough to read in every version, or flag the version that can't.
- Never name the client on screen unless the brief clears it.
- Edit in After Effects; don't render. The person renders.

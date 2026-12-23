# Plan and spec formats

`ae_build.py` builds an **edit plan** (one per video deliverable) or a **carousel spec** in After Effects; `render_video.py` and `carousel.py` (ffmpeg) read the same files for storyboards and the fallback. Both are JSON. Paths inside them are relative to `root`, and `root` is relative to the JSON file's own folder. With plans saved at `_social/<platform>/plan.json`, use `"root": "../.."` so sources are written as they appear in the footage folder.

Contents: Edit plan · Beats · Framing modes · Text cues and styles · Audio · End card and watermark · Carousel spec · After Effects additions · Worked examples

---

## Edit plan

```json
{
  "platform": "ig-reel",
  "root": "../..",
  "output": "_social/ig-reel/reel_9x16",
  "brand": "demo",
  "beats": [ ... ],
  "text": [ ... ],
  "audio": { ... },
  "cover_at": 0.4,
  "end_card": false,
  "watermark": false
}
```

| key | required | meaning |
|---|---|---|
| `platform` | yes | a video preset from `scripts/presets.json`: `ig-reel`, `linkedin-4x5` (default for LinkedIn) or `linkedin-16x9` (when the work needs width) |
| `output` | yes | output path without extension; `.mp4`, `_clean.mp4`, `.ass`, `.srt` and `_cover.jpg` are added |
| `root` | no | folder that source paths are relative to (default: the plan's folder) |
| `width`, `height`, `fps` | no | override the preset (rarely needed) |
| `brand` | no | the brand kit: `"<slug>"`, `{"brand": "<slug>", "workspace": "<path>"}` or `{"brand_dir": "<path>"}` (see `references/brand.md`). Leave it out for neutral text |
| `cover_at` | no | timestamp in the finished edit for `<output>_cover.jpg` |
| `end_card` | no | `true`/`false`, or `{"surface", "duration", "text", "logo"}`; default from the brand's `video.json` |
| `watermark` | no | `true`/`false`, or `{"position", "width", "opacity", "surface"}`; default from the brand's `video.json` |

## Beats

The edit is the beats in order. Each beat becomes one normalised segment, cached by its content, so editing one beat re-renders only that beat.

| key | default | meaning |
|---|---|---|
| `src` | required | video, still image, or image sequence pattern (`renders/shot_%04d.png`) |
| `in` | 0 | start time in the source (seconds) |
| `dur` | required | length **on the timeline** (seconds) |
| `speed` | 1.0 | 1.5 = faster; the source read is `dur × speed`. Slowing below 1 only looks smooth on high-fps sources |
| `framing` | crop centre | see below |
| `audio` | false | keep this beat's source audio (otherwise it's silent) |
| `volume_db` | 0 | gain for kept source audio |
| `seq_fps` | preset fps | frame rate of an image sequence source |
| `dim` | 0 | darken the beat (0–1), useful under large text |
| `transition` | hard cut | transition **into** this beat: `{"type": "fade", "dur": 0.3}`. Types: any ffmpeg xfade transition: `fade`, `fadewhite`, `fadeblack`, `wipeleft`, `wiperight`, `slideleft`, `slideup`, `circleopen`, `smoothleft`, `dissolve`, … A transition overlaps the two beats and shortens the edit by its length |
| `note` | — | free text (ignored) |
| `why`, `why_in` | — | the reason for the out / in point when the cut check can't see it ("the phrase ends", "the hand leaves frame") |
| `role` | — | hook / context / development / payoff / cta |
| `burst` | false | a deliberate run of shots under the platform's minimum hold |
| `transition_why` | — | why this beat uses a transition or wipe instead of a hard cut |
| `allow` | [] | cut-check findings accepted after looking: `"warp"`, `"internal_cut"`, or a flaw kind |

A `compare` slide becomes a video when it has `dur`: both panels play from `in` (and `in2` for the second, default the same), in sync.

`cutcheck.py` reads these (see `shot-review.md`). A carousel video slide can also take `why_multi` when it deliberately holds several shots.

If a beat asks for more source than exists, the script warns and holds the last frame.

## Framing modes

| mode | keys | use |
|---|---|---|
| `crop` (default) | `x`, `y` (0–1; 0.5 = centre) | subject-aware crop to the canvas ratio. Set `x` from the subject position in the shot log |
| `pan` | `x_from`, `x_to`, `y_from`, `y_to` | crop that drifts across the frame over the beat. Gives life to static shots and follows a subject |
| `zoom` | `amount` (e.g. 1.15), `x`, `y`, `animate` (bool), `from` | punch-in; with `animate` a slow push from `from` to `amount` (may shimmer slightly on very detailed frames) |
| `fill` | `bg_dim` | whole frame over a blurred, darkened copy. Use when a crop would ruin a wide composition |
| `fit` | `bg` (hex) | whole frame with plain bars |
| `native` | — | scale straight to the canvas (source already has the right ratio) |
| `stack` | `src2`, `in2`, `x`, `x2`, `gap`, `bg`, `reserve_bottom` | two shots as a comparison: stacked on portrait/square canvases, side by side on landscape ones. Panels keep the source shape |
| `stack` with `panels` | `panels`: 2–4 of `{"src", "in", "x"}`, `layout` (`rows`, `cols`, `grid`, `auto`), `gap`, `bg` | synced panels, each cover-cropped to its cell (e.g. one blockout and three market versions in a 2×2 grid) |
| `wipe` | `src2`, `in2`, `at`, `wipe_dur`, `transition` (default `wiperight`), `base` (crop/fill/fit…), `x`, `y` | starts on `src`, wipes to `src2` at `at` seconds into the beat. Use with matched shots (viewport → final) and `in2` = `in` so they stay in sync |

## Text cues and styles

```json
{"start": 0.2, "end": 2.4, "style": "hook", "text": "None of this was *filmed*"}
```
Times are on the finished timeline. `\n` in text makes a line break. `*word*` marks the one emphasised word: it renders in the brand's emphasis (the heading font's italic face, in the accent colour). Optional: `"pos": [x, y]` with `"an": 1–9` (anchor) to place text exactly, and `"fade": false`.

A **stack** puts several styles in one block (for text slides and title cards), positioned by its most prominent line:
```json
{"start": 0, "end": 3, "lines": [
  {"style": "label", "text": "Step 2"},
  {"style": "headline", "text": "Depth keeps the *layout* locked"},
  {"style": "key", "text": "The AI repaints surfaces, never the geometry."}]}
```

| style | font | where (video / footage) | for |
|---|---|---|---|
| `hook` | heading | top, inside the safe zone | the opening line |
| `title` | heading | centre, large | one big statement or number |
| `headline` | heading | top block | text-slide headline (usually inside `lines`) |
| `key` | body | top block | the line under a headline |
| `support` | body, muted | top block | a secondary line |
| `body` | body | centre | a short paragraph (CTA, text slides) |
| `label` | body, strong | bottom, on the brand's label panel | naming what's on screen ("Depth pass"); acts as a kicker in stacks |
| `caption` | body | bottom | a sentence of explanation (LinkedIn) |
| `small` | body | bottom, small | credits, a swipe cue |
| `meta` | body, strong | top-left | the handle (carousel header) |
| `counter` | body, strong | top-right | slide counter |

Sizes come from the brand's `typeScale` (full size on carousel slides, scaled by `video.json` → `overlay_scale` on video), alignment from `video.json` → `align`, case and tracking from `video.json`, and margins from the brand's `spacing.margin` and the platform's safe zone. The script warns when a cue is shorter than ~1 s plus 0.3 s per word, or runs past the end. The `.srt` written beside the output holds the same lines (without counters/handles), for LinkedIn's caption upload.

## Audio

```json
"audio": {"music": "music/track.mp3", "music_in": 12.0, "music_gain_db": -4, "source_gain_db": 0,
          "loudness": -14, "fade_out": 1.5}
```
With music, the track is trimmed to the edit, faded, mixed with any kept source audio, and normalised to about −14 LUFS. Without music, kept source audio is normalised. With neither, the file has a silent track (add trending audio in-app). Both the clean and the captioned version get the same audio.

---

## End card and watermark

The **end card** is a synthetic last beat on a brand surface (default: the brand's dark colour): logo, the closing CTA from `brand.md` (or `text`), and the handle, joined with a fade. Use it on LinkedIn; leave it off Reels so they loop (or put the logo/CTA over the payoff shot). The **watermark** is a small logo in a corner on every beat except the end card. `surface: "light"` uses the dark logo variant for bright footage.

## Carousel spec

```json
{
  "platform": "ig-carousel",
  "root": "../..",
  "out_dir": "_social/ig-carousel",
  "brand": "demo",
  "header": true,
  "counter_format": "{i:02d} / {n:02d}",
  "slides": [ ... ],
  "pdf": "_social/linkedin/breakdown.pdf"
}
```
Carousel presets: `ig-carousel` (4:5, 20 slides, video ≤ 60 s), `linkedin-images` (4:5, 1–4 images is the target, no video), `linkedin-doc` (4:5 pages for the PDF, 6–10 is the target).

`header: true` puts the brand handle (top-left, `meta`) and a counter (top-right) on every slide except the CTA, at identical coordinates, like Carousel Studio. A slide can opt out with `"header": false`, or show only a counter with `"counter": true`.

Slide types (each also takes `name`, `text` (a list of cues or stacks, without times) and `dim`):

| type | keys | output |
|---|---|---|
| `still` | `src` (video or image), `at`, `framing` | JPG of one frame, framed to the canvas |
| `compare` | `src`, `at`, `src2`, `at2`, `labels` (two strings), `x`, `x2`, `gap`, `bg` (brand colour), `reserve_top`, `reserve_bottom` | two frames stacked with labels on each panel; room is kept for the header and for a caption |
| `video` | `src`, `in`, `dur`, `speed`, `framing` (any mode, including `wipe`), `audio`, text cues with `start`/`end` | MP4 slide (video carousels) |
| `text` | `bg`: `{"surface": "background" \| "light" \| "dark"}`, `{"color": "<brand colour name>"}`, or `{"src", "at", "framing", "dim"}` | brand text slide on a solid brand surface or a darkened frame |
| `cta` | `bg` (default: brand background), `logo` (default true), `text` (default: the brand's closing CTA + handle) | the brand's closing slide |
| `file` | `src` (an image, e.g. a Carousel Studio PNG), `framing` (`crop` or `fit`) | the image fitted to the canvas |

Slides are written as `NN_<name>.jpg/.mp4`, plus `work/contact.jpg` with every slide in order. With `pdf`, image slides (and a frame of each video slide) become a PDF for a LinkedIn document post. This needs `img2pdf` or Pillow (`pip install img2pdf`).

---

## After Effects additions

Used by `ae_build.py` (the ffmpeg renderers ignore them):

| where | key | meaning |
|---|---|---|
| plan / spec | `ae_name` | comp name prefix (or pass `--name`) |
| beat | `{"comp": "<comp name>", "dur": 4.2, "in": 0}` | nest an existing comp as a shot, e.g. carousel slides cut into a LinkedIn video |
| plan | `scrims`: `[{"side": "bottom" \| "top" \| "both", "height": 0.45, "strength": 0.7, "start", "end"}]` | feathered dark bands behind text on a video |
| video slide | `beats`: a list of beats (as in a plan, with transitions) | a slide made of several shots; its length is the beats' total |
| slide | `scrim` (as above, without times) | dark band behind the slide's text; text over a scrim gets no drop shadow (`"shadow": true` keeps it). With `"side": "both"`, `top_height` / `top_strength` make the top band lighter (e.g. 0.22 / 0.5) so kickers read without darkening the frame |
| text cue | `gap` (stacks) | space between a big line and the smaller line under it, as a fraction of the smaller size (default 0.5) |
| slide | `overlays`: `["<png>", …]` | full-frame images above the picture (a Carousel Studio overlay, a hand-drawn mark) |
| text cue | `pos` + `an` | exact placement; `an` is the numpad anchor of the text's box (7 = top-left, 2 = bottom-centre, 3 = bottom-right) |

Point text doesn't wrap in AE: put line breaks (`\n`) in long lines yourself.

Example: a full-bleed video slide with a kicker, a two-line headline and a support line over a bottom scrim:

```json
{"name": "blockout", "type": "video",
 "beats": [{"src": "Blockout Anim/Blockout.mp4", "in": 1.6, "dur": 2.1, "framing": {"mode": "crop", "x": 0.5}},
           {"src": "Blockout Anim/Blockout.mp4", "in": 3.8, "dur": 2.15, "framing": {"mode": "pan", "x_from": 0.66, "x_to": 0.52}}],
 "scrim": {"side": "bottom", "height": 0.5, "strength": 0.75},
 "text": [{"style": "meta", "text": "01 · Animate the blockout", "pos": [72, 80], "an": 7, "fade": false},
          {"lines": [{"style": "headline", "text": "Shapes *first.*"},
                     {"style": "key", "text": "Camera, timing and staging are locked in\nBlender before anything is rendered."}],
           "pos": [72, 1200], "an": 1, "fade": false},
          {"style": "counter", "text": "[ 002 ]", "pos": [1008, 1278], "an": 3, "fade": false}]}
```

---

## Ad versions

Plans written by `versions.py` (the ad-versioning skill) use the same format with a few extra keys:

| key | where | meaning |
|---|---|---|
| `platform` | plan | `ad-9x16`, `ad-4x5`, `ad-1x1` or `ad-16x9` (sizes and safe zones in `presets.json`) |
| `tier` | plan | `6s`, `15s`, `30s` or `full`; the cut check applies that tier's length and pacing rules (`_ad_tiers` in `presets.json`) |
| `source_duration` | plan | length of the master, so a full re-cut can be checked against it |
| `version` | plan | the version's id, tier, hook, order and CTA, for the matrix |
| `brand` | beat | `true` when the product and brand are on screen, so the final beat counts as the brand moment |
| `gain_db` | beat | level of the beat's own sound |
| `audio_fade_frames` | beat or plan | frames of fade at each end of a beat's sound (default 2), so cut dialogue and music don't click |
| `allow: ["mid_line"]` | beat | accept a cut inside a spoken line after checking the part kept stands on its own |

Captions from `versions.py` are ordinary text cues with `"role": "caption"`; they go in the main comp, so the `(clean)` comp is the caption-free version.

## Worked examples

### Technical Reel

```json
{
  "platform": "ig-reel", "root": "../..", "output": "_social/ig-reel/reel_9x16", "brand": "demo",
  "beats": [
    {"src": "renders/car_viewport.mp4", "in": 1.0, "dur": 2.4,
     "framing": {"mode": "wipe", "src2": "renders/car_final.mp4", "x": 0.55, "at": 0.8, "wipe_dur": 0.9}},
    {"src": "renders/car_viewport.mp4", "in": 3.0, "dur": 2.0,
     "framing": {"mode": "stack", "src2": "renders/car_final.mp4"}},
    {"src": "renders/car_depth.mov", "in": 4.0, "dur": 1.8, "framing": {"mode": "crop", "x": 0.6},
     "transition": {"type": "fadewhite", "dur": 0.25}},
    {"src": "screen/comfy_capture.mp4", "in": 1.0, "dur": 2.0, "framing": {"mode": "fill"}},
    {"src": "renders/car_final.mp4", "in": 4.5, "dur": 3.5,
     "framing": {"mode": "pan", "x_from": 0.2, "x_to": 0.8}, "transition": {"type": "fade", "dur": 0.3}}
  ],
  "text": [
    {"start": 0.1, "end": 2.6, "style": "hook", "text": "None of this was *filmed*"},
    {"start": 2.5, "end": 4.4, "style": "label", "text": "Blockout vs final"},
    {"start": 4.3, "end": 6.8, "style": "label", "text": "Depth map locks the layout"}
  ],
  "audio": {"music": "music/track.mp3", "music_gain_db": -4},
  "cover_at": 9.5
}
```

### Video carousel

```json
{
  "platform": "ig-carousel", "root": "../..", "out_dir": "_social/ig-carousel", "brand": "demo", "header": true,
  "slides": [
    {"name": "hook", "type": "video", "src": "renders/car_final.mp4", "in": 2, "dur": 5,
     "framing": {"mode": "pan", "x_from": 0.3, "x_to": 0.6},
     "text": [{"style": "hook", "text": "Nothing here was *photographed*"}]},
    {"name": "wipe", "type": "video", "src": "renders/car_viewport.mp4", "in": 1, "dur": 5,
     "framing": {"mode": "wipe", "src2": "renders/car_final.mp4", "at": 1.5, "wipe_dur": 1.5},
     "text": [{"style": "label", "text": "Blockout to final"}]},
    {"name": "explain", "type": "text", "bg": {"surface": "background"},
     "text": [{"lines": [{"style": "label", "text": "Step 2"},
                         {"style": "headline", "text": "Depth keeps the *layout* locked"},
                         {"style": "key", "text": "The AI repaints surfaces, never the geometry."}]}]},
    {"name": "bts", "type": "video", "src": "bts/phone_setup.mov", "dur": 4, "framing": {"mode": "fill"}},
    {"name": "cta", "type": "cta"}
  ],
  "pdf": "_social/linkedin/breakdown.pdf"
}
```

### LinkedIn images (images-only project)

```json
{
  "platform": "linkedin-images", "root": "../..", "out_dir": "_social/linkedin/images", "brand": "demo",
  "slides": [
    {"name": "hero", "type": "still", "src": "finals/car_hero.png", "framing": {"mode": "crop", "x": 0.4}},
    {"name": "detail", "type": "still", "src": "finals/car_detail_01.png"},
    {"name": "clay", "type": "compare", "src": "finals/car_clay.png", "src2": "finals/car_hero.png",
     "labels": ["Clay", "Final"]}
  ]
}
```

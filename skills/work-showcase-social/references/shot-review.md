# Reviewing the footage: analysis, strips and the shot log

Cuts feel random when they're placed by the clock, and edits feel blind to the footage when nobody has looked at how each shot moves. So before planning, scripts measure the footage and Claude looks at it, shot by shot, and writes down what it sees. Every cut in a plan then points back to something in that record, and `cutcheck.py` checks that it does.

Contents: 1 Measure · 2 Look, coarse then dense · 3 The shot log · 4 Plan with reasons · 5 Check

---

## 1 Measure (scripts)

```
python3 scripts/analyze.py "<folder or files>" [--speech auto|off] [--model small] [--language en]
```

Writes `_social/analysis/<name>.json`, `<name>.md` and `<name>_timeline.png` per file, plus `index.json`. Read the `.md` first; open the timeline PNG to see the whole clip at once.

| what | how | gives |
|---|---|---|
| Shots | PySceneDetect (or FFmpeg's scene score), then checked frame by frame | shot boundaries; `shot_notes` say which detections were motion, which were moved to the real cut, which are soft (whip, blur) and which cuts were added |
| Motion | frame differencing and optical flow | per shot: where movement **starts, peaks and settles**, the camera move (pan, tilt, push, pull), its direction entering and leaving |
| Warp hints | flow-compensated change: how much of each frame its motion doesn't explain | ranges to look at for morphing, warping, popping, or a missed cut. Hints, not verdicts: fast real motion (a lid slamming, a whip) triggers them too |
| Music | librosa | tempo, beats, strong beats (bar starts and accents), energy changes |
| Silence | FFmpeg silencedetect | gaps in the sound |
| Speech | faster-whisper, WhisperX or Whisper | word-level timestamps and phrases, so no cut lands mid-word |
| Cut candidates | all of the above | per shot, in and out points with the reason for each |

Speech needs a one-time setup: `python3 scripts/setup_speech.py` installs faster-whisper, downloads the model (`small`, about 0.5 GB, by default), checks it and saves the choice for `analyze.py`. `--check` reports the state; `--model-dir` keeps the model in a folder you can copy to a machine or session that can't download (Hugging Face hosts the models). Without it, speech is skipped and the report says so. Use `--speech off` for footage without dialogue.

Shot changes in **finished edits** matter most: a final render is usually an edit already, and a beat that runs across one of its cuts reads as an accidental jump.

## 2 Look, coarse then dense (Claude)

```
python3 scripts/strips.py _social/analysis/<name>.json coarse          # one row per shot, ~7 frames, events marked
python3 scripts/strips.py _social/analysis/<name>.json auto            # every frame around each shot change and warp hint
python3 scripts/strips.py _social/analysis/<name>.json dense --at 6.2 --at 9.0 [--window 0.5] [--step 1]
```

Every tile is labelled with its source time and frame number. Strips land in `_social/strips/<name>/`.

1. **Coarse pass**: view every coarse sheet. For each shot, note what happens, the framing (wide / medium / close / detail), where the subject sits, which way things move, where the frame is quiet (for text), and anything wrong.
2. **Dense pass** where it matters: every shot change the notes call soft or moved, every warp hint, and every point you're thinking of cutting on. Pick the exact frame: the first frame after movement starts, the frame an action completes, the last clean frame before a morph.
3. **AI-generated clips**: look specifically for morphing (shapes melting into others), warping (straight lines bending, faces or hands deforming), drift (the subject slowly changing identity, scale or colour), popping (objects appearing or vanishing), flicker, and text or logos going to mush. Log each one with its range. Cut around it: end the shot before it starts, or start after it ends.
4. A warp hint that turns out clean (fast real motion) needs no log entry; if a plan beat covers it, add `"allow": ["warp"]` to that beat so the check stops flagging it.

## 3 The shot log

`_social/shot_log.json`, written by Claude from the strips (and `shot_log.md` beside it for people). One entry per usable shot:

```json
{"shots": [
  {"src": "renders/final_v3.mp4", "shot": 4, "start": 6.25, "end": 9.5,
   "role": "HERO",
   "what": "Product turns on the plinth; camera eases back",
   "framing": "close", "subject_pos": "centre", "motion": "turntable left to right, camera pull out",
   "quiet_area": "top third",
   "best_in": 6.375, "best_out": 9.0, "money_frame": 7.8, "quality": 4,
   "flaws": [{"t0": 9.04, "t1": 9.5, "kind": "morph", "note": "logo edge melts into the background"}]}
]}
```

| key | meaning |
|---|---|
| `src`, `shot`, `start`, `end` | the file (relative to the project folder, as in plans) and the analysis's shot number and range |
| `role` | HERO, VIEWPORT, PASSES, PROCESS, BTS, COMPARE, STILL. A wipe from VIEWPORT/PASSES/PROCESS to HERO counts as explaining |
| `what` | what happens, in one line |
| `framing` | wide / medium / close / detail. Used to catch jump cuts |
| `subject_pos`, `quiet_area` | for crops and text placement |
| `motion` | direction, speed and shape of the movement |
| `best_in`, `best_out` | the frames you'd cut on (source seconds). A cut there counts as having a reason |
| `money_frame` | the single best frame: covers, carousel slide 1, payoffs |
| `quality` | 1–5 |
| `flaws` | `[{t0, t1, kind, note, severity}]`, kind = morph, warp, drift, pop, flicker, artifact, watermark. A beat that shows a flaw fails the check; `"severity": "minor"` (hidden by motion blur or speed, only visible frame by frame) makes it a warning |

**Correcting the shot boundaries.** The scripts sometimes read a crash zoom or whip as a cut, or miss a cut. When the dense strip shows otherwise, record it at the top level of the shot log, and `cutcheck.py` uses your reading:

```json
{"not_cuts":   [{"src": "renders/final_v3.mp4", "t": 2.75, "note": "continuous crash pull-out, no cut"}],
 "extra_cuts": [{"src": "renders/final_v3.mp4", "t": 9.5, "note": "cut hidden in a whip"}],
 "shots": [ … ]}
```

## 4 Plan with reasons

Plan each deliverable against the skill's guide (`content-guide.md` for showcase posts, `ad-guide.md` for ad versions), choosing in and out points from the shot log and the analysis's candidates rather than from round numbers. In the plan, a beat can say why it ends where it does:

| beat key | meaning |
|---|---|
| `why` | the reason for the out point, when it isn't one the check can see ("the hand leaves frame", "the phrase ends") |
| `why_in` | the reason for the in point, likewise |
| `role` | hook / context / development / payoff / cta |
| `burst` | `true` for a deliberate run of very short shots |
| `transition_why` | why this beat uses a transition instead of a hard cut |
| `allow` | warnings accepted after looking: `"warp"`, `"internal_cut"` (rare: a cut inside the source you mean to keep), or a flaw kind |
| `why_multi` (carousel video slide) | why a video slide holds several shots |

Cut on a music beat only when the picture also gives a reason; the check credits beats, but a cut whose only reason is the beat still reads as random if the picture fights it.

## 5 Check

```
python3 scripts/cutcheck.py _social/<platform>/plan.json        (or carousel.json)
```

It lists every cut with its reasons and writes `cutcheck.md` beside the plan. FAILs (a beat across an internal source cut, a mid-word cut in kept audio, a logged flaw on screen) must be fixed; WARNs (no reason found, short holds, a short payoff, motion reversing across a cut, jump cuts, transitions without a reason, lengths and slide counts outside the guide, multi-shot video slides) need a fix or a deliberate reason in the plan. `ae_build.py` runs the same check and won't write build steps while anything fails, unless `--force`.

# work-showcase-social

A Claude skill that turns a folder of project footage or images (finals, viewport captures, render passes, BTS, screen recordings) into an Instagram Reel, an Instagram carousel and a LinkedIn post that showcase the work. Edits are built in Adobe After Effects through the After Effects MCP Plus connector and left queued for you to render.

Claude reads `SKILL.md`; this file is for people.

## What it does

1. **Inventories** the media and routes it: stills become carousels; video becomes a Reel, a video carousel and a LinkedIn post.
2. **Measures** every clip (`scripts/analyze.py`): shot boundaries, where motion starts, peaks and settles, camera direction, music beats and energy, silences, word timestamps, and hints of AI morphing.
3. **Reviews** the footage: Claude looks at timestamped frame strips (`scripts/strips.py`), coarse then dense, and writes a shot log with the best cut points and any flaws.
4. **Plans** each post against `references/content-guide.md` and **checks** every cut has a reason (`scripts/cutcheck.py`).
5. **Builds** the edits in After Effects (`scripts/ae_build.py`), with on-brand text and a clean version of each video, all queued in the Render Queue.

## Requirements

- Python 3.8+, and ffmpeg / ffprobe on PATH.
- For the footage analysis: `pip install -r scripts/requirements.txt` (each package is optional; see the file). For speech (word timestamps), run `python3 scripts/setup_speech.py` once.
- Adobe After Effects with the **After Effects MCP Plus** plugin (https://github.com/5x00/after-effects-mcp-plus), which also bundles this skill. Without After Effects, the ffmpeg renderers in `scripts/` can produce the edits as a fallback.
- Optional: a brand kit (Carousel Studio format; `scripts/brand.py init` creates one from `assets/brand-template/`). Without one, text is neutral white.

## Make it yours

- `references/content-guide.md`: the structure and cutting rules for each format. Edit it to your house style; the matching numbers live in `scripts/presets.json` (platform specs) and `scripts/cutcheck.py` (pacing rules).
- `scripts/presets.json`: sizes, safe zones, durations and slide counts per format.
- Your brand kit: fonts, colours, type scale, handle and closing CTA.

Everything the skill writes goes into a `_social/` folder inside the project; source media is never modified.

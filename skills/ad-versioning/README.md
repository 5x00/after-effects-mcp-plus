# ad-versioning

A Claude skill that cuts one master ad or brand video into a matrix of versions for performance campaigns, and builds each one in After Effects.

- **Tiers**: 6 s bumpers, 10–15 s and 20–30 s cut-downs, and a full-length re-cut.
- **Variables to test**: hooks, message order and CTA, one at a time.
- **Placements**: 9:16, 4:5, 1:1 and 16:9, each reframed around the subject and kept clear of the platform's safe zones.
- **Speech-aware**: Whisper word timestamps (faster-whisper) keep cuts between spoken lines and drive word-synced captions.
- **Checked**: every cut is checked for a reason; mid-word cuts, hidden source cuts, logged AI flaws and over-length bumpers are refused.
- **Built in After Effects** through the After Effects MCP Plus connector: a main comp with captions, a clean comp, CTA end card, and render queue entries named `<campaign>_<tier>_<hook>_<order>_<cta>_<placement>`. You render.

## Requirements

- Python 3.8+ and ffmpeg/ffprobe on PATH.
- `pip install -r scripts/requirements.txt` for the footage analysis (each package is optional).
- Speech: `python3 scripts/setup_speech.py` once. It installs faster-whisper and downloads a Whisper model (`small`, about 0.5 GB) from Hugging Face. On a machine or session that can't reach Hugging Face, run it elsewhere with `--model-dir <folder>` and point the skill at that folder (`setup_speech.py --model-dir <folder> --no-install`).
- After Effects with the After Effects MCP Plus connector and its bridge panel.
- Optional: a Carousel Studio brand kit for captions, supers and end cards.

## Files

- `SKILL.md`: the workflow Claude follows.
- `references/ad-guide.md`: the rules for tiers, hooks, orders, sound, captions, CTAs, placements and naming. Edit it into your own house style; the numbers it relies on are in `scripts/presets.json` (`_ad_tiers`, `ad-*`).
- `references/versions-schema.md`: the version matrix format.
- `references/shot-review.md`, `plan-schema.md`, `after-effects.md`, `brand.md`: shared with the work-showcase-social skill.
- `scripts/`: analysis, review strips, the version expander, the cut checker and the After Effects builder. The shared scripts are identical in both skills.

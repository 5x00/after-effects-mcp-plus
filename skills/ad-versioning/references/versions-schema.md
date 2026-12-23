# versions.json

The version matrix for one master ad. Claude writes it after reviewing the footage; `versions.py expand` turns it into one edit plan per version and placement (the plan format is in `plan-schema.md`).

```json
{
  "campaign": "SPRING",
  "root": "..",
  "source": "renders/master_v4.mp4",
  "fps": 25,
  "brand": "acme",
  "placements": ["9x16", "4x5", "1x1", "16x9"],
  "captions": {"enabled": true, "max_words": 5, "max_chars": 32},
  "ctas": {"shop": "Shop now", "learn": "Learn more"},
  "end_card": {"duration": 1.5},
  "framing": {"default_x": 0.5},
  "audio_fade_frames": 2,
  "versions": [
    {"id": "06-H1", "tier": "6s", "hook": "H1", "order": "product", "cta": "shop",
     "end_card": {"duration": 1.0},
     "beats": [
       {"in": 12.04, "dur": 1.6, "audio": true, "why": "the lid snaps shut", "x": 0.47},
       {"in": 19.71, "dur": 2.5, "audio": true, "brand": true, "why": "product and logo on screen"}
     ]},
    {"id": "15-H2", "tier": "15s", "hook": "H2", "order": "problem", "cta": "learn",
     "placements": ["9x16", "4x5"],
     "beats": [ … ]}
  ]
}
```

| key | meaning |
|---|---|
| `campaign` | short code at the start of every name |
| `root` | the project folder, relative to this file (with versions.json in `_social/`, use `".."`) |
| `source` | the master; beats without `src` use it |
| `fps` | build rate (usually the master's) |
| `brand` | brand kit slug or `{"brand_dir": …}` |
| `placements` | default placements for every version: `9x16`, `4x5`, `1x1`, `16x9` |
| `captions` | `enabled`, `max_words` per card (default 5), `max_chars` (32), `style` (`caption`), `gap` above the safe zone in px |
| `ctas` | CTA ids → end card text |
| `end_card` | default end card (`duration`, `surface`); a version with a `cta` gets one with that CTA's text |
| `watermark` | the brand kit's corner logo; off by default for ads |
| `framing.default_x` | horizontal subject position used when neither the beat nor the shot log gives one |
| `analysis`, `shot_log` | override where the analysis and shot log are (default `_social/analysis`, `_social/shot_log.json`) |

**Per version**

| key | meaning |
|---|---|
| `id` | unique id, used with `--only` |
| `tier` | `6s`, `15s`, `30s`, `full` |
| `hook`, `order`, `cta` | the variables being tested; they also form the name |
| `beats` | the edit, as in plans: `in`, `dur`, `src`, `speed`, `audio`, `why`, `brand`, `gain_db`, `allow`, `x` (subject position for the crop), `keep_whole` (show the whole frame over a blurred fill wherever the placement's shape differs from the source's; on by default for `brand` beats, so a wordmark is never cropped; `"crop"` turns it off), or `framing` (one framing for all placements, or per placement: `{"9x16": {…}, "16x9": {…}}`) |
| `placements` | override the default list |
| `captions` | `false` to leave captions out of this version |
| `end_card` | `false`, or a dict to override duration/text |
| `text` | extra supers in edit time (text cues as in plans) |
| `audio` | a music bed, as in plans (`{"music": "audio/stem.wav", "music_in": 0}`) |

Output: `_social/ads/<campaign>/<name>/plan.json` and `cutcheck.md` per deliverable, `matrix.md` for the whole set, and renders queued to `_social/ads/<campaign>/renders/`.

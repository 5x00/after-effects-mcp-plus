# Ad versioning guide

How to cut one master ad into versions for performance campaigns. Plan the matrix against this guide; `cutcheck.py` checks the measurable parts (tier lengths, holds, mid-word and mid-line cuts, the brand moment) and `versions.py` handles the mechanical parts (placements, captions, CTA cards, naming). Edit this file to make it your house style; the matching numbers live in `scripts/presets.json` (`_ad_tiers` and the `ad-*` placements).

Contents: Principles · Tiers · Hooks · Message orders · Speech and sound · Captions · CTA and end cards · Placements · The matrix · Naming

---

## Principles

- **Each version is its own edit with one job**, not the master trimmed until it fits. A 6 s bumper says one thing; a 15 s cut makes one argument; a 30 s cut tells the story.
- **Win the first second.** Open on the most arresting moment already in motion: the product doing its thing, the payoff, a strong face or line. No logo sting, no slow build, no fade from black.
- **Show the brand early and end on it.** The product or brand should be on screen within the first few seconds of anything longer than a bumper, and every version ends on a clear brand or CTA moment.
- **Design for sound off.** Most feed placements start muted: the picture and captions carry the message; sound is a bonus.
- **Change one thing between versions you'll compare.** Two versions that differ only in the hook tell you which hook works; versions that differ in hook, length and CTA at once tell you nothing.
- **Never change what the client must say the same way.** Claims, legal supers, prices, disclaimers and mandatory brand assets stay intact and readable in every version. If a cut-down can't hold a mandatory super long enough to read, say so instead of shortening it.
- **Cut for a reason**, as in any edit: an action completes, a move settles, a line ends, the music hits. Short versions still need held frames; a 6 s ad of eight cuts reads as noise.

---

## Tiers

| tier | length | structure | holds |
|---|---|---|---|
| `6s` bumper | 5–6 s, **6 s at most** (YouTube bumpers must be 6 s or shorter) | one idea: hook → product/brand. One line of dialogue or super at most | 0.5–2 s; last 1 s or more on brand/CTA |
| `15s` | 10–15 s (non-skippable in-stream is 15 s or shorter; 20 s in some markets) | hook (0–2 s) → one benefit or demo → product → CTA (last 1.5–3 s) | 0.8–3 s |
| `30s` | 20–30 s | hook → problem or context → product/solution → proof → CTA | 1–4 s |
| `full` | up to the master's length | the full story re-cut: tighter, with a new opening (often a cold open on the payoff) | 1 s and up |

A master shorter than a tier can't make that tier honestly; skip it rather than padding with slow motion or repeats.

---

## Hooks

Make 2–3 hooks per tier and keep the body identical, so a test compares openings only:

- **Payoff first**: the result or the product's best moment, then the story (a cold open).
- **Problem first**: the frustration or the situation the product solves.
- **Line first**: the strongest spoken line opens the ad (needs speech; cut on whole lines).
- **Pattern break**: the most surprising or kinetic shot in the footage.
- **Text hook**: a short super over the first shot, when the picture alone won't stop a scroll (keep it inside the safe zone, 6 words or fewer).

Name hooks `H1`, `H2`, … and describe each in the matrix.

---

## Message orders

For the same tier and hook, the body can run in different orders to test what persuades:

- `product`: product and benefit first, then context.
- `problem`: problem, then the product as the answer.
- `story`: the master's own order.
- `proof`: proof (result, demo, social proof) first, then product.

Reordering works on whole shots and whole lines; it never splits a line.

---

## Speech and sound

- **Run speech analysis** (`setup_speech.py` once, then `analyze.py`); `versions.py lines` lists every spoken line with its time, so versions are built from whole lines.
- **Cut between lines, never inside a word.** The cut check fails a mid-word cut and warns on a cut inside a line; leave a few frames of breath around each line.
- **Lines can move**, as whole lines, when the order changes; check that what's left still makes sense and doesn't change a claim's meaning.
- **Music**: cutting a mixed master jumps the music at every cut. Short fades at each cut (the builder adds 2 frames by default; `audio_fade_frames`) soften it; landing cuts on the music's beats hides it. For heavily cut versions, a clean music stem under the edit is better: ask for stems when they exist (dialogue, music, effects), and put music in the plan's `audio`.
- **End on the music's button** where the master has one; a bumper that stops mid-phrase feels broken.

---

## Captions

- Burn captions into every version with dialogue (sound-off viewing); `versions.py` makes them from the speech, timed to the words, 3–5 words per card, broken at punctuation and pauses.
- The main comp has captions; the `(clean)` comp doesn't, so both are available per version.
- Check the transcription before building: names, product terms and numbers are where speech recognition errs. Fix the words in the analysis JSON (`speech.words`) or in the plan's caption cues.
- Captions sit above the placement's bottom safe zone; supers and captions never overlap.

---

## CTA and end cards

- Every version ends on a brand or CTA moment: the master's own product/logo shot (mark that beat `"brand": true`) or the brand end card from the kit.
- CTA variants (`ctas` in versions.json) change only the end card text, so they're cheap to add; keep them short (platforms cap CTA text, and Google's ad CTAs are 10 characters).
- End card length: 1–1.5 s in a bumper, 1.5–2.5 s otherwise.
- The end card, captions and supers use the brand kit named in versions.json: for client work that's the **client's** kit, not the studio's. If the master already ends on the client's packshot or logo, the CTA can sit on that beat as a super instead of adding a card.

---

## Placements

| placement | size | for | keep clear |
|---|---|---|---|
| `9x16` | 1080×1920 | Reels, Stories, TikTok, Shorts | top 14%, bottom 35%, 6% each side (Meta's Reels ad margins, the tightest of the vertical placements) |
| `4x5` | 1080×1350 | Instagram/Facebook/LinkedIn feed | about 14% top, 20% bottom |
| `1x1` | 1080×1080 | square feed and in-feed | edges and bottom |
| `16x9` | 1920×1080 | YouTube in-stream, bumpers, CTV, web | edges; the player's controls and skip button sit along the bottom |

Recompose every placement around the subject. Brand beats (`"brand": true`) and any beat marked `keep_whole` are shown whole over a blurred fill instead of cropped, so a wordmark or packshot never loses its edges (the shot log's subject position, or a beat's `x`); when a crop would lose the subject in one placement, give that beat its own framing for it (`"framing": {"9x16": {…}}`) or use another shot. Specs change: check the platform's current ad specs when a campaign depends on them.

---

## The matrix

The matrix multiplies fast: 4 tiers × 3 hooks × 2 orders × 4 placements × 2 CTAs is 192 files. Build it on purpose:

1. Decide the **edits** first: per tier, the hooks and orders worth testing (usually 2–4 edits per tier).
2. **Placements** multiply every edit; choose the ones the campaign will run.
3. **CTA** variants only change end cards; add them where the CTA is the thing being tested.
4. Show the person the matrix (`matrix.md`) and the storyboards before building; if it's over about 24 deliverables, confirm the count.

---

## Naming

`versions.py` names each deliverable `<campaign>_<tier>_<hook>_<order>_<cta>_<placement>`, e.g. `SPRING_06s_H1_product_shop_9x16`. The same name is used for the AE comp, the render and the plan folder, so a result in an ads manager maps straight back to its edit.

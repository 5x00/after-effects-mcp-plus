# Content guide: Reels, carousels and LinkedIn

The default rules for structuring and cutting showcase posts. Plan every deliverable against this guide, and edit it to make it your own house style (the measurable numbers also live in `scripts/presets.json` and `scripts/cutcheck.py`, so change them together); `cutcheck.py` checks the measurable parts. Only three formats are made: **Instagram Reel, Instagram carousel and LinkedIn post.** Delivery specs are in `platforms.md`.

Contents: All three · Reel · Carousel · LinkedIn · How the rules map to the tools

---

## All three

- **One point per post.** Start from the finished work: the result comes first.
- **Route by media.** Stills become carousels, not Reels. Video can become any of the three.
- **Text only when it says something the picture can't.** Brand font, one short thought at a time.
- **Recompose for each format around the subject.** If the crop loses the subject, use another shot rather than forcing the crop.

---

## Reel

**Structure** (target 15–30 s):

| part | time | what |
|---|---|---|
| Hook | 0–2 s | the strongest shot, already in motion. No logo, title card or fade-in |
| Context | 2–5 s | what this is, if the hook doesn't already say it |
| Development | middle | each shot adds something new: a new angle, a new layer, a new detail. A shot that repeats goes |
| Payoff | last 3–5 s | the hero shot, held longest. Logo or CTA over it, or match the first frame so it loops |

**Cutting:**
- Hold most shots **1.5–3 s**, hero shots **3–5 s**. Under 1 s only for a deliberate burst.
- **Cut for a reason**: an action completes, a camera move settles, a phrase ends, the music changes. Otherwise hold.
- Beats are options, not a rule for every cut. Land a cut on a beat when the picture also gives a reason.
- **Carry motion across cuts** (direction, speed, shape), and change framing clearly between neighbouring shots so the cut doesn't read as a jump.
- **Trim dead frames**: enter just after movement starts. On AI clips, cut before warping or drift sets in.
- **Never cut mid-word.** Leave a few frames of breath around each phrase.
- **Hard cuts by default.** A transition only when it explains something, for example a wipe from viewport to final.

Must make sense muted: caption any speech.

---

## Carousel

**Structure** (5–8 slides):

| slide | what |
|---|---|
| 1 Cover | the strongest frame, readable at thumbnail size. Headline of 8 words or fewer, only if needed |
| 2 Second hook | works without the cover, because Instagram can show slide 2 first to people who skipped slide 1 |
| Middle | one step each: process, wide to detail, or before/after |
| Last | the close: final hero image, one CTA and the logo |

**Cropping and cutting:**
- **Full-bleed**, with text over the image. Never a small card on a blank canvas.
- **Vary the scale**: wide, medium, detail.
- Text in the **same position, size and margins** on every slide, about **20 words max** per slide.
- **Video carousels: every slide is a video, 6–10 s**, depending on the clip and its cuts. A slide can run across the footage's own cuts; it starts on a strong frame, ends on a cut or a settled moment, and loops cleanly. Stills only for stills-only projects.
- **Hold comparisons still**: before / wireframe / final need identical framing.
- **Cut repeats**: if removing a slide loses nothing, remove it.

---

## LinkedIn

**Post copy** (800–1,500 characters, short paragraphs):
1. **Opening line, 140 characters or fewer**: the result, the problem or a surprising constraint.
2. **Context** in 1–2 sentences.
3. **Breakdown**: 3–5 short points: the approach, the tools, one trade-off or failure.
4. **Result** with a real number.
5. **Close** with one specific question or takeaway, plus credits.

**Choose the media by what the post explains:**

| media | when | shape |
|---|---|---|
| Video | motion or process is the point | 30–90 s, result in the first 3 s, technical shots held 3–6 s |
| PDF document | the explanation has steps | 6–10 pages, one step each, more text than an IG slide |
| Images | the finished visual speaks for itself | 1–4 images, strongest first |

**The LinkedIn video is a re-edit of the Reel, slower**: add process shots and label each stage (blockout, render, final). Cut on the explanation, and keep labels up long enough to read twice.

Must make sense muted.

---

## How the rules map to the tools

| rule | where it's enforced |
|---|---|
| internal cuts, mid-word cuts, logged AI flaws | `cutcheck.py` FAIL |
| holds, payoff length, reasons for cuts, motion reversals, jump cuts, transitions, lengths, slide counts, one shot per slide | `cutcheck.py` WARN |
| text word counts and reading time | `render_video.py --stills` and `ae_build.py` warnings |
| safe zones, sizes, ratios | `presets.json`, used by `ae_build.py` and `qc.py` |
| one point per post, result first, what each shot adds, text only when needed | Claude, in `strategy.md` and each `plan.md` |

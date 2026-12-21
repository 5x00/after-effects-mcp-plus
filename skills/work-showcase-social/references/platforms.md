# Platform specs, structures and copy

Specs were checked in December 2026. Platforms change limits often. If an upload is rejected, re-check the current spec rather than trusting this table.

Contents: What each content type gets · Instagram Reel · Instagram carousel (image and video) · LinkedIn · X · Reusing for Shorts/TikTok · Copy rules for every platform

---

## What each content type gets

| | Images only | Video (± images) |
|---|---|---|
| Instagram | carousel of images (`ig-carousel`) | Reel (`ig-reel`) + **video carousel** (`ig-carousel` with `video` slides, stills or images between them) |
| LinkedIn | multi-image post (`linkedin-images`) or PDF document (`linkedin-doc` / `"pdf"`) | video post (`linkedin-4x5` / `-1x1` / `-16x9`), optional PDF breakdown made from frames |
| X | multi-image post, 2–4 images (`x-multi`), or a thread of single images | video post (`x-16x9` / `x-1x1`), or a multi-video post of up to 4 clips (`x-multi` with `video` slides) |
| Shorts / TikTok | none | the Reel (`yt-shorts`, `tiktok`) |

Stills never become a Reel. LinkedIn multi-image posts and documents can't hold video, so video projects use frames there.

---

## Instagram Reel

**Spec:** 1080×1920, 9:16, H.264 + AAC, 30 fps, MP4. Reels can now be very long (up to 20 min), but for showcase work keep them to **12–30 s**, and only longer with a clear reason.

**Safe zones (1080×1920):** keep text and key action out of roughly the top 250 px, the bottom 420 px (caption and buttons) and the right 140 px (action buttons). Instagram shows the profile grid at about 3:4, so keep the cover's subject and any cover text inside the centre 1080×1440.

**Job:** stop the scroll, deliver one feeling or one "how?", and loop.

**Structures:**
- *Visual:* money frame (0–1.5 s) → 6–12 shots at 0.6–2 s each, cut on action → hero hold (2–4 s) → last frame flows back into the first.
- *Technical:* the transformation as the hook (0–2 s) → 2–4 layer reveals with 2–5 word labels (about 1.5 s each) → final hold → optional end line ("Full breakdown on LinkedIn").

**Also deliver:** `cover.jpg` (1080×1920 using the money frame, with the subject inside the 3:4 centre), a clean version, and a note that trending audio is added in-app.

**Caption:** first line is the hook (only about 125 characters show before "more"); 1–3 short lines of context; a soft CTA ("Breakdown in the carousel →", "Save for later"); **3–5 specific hashtags** (craft and tool tags like #cgi #blender #comfyui, not #art #love).

---

## Instagram carousel (image and video)

**Spec:** up to 20 slides; images and up to 60 s videos can be mixed. Use **4:5 at 1080×1350** for every slide. The first slide sets the crop for the whole post, so never mix ratios. Export JPG (quality 2–3 in ffmpeg terms) or PNG; video slides as MP4 4:5.

**Job:** make them swipe to the end, and get saved. Carousels are where how-it-was-made content works best on Instagram, because people move at their own pace.

**Structures:**
- *Visual (5–8 slides):* 1 hero (strongest frame, or a short looping video slide) → 2–6 details, alternates and close-ups (vary scale) → last: the full set as a grid, or a credits/CTA slide.
- *Technical (7–12 slides):* 1 hook (hero + claim or question) → 2 the problem/brief → 3–N one process step per slide (matched pair, pass, or node graph crop + one plain-language caption) → result (full-bleed hero, no text) → takeaway + CTA.

**Video carousels** (when the project has video): each `video` slide is a short clip (3–8 s) that makes sense on its own and loops cleanly: a pan across the hero, a viewport → final wipe, a BTS moment. Mix in stills and brand text slides where a pause helps. A video slide as slide 1 is a strong hook, because it moves in the feed. Video slides play muted by default, so carry meaning in the picture or a short label, not in sound.

**Slide design:** one consistent text style across slides (from the brand), text over a darkened region or on a solid band, large type (headline about 64–80 px at 1080 width), a step number on process slides (`02 / 08`), and a subtle swipe cue on slide 1.

**Caption:** as for Reels, plus a line saying what's inside ("8 steps from blockout to final"); 3–5 hashtags.

---

## LinkedIn

**Video spec:** MP4 H.264/AAC. Feed video runs 3 s to 10 min; anything between 1:2.4 and 2.4:1 uploads. Use **4:5 at 1080×1350** (best for the mobile feed) or 1:1 at 1080×1080; 16:9 if the content is very wide or mostly desktop-viewed. LinkedIn also pushes 9:16 into a vertical video feed, so the Reel can be reused there as a second post. Autoplay is muted, so captions are essential. LinkedIn accepts an `.srt` upload, so deliver one alongside the burned-in version.

**Multi-image post** (`linkedin-images`): up to 20 images, 4:5 at 1080×1350 (or 1:1). Images only, no video. The first image carries the post in the feed, so treat it like a hook slide.

**Document (PDF) post:** a carousel exported as a PDF shows as a swipeable document. It's a strong format for technical breakdowns.

**Length:** 30–90 s for a technical breakdown; 15–30 s for a pure visual post.

**Job:** credibility with peers, clients and agencies. Show *how you think*, not only what you made.

**Structure (technical):** result (2–3 s, with the claim or number on screen) → the brief or problem in one sentence → 3–5 steps, each a matched visual + a short sentence (held 3–6 s, longer than on Instagram) → result again → end card with name/studio and one line of what you offer.

**Post copy (`post.md`):**
- **First two lines are everything**: only about 210 characters show before "see more". Open with a claim, a number or a tension, never "Excited to share".
- Context: what the brief was and what made it hard (name the client only if cleared).
- 3–5 short lines or bullets on the approach and the *decision* behind it.
- One insight or lesson a peer can steal.
- A question or soft CTA. 0–3 hashtags at most. Tag collaborators and the agency if the brief names them.
- Short paragraphs, white space, no emoji walls.

---

## X

**Spec:** MP4 H.264, yuv420p, AAC stereo, at most 60 fps, square pixels. 16:9 at 1920×1080 (or 1280×720), 1:1 at 1080×1080, or 9:16 all work. Keep videos **at or under 2:20 (140 s)**, which works on every account type. Up to 4 media per post.

**Multi-media post** (`x-multi`): up to 4 images or videos in one post, shown as a grid in the timeline (cropped there, full when tapped). Export at 1:1 (1080×1080), which crops least in the grid. Put the strongest piece first; with 2, use a before/after pair; with 4, a hero plus three details. More than 4 → a thread.

**Job:** one crisp idea, fast. People scroll at speed and the platform rewards a strong first frame and a quote-worthy line.

**Structure:** 8–30 s. The money frame or the transformation in the first second → 3–6 fast shots → end on the hero. Minimal text; the post text does the talking.

**Post copy (`post.md`):** one punchy sentence (a claim, a number or a "how?"), at most 280 characters for standard accounts. 0–1 hashtag. Optional **thread**: 3–6 posts, one per process step, each with its own short clip or still; the last post links to the full breakdown or portfolio.

---

## Reusing for YouTube Shorts / TikTok

The Reel works as-is at 1080×1920. Write a separate title/description; Shorts titles do best as plain "how/what" phrasing. TikTok's UI covers more of the right edge and bottom, so check text is clear of roughly 150 px on the right and 480 px at the bottom.

---

## Copy rules for every platform

- Write in the creator's voice: first person, specific, plain. Name tools when peers would care.
- No hype words ("mind-blowing", "insane", "game-changer"), and no AI-sounding filler.
- Hook lines must work alone. Test: if only this line were read, would someone stop?
- Alt text for every image and slide: describe what's visible in one sentence.
- Never invent numbers, clients or results. Use only what the brief or footage shows; ask if a number would really help.

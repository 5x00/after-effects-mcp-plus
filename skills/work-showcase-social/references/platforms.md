# Platforms: what gets made, delivery specs and copy

Three formats only: **Instagram Reel, Instagram carousel, LinkedIn post.** How to structure and cut each one is in `content-guide.md`; this file covers routing, the delivery specs behind `scripts/presets.json`, and the copy. Specs checked December 2026: if an upload is rejected, re-check the platform's current spec rather than trusting this.

Contents: Routing · Instagram Reel · Instagram carousel · LinkedIn · Frame rate · Copy rules

---

## Routing

| | Images only | Video (± images) |
|---|---|---|
| Instagram Reel | **none** (stills don't make a Reel) | `ig-reel` |
| Instagram carousel | image slides (`ig-carousel`) | video slides, with stills between them (`ig-carousel`) |
| LinkedIn post | PDF document (`linkedin-doc`) or 1–4 images (`linkedin-images`) | video (`linkedin-4x5`, or `linkedin-16x9` when the work needs width), or a PDF / images made from frames |

Pick the LinkedIn media by what the post explains (`content-guide.md`): video when motion or process is the point, a PDF when it has steps, images when the finished visual speaks for itself. LinkedIn documents and image posts can't hold video.

---

## Instagram Reel (`ig-reel`)

- **1080×1920**, MP4, H.264 + AAC, 30 fps (see "Frame rate"). Target **15–30 s**; keep it under 3 min.
- **Text safe zone:** clear of the top **270 px**, the bottom **672 px** and **65 px** on each side, and keep the lower right free (the buttons sit there).
- **Cover:** 1080×1920 with the subject inside the central **1080×1440** (the profile grid crops to it). Use the money frame; save it as `cover.jpg` (set `cover_at`).
- **Muted:** must make sense without sound; caption any speech.
- Also deliver the clean version, and a note that trending audio is added in-app if there's no track.

## Instagram carousel (`ig-carousel`)

- **1080×1350 (4:5) on every slide.** The first slide sets the ratio for the whole post.
- Up to **20 slides in the app, 10 through most scheduling tools.** Aim for 5–8.
- Images: JPEG or PNG, sRGB, under 8 MB. Video slides: MP4 H.264, 60 s at most (3–8 s per the guide).
- The profile grid shows the cover at 3:4, so keep key content at least **34 px** from the left and right edges.
- Name files in order: `01_…`, `02_…`, `03_…`.

## LinkedIn post

- **Text:** up to 3,000 characters; aim for 800–1,500 (structure in `content-guide.md`).
- **Video** (`linkedin-4x5` 1080×1350 by default, `linkedin-16x9` when the work needs width): MP4, 30 fps, up to 15 min on a personal profile and 10 min on a Company Page, 5 GB. Target 30–90 s. Must make sense muted: burn in captions and also deliver the `.srt` for upload.
- **PDF document** (`linkedin-doc`): pages 1080×1350, all one size, 300 pages and 100 MB at most; 6–10 pages is the target.
- **Images** (`linkedin-images`): 1080×1350 or 1200×1200, under 8 MB each; 1–4, strongest first.

---

## Frame rate

The guide's delivery rate is 30 fps, but showcase footage is often 24 fps (most CG and AI video). Converting 24 to 30 repeats frames unevenly and makes pans judder. So:

- If the footage is 30 fps (or 60), deliver at 30.
- If it's 24 fps, build the comps at 24 (`"fps": 24` in the plan) and tell the person that the guide asks for 30 and why 24 was kept. Both platforms accept 24 fps. Build at 30 only if they ask, and then expect some judder on camera moves.

---

## Copy rules

**Every platform**
- The creator's voice: first person, specific, plain. Name tools when peers would care.
- No hype words ("mind-blowing", "insane", "game-changer") and no filler.
- The first line must work alone.
- Alt text for every image and slide: one sentence describing what's visible.
- Never invent numbers, clients or results. Use what the brief or footage shows; ask if a number would really help. Name the client only when cleared.

**Instagram (Reel and carousel captions, `caption.md`)**
- First line is the hook (about 125 characters show before "more").
- 1–3 short lines of context; for a carousel, say what's inside ("6 steps from blockout to final").
- A soft CTA, and 3–5 specific hashtags (craft and tool tags like #cgi #blender #comfyui, not #art).

**LinkedIn (`post.md`)**: follow the structure in `content-guide.md` (opening line ≤ 140 characters → context → 3–5 points → result with a real number → question or takeaway + credits). 0–3 hashtags. Tag collaborators and the agency when the brief names them.

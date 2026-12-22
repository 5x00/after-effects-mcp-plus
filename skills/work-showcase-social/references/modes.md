# Edit modes

These are the story choices inside the structures of `content-guide.md` (hook → context → development → payoff for a Reel; cover → second hook → steps → close for a carousel). Pacing and cutting rules come from that guide.

Contents: 1. Technical showcase · 2. Visual showcase · 3. Platform optimisation · 4. Mixed · 5. Hook patterns for work showcases

---

## 1. Technical showcase

**Goal:** a viewer who has never opened Blender or ComfyUI understands *what was hard* and *how it was solved*, and a peer still learns something. The footage does the explaining, and text only labels what the eye is already seeing.

### The reveal ladder (default structure)

1. **Result first** (1–3 s). The best final shot. Earn attention before explaining anything.
2. **The question.** One text card naming the problem or the surprise: "None of this was filmed." "One product, 40 environments, 2 days." "This started as grey boxes."
3. **Rewind.** A wipe or cut from the final to its earliest state (blockout or viewport). This transformation is often the strongest single moment in the edit, so consider using it as the hook itself.
4. **Build-up.** 2–5 steps, each one a visible layer being added: blockout → lighting → passes → AI pass → comp/grade. One step per beat.
5. **Payoff.** Back to the final, held longer than anything else.
6. **Takeaway or CTA** (LinkedIn): one line on why it matters, like speed, control, cost or consistency.

### Other technical structures

- **Split/wipe comparison**: a matched pair in a stack (9:16) or side-by-side (16:9), with an animated wipe. Best for a single strong pair.
- **Layer stack**: the same frame shown as successive passes (depth → normals → lighting → beauty) with identical framing and a two-word label each. Held 1.5 s or more each in a video; a fast flick through them is a deliberate burst (`"burst": true`). Works best as carousel slides.
- **Process screen-cap with result inset**: the node graph or UI recording full-frame, with the output updating in a corner inset. Use sparingly, because UI is hard to read on phones; crop into the relevant region and zoom.
- **Numbers beat**: one hard number per card ("12K output", "4× faster backplates", "150+ LoRAs trained"), each over the shot it refers to.

### Translating technical ideas

Every technical beat gets a caption that names it **plainly**, in the language of what it does rather than what it's called. The technical term can appear once, after the plain version, for the peers watching.

| Term | On-screen plain version |
|---|---|
| Blockout / viewport | "A rough 3D sketch to lock camera and layout" |
| Render passes / AOVs | "Built in layers (light, reflections, shadow) so each can be tuned" |
| Depth / normal map, ControlNet | "A depth map tells the AI where everything sits, so the layout stays locked" |
| LoRA / fine-tune | "A small model trained on the product, so the AI draws it accurately" |
| Upscale / enhance pass | "Rebuilt at 4× resolution with real surface detail" |
| Custom node / pipeline | "A tool I built to do this step automatically" |
| Relight | "Same shot, new lighting, no re-render" |
| Comp / grade | "Layers combined and colour-finished" |
| Inpainting | "Only this region is regenerated; the rest stays untouched" |

Rules for technical text (styled from the brand; `*one word*` per line may carry the brand's emphasis):
- **Problem before technique.** "The car had to stay pixel-accurate" comes before "so I trained a LoRA".
- **One idea per card**, about 6–8 words on short-form platforms. LinkedIn can take a short sentence.
- **Label only what's visible right now.** If the viewer can't see the depth map, don't mention it.
- **Analogies are welcome** when they're quick ("like a stencil", "like a lighting rig you can move after the shoot").
- For short-form, set the pace by the *change on screen*, not the reading speed: if a label needs more time, hold the shot rather than cramming the text.

### Audience depth per platform

- **IG Reel**: why it's impressive. Two or three steps at most.
- **IG carousel**: how it was made, one step per slide; people swipe at their own pace, so carousels can carry more steps.
- **LinkedIn**: how, plus the decision behind it (why this approach, what it saved, what it unlocks for clients). This is where the depth goes: a slower re-edit with process shots and each stage labelled, or a PDF with one step per page.

---

## 2. Visual showcase

**Goal:** make the work look as good as it is, and make people want to see more.

- **The hook is the money frame.** Open on the single most striking moment. No setup.
- **Sequence by contrast:** wide → close, dark → light, still → motion, so each cut feels like a reveal. Keep screen direction continuous across cuts unless a break is intentional.
- **Give the hero shot time.** Over-cutting the best shot is the most common mistake. Hold it longest, ideally near the end.
- **Match cuts** between shots that share a shape, colour or motion make AI or CG work feel authored rather than generated.
- **Speed ramps**, used sparingly, on the shots that already have motion.
- **Minimal text:** often none. At most a title or a 3–5 word line, plus the brand end card on LinkedIn. If you can't say what a line of text adds, leave it out.
- **Loop:** for Reels, try to make the last frame flow back into the first, because loops add watch time.
- **Rhythm:** cut where the picture gives a reason (an action completes, a move settles); with music, prefer the beat nearest such a point (`analyze.py` lists both). Beats are options, not a rule for every cut. Without music, the picture's own rhythm is the grid: don't impose a fixed one.

---

## 3. Platform optimisation

**Goal:** the same piece, delivered correctly everywhere. No re-edit.

- Reframe with subject awareness, or with `fill`/letterbox when the composition must stay intact. Ask if unsure: some creators hate blurred fills.
- Trim only to meet platform length limits, cutting from the least important section rather than the end.
- Encode to spec, plus a cover frame and an optional end card.
- Add captions only if the person asks.

---

## 4. Mixed (the default)

Visual-led on the Reel, technical-led on LinkedIn, and the carousel takes the middle path (hero slide first, then a breakdown). Most work-showcase posts want this, because the audiences really are different.

---

## 5. Hook patterns for work showcases

Choose 2–3 candidates for `strategy.md`. Each must be a **specific shot plus specific text (or no text)**.

| Pattern | What's on screen in the first ~1.5 s | Good for |
|---|---|---|
| **Money frame** | The best frame, already in motion | Visual, any platform |
| **Transformation** | Viewport/blockout wipes into final | Technical Reel, carousel cover |
| **Flash before/after** | Final, then a short flash of the raw state, then final (a deliberate burst) | Technical, high energy |
| **Bold claim** | Hero shot plus a short claim ("Nothing here was filmed") | Reel, LinkedIn |
| **Number** | Hero shot plus one striking number | LinkedIn |
| **Question** | Raw state plus "How does this become…" | Carousel slide 1, Reel |
| **Impossible shot** | The camera move or scene that couldn't be photographed | Visual, automotive/product |

Avoid: logo intros, "Hey guys", a slow fade-in, a title card with no image, and text that explains before the viewer has seen anything worth explaining.

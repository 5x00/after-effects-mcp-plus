# Brand kits

This skill shares brand kits with **Carousel Studio**: same folder, same files, same format. A brand set up in either skill works in both. This skill adds one file, `video.json`, which Carousel Studio ignores.

Contents: Where kits live · What the renderers take from a kit · video.json · Translating design-language.md · Setting up a new brand · Checking the result · Working alongside Carousel Studio

---

## Where kits live

```
<workspace>/                      Carousel Studio workspace
  config.json                     {"activeBrand": "<slug>"}
  brands/<slug>/
    brand.md                      name, **Handle:**, positioning, voice, words to use/avoid, ## Closing CTA
    tokens.json                   colors (value + role), fonts (family + files), typeScale, spacing, logo
    design-language.md            the look in measurable rules (layout, type, colour use, motion, do/don't)
    images.json                   Carousel Studio's AI image settings (not used here)
    fonts/  logo/  layouts/       font files, logo files (primary for light bg, alt for dark), reference layouts
    video.json                    this skill only: how the brand behaves on video
```

The workspace is found in this order: `--workspace` / `"workspace"` in a plan, `$CAROUSEL_STUDIO_HOME`, `./carousel-studio`, a `carousel-studio/` folder beside or above the project, `~/carousel-studio`. `brand.py find --near <project>` shows what it found. In a plan or spec, name the brand with `"brand": "<slug>"`, or `"brand": {"brand": "<slug>", "workspace": "<path>"}`, or `"brand": {"brand_dir": "<path to the brand folder>"}`. With no slug, the workspace's `activeBrand` is used.

## What the renderers take from a kit

| from | used for |
|---|---|
| `tokens.json` → `fonts.heading` | Hook, Title, Headline. The italic file (if present) is the `*emphasis*` face |
| `tokens.json` → `fonts.body` | Key, Support, Body, Label, Caption, Small, Meta, Counter (the 600+ weight for Label/Meta/Counter if present) |
| `tokens.json` → `colors` (by `role`) | **light** and **dark** = the lighter/darker of the `text` and `background` roles; **accent** = the `accent` role for light surfaces, and an accent whose role says "on ink/dark/inverse" for dark surfaces and footage; **muted** = the `secondary`/`muted` role (only where it passes contrast) |
| `tokens.json` → `typeScale` | carousel slides use it directly; video overlays use it scaled by `video.json` → `overlay_scale` (key and caption sizes stay full, for legibility) |
| `tokens.json` → `spacing.margin` | side margins (never inside the platform's safe zone) |
| `tokens.json` → `logo` | end card, CTA slide and watermark. SVGs are rasterised with ffmpeg (librsvg), rsvg-convert, ImageMagick or Inkscape, whichever exists; if none does, add a PNG and point `tokens.json` at it |
| `brand.md` | `**Handle:**` (header, end card), `## Closing CTA` (end card, CTA slide), voice and words to avoid (all copy) |

Fonts are addressed by the exact face names inside the font files, so every weight and the italic render as the real face, not a synthesised one. If a font file is missing, the renderer warns and the text falls back to a system font. Treat that as a failure to fix, not a look to accept.

Text sits on one of three **surfaces**, and the styles adapt:
- `footage`: light text with a soft dark outline; `label` text sits on a solid brand panel.
- `light`: the brand's light colour as background, dark text, the accent for emphasis and kickers.
- `dark`: the brand's dark colour as background, light text, the on-dark accent.

## video.json

Defaults (written by `brand.py video-init`):

```json
{
  "align": "center",
  "label_panel": "dark",
  "panel_opacity": 0.9,
  "overlay_scale": 0.8,
  "headline_case": "none",
  "label_case": "none",
  "label_tracking": 0.0,
  "meta_case": "upper",
  "meta_tracking": 0.1,
  "text_in": "fade",
  "sizes": {},
  "end_card": {"enabled": false, "surface": "dark", "duration": 2.5, "text": null, "logo": true},
  "watermark": {"enabled": false, "position": "top-left", "width": 110, "opacity": 0.85, "surface": "dark"}
}
```

| key | meaning |
|---|---|
| `align` | `left` or `center`: how text blocks sit on video and on footage/text slides |
| `label_panel` | panel behind `label` text on footage: `dark`, `light`, a brand colour name (`ink`), or `none` |
| `overlay_scale` | video type size relative to the carousel `typeScale` |
| `*_case`, `*_tracking` | `upper`/`lower`/`none`; tracking in em (0.12 = 12%), for kickers/labels and meta (handle, counter) |
| `headline_tracking` | em tracking for hook/title/headline (negative = tighter, e.g. -0.04) |
| `emphasis` | how `*word*` renders: `font` = `auto` (the accent font if the kit has an italic one, else the heading italic), `heading` or `accent`; `color` = `accent` or `same` |
| `colors` | override the resolved roles with kit colour names or hex: `{"dark": "ink", "light": "paper", "accent_dark": "blueSoft"}` |
| `dot_grid` | dotted ground for brand surfaces (ffmpeg slides): `{"pitch": 48, "size": 3, "offset": 24, "dots": {"<ground colour>": "<dot colour>"}}` |
| `text_in` | `fade` or `none` |
| `sizes` | per-style px overrides at 1080 reference: `{"Hook": 84, "Label": 40}` |
| `end_card` | default brand end card for videos: `surface` (`dark`, `light` or a colour name), `duration`, `text` (default: the closing CTA), `logo` |
| `watermark` | small logo on videos (never over the end card): `position` (`top-left`, `top-right`, `bottom-left`, `bottom-right`), `width` (px at 1080), `opacity`, `surface` (what it sits on: `dark` uses the light logo variant) |

A plan can override the end card and watermark for one deliverable: `"end_card": false`, `"end_card": {"surface": "light"}`, `"watermark": {"enabled": true, "position": "top-right"}`.

## Translating design-language.md

Read the brand's `design-language.md` and set `video.json` so video matches it. Typical mappings:

| design-language says | video.json |
|---|---|
| "Text block is left-aligned" | `"align": "left"` |
| "Kicker: 22px, uppercase, 0.14em, accent" | `"label_case": "upper", "label_tracking": 0.14` (labels act as kickers on footage) |
| "Handle and counter uppercase, 0.12em" | `"meta_case": "upper", "meta_tracking": 0.12` |
| "Headlines in sentence case" | `"headline_case": "none"` |
| "Inverse slides on ink" / a dark panel colour | `"label_panel": "ink"`, `"end_card": {"surface": "ink"}` |
| "No drop shadows" | still keep the soft outline on footage (legibility), but use `label` panels for anything long |
| "## Motion: text fades in over 200ms" | `"text_in": "fade"` |
| a very type-led brand with large headlines | raise `overlay_scale` toward 0.9; a quiet brand lowers it to 0.7 |
| "One accent element per slide" | use `*emphasis*` on at most one word per line, and not on every card |

Also carry the **Do/Don't** lists into the edit itself: if the brand says "leave a third of each slide empty", keep text short and in one zone; if it says "no centred text except the CTA", use `align: left` and keep `title` cues for the end.

## Setting up a new brand

Prefer Carousel Studio's own setup when it's installed (it interviews in small batches and renders HTML test slides). Then add `video.json` here. Without Carousel Studio:

1. `python3 scripts/brand.py init --brand <slug> [--workspace <path>]`: creates the workspace (if needed) and the kit from `assets/brand-template/`, plus `video.json`.
2. **Identity and voice** → `brand.md`: name, `**Handle:**`, website, positioning, audience, 3–5 voice traits with do/don't lines, words to use/avoid, and the exact `## Closing CTA` line. Ask in small batches; draft from their site or Instagram if they give a link, and let them correct it.
3. **Fonts** → `brand.py fonts --brand <slug> --family "<Google font>" --weights 400,600 [--italic] --role heading|body`. Download every weight the design uses, and the italic if headlines use an emphasis word. For their own font files: copy them into `fonts/` and add `{"family", "files": [{"path", "weight", "style"}]}` to `tokens.json`.
4. **Logo** → `logo/`, with `logo.primary` (for light backgrounds) and `logo.alt` (for dark) in `tokens.json`.
5. **Colours** → `tokens.json`: at least `background`, `text` and `accent` roles, plus an on-dark accent (`"role": "accent on ink"`) if the accent fails on dark, and `"never text"` for decorative colours. Check contrast with `brand.py show` (aim for ≥ 4.5 for text).
6. **Design language** → `design-language.md`: draft it yourself in measurable rules (margins in px, case and tracking, where colour goes, image treatment, motion, Do/Don't). Get approval.
7. **Video** → `video.json` from the design language (table above).
8. **Specimen** → `brand.py specimen --brand <slug> --frame <a project clip or image>` and show the sheet. Iterate until the person approves the *system* (type, colour, margins, logo use), not the copy.

## Checking the result

`brand.py specimen` renders, on a frame from the project: Reel overlays (hook with emphasis, label, title, caption), a carousel slide on footage with header, and brand text slides on the light and dark surfaces. Look for: the right faces (serif vs sans, the italic emphasis), colours from the kit only, labels readable on the panel, margins matching the design language, and the logo rendering crisply.

## Working alongside Carousel Studio

- **Same brand, two renderers.** Carousel Studio renders designed HTML slides (its layouts, rules, textures); this skill builds text over footage and simple brand slides in After Effects (or with ffmpeg as a fallback). For a carousel that needs both, render the type-led slides in Carousel Studio and bring their PNGs in as `file` slides, or a slide's transparent overlay layer (`scripts/cs_layers.mjs` writes `over.png`) as `overlays` on a video slide (Carousel Studio requires a headline on every slide, so frame-only slides belong here).
- **Fonts in After Effects.** AE uses installed fonts, addressed by PostScript name (read from the kit's font files). Install the kit's `fonts/` on the computer running AE; `ae_build.py` lists the names a build needs and the connector's `find-fonts` confirms them.
- **Logos in After Effects.** AE needs a raster logo: keep a PNG of each logo variant in `logo/` and list it in `tokens.json`. SVG-only kits get no logo in AE builds (the builder warns).
- **Edits to the kit are shared.** Changing `tokens.json`, `brand.md` or fonts changes both skills' output; say so before editing. `video.json` only affects this skill.
- **Slide Motion**, if installed, animates Carousel Studio carousels into video. This skill doesn't replace it: it cuts real project footage.

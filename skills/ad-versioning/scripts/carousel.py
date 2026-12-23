#!/usr/bin/env python3
"""Build carousel slides (and optionally a PDF) from a JSON spec, styled by the brand.

    python3 carousel.py path/to/carousel.json
    python3 carousel.py path/to/carousel.json --only 3     # re-render slide 3 only

Slide types:
    still    one frame of a video, or an image, framed to the slide; optional text
    compare  two frames (e.g. viewport vs final) stacked, with labels
    video    a short clip slide (MP4), framed like a video beat; optional text (a video carousel)
    text     designed text on a brand surface (light/dark/colour) or over a darkened frame
    cta      the brand's closing slide: logo, closing CTA, handle
    file     a ready-made image (e.g. a slide rendered by Carousel Studio), fitted to the canvas

Output: NN_<name>.jpg / .mp4 in out_dir, work/contact.jpg, and the PDF if requested.
See references/plan-schema.md for the spec format.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (die, get_preset, load_json, need_ffmpeg, render_segment, resolve_source,  # noqa: E402
                    run_ffmpeg, stack_geometry, tile_images, warn)
from brandkit import (TextStyles, _lum, brand_dir_from, burn_text_on_image, color_value,  # noqa: E402
                      ground_image, load_brand, logo_png)


class Ctx:
    pass


def header_cues(ctx, slide, idx, n):
    cues = []
    want = slide.get("header", ctx.header)
    if slide.get("type") == "cta":
        return cues
    if want and ctx.brand.get("handle"):
        cues.append({"start": 0, "end": 10, "style": "Meta", "text": ctx.brand["handle"], "fade": False})
    if want or slide.get("counter"):
        fmt = ctx.spec.get("counter_format", "{i:02d} / {n:02d}")
        cues.append({"start": 0, "end": 10, "style": "Counter", "text": fmt.format(i=idx, n=n), "fade": False})
    return cues


def compare_reserve(slide, H):
    """Leave a band under the comparison when the slide has a caption, so text never covers a panel."""
    if "reserve_bottom" in slide:
        return int(slide["reserve_bottom"])
    return int(H * 0.22) if slide.get("text") else 0


def compare_top(ctx, slide):
    """Room above the comparison for the handle/counter header."""
    if "reserve_top" in slide:
        return int(slide["reserve_top"])
    return int(ctx.H * 0.11) if slide.get("header", ctx.header) or slide.get("counter") else 0


def compare_label_cues(ctx, slide):
    labels = slide.get("labels") or []
    if not labels:
        return []
    a = resolve_source(ctx.root, slide["src"])
    b = resolve_source(ctx.root, slide.get("src2", slide["src"]))
    _, rects = stack_geometry(ctx.W, ctx.H, a.get("width") or 16, a.get("height") or 9,
                              b.get("width") or 16, b.get("height") or 9, int(slide.get("gap", 8)),
                              compare_reserve(slide, ctx.H), None, compare_top(ctx, slide))
    f = min(ctx.W, ctx.H) / 1080
    return [{"start": 0, "end": 10, "style": "Label", "text": t, "an": 1, "fade": False,
             "pos": [x + int(30 * f), y + h - int(26 * f)]} for (x, y, w, h), t in zip(rects, labels)]


def surface_for(ctx, bg):
    """(surface, hex) for a text/cta slide background: 'footage' for a frame, else 'light'/'dark'."""
    if bg.get("src"):
        return "footage", None
    name = bg.get("surface") or bg.get("color")
    if name in (None, "background"):
        hexc = ctx.brand["c"]["background"]
    elif name == "dark":
        hexc = ctx.brand["c"]["dark"]
    elif name == "light":
        hexc = ctx.brand["c"]["light"]
    else:
        hexc = color_value(ctx.brand, name, ctx.brand["c"]["background"])
    return ("light" if _lum(hexc) > 0.4 else "dark"), hexc


def styles(ctx, surface):
    if surface not in ctx.styles:
        ctx.styles[surface] = TextStyles(ctx.brand, ctx.W, ctx.H, ctx.safe, "slide", surface)
    return ctx.styles[surface]


def solid(ctx, hexc, out):
    return ground_image(ctx.brand, hexc, ctx.W, ctx.H, out)


def with_logo(ctx, img, surface, out, width_frac=0.2, y_frac=0.36):
    logo = logo_png(ctx.brand, surface, ctx.W * width_frac, ctx.work / "logo")
    if not logo:
        return img
    run_ffmpeg(["-i", str(img), "-i", str(logo), "-filter_complex",
                f"[1:v]format=rgba[l];[0:v][l]overlay=(W-w)/2:{int(ctx.H * y_frac)}-h/2",
                "-frames:v", "1", "-q:v", "2", str(out)])
    return out


def render_slide(ctx, slide, idx, n):
    name = slide.get("name") or slide.get("type", "slide")
    stype = slide.get("type", "still")
    raw = ctx.work / f"raw_{idx:02d}.jpg"
    text = [dict(c, start=0, end=10) for c in slide.get("text", [])]
    head = header_cues(ctx, slide, idx, n)
    out = ctx.out_dir / f"{idx:02d}_{name}.jpg"

    if stype in ("still", "image", "compare"):
        beat = {"src": slide["src"], "in": float(slide.get("at", 0)), "dur": 0.2,
                "framing": slide.get("framing") or {"mode": "crop"}}
        if stype == "compare":
            bg = slide.get("bg") or "dark"
            beat["framing"] = {"mode": "stack", "src2": slide.get("src2", slide["src"]),
                               "in2": float(slide.get("at2", slide.get("at", 0))),
                               "x": slide.get("x", 0.5), "x2": slide.get("x2", slide.get("x", 0.5)),
                               "gap": int(slide.get("gap", 8)),
                               "bg": color_value(ctx.brand, bg, ctx.brand["c"]["dark"]),
                               "reserve_bottom": compare_reserve(slide, ctx.H),
                               "reserve_top": compare_top(ctx, slide)}
            text = compare_label_cues(ctx, slide) + text
        render_segment(beat, ctx.W, ctx.H, ctx.fps, ctx.root, raw, still_at=0.0)
        return burn_text_on_image(raw, out, styles(ctx, "footage"), text + head, float(slide.get("dim", 0)))

    if stype in ("text", "cta"):
        bg = slide.get("bg") or {"surface": "background"}
        surface, hexc = surface_for(ctx, bg)
        dim = 0.0
        if surface == "footage":
            beat = {"src": bg["src"], "in": float(bg.get("at", 0)), "dur": 0.2,
                    "framing": bg.get("framing") or {"mode": "crop"}}
            render_segment(beat, ctx.W, ctx.H, ctx.fps, ctx.root, raw, still_at=0.0)
            dim = float(bg.get("dim", 0.45))
        else:
            solid(ctx, hexc, raw)
        if stype == "cta":
            if slide.get("logo", True) and surface != "footage":
                raw = with_logo(ctx, raw, surface, ctx.work / f"raw_{idx:02d}_logo.jpg")
            if not text:
                cta = ctx.brand.get("cta") or (f"Follow {ctx.brand['handle']}" if ctx.brand.get("handle") else None)
                if cta:
                    text.append({"start": 0, "end": 10, "style": "Body", "text": cta,
                                 "an": 5, "pos": [ctx.W // 2, int(ctx.H * 0.56)]})
                if ctx.brand.get("handle"):
                    text.append({"start": 0, "end": 10, "style": "Meta", "text": ctx.brand["handle"],
                                 "an": 2, "pos": [ctx.W // 2, ctx.H - int(ctx.H * 0.09)]})
        return burn_text_on_image(raw, out, styles(ctx, surface), text + head, dim)

    if stype == "file":
        src = Path(slide["src"])
        src = src if src.is_absolute() else ctx.root / src
        if not src.exists():
            die(f"slide {idx}: file not found: {src}")
        mode = (slide.get("framing") or {}).get("mode", "crop")
        vf = (f"scale={ctx.W}:{ctx.H}:force_original_aspect_ratio=increase,crop={ctx.W}:{ctx.H}" if mode == "crop"
              else f"scale={ctx.W}:{ctx.H}:force_original_aspect_ratio=decrease,"
                   f"pad={ctx.W}:{ctx.H}:(ow-iw)/2:(oh-ih)/2:color=0x{ctx.brand['c']['dark'].lstrip('#')}")
        run_ffmpeg(["-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "2", str(raw)])
        if text:
            return burn_text_on_image(raw, out, styles(ctx, "footage"), text, 0)
        Path(raw).replace(out)
        return out

    if stype == "video":
        dur = float(slide.get("dur", 6))
        if ctx.max_video == 0:
            die(f"slide {idx}: {ctx.preset['name']} posts can't hold video; use stills or another platform")
        if dur > ctx.max_video:
            warn(f"slide {idx}: video slide is {dur}s; platform limit is {ctx.max_video}s")
        beat = {k: slide[k] for k in ("src", "in", "speed", "framing", "seq_fps", "dim", "audio") if k in slide}
        beat["dur"] = dur
        seg = ctx.work / f"seg_{idx:02d}.mp4"
        render_segment(beat, ctx.W, ctx.H, ctx.fps, ctx.root, seg)
        out = ctx.out_dir / f"{idx:02d}_{name}.mp4"
        cues = [dict(c, start=c.get("start", 0), end=c.get("end", dur)) for c in slide.get("text", [])]
        cues += [dict(c, end=dur + 1) for c in head]
        st = styles(ctx, "footage")
        if cues:
            ass_name = f"vid_{idx:02d}.ass"
            st.write_ass(ctx.work / ass_name, cues)
            run_ffmpeg(["-i", seg.name, "-vf", st.filter(ass_name), "-c:v", "libx264", "-crf", "18",
                        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy",
                        "-movflags", "+faststart", str(out.resolve())], cwd=str(ctx.work))
        else:
            run_ffmpeg(["-i", str(seg), "-c", "copy", "-movflags", "+faststart", str(out)])
        return out
    die(f"slide {idx}: unknown type '{stype}' (still, compare, video, text, cta, file)")


def poster(path, work):
    if path.suffix.lower() != ".mp4":
        return path
    p = work / f"poster_{path.stem}.jpg"
    run_ffmpeg(["-ss", "0.5", "-i", str(path), "-frames:v", "1", "-q:v", "2", str(p)])
    return p


def make_pdf(images, pdf_path):
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import img2pdf  # type: ignore
        with open(pdf_path, "wb") as f:
            f.write(img2pdf.convert([str(i) for i in images]))
        return pdf_path
    except ImportError:
        pass
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        die("PDF export needs img2pdf or Pillow: pip install img2pdf (or pillow)")
    pages = [Image.open(i).convert("RGB") for i in images]
    pages[0].save(pdf_path, save_all=True, append_images=pages[1:], resolution=144)
    return pdf_path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--only", type=int, help="render only this slide number")
    a = ap.parse_args()
    need_ffmpeg()
    ctx = Ctx()
    ctx.spec = spec = load_json(a.spec)
    ctx.preset = get_preset(spec.get("platform", "ig-carousel"))
    if ctx.preset["kind"] != "carousel":
        die(f"{ctx.preset['name']} is a video preset; use render_video.py")
    ctx.W, ctx.H = int(spec.get("width", ctx.preset["width"])), int(spec.get("height", ctx.preset["height"]))
    ctx.fps = int(spec.get("fps", ctx.preset["fps"]))
    ctx.safe = ctx.preset["safe"]
    ctx.max_video = ctx.preset.get("max_slide_video_dur", 60)
    ctx.root = (Path(a.spec).resolve().parent / spec.get("root", ".")).resolve()
    ctx.brand = load_brand(brand_dir_from(spec.get("brand"), ctx.root))
    if ctx.brand["slug"]:
        print(f"brand: {ctx.brand['name'] or ctx.brand['slug']} ({ctx.brand['dir']})")
    ctx.header = spec.get("header", False)
    ctx.styles = {}
    out_dir = Path(spec.get("out_dir") or die("spec needs 'out_dir'"))
    ctx.out_dir = out_dir if out_dir.is_absolute() else ctx.root / out_dir
    ctx.out_dir.mkdir(parents=True, exist_ok=True)
    ctx.work = ctx.out_dir / "work"
    ctx.work.mkdir(exist_ok=True)
    slides = spec.get("slides") or die("spec has no slides")
    n = len(slides)
    if n > ctx.preset.get("max_slides", 20):
        warn(f"{n} slides; {ctx.preset['name']} allows {ctx.preset.get('max_slides')}")

    def existing(i=None):
        pat = f"{i:02d}_*" if i else "[0-9][0-9]_*"
        return list(ctx.out_dir.glob(pat + ".jpg")) + list(ctx.out_dir.glob(pat + ".mp4"))

    for old in (existing(a.only) if a.only else existing()):
        old.unlink()
    for i, s in enumerate(slides, 1):
        if a.only and i != a.only:
            continue
        out = render_slide(ctx, s, i, n)
        print(f"  slide {i}/{n}: {Path(out).name}")

    all_slides = sorted(existing())
    posters = [poster(p, ctx.work) for p in all_slides]
    tile_images(posters, ctx.work / "contact.jpg", cols=min(len(posters), 5), thumb_w=280)
    print(f"  contact sheet: {ctx.work / 'contact.jpg'}")
    if spec.get("pdf"):
        if any(p.suffix.lower() == ".mp4" for p in all_slides):
            warn("PDF pages for video slides use a single frame of each clip")
        pdf = Path(spec["pdf"])
        pdf = pdf if pdf.is_absolute() else ctx.root / pdf
        make_pdf(posters, pdf)
        print(f"  pdf: {pdf}")
    for p in list(ctx.work.glob("raw_*.jpg")):
        p.unlink()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

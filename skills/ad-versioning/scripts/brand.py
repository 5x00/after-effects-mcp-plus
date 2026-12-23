#!/usr/bin/env python3
"""Find, inspect, create and preview brand kits (Carousel Studio format, shared between both skills).

    python3 brand.py find [--workspace W] [--near FOOTAGE]       workspace, active brand, brands + readiness
    python3 brand.py show --brand SLUG [--workspace W]           what the renderers will use from the kit
    python3 brand.py init --brand SLUG [--workspace W]           new kit from the template (+ video.json)
    python3 brand.py fonts --brand SLUG --family "Inter" --weights 400,600 [--italic] --role heading|body|accent
    python3 brand.py video-init --brand SLUG                     add video.json (defaults) to an existing kit
    python3 brand.py specimen --brand SLUG [--frame FILE [--at T]] [--out DIR]
                                                                 how the brand's text looks on video and slides

--brand-dir PATH can replace --brand/--workspace everywhere.
"""
import argparse
import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die, get_preset, need_ffmpeg, render_segment, run_ffmpeg, save_json, tile_images  # noqa: E402
from brandkit import (VIDEO_DEFAULTS, TextStyles, _lum, active_brand, brand_dir_from, burn_text_on_image,  # noqa
                      contrast, find_workspace, list_brands, load_brand, logo_png)

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "brand-template"


def resolve(a, need_existing=True):
    if a.brand_dir:
        d = Path(a.brand_dir).resolve()
        if need_existing and not (d / "tokens.json").exists():
            die(f"no tokens.json in {d}")
        return d
    ws = find_workspace(a.workspace, a.near)
    if need_existing:
        return brand_dir_from({"brand": a.brand, "workspace": str(ws) if ws else None})
    ws = Path(a.workspace).resolve() if a.workspace else (ws or (Path.cwd() / "carousel-studio"))
    return ws / "brands" / a.brand


def status(bdir):
    b = load_brand(bdir)
    tok = json.loads((bdir / "tokens.json").read_text(encoding="utf-8"))
    fonts = tok.get("fonts") or {}
    font_files_ok = all((bdir / f["path"]).exists() for e in fonts.values() for f in e.get("files", []))
    return {
        "slug": bdir.name, "name": b["name"], "handle": b["handle"],
        "fonts": {r: e.get("family") for r, e in fonts.items()}, "font_files_ok": bool(fonts) and font_files_ok,
        "logo": bool(b["logo"]), "design_language": (bdir / "design-language.md").exists(),
        "layouts": sorted(p.parent.name for p in (bdir / "layouts").glob("*/spec.md")) if (bdir / "layouts").is_dir()
        else [],
        "video_json": (bdir / "video.json").exists(),
    }


def cmd_find(a):
    ws = find_workspace(a.workspace, a.near)
    if not ws:
        print(json.dumps({"workspace": None, "brands": [],
                          "hint": "no Carousel Studio workspace found; create one with `brand.py init`"}, indent=2))
        return
    brands = [status(ws / "brands" / s) for s in list_brands(ws)]
    print(json.dumps({"workspace": str(ws), "activeBrand": active_brand(ws), "brands": brands}, indent=2))


def cmd_show(a):
    b = load_brand(resolve(a))
    c = b["c"]
    out = {
        "brand": b["name"] or b["slug"], "dir": b["dir"], "handle": b["handle"], "closing_cta": b["cta"],
        "fonts": {"heading": b["heading"], "body": b["body"], "fontsdir": b["fontsdir"]},
        "colours_used": {k: v for k, v in c.items() if v},
        "contrast": {"light_on_dark": round(contrast(c["light"], c["dark"]), 2),
                     "accent_on_dark": round(contrast(c["accent_dark"], c["dark"]), 2),
                     "accent_on_light": round(contrast(c["accent_light"], c["light"]), 2)},
        "typeScale": b["typeScale"], "margin": b["spacing"].get("margin"), "logo": b["logo"], "video": b["video"],
    }
    print(json.dumps(out, indent=2))


def cmd_init(a):
    d = resolve(a, need_existing=False)
    if (d / "tokens.json").exists():
        die(f"brand already exists: {d}")
    if not re.fullmatch(r"[a-z0-9-]+", d.name):
        die("brand slug must be lowercase letters, digits and dashes")
    ws = d.parent.parent
    for sub in ("brands", "output"):
        (ws / sub).mkdir(parents=True, exist_ok=True)
    cfg = ws / "config.json"
    data = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else {}
    data.setdefault("activeBrand", d.name)
    save_json(cfg, data)
    shutil.copytree(TEMPLATE, d)
    (d / "fonts").mkdir(exist_ok=True)
    (d / "logo").mkdir(exist_ok=True)
    save_json(d / "video.json", VIDEO_DEFAULTS)
    print(f"created {d}\nnext: fill brand.md, fonts (brand.py fonts), logo/, colours in tokens.json, "
          f"design-language.md, then video.json, and check with brand.py specimen")


def cmd_video_init(a):
    d = resolve(a)
    p = d / "video.json"
    if p.exists() and not a.force:
        die(f"{p} exists (use --force to reset it to defaults)")
    save_json(p, VIDEO_DEFAULTS)
    print(f"wrote {p}; now translate design-language.md into it (align, label panel, case, tracking, end card)")


def cmd_fonts(a):
    d = resolve(a)
    if not a.family or not a.role:
        die("fonts needs --family and --role")
    weights = [w.strip() for w in str(a.weights or "400").split(",") if w.strip()]
    axis = (f"ital,wght@{';'.join([f'0,{w}' for w in weights] + [f'1,{w}' for w in weights])}" if a.italic
            else f"wght@{';'.join(weights)}")
    url = f"https://fonts.googleapis.com/css2?family={a.family.replace(' ', '+')}:{axis}"
    try:
        css = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=30) \
            .read().decode()
    except Exception as e:  # noqa: BLE001
        die(f"Google Fonts request failed ({e}). Check the family name/weights, or copy font files into "
            f"{d / 'fonts'} and add them to tokens.json by hand.\n{url}")
    faces = re.findall(r"@font-face\s*{([^}]*)}", css)
    files = []
    slug = re.sub(r"[^A-Za-z0-9]+", "", a.family)
    for body in faces:
        style = (re.search(r"font-style:\s*(\w+)", body) or [None, "normal"])[1]
        weight = (re.search(r"font-weight:\s*([\d ]+);", body) or [None, "400"])[1].strip()
        src = re.search(r"url\(([^)]+)\)", body)
        if not src:
            continue
        ext = Path(src.group(1).split("?")[0]).suffix or ".ttf"
        name = f"{slug}-{weight.replace(' ', '_')}{'-italic' if style == 'italic' else ''}{ext}"
        (d / "fonts").mkdir(exist_ok=True)
        with urllib.request.urlopen(src.group(1), timeout=60) as r:
            (d / "fonts" / name).write_bytes(r.read())
        files.append({"path": f"fonts/{name}", "weight": int(weight) if weight.isdigit() else weight, "style": style})
        print(f"  saved fonts/{name}")
    if not files:
        die(f"no font files in the Google Fonts response for {a.family}")
    tp = d / "tokens.json"
    tok = json.loads(tp.read_text(encoding="utf-8"))
    tok.setdefault("fonts", {})
    prev = tok["fonts"].get(a.role) or {}
    keep = [f for f in prev.get("files", []) if prev.get("family") == a.family
            and not any(f["path"] == n["path"] for n in files)]
    tok["fonts"][a.role] = {**(prev if prev.get("family") == a.family else {}), "family": a.family,
                            "source": "google", "files": keep + files}
    save_json(tp, tok)
    print(f"registered {a.family} as the {a.role} font in {tp}")


def cmd_specimen(a):
    need_ffmpeg()
    d = resolve(a)
    b = load_brand(d)
    out = Path(a.out).resolve() if a.out else d / "video-specimen"
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    work.mkdir(exist_ok=True)
    name = b["name"] or b["slug"]
    reel, car = get_preset("ig-reel"), get_preset("ig-carousel")

    def frame(W, H, path):
        if a.frame:
            beat = {"src": str(Path(a.frame).resolve()), "in": float(a.at or 0), "dur": 0.2,
                    "framing": {"mode": "crop"}}
            render_segment(beat, W, H, 30, Path("/"), path, still_at=0.0)
        else:  # a neutral mid-grey gradient stands in for footage
            run_ffmpeg(["-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0=0x5a6270:c1=0xb9a58a:x0=0:y0=0:x1={W}:y1={H}"
                        ":nb_colors=2:d=1", "-frames:v", "1", "-q:v", "2", str(path)])
        return path

    shots = []
    st = TextStyles(b, reel["width"], reel["height"], reel["safe"], "overlay", "footage")
    f1 = frame(reel["width"], reel["height"], work / "f_reel.jpg")
    shots.append(burn_text_on_image(f1, out / "1_reel_hook_label.jpg", st, [
        {"style": "hook", "text": "None of this was *filmed*"},
        {"style": "label", "text": "Depth pass"}]))
    shots.append(burn_text_on_image(f1, out / "1_reel_caption.jpg", st, [
        {"style": "title", "text": "4× *faster*"},
        {"style": "caption", "text": "A rough 3D blockout drives every AI render"}]))
    st = TextStyles(b, car["width"], car["height"], car["safe"], "slide", "footage")
    f2 = frame(car["width"], car["height"], work / "f_car.jpg")
    shots.append(burn_text_on_image(f2, out / "2_slide_on_footage.jpg", st, [
        {"style": "hook", "text": f"{name}: the *hook* line"},
        {"style": "meta", "text": b["handle"] or "@handle"}, {"style": "counter", "text": "01 / 06"},
        {"style": "label", "text": "Blockout"}]))
    for surf, hexc in (("light", b["c"]["light"]), ("dark", b["c"]["dark"])):
        st = TextStyles(b, car["width"], car["height"], car["safe"], "slide", surf)
        bg = work / f"bg_{surf}.jpg"
        run_ffmpeg(["-f", "lavfi", "-i", f"color=c=0x{hexc.lstrip('#')}:s={car['width']}x{car['height']}:d=1",
                    "-frames:v", "1", "-q:v", "2", str(bg)])
        shots.append(burn_text_on_image(bg, out / f"3_text_slide_{surf}.jpg", st, [
            {"lines": [{"style": "label", "text": "Step 2"},
                       {"style": "headline", "text": "Depth keeps the *layout* locked"},
                       {"style": "key", "text": "The AI repaints surfaces, never the geometry."}]},
            {"style": "meta", "text": b["handle"] or "@handle"}, {"style": "counter", "text": "03 / 06"}]))
    logo = logo_png(b, "light", car["width"] * 0.2, work)
    print(json.dumps({"logo_png": str(logo) if logo else None}))
    sheet = out / "specimen.jpg"
    tile_images(shots, sheet, cols=4, thumb_w=420)
    print(f"specimen: {sheet}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["find", "show", "init", "fonts", "video-init", "specimen"])
    ap.add_argument("--brand")
    ap.add_argument("--brand-dir")
    ap.add_argument("--workspace")
    ap.add_argument("--near", help="footage folder (to find a carousel-studio workspace beside it)")
    ap.add_argument("--family")
    ap.add_argument("--weights")
    ap.add_argument("--italic", action="store_true")
    ap.add_argument("--role")
    ap.add_argument("--frame", help="a video or image from the project to preview text on")
    ap.add_argument("--at", type=float, help="time in --frame (video)")
    ap.add_argument("--out")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.cmd in ("show", "fonts", "video-init", "specimen", "init") and not (a.brand or a.brand_dir) \
            and a.cmd == "init":
        die("init needs --brand <slug>")
    {"find": cmd_find, "show": cmd_show, "init": cmd_init, "fonts": cmd_fonts, "video-init": cmd_video_init,
     "specimen": cmd_specimen}[a.cmd](a)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

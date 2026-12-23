#!/usr/bin/env python3
"""Brand kits and brand-driven text styles.

Brand kits use Carousel Studio's format, so one kit serves both skills:

    <workspace>/config.json                 {"activeBrand": "<slug>"}
    <workspace>/brands/<slug>/brand.md       name, handle, voice, closing CTA
    <workspace>/brands/<slug>/tokens.json    colors, fonts, typeScale, spacing, logo
    <workspace>/brands/<slug>/design-language.md
    <workspace>/brands/<slug>/fonts/  logo/  layouts/
    <workspace>/brands/<slug>/video.json     (this skill only) how the brand behaves on video

The workspace is found in this order: an explicit path, $CAROUSEL_STUDIO_HOME, ./carousel-studio,
a carousel-studio/ folder beside or above the footage, ~/carousel-studio.
"""
import os
import re
from pathlib import Path

from common import die, even, fnum, load_json, run_ffmpeg, warn

# Used when no brand is given: neutral, legible on any footage.
DEFAULT_TOKENS = {
    "colors": {
        "light": {"value": "#FFFFFF", "role": "text on footage"},
        "dark": {"value": "#111111", "role": "background"},
        "accent": {"value": "#FFD84D", "role": "accent"},
    },
    "fonts": {},
    "typeScale": {"hook": 120, "headline": 92, "key": 44, "support": 32, "item": 36, "clarifier": 28, "meta": 22},
    "spacing": {"margin": 72, "safeArea": 60},
}

VIDEO_DEFAULTS = {
    "align": "center",          # center | left: how text blocks sit on video and footage slides
    "label_panel": "dark",      # panel behind Label text on footage: dark | light | <colour name> | none
    "panel_opacity": 0.9,
    "overlay_scale": 0.8,       # video type = carousel typeScale x this (key/caption sizes stay full)
    "headline_case": "none",    # none | upper | lower
    "headline_tracking": 0.0,   # em, for Hook/Title/Headline (negative = tighter)
    "emphasis": {"font": "auto", "color": "accent"},  # font: auto | heading | accent; color: accent | same
    "colors": {},               # override resolved roles: {"dark": "graphite", "accent_dark": "blueSoft"}
    "dot_grid": None,           # {"pitch": 48, "size": 3, "offset": 24, "dots": {"<ground colour>": "<dot colour>"}}
    "label_case": "none",
    "label_tracking": 0.0,      # em
    "meta_case": "upper",
    "meta_tracking": 0.1,
    "text_in": "fade",          # fade | none
    "sizes": {},                # per-style px overrides at 1080 reference, e.g. {"Hook": 80}
    "end_card": {"enabled": False, "surface": "dark", "duration": 2.5, "text": None, "logo": True},
    "watermark": {"enabled": False, "position": "top-left", "width": 110, "opacity": 0.85, "surface": "dark"},
}

STYLE_NAMES = ["Hook", "Title", "Headline", "Key", "Support", "Body", "Label", "Caption", "Small",
               "Meta", "Counter"]


# ---------------------------------------------------------------- workspace / brand discovery

def find_workspace(explicit=None, near=None):
    cands = []
    if explicit:
        cands.append(Path(explicit))
    if os.environ.get("CAROUSEL_STUDIO_HOME"):
        cands.append(Path(os.environ["CAROUSEL_STUDIO_HOME"]))
    cands.append(Path.cwd() / "carousel-studio")
    if near:
        p = Path(near).resolve()
        for d in [p] + list(p.parents):
            cands.append(d / "carousel-studio")
    cands.append(Path.home() / "carousel-studio")
    for c in cands:
        if (c / "config.json").exists() or (c / "brands").is_dir():
            return c.resolve()
    return Path(explicit).resolve() if explicit else None


def list_brands(ws):
    ws = Path(ws)
    if not (ws / "brands").is_dir():
        return []
    return sorted(d.name for d in (ws / "brands").iterdir() if (d / "tokens.json").exists())


def active_brand(ws):
    cfg = Path(ws) / "config.json"
    return load_json(cfg).get("activeBrand") if cfg.exists() else None


def brand_dir_from(spec, plan_root=None):
    """Resolve the brand a plan asks for. spec: slug string, or {"brand", "workspace", "brand_dir"}."""
    if not spec:
        return None
    if isinstance(spec, str):
        spec = {"brand": spec}
    if spec.get("brand_dir"):
        d = Path(spec["brand_dir"])
        d = d if d.is_absolute() or not plan_root else Path(plan_root) / d
        if not (d / "tokens.json").exists():
            die(f"brand_dir has no tokens.json: {d}")
        return d.resolve()
    ws_hint = spec.get("workspace")
    if ws_hint and plan_root and not Path(ws_hint).is_absolute():
        ws_hint = str(Path(plan_root) / ws_hint)
    ws = find_workspace(ws_hint, plan_root)
    if not ws:
        die("no Carousel Studio workspace found; pass 'workspace' or 'brand_dir', or set CAROUSEL_STUDIO_HOME")
    slug = spec.get("brand") or active_brand(ws)
    if not slug:
        die(f"no brand named and no activeBrand in {ws / 'config.json'}")
    d = ws / "brands" / slug
    if not (d / "tokens.json").exists():
        die(f"brand '{slug}' not found in {ws / 'brands'} (have: {', '.join(list_brands(ws)) or 'none'})")
    return d


# ---------------------------------------------------------------- loading

def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if not str(k).startswith("//")}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    return o


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _lum(hexc):
    c = hexc.lstrip("#")
    if len(c) != 6:
        return 0.5
    vals = []
    for i in (0, 2, 4):
        x = int(c[i:i + 2], 16) / 255
        vals.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def font_names(path):
    """Names from a TTF/OTF (or zlib WOFF) 'name' table: {id: text}. libass selects faces by these."""
    import struct
    import zlib
    try:
        data = Path(path).read_bytes()
    except OSError:
        return {}
    try:
        if data[:4] == b"wOFF":
            num = struct.unpack(">H", data[12:14])[0]
            for i in range(num):
                tag, off, clen, olen, _ = struct.unpack(">4sIIII", data[44 + 20 * i:64 + 20 * i])
                if tag == b"name":
                    raw = data[off:off + clen]
                    tbl = zlib.decompress(raw) if clen < olen else raw
                    break
            else:
                return {}
        elif data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            num = struct.unpack(">H", data[4:6])[0]
            for i in range(num):
                tag, _, off, ln = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
                if tag == b"name":
                    tbl = data[off:off + ln]
                    break
            else:
                return {}
        else:
            return {}
        _, count, soff = struct.unpack(">HHH", tbl[:6])
        names, rank = {}, {}
        for i in range(count):
            pid, eid, lang, nid, ln, off = struct.unpack(">HHHHHH", tbl[6 + 12 * i:18 + 12 * i])
            raw = tbl[soff + off:soff + off + ln]
            if pid == 3:
                txt, r = raw.decode("utf-16-be", "ignore"), (2 if lang == 0x409 else 1)
            elif pid == 1:
                txt, r = raw.decode("latin-1", "ignore"), 0
            else:
                continue
            if r >= rank.get(nid, -1):
                names[nid], rank[nid] = txt, r
        return names
    except (struct.error, zlib.error, IndexError):
        return {}


def _font_info(entry, bdir):
    """Font role info with one entry per face. 'face' names are what libass matches exactly."""
    if not entry:
        return None
    faces, missing = [], []
    for f in entry.get("files", []):
        fp = bdir / f["path"]
        if not fp.exists():
            missing.append(f["path"])
            continue
        w = int(f["weight"]) if str(f.get("weight", 400)).isdigit() else 400
        n = font_names(fp)
        faces.append({"weight": w, "italic": f.get("style") == "italic",
                      "face": n.get(4) or n.get(6) or None, "family": n.get(16) or n.get(1) or entry.get("family"),
                      "postscript": n.get(6), "file": str(fp)})
    if missing:
        warn(f"brand font files missing: {', '.join(missing)}")
    normal = sorted({fc["weight"] for fc in faces if not fc["italic"]})
    return {"family": entry.get("family"), "weights": normal or [400], "italic": any(fc["italic"] for fc in faces),
            "faces": faces}


def pick_face(font, weight, italic=False):
    """(fontname, bold_flag) for the face closest to `weight`; falls back to family + bold flag."""
    faces = [f for f in font.get("faces", []) if f["italic"] == italic and f.get("face")]
    if faces:
        best = min(faces, key=lambda f: (abs(f["weight"] - weight), -f["weight"]))
        return best["face"], 0
    return font["family"], (-1 if weight >= 600 else 0)


def pick_face_info(font, weight, italic=False):
    """The face dict closest to `weight` (with 'postscript' name and 'file'), or None."""
    faces = [f for f in font.get("faces", []) if f["italic"] == italic]
    if not faces:
        return None
    return min(faces, key=lambda f: (abs(f["weight"] - weight), -f["weight"]))


def _parse_brand_md(path):
    info = {"name": None, "handle": None, "cta": None}
    if not path.exists():
        return info
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^#\s+(.+)$", text, re.M)
    if m:
        info["name"] = re.sub(r"\s*\(.*?\)\s*$", "", m.group(1)).strip()
    m = re.search(r"\*\*Handle:\*\*\s*(\S+)", text)
    if m and m.group(1).strip() not in ("@handle", "<handle>"):
        info["handle"] = m.group(1).strip()
    m = re.search(r"^##\s+Closing CTA\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if m:
        lines = [ln.strip().lstrip("-* ").strip() for ln in m.group(1).splitlines()]
        lines = [ln for ln in lines if ln and not ln.startswith("<!--")]
        info["cta"] = lines[0] if lines else None
    if info["name"] and info["name"].startswith("<"):
        info["name"] = None
    return info


def load_brand(bdir=None):
    """Brand dict used by every renderer. bdir=None gives the neutral default brand."""
    bdir = Path(bdir) if bdir else None
    tok = _strip(load_json(bdir / "tokens.json")) if bdir else DEFAULT_TOKENS
    colors, roles = {}, {}
    for k, v in (tok.get("colors") or {}).items():
        colors[k] = (v.get("value") if isinstance(v, dict) else v) or "#000000"
        roles[k] = (v.get("role", "") if isinstance(v, dict) else "").lower()

    def pick(pred):
        return next((n for n in colors if pred(n, roles[n])), None)

    bg = pick(lambda n, r: r.startswith("background")) or pick(lambda n, r: "background" in r) \
        or pick(lambda n, r: n.lower() in ("background", "bg", "paper"))
    txt = pick(lambda n, r: r.startswith("text")) or pick(lambda n, r: n.lower() in ("text", "ink"))
    dark_words = ("on ink", "on dark", "inverse", "on black", "on night")
    acc = pick(lambda n, r: r.startswith("accent") and not any(w in r for w in dark_words)) \
        or pick(lambda n, r: r.startswith("accent")) or pick(lambda n, r: "accent" in n.lower())
    acc_dark = pick(lambda n, r: r.startswith("accent") and any(w in r for w in dark_words))
    muted = pick(lambda n, r: ("secondary" in r or "muted" in r) and "never" not in r)
    pair = [c for c in (txt, bg) if c] or list(colors)[:2]
    if not pair:
        die("brand has no colours")
    light_n = max(pair, key=lambda n: _lum(colors[n]))
    dark_n = min(pair, key=lambda n: _lum(colors[n]))
    light, dark = colors[light_n], colors[dark_n]
    if _lum(light) - _lum(dark) < 0.3:  # brand pair too close to carry text over footage
        light, dark = ("#FFFFFF", dark) if _lum(dark) < 0.3 else (light, "#111111")
    accent = colors[acc] if acc else light
    accent_dark = colors[acc_dark] if acc_dark else (accent if contrast(accent, dark) >= 3 else light)
    accent_light = accent if contrast(accent, light) >= 3 else dark
    muted_c = colors[muted] if muted else None

    fonts = tok.get("fonts") or {}
    heading = _font_info(fonts.get("heading"), bdir) if bdir else None
    body = _font_info(fonts.get("body"), bdir) if bdir else None
    accent_font = _font_info(fonts.get("accent"), bdir) if bdir and fonts.get("accent") else None
    heading = heading or body or {"family": "Inter", "weights": [400, 700], "italic": False}
    body = body or heading

    info = _parse_brand_md(bdir / "brand.md") if bdir else {"name": None, "handle": None, "cta": None}
    logo = tok.get("logo") or {}
    video = _merge(VIDEO_DEFAULTS, _strip(load_json(bdir / "video.json")) if bdir and (bdir / "video.json").exists()
                   else {})
    ts = dict(DEFAULT_TOKENS["typeScale"])
    ts.update(tok.get("typeScale") or {})
    spacing = dict(DEFAULT_TOKENS["spacing"])
    spacing.update(tok.get("spacing") or {})
    resolved = {"light": light, "dark": dark, "accent": accent, "accent_dark": accent_dark,
                "accent_light": accent_light, "muted": muted_c,
                "background": colors[bg] if bg else dark, "text": colors[txt] if txt else light}
    for role, name in (video.get("colors") or {}).items():
        if name in colors:
            resolved[role] = colors[name]
        elif re.fullmatch(r"#?[0-9a-fA-F]{6}", str(name)):
            resolved[role] = "#" + str(name).lstrip("#")
        else:
            warn(f"video.json colors.{role}: unknown colour '{name}'")
    return {
        "dir": str(bdir) if bdir else None, "slug": bdir.name if bdir else None,
        "name": info["name"], "handle": info["handle"], "cta": info["cta"],
        "colors": colors,
        "c": resolved,
        "heading": heading, "body": body, "accent_font": accent_font,
        "fontsdir": str(bdir / "fonts") if bdir and (bdir / "fonts").is_dir() else None,
        "typeScale": ts, "spacing": spacing,
        "logo": {k: str(bdir / v) for k, v in logo.items() if isinstance(v, str) and bdir and (bdir / v).exists()},
        "video": video,
    }


def color_value(brand, name_or_hex, default):
    """A brand colour by name ('ink'), by role key ('dark', 'accent'), or a hex value."""
    if not name_or_hex:
        return default
    if name_or_hex in brand["colors"]:
        return brand["colors"][name_or_hex]
    if name_or_hex in brand["c"] and brand["c"][name_or_hex]:
        return brand["c"][name_or_hex]
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", name_or_hex):
        return "#" + name_or_hex.lstrip("#")
    warn(f"unknown colour '{name_or_hex}', using {default}")
    return default


def logo_png(brand, surface, width, cache_dir):
    """The brand logo for a surface ('light' or 'dark') as a PNG of the given width, or None."""
    lg = brand.get("logo") or {}
    src = lg.get("alt") if surface == "dark" and lg.get("alt") else lg.get("primary") or lg.get("alt")
    if not src:
        return None
    src = Path(src)
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / f"logo_{src.stem}_{int(width)}.png"
    if out.exists():
        return out
    if src.suffix.lower() != ".svg":
        run_ffmpeg(["-i", str(src), "-vf", f"scale={int(width)}:-1", "-frames:v", "1", str(out)])
        return out
    tries = [
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-width", str(int(width)), "-i", str(src),
         "-frames:v", "1", str(out)],
        ["rsvg-convert", "-w", str(int(width)), "-o", str(out), str(src)],
        ["magick", "-background", "none", "-density", "600", str(src), "-resize", f"{int(width)}x", str(out)],
        ["convert", "-background", "none", "-density", "600", str(src), "-resize", f"{int(width)}x", str(out)],
        ["inkscape", str(src), "--export-type=png", f"--export-filename={out}", f"--export-width={int(width)}"],
    ]
    import shutil
    import subprocess
    for cmd in tries:
        if not shutil.which(cmd[0]):
            continue
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and out.exists() and out.stat().st_size > 0:
            return out
    warn(f"could not rasterise {src.name} (needs ffmpeg with librsvg, rsvg-convert, ImageMagick or Inkscape); "
         "add a PNG version to the brand's logo/ folder and point tokens.json at it")
    return None


# ---------------------------------------------------------------- text styles

def _ass_color(hex_color, alpha=0.0):
    c = (hex_color or "#FFFFFF").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        c = "FFFFFF"
    a = max(0, min(255, int(round(float(alpha) * 255))))
    return f"&H{a:02X}{c[4:6]}{c[2:4]}{c[0:2]}".upper()


def _ass_inline(hex_color):
    c = hex_color.lstrip("#")
    return f"&H{c[4:6]}{c[2:4]}{c[0:2]}&".upper()


def _ass_time(t):
    cs = int(round(max(0.0, float(t)) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _srt_time(t):
    ms = int(round(max(0.0, float(t)) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


class TextStyles:
    """ASS styles for one canvas, built from a brand.

    context  'overlay' = text on video (smaller scale) | 'slide' = carousel slide (full typeScale)
    surface  'footage' = over pictures (outline + label panels) | 'light' | 'dark' = solid backgrounds
    """

    def __init__(self, brand, W, H, safe, context="overlay", surface="footage"):
        self.brand, self.W, self.H, self.context, self.surface = brand, W, H, context, surface
        self.fontsdir = brand.get("fontsdir")
        v, ts, c = brand["video"], brand["typeScale"], brand["c"]
        f = min(W, H) / 1080.0
        self.f = f
        hf, bf = brand["heading"], brand["body"]
        h_w = max(hf["weights"])
        b_strong = min((w for w in bf["weights"] if w >= 600), default=None)
        if context == "slide":
            size = {"Hook": ts["hook"], "Title": ts["headline"] * 1.1, "Headline": ts["headline"],
                    "Key": ts["key"], "Support": ts["support"], "Body": ts["key"] * 1.3, "Label": ts["key"] * 0.82,
                    "Caption": ts["key"], "Small": max(ts["meta"] * 1.2, 26), "Meta": ts["meta"],
                    "Counter": ts["meta"]}
        else:
            s = float(v.get("overlay_scale", 0.8))
            size = {"Hook": ts["headline"] * s, "Title": ts["hook"] * s, "Headline": ts["headline"] * s * 0.85,
                    "Key": ts["key"], "Support": ts["support"] * 1.1, "Body": ts["key"] * 1.25,
                    "Label": ts["key"], "Caption": ts["key"], "Small": max(ts["support"], 30),
                    "Meta": max(ts["meta"] * 1.3, 26), "Counter": max(ts["meta"] * 1.3, 26)}
        size.update({k: float(x) for k, x in (v.get("sizes") or {}).items() if k in size})
        floor = {"Meta": 20, "Counter": 20} if context == "slide" else {"Meta": 24, "Counter": 24}
        self.size = {k: max(floor.get(k, 28), val) * f for k, val in size.items()}

        # colours per surface
        if surface == "light":
            prim, acc = c["dark"], c["accent_light"]
            quiet = c["muted"] if c["muted"] and contrast(c["muted"], c["light"]) >= 4.5 else c["dark"]
        else:
            prim, acc = c["light"], c["accent_dark"]
            quiet = c["light"]
        self.primary, self.accent, self.quiet = prim, acc, quiet
        outline = surface == "footage"
        olc = _ass_color(c["dark"], 0.45)
        shc = _ass_color(c["dark"], 0.55)

        # label panel on footage
        lp = v.get("label_panel", "dark")
        panel_hex = None
        if surface == "footage" and lp and lp != "none":
            panel_hex = color_value(brand, lp, c["dark"])
        if panel_hex:
            label_text = c["light"] if contrast(c["light"], panel_hex) >= contrast(c["dark"], panel_hex) else c["dark"]
        else:
            label_text = acc if surface != "footage" else prim
        self.label_text = label_text
        self.label_accent = c["accent_dark"] if _lum(panel_hex or c["dark"]) < 0.4 else c["accent_light"]

        left = v.get("align", "center") == "left"
        safe = safe or {}
        margin = float(brand["spacing"].get("margin", 72)) * f
        ml = int(max(safe.get("left", 0), margin))
        mr = int(max(safe.get("right", 0), margin))
        top = int(max(safe.get("top", 0), margin * (0.75 if context == "overlay" else 1)))
        bot = int(max(safe.get("bottom", 0), margin * (0.75 if context == "overlay" else 1)))
        A = {"top": 7 if left else 8, "mid": 4 if left else 5, "bot": 1 if left else 2}
        if context == "slide":
            hook_v = int(H * 0.28)
            head_v = int(H * 0.24)
        else:
            hook_v = top + int(40 * f)
            head_v = top + int(40 * f)
        self.margins = (ml, mr, top, bot)
        bs = b_strong or 700
        # name: (font, weight, align, marginV, colour, box?, outline?)
        spec = {
            "Hook": (hf, h_w, A["top"], hook_v, prim, False, outline),
            "Title": (hf, h_w, A["mid"], 0, prim, False, outline),
            "Headline": (hf, h_w, A["top"], head_v, prim, False, outline),
            "Key": (bf, 400, A["top"], head_v, prim, False, outline),
            "Support": (bf, 400, A["top"], head_v, quiet, False, outline),
            "Body": (bf, 400, A["mid"], 0, prim, False, outline),
            "Label": (bf, bs, A["bot"], bot + int(110 * f), label_text, bool(panel_hex), outline and not panel_hex),
            "Caption": (bf, 400, A["bot"], bot + int(40 * f), prim, False, outline),
            "Small": (bf, 400, A["bot"], bot + int(8 * f), quiet, False, outline),
            "Meta": (bf, bs, 7, top, quiet, False, outline),
            "Counter": (bf, bs, 9, top, acc if surface != "footage" else prim, False, outline),
        }
        cases = {"Hook": v.get("headline_case"), "Title": v.get("headline_case"),
                 "Headline": v.get("headline_case"), "Label": v.get("label_case"),
                 "Meta": v.get("meta_case"), "Counter": v.get("meta_case")}
        ht = v.get("headline_tracking", 0)
        track = {"Label": v.get("label_tracking", 0), "Meta": v.get("meta_tracking", 0),
                 "Counter": v.get("meta_tracking", 0), "Hook": ht, "Title": ht, "Headline": ht}
        self.case = {k: (cases.get(k) or "none") for k in spec}
        self.panel_hex = panel_hex
        # resolved settings per style, for renderers that don't use ASS (After Effects)
        self.info = {}
        self.lines, self.fonts, self.face, self.italic_face = [], {}, {}, {}
        emph = v.get("emphasis") or {}
        af = brand.get("accent_font")
        use_accent = emph.get("font") == "accent" or (emph.get("font", "auto") == "auto" and af and af.get("italic"))
        self.emph_same_color = emph.get("color") == "same"
        for name, (font, weight, align, mv, col, box, ol) in spec.items():
            fontname, bold = pick_face(font, weight)
            self.face[name] = fontname
            if use_accent and af and af.get("faces"):
                # emphasis in the accent family (e.g. a serif italic word inside sans titles)
                self.italic_face[name] = pick_face(af, 400, italic=af.get("italic", False))[0]
            elif font.get("italic") and font.get("faces"):
                self.italic_face[name] = pick_face(font, weight, italic=True)[0]
            sz = self.size[name]
            spacing = float(track.get(name) or 0) * sz
            if box:
                border, o, sh = 3, 14 * f, 0
                oc = back = _ass_color(panel_hex, 1 - float(v.get("panel_opacity", 0.9)))
            elif ol:
                border, o, sh, oc, back = 1, 2.2 * f, 1.5 * f, olc, shc
            else:
                border, o, sh, oc, back = 1, 0, 0, olc, shc
            self.fonts[name] = font
            emph_face = None
            if use_accent and af and af.get("faces"):
                emph_face = pick_face_info(af, 400, italic=af.get("italic", False))
            elif font.get("italic") and font.get("faces"):
                emph_face = pick_face_info(font, weight, italic=True)
            self.info[name] = {
                "face": pick_face_info(font, weight), "family": font.get("family"), "weight": weight,
                "emph_face": emph_face, "size": sz, "tracking_em": float(track.get(name) or 0),
                "align": align, "marginV": mv, "margins": (ml, mr, top, bot), "color": col,
                "accent": (self.label_accent if name == "Label" and surface == "footage" else acc),
                "panel": panel_hex if box else None, "panel_opacity": float(v.get("panel_opacity", 0.9)),
                "outline": bool(ol), "case": self.case[name]}
            self.lines.append(
                f"Style: {name},{fontname},{int(round(sz))},{_ass_color(col)},{_ass_color(col)},{oc},{back},"
                f"{-1 if bold else 0},0,0,0,100,100,{fnum(spacing)},0,{border},{fnum(o)},{fnum(sh)},"
                f"{align},{ml},{mr},{mv},1")
        self.style_color = {n: (spec[n][4]) for n in spec}

    # ---- text

    def _case(self, text, style):
        c = self.case.get(style, "none")
        return text.upper() if c == "upper" else text.lower() if c == "lower" else text

    def markup(self, text, style):
        """Escape text, apply case, turn *word* into the brand's emphasis (italic heading + accent)."""
        t = self._case(str(text), style).replace("\\", "\\\\").replace("{", "(").replace("}", ")")
        t = t.replace("\r", "").replace("\n", "\\N")
        font = self.fonts.get(style, {})
        base = self.style_color.get(style, self.primary)
        acc = self.label_accent if style == "Label" and self.surface == "footage" else self.accent
        it_on = it_off = ""
        if self.italic_face.get(style) and (font is self.brand["heading"] or self.brand.get("accent_font")):
            it_on, it_off = f"\\fn{self.italic_face[style]}", f"\\fn{self.face[style]}"
        elif font is self.brand["heading"] and font.get("italic"):
            it_on, it_off = "\\i1", "\\i0"
        if self.emph_same_color:
            acc = base

        def emph(m):
            return "{" + it_on + "\\1c" + _ass_inline(acc) + "}" + m.group(1) + "{" + it_off + "\\1c" \
                + _ass_inline(base) + "}"
        return re.sub(r"\*(.+?)\*", emph, t)

    def style_of(self, cue):
        s = str(cue.get("style", "Caption"))
        s = s[:1].upper() + s[1:].lower()
        if s not in STYLE_NAMES:
            warn(f"unknown text style '{cue.get('style')}', using Caption (styles: {', '.join(STYLE_NAMES)})")
            s = "Caption"
        return s

    def event(self, cue):
        """One Dialogue line. A cue may hold 'lines': [{style, text}, …] to stack styles in one block."""
        if cue.get("lines"):
            parts = cue["lines"]
            names = [self.style_of(p) for p in parts]
            # the block sits where its most prominent line would sit
            style = next((s for s in ("Hook", "Title", "Headline", "Body", "Key") if s in names), names[0])
            body = ""
            for i, (p, ps) in enumerate(zip(parts, names)):
                if i:
                    gap = int(self.size[ps] * 0.45)
                    body += f"\\N{{\\fs{gap}}} \\N"
                body += f"{{\\r{ps}}}" + self.markup(p["text"], ps)
        else:
            style = self.style_of(cue)
            body = self.markup(cue["text"], style)
        tags = ""
        if cue.get("an"):
            tags += f"\\an{int(cue['an'])}"
        if cue.get("pos"):
            tags += f"\\pos({int(cue['pos'][0])},{int(cue['pos'][1])})"
        if cue.get("fade", self.brand["video"].get("text_in", "fade") == "fade"):
            tags += "\\fad(150,120)"
        prefix = "{" + tags + "}" if tags else ""
        return (f"Dialogue: 0,{_ass_time(cue['start'])},{_ass_time(cue['end'])},{style},,0,0,0,,"
                f"{prefix}{body}")

    def write_ass(self, path, cues):
        head = [
            "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {self.W}", f"PlayResY: {self.H}",
            "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        ] + self.lines + ["", "[Events]",
                          "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(head + [self.event(c) for c in cues]) + "\n")
        return path

    def filter(self, ass_name):
        """subtitles= filter for an ASS file in the ffmpeg working directory (avoids path escaping)."""
        flt = f"subtitles={ass_name}"
        if self.fontsdir:
            fd = str(self.fontsdir).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
            flt += f":fontsdir='{fd}'"
        return flt


def cue_plain_text(c):
    if c.get("lines"):
        return " ".join(str(p["text"]) for p in c["lines"])
    return str(c.get("text", ""))


def write_srt(path, cues):
    keep = [c for c in cues if str(c.get("style", "")).lower() not in ("counter", "meta")]
    out = []
    for i, c in enumerate(sorted(keep, key=lambda c: float(c["start"])), 1):
        out += [str(i), f"{_srt_time(c['start'])} --> {_srt_time(c['end'])}",
                re.sub(r"\*(.+?)\*", r"\1", cue_plain_text(c)), ""]
    Path(path).write_text("\n".join(out), encoding="utf-8")
    return path


def burn_text_on_image(src_img, out_img, styles, cues, dim=0.0):
    """Burn static text cues onto a still (cue times are ignored)."""
    out_img = Path(out_img).resolve()
    work = out_img.parent
    ass_name = f".{out_img.stem}.ass"
    flat = [dict(c, start=0, end=10, fade=False) for c in cues]
    vf = [f"scale={styles.W}:{styles.H}"]
    if dim:
        vf.append(f"eq=brightness=-{fnum(dim)}")
    if flat:
        styles.write_ass(work / ass_name, flat)
        vf.append(styles.filter(ass_name))
    try:
        run_ffmpeg(["-loop", "1", "-t", "1", "-i", str(Path(src_img).resolve()), "-vf", ",".join(vf),
                    "-frames:v", "1", "-q:v", "2", str(out_img)], cwd=str(work))
    finally:
        (work / ass_name).unlink(missing_ok=True)
    return out_img


def logo_overlay_args(png, W, H, width, position, margin, opacity=1.0, until=None):
    """filter_complex snippet to overlay logo input [1:v] on [base] (optionally only before `until` s) -> [vo]."""
    x = {"left": f"{margin}", "right": f"{W}-w-{margin}", "center": "(W-w)/2"}
    y = {"top": f"{margin}", "bottom": f"{H}-h-{margin}", "middle": "(H-h)/2"}
    pos = position.split("-")
    vy = pos[0] if pos[0] in y else "top"
    hx = pos[1] if len(pos) > 1 and pos[1] in x else "left"
    alpha = f",colorchannelmixer=aa={fnum(opacity)}" if opacity < 1 else ""
    return (f"[1:v]format=rgba,scale={even(width)}:-1{alpha}[lg];"
            f"[base][lg]overlay=x={x[hx]}:y={y[vy]}:format=auto"
            + (f":enable='lt(t,{fnum(until)})'" if until else "") + ",format=yuv420p[vo]")


def ground_image(brand, hexc, W, H, out):
    """A solid brand ground as an image, with the brand's dot grid when video.json defines one for it."""
    out = Path(out)
    dg = brand["video"].get("dot_grid") or {}
    names = {v.lower(): k for k, v in brand["colors"].items()}
    ground_name = names.get(hexc.lower())
    dot_name = (dg.get("dots") or {}).get(ground_name) if ground_name else None
    if not dot_name or dot_name not in brand["colors"]:
        run_ffmpeg(["-f", "lavfi", "-i", f"color=c=0x{hexc.lstrip('#')}:s={W}x{H}:d=1",
                    "-frames:v", "1", "-q:v", "2", str(out)])
        return out
    f = min(W, H) / 1080.0
    pitch, size = float(dg.get("pitch", 48)) * f, float(dg.get("size", 3)) * f
    off = float(dg.get("offset", pitch / f / 2)) * f
    r = size / 2.0
    bg, dot = hexc.lstrip("#"), brand["colors"][dot_name].lstrip("#")
    def ch(i):
        return int(bg[i:i + 2], 16), int(dot[i:i + 2], 16)
    exprs = []
    for i in (0, 2, 4):
        b, d = ch(i)
        # anti-aliased dot: coverage falls off over one pixel at the edge
        dx = f"(mod(X-{fnum(off)}+{fnum(pitch / 2)}+{fnum(pitch * 100)},{fnum(pitch)})-{fnum(pitch / 2)})"
        dy = f"(mod(Y-{fnum(off)}+{fnum(pitch / 2)}+{fnum(pitch * 100)},{fnum(pitch)})-{fnum(pitch / 2)})"
        exprs.append(f"{b}+({d}-{b})*clip({fnum(r + 0.5)}-hypot({dx},{dy}),0,1)")
    run_ffmpeg(["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:d=1", "-vf",
                f"format=rgb24,geq=r='{exprs[0]}':g='{exprs[1]}':b='{exprs[2]}'",
                "-frames:v", "1", "-q:v", "2", str(out)])
    return out

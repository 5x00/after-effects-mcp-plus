#!/usr/bin/env python3
"""Build an edit plan or carousel spec in After Effects, through the After Effects MCP Plus connector.

This script never touches media and never talks to After Effects itself. It turns the same plan.json /
carousel.json that the ffmpeg renderers read into JSON for the connector's tools:

  1. imports:  python3 ae_build.py <spec.json> --device-root "E:\\Work\\Project" imports
               -> <spec dir>/ae/import.json: the arguments for the `import-files` tool.
               Call import-files with them and save its full answer to <spec dir>/ae/items.json.
  2. steps:    python3 ae_build.py <spec.json> --device-root "E:\\Work\\Project" steps --items <spec dir>/ae/items.json
               -> <spec dir>/ae/steps_01.json, steps_02.json …: each is the `steps` list for one `batch` call.
               Run them in order. Each batch is one undo step in AE.

--device-root is the folder the spec's `root` points to, as After Effects sees it (on the computer running
AE). Output paths for the Render Queue are made under it too. Brand fonts must be installed on that computer;
`steps` prints the PostScript names to check with the `find-fonts` tool.
"""
import argparse
import json
import ntpath
import posixpath
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die, warn, load_json, get_preset, panel_rects  # noqa: E402
import brandkit  # noqa: E402

FOOTAGE_FOLDER = "Social · Footage"
COMPS_FOLDER = "Social · Deliverables"
PARTS_FOLDER = "Social · Parts"
BATCH_SIZE = 70
H264 = "H.264 - Match Render Settings - 15 Mbps"
WIPE_ANGLE_OUT = {"wiperight": 90, "wipeleft": 270, "wipedown": 180, "wipeup": 0}     # top layer wiped away
WIPE_ANGLE_IN = {"wiperight": 270, "wipeleft": 90, "wipedown": 0, "wipeup": 180}      # incoming layer revealed
SLIDE_LIKE = {"slideleft": "wipeleft", "slideright": "wiperight", "slideup": "wipeup", "slidedown": "wipedown",
              "smoothleft": "wipeleft", "smoothright": "wiperight", "smoothup": "wipeup", "smoothdown": "wipedown"}


# ------------------------------------------------------------------ paths

def is_windows(p):
    return bool(re.match(r"^[A-Za-z]:[\\/]", p)) or p.startswith("\\\\")


def device_join(root, *parts):
    mod = ntpath if is_windows(root) else posixpath
    clean = [str(p).replace("/", "\\") if mod is ntpath else str(p) for p in parts]
    return mod.normpath(mod.join(root, *clean))


def norm_key(p):
    return str(p).replace("/", "\\").rstrip("\\").lower()


# ------------------------------------------------------------------ spec

def load_spec(path):
    spec = load_json(path)
    kind = "carousel" if "slides" in spec else "video"
    preset = get_preset(spec.get("platform") or die("spec has no platform"))
    W = int(spec.get("width") or preset["width"])
    H = int(spec.get("height") or preset["height"])
    fps = float(spec.get("fps") or preset.get("fps", 30))
    bspec = spec.get("brand")
    bdir = brandkit.brand_dir_from(bspec, Path(path).parent) if bspec else None
    brand = brandkit.load_brand(bdir)
    return spec, kind, preset, W, H, fps, brand


def label_for(spec, kind):
    if spec.get("ae_name"):
        return spec["ae_name"]
    plat = spec["platform"]
    nice = {"ig-reel": "IG Reel", "ig-carousel": "IG Carousel", "linkedin-images": "LinkedIn Images",
            "linkedin-doc": "LinkedIn Doc"}
    if plat in nice:
        return nice[plat]
    m = re.match(r"linkedin-(\w+)", plat)
    return f"LinkedIn {m.group(1)}" if m else plat


def media_refs(spec, kind):
    """Every source path the spec uses (relative to its root)."""
    refs = []

    def add(p):
        if p and p not in refs:
            refs.append(p)

    def from_beat(b):
        add(b.get("src"))
        fr = b.get("framing") or {}
        add(fr.get("src2"))
        for p in fr.get("panels") or []:
            add(p.get("src") if isinstance(p, dict) else p)
        bg = b.get("bg")
        if isinstance(bg, dict):
            add(bg.get("src"))

    if kind == "video":
        for b in spec.get("beats", []):
            if not b.get("comp"):
                from_beat(b)
        add((spec.get("audio") or {}).get("music"))
    else:
        for s in spec.get("slides", []):
            from_beat(s)
            for b in s.get("beats") or []:
                from_beat(b)
            for ov in s.get("overlays") or []:
                add(ov)
    return refs


def brand_logo(brand, surface):
    """Raster logo file for a surface (AE can't import SVG reliably), or None."""
    logos = brand.get("logo") or {}
    order = ["onDark", "light", "white", "inverse", "primary", "default"] if surface == "dark" else \
        ["onLight", "dark", "black", "primary", "default"]
    cands = [logos[k] for k in order if k in logos] + list(logos.values())
    for c in cands:
        if Path(c).suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".psd"):
            return c
    if cands:
        warn(f"brand logo is {Path(cands[0]).name}; After Effects needs a PNG of it, so the logo is left out")
    return None


def logo_needs(spec, kind, brand):
    v = brand["video"]
    out = []
    if kind == "video":
        ec = spec.get("end_card", (v.get("end_card") or {}).get("enabled", False))
        wm = spec.get("watermark", (v.get("watermark") or {}).get("enabled", False))
        if ec:
            out.append(("end", "dark" if not isinstance(ec, dict) or ec.get("surface", "dark") == "dark" else "light"))
        if wm:
            out.append(("wm", (wm.get("surface") if isinstance(wm, dict) else None) or "footage"))
    else:
        for s in spec.get("slides", []):
            if s.get("type") == "cta" and s.get("logo", True):
                out.append(("cta", "dark"))
    return out


# ------------------------------------------------------------------ geometry

def hex01(h):
    h = str(h).lstrip("#")
    return [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]


def snap(t, fps):
    return round(round(float(t) * fps) / fps, 6)


def cover(it, W, H, fx=0.5, fy=0.5, zoom=1.0, rect=None):
    """Scale % and position to fill (rect or the canvas), shifted toward focus fx/fy."""
    rx, ry, rw, rh = rect or (0, 0, W, H)
    iw, ih = it["width"] * it.get("pixelAspect", 1), it["height"]
    s = max(rw / iw, rh / ih) * zoom
    ox, oy = iw * s - rw, ih * s - rh
    px = rx + rw / 2 + ((0.5 - fx) * ox if ox > 0 else 0)
    py = ry + rh / 2 + ((0.5 - fy) * oy if oy > 0 else 0)
    return [round(s * 100, 3)] * 2, [round(px, 2), round(py, 2)]


def contain(it, rect):
    rx, ry, rw, rh = rect
    iw, ih = it["width"] * it.get("pixelAspect", 1), it["height"]
    s = min(rw / iw, rh / ih)
    return [round(s * 100, 3)] * 2, [round(rx + rw / 2, 2), round(ry + rh / 2, 2)]


# ------------------------------------------------------------------ builder

class Builder:
    def __init__(self, spec, kind, W, H, fps, brand, items, device_root, spec_root, out_root, opts):
        self.spec, self.kind, self.W, self.H, self.fps, self.brand = spec, kind, W, H, fps, brand
        self.items, self.device_root, self.spec_root, self.out_root, self.opts = \
            items, device_root, spec_root, out_root, opts
        self.steps, self.notes, self.fonts = [], [], set()
        self.nlayers = {}
        self.text_n = 0
        self.on_scrim = False

    # -- low level
    def step(self, command, **args):
        self.steps.append({"command": command, "args": args})

    def item(self, rel):
        key = norm_key(device_join(self.device_root, self.spec_root, rel))
        it = self.items.get(key)
        if not it:
            die(f"'{rel}' isn't in the imported items (looked for {key}). Re-run `imports`, call import-files, save items.json.")
        return it

    def add_layer(self, comp):
        self.nlayers[comp] = self.nlayers.get(comp, 0) + 1

    def comp(self, name, dur, folder):
        self.step("createComp", name=name, width=self.W, height=self.H, frameRate=self.fps,
                  duration=max(dur, 1 / self.fps), folderName=folder)
        self.nlayers[name] = 0

    def solid(self, comp, hexc, name, t, dur, opacity=None):
        self.step("createSolidLayer", compName=comp, color=hex01(hexc), name=name, size=[self.W, self.H],
                  position=[self.W / 2, self.H / 2], startTime=t, duration=dur)
        self.add_layer(comp)
        if opacity is not None and opacity < 100:
            self.prop(comp, "Transform>Opacity", value=round(opacity, 2))

    def prop(self, comp, path, layer=1, **kw):
        args = {"compName": comp, "propertyPath": path}
        args.update({"layerIndex": layer} if isinstance(layer, int) else {"layerName": layer})
        args.update(kw)
        self.step("setPropertyValue", **args)

    def place(self, comp, it, t, sin, dur, speed=1.0, name=None, audio=False, fit="none", scale=None, pos=None):
        a = {"compName": comp, "itemId": it["id"], "startTime": t, "sourceIn": sin, "duration": dur,
             "fit": fit, "audio": bool(audio)}
        if speed != 1:
            a["speed"] = speed
        if name:
            a["layerName"] = name
        if scale:
            a["scale"] = scale
        if pos:
            a["position"] = pos
        self.step("placeClip", **a)
        if audio and getattr(self, "beat_audio", None) is not None:
            # a few frames of fade at each end so cut dialogue and music don't click
            g = float(self.beat_audio.get("gain_db", 0))
            ff = int(self.beat_audio.get("audio_fade_frames", self.spec.get("audio_fade_frames", 2)))
            f = ff / float(self.fps)
            if ff > 0 and dur > 4 * f:
                keys = [(t, -48), (t + f, g), (t + dur - f, g), (t + dur, -48)]
                self.prop(comp, "ADBE Audio Group>ADBE Audio Levels",
                          keyframes=[{"time": round(k, 4), "value": [v, v]} for k, v in keys], ease="linear")
            elif g:
                self.prop(comp, "ADBE Audio Group>ADBE Audio Levels", value=[g, g])
        self.add_layer(comp)

    # -- framing: one beat or slide picture, bottom layer first; returns layers added
    def picture(self, comp, b, t, dur, tag):
        W, H = self.W, self.H
        if b.get("comp"):
            # an existing comp (e.g. a carousel slide) nested as a shot
            before = self.nlayers[comp]
            self.step("placeClip", compName=comp, itemName=b["comp"], startTime=t, sourceIn=float(b.get("in", 0)),
                      duration=dur, fit=(b.get("framing") or {}).get("mode", "cover").replace("crop", "cover").replace("fit", "contain"),
                      layerName=f"{tag} {b['comp']}", audio=bool(b.get("audio", True)))
            self.add_layer(comp)
            if b.get("dim"):
                self.solid(comp, self.brand["c"]["dark"], f"{tag} dim", t, dur, 100 * float(b["dim"]))
            return self.nlayers[comp] - before
        fr = dict(b.get("framing") or {})
        mode = fr.get("mode", "crop")
        speed = float(b.get("speed", 1.0))
        sin = float(b.get("in", b.get("at", 0)))
        it = self.item(b["src"])
        base = f"{tag} {Path(b['src']).name}"
        before = self.nlayers[comp]
        audio = b.get("audio", False)
        if it.get("type") == "still":
            sin, speed = 0, 1.0
        if mode in ("crop", "native"):
            sc, ps = cover(it, W, H, fr.get("x", 0.5), fr.get("y", 0.5))
            self.place(comp, it, t, sin, dur, speed, base, audio, scale=sc, pos=ps)
        elif mode == "zoom":
            amt = float(fr.get("amount", 1.15))
            x, y = fr.get("x", 0.5), fr.get("y", 0.5)
            sc1, p1 = cover(it, W, H, x, y, amt)
            self.place(comp, it, t, sin, dur, speed, base, audio, pos=p1)
            if fr.get("animate"):
                sc0, p0 = cover(it, W, H, x, y, float(fr.get("from", 1.0)))
                self.prop(comp, "Transform>Scale", keyframes=[{"time": t, "value": sc0}, {"time": t + dur, "value": sc1}],
                          ease="linear")
                self.prop(comp, "Transform>Position", keyframes=[{"time": t, "value": p0}, {"time": t + dur, "value": p1}],
                          ease="linear")
            else:
                self.prop(comp, "Transform>Scale", value=sc1)
        elif mode == "pan":
            y0, y1 = fr.get("y_from", fr.get("y", 0.5)), fr.get("y_to", fr.get("y", 0.5))
            sc, p0 = cover(it, W, H, fr.get("x_from", 0.3), y0)
            _, p1 = cover(it, W, H, fr.get("x_to", 0.7), y1)
            self.place(comp, it, t, sin, dur, speed, base, audio, scale=sc)
            self.prop(comp, "Transform>Position", keyframes=[{"time": t, "value": p0}, {"time": t + dur, "value": p1}],
                      ease="linear")
        elif mode in ("fill", "fit"):
            if mode == "fill":
                sc, ps = cover(it, W, H)
                self.place(comp, it, t, sin, dur, speed, f"{base} bg", False, scale=sc, pos=ps)
                self.step("addEffect", compName=comp, layerIndex=1, matchName="ADBE Gaussian Blur 2",
                          settings={"Blurriness": round(60 * min(W, H) / 1080), "Repeat Edge Pixels": 1})
                self.solid(comp, self.brand["c"]["dark"], f"{tag} dim", t, dur, 100 * float(fr.get("bg_dim", 0.45)))
            else:
                self.solid(comp, fr.get("bg") or self.brand["c"]["dark"], f"{tag} bg", t, dur)
            sc, ps = contain(it, (0, 0, W, H))
            self.place(comp, it, t, sin, dur, speed, base, audio, scale=sc, pos=ps)
        elif mode == "stack":
            panels = fr.get("panels") or [{"src": b["src"], "in": sin, "x": fr.get("x", 0.5)},
                                          {"src": fr["src2"], "in": fr.get("in2", sin), "x": fr.get("x2", 0.5)}]
            panels = [p if isinstance(p, dict) else {"src": p, "in": sin} for p in panels]
            # a `panels` list is cover-cropped per cell (as in the ffmpeg renderer); a src2 pair keeps its shape
            fr.setdefault("panel_fit", "cover" if fr.get("panels") else "contain")
            self.solid(comp, brandkit.color_value(self.brand, fr.get("bg"), self.brand["c"]["dark"])
                       if fr.get("bg") else self.brand["c"]["dark"], f"{tag} bg", t, dur)
            rects = panel_rects(W, H, len(panels), fr.get("layout", "auto"), int(fr.get("gap", 8)),
                                int(fr.get("reserve_top", 0)), int(fr.get("reserve_bottom", 0)))
            for i, (p, r) in enumerate(zip(panels, rects)):
                pit = self.item(p["src"])
                sc, ps = contain(pit, r) if fr.get("panel_fit", "contain") == "contain" else \
                    cover(pit, W, H, p.get("x", 0.5), 0.5, rect=r)
                self.place(comp, pit, t, float(p.get("in", sin)), dur, speed, f"{tag} panel {i + 1}", audio and i == 0,
                           scale=sc, pos=ps)
                if fr.get("panel_fit", "contain") != "contain":
                    self.mask_to(comp, pit, sc, ps, r)
        elif mode == "wipe":
            it2 = self.item(fr["src2"])
            sin2 = float(fr.get("in2", sin))
            x, y = fr.get("x", 0.5), fr.get("y", 0.5)
            sc2, p2 = cover(it2, W, H, x, y)
            self.place(comp, it2, t, sin2, dur, speed, f"{tag} {Path(fr['src2']).name} (after)", audio, scale=sc2, pos=p2)
            sc, ps = cover(it, W, H, x, y)
            self.place(comp, it, t, sin, dur, speed, f"{base} (before)", False, scale=sc, pos=ps)
            at, wd = t + float(fr.get("at", dur / 2)), float(fr.get("wipe_dur", 0.8))
            direction = SLIDE_LIKE.get(fr.get("transition", "wiperight"), fr.get("transition", "wiperight"))
            self.step("addEffect", compName=comp, layerIndex=1, matchName="ADBE Linear Wipe",
                      settings={"Wipe Angle": WIPE_ANGLE_OUT.get(direction, 90), "Feather": 0})
            self.prop(comp, "Effects>ADBE Linear Wipe>ADBE Linear Wipe-0001",
                      keyframes=[{"time": at, "value": 0}, {"time": at + wd, "value": 100}], ease="easeInOut")
        else:
            die(f"framing mode '{mode}' isn't supported in After Effects builds yet")
        if b.get("dim"):
            self.solid(comp, self.brand["c"]["dark"], f"{tag} dim", t, dur, 100 * float(b["dim"]))
        return self.nlayers[comp] - before

    def group(self, comp, count, name, t, dur):
        """Nest a beat's layers so it fades and cuts as one layer."""
        if count <= 1:
            return
        self.step("precomposeLayers", compName=comp, layerIndices=list(range(1, count + 1)), newCompName=name)
        self.step("moveItemsToFolder", itemNames=[name], folderName=PARTS_FOLDER)
        self.step("setLayerTiming", compName=comp, layerIndex=1, inPoint=t, outPoint=t + dur)
        self.nlayers[comp] -= count - 1

    def transition_in(self, comp, tr, t):
        typ, d = tr.get("type", "fade"), float(tr.get("dur", 0.3))
        typ = SLIDE_LIKE.get(typ, typ)
        if typ in WIPE_ANGLE_IN:
            self.step("addEffect", compName=comp, layerIndex=1, matchName="ADBE Linear Wipe",
                      settings={"Wipe Angle": WIPE_ANGLE_IN[typ], "Feather": 0, "Transition Completion": 100})
            self.prop(comp, "Effects>ADBE Linear Wipe>ADBE Linear Wipe-0001",
                      keyframes=[{"time": t, "value": 100}, {"time": t + d, "value": 0}], ease="easeInOut")
        elif typ in ("fadeblack", "fadewhite"):
            col = "#000000" if typ == "fadeblack" else "#FFFFFF"
            self.solid(self.cur_comp, col, f"{typ} {t:.2f}", t - d / 2, d)
            self.prop(comp, "Transform>Opacity", keyframes=[{"time": t - d / 2, "value": 0}, {"time": t, "value": 100},
                                                            {"time": t + d / 2, "value": 0}], ease="easeInOut")
        else:
            if typ not in ("fade", "dissolve"):
                self.notes.append(f"transition '{typ}' at {t:.2f}s is built as a cross-dissolve")
            self.prop(comp, "Transform>Opacity", keyframes=[{"time": t, "value": 0}, {"time": t + d, "value": 100}],
                      ease="linear")

    # -- text
    def runs(self, styles, sname, text, first=True):
        inf = styles.info[sname]
        case = inf["case"]
        txt = str(text)
        txt = txt.upper() if case == "upper" else txt.lower() if case == "lower" else txt
        face = inf["face"]
        efac = inf["emph_face"] or face
        same = styles.emph_same_color
        out = []
        for i, part in enumerate(re.split(r"\*(.+?)\*", txt)):
            if not part:
                continue
            emph = i % 2 == 1
            f = efac if emph else face
            r = {"text": part, "size": round(inf["size"], 1), "tracking": round(inf["tracking_em"] * 1000),
                 "color": (inf["color"] if (same or not emph) else inf["accent"])}
            if f and f.get("postscript"):
                r["font"] = f["postscript"]
                self.fonts.add(f["postscript"])
            else:
                r["fauxItalic"] = emph
            out.append(r)
        return out

    def place_point(self, styles, sname):
        inf = styles.info[sname]
        ml, mr, _, _ = inf["margins"]
        a, mv = inf["align"], inf["marginV"]
        col = (a - 1) % 3
        row = 0 if a >= 7 else 1 if a >= 4 else 2
        x = [ml, ml + (self.W - ml - mr) / 2, self.W - mr][col]
        y = [mv, self.H / 2, self.H - mv][row]
        anchor = ["top", "center", "bottom"][row] + "-" + ["left", "center", "right"][col]
        anchor = "center" if anchor == "center-center" else anchor
        return [round(x, 1), round(y, 1)], anchor, ["left", "center", "right"][col]

    def text(self, comp, cue, t0, t1, styles, fade=True):
        self.text_n += 1
        if cue.get("lines"):
            parts = cue["lines"]
            names = [styles.style_of(p) for p in parts]
            lead = max(names, key=lambda n: styles.info[n]["size"])
            runs = []
            for i, (p, n) in enumerate(zip(parts, names)):
                rr = self.runs(styles, n, p["text"])
                if i < len(parts) - 1 and rr:
                    rr[-1]["text"] += "\n"
                    # a step down in size (headline -> support) gets breathing room: an empty, small paragraph
                    nxt = styles.info[names[i + 1]]["size"]
                    if nxt < styles.info[n]["size"] * 0.8:
                        rr.append({"text": "\n", "size": round(nxt * float(cue.get("gap", 0.5)), 1)})
                runs += rr
            words = " ".join(p["text"] for p in parts)
        else:
            lead = styles.style_of(cue)
            runs = self.runs(styles, lead, cue["text"])
            words = cue["text"]
        pos, anchor, just = self.place_point(styles, lead)
        if cue.get("pos"):
            pos = cue["pos"]
            an = int(cue.get("an", 5))
            col, row = (an - 1) % 3, 0 if an >= 7 else 1 if an >= 4 else 2
            anchor = ["top", "center", "bottom"][row] + "-" + ["left", "center", "right"][col]
            anchor = "center" if anchor == "center-center" else anchor
            just = ["left", "center", "right"][col]
        name = f"T{self.text_n:02d} " + re.sub(r"\s+", " ", re.sub(r"[*\n]", " ", words))[:28].strip()
        self.step("createStyledText", compName=comp, runs=runs, position=pos, anchor=anchor, justification=just,
                  startTime=t0, duration=max(t1 - t0, 1 / self.fps), layerName=name)
        self.add_layer(comp)
        inf = styles.info[lead]
        if inf["outline"] and not self.on_scrim:
            self.step("addEffect", compName=comp, layerIndex=1, matchName="ADBE Drop Shadow",
                      settings={"Distance": 3, "Softness": 14})
        if fade and cue.get("fade", True) and t1 - t0 > 0.8:
            f = 0.2
            self.prop(comp, "Transform>Opacity", keyframes=[
                {"time": t0, "value": 0}, {"time": t0 + f, "value": 100},
                {"time": t1 - f, "value": 100}, {"time": t1, "value": 0}], ease="easeInOut")
        if inf["panel"]:
            px, py = round(0.45 * inf["size"]), round(0.28 * inf["size"])
            self.step("createShapeLayer", compName=comp, shapeType="rectangle", size=[10, 10],
                      fillColor=hex01(inf["panel"]), name=f"{name} panel", startTime=t0, duration=max(t1 - t0, 1 / self.fps))
            self.add_layer(comp)
            ref = f'thisComp.layer("{name}")'
            self.prop(comp, "ADBE Root Vectors Group>ADBE Vector Group>ADBE Vectors Group>ADBE Vector Shape - Rect>ADBE Vector Rect Size",
                      expression=f"var r = {ref}.sourceRectAtTime(time, false); [r.width + {2 * px}, r.height + {2 * py}];")
            self.prop(comp, "Transform>Position",
                      expression=f"var t = {ref}; var r = t.sourceRectAtTime(time, false); t.toComp([r.left + r.width / 2, r.top + r.height / 2]);")
            self.prop(comp, "Transform>Opacity",
                      expression=f"{ref}.transform.opacity * {round(inf['panel_opacity'], 3)};")
            self.step("reorderLayer", compName=comp, layerIndex=1, below=name)

    def mask_to(self, comp, it, scale, pos, rect):
        """Mask layer 1 to a comp-space rectangle (mask points are in the layer's own pixels)."""
        s = scale[0] / 100
        ax, ay = it["width"] / 2, it["height"] / 2
        left = (rect[0] - pos[0]) / s + ax
        top = (rect[1] - pos[1]) / s + ay
        self.step("setLayerMask", compName=comp, layerIndex=1, maskMode="add",
                  maskRect={"left": round(left, 2), "top": round(top, 2),
                            "width": round(rect[2] / s, 2), "height": round(rect[3] / s, 2)})

    def logo(self, comp, path, surface, width_frac, pos_mode, t, dur):
        it = self.items.get(norm_key(path))
        if not it:
            return
        w = self.W * width_frac
        s = w / it["width"] * 100
        h = it["height"] * s / 100
        m = float(self.brand["spacing"].get("margin", 72)) * min(self.W, self.H) / 1080
        x = {"center": self.W / 2, "tl": m + w / 2, "tr": self.W - m - w / 2, "bl": m + w / 2, "br": self.W - m - w / 2}[pos_mode]
        y = {"center": self.H * 0.36, "tl": m + h / 2, "tr": m + h / 2, "bl": self.H - m - h / 2, "br": self.H - m - h / 2}[pos_mode]
        self.place(comp, it, t, 0, dur, name="Logo", scale=[round(s, 3)] * 2, pos=[round(x, 1), round(y, 1)])

    # -- deliverables
    def timeline(self, beats):
        """Frame-snapped (start, duration) per beat; each beat ends exactly where the next starts (minus its transition)."""
        spans, end = [], 0.0
        for i, b in enumerate(beats):
            tr = b.get("transition") if i else None
            t0 = snap(max(end - (float(tr.get("dur", 0.3)) if tr else 0), 0), self.fps)
            end = snap(t0 + float(b["dur"]), self.fps)
            spans.append((t0, round(end - t0, 6)))
        return spans, end

    def edit(self, comp, beats, spans, label, tag="B"):
        for i, (b, (t0, dur)) in enumerate(zip(beats, spans)):
            self.beat_audio = b
            n = self.picture(comp, b, t0, dur, f"{tag}{i + 1:02d}")
            self.beat_audio = None
            self.group(comp, n, f"{label} · {'beat' if tag == 'B' else 'shot'} {i + 1:02d}", t0, dur)
            if i and b.get("transition"):
                self.transition_in(comp, b["transition"], t0)

    def scrim(self, comp, sc, t, dur):
        """Darken the top and/or bottom of the frame behind text: a feathered black solid."""
        sc = {"side": sc} if isinstance(sc, str) else dict(sc)
        sides = ["top", "bottom"] if sc.get("side", "bottom") == "both" else [sc.get("side", "bottom")]
        for side in sides:
            # with side "both", the top band can be lighter and shorter (top_height / top_strength)
            pre = "top_" if side == "top" and sc.get("side") == "both" else ""
            h = self.H * float(sc.get(pre + "height", sc.get("height", 0.45)))
            feather = round(h * 0.8)
            top = -feather if side == "top" else self.H - h
            self.solid(comp, self.brand["c"]["dark"], f"scrim {side}", t, dur,
                       100 * float(sc.get(pre + "strength", sc.get("strength", 0.7))))
            self.step("setLayerMask", compName=comp, layerIndex=1, maskMode="add", maskFeather=[0, feather],
                      maskRect={"left": -50, "top": round(top), "width": self.W + 100, "height": round(h + feather)})

    def video(self, label):
        spec, fps = self.spec, self.fps
        beats = spec.get("beats") or die("plan has no beats")
        spans, total = self.timeline(beats)
        v = self.brand["video"]
        ec = spec.get("end_card", (v.get("end_card") or {}).get("enabled", False))
        ec = ({**(v.get("end_card") or {}), **ec} if isinstance(ec, dict) else (v.get("end_card") or {})) if ec else None
        ec_dur = float(ec.get("duration", 2.0)) if ec else 0
        clean, main = f"{label} (clean)", label
        self.comp(main, total + ec_dur, COMPS_FOLDER)
        self.cur_comp = main
        self.edit(main, beats, spans, label)
        if ec:
            surf = ec.get("surface", "dark")
            hexc = self.brand["c"]["dark"] if surf == "dark" else self.brand["c"]["light"]
            before = self.nlayers[main]
            self.solid(main, hexc, "End card", total, ec_dur)
            st = brandkit.TextStyles(self.brand, self.W, self.H, None, "slide", "dark" if surf == "dark" else "light")
            if self.logo_paths.get("end"):
                self.logo(main, self.logo_paths["end"], surf, 0.32, "center", total, ec_dur)
            cta = ec.get("text") or self.brand.get("cta") or ""
            lines = [{"style": "body", "text": cta}] if cta else []
            if self.brand.get("handle"):
                lines.append({"style": "small", "text": self.brand["handle"]})
            if lines:
                self.text(main, {"lines": lines}, total, total + ec_dur, st, fade=False)
            self.group(main, self.nlayers[main] - before, f"{label} · end card", total, ec_dur)
            self.transition_in(main, {"type": "fade", "dur": 0.3}, total)
        wm = spec.get("watermark", (v.get("watermark") or {}).get("enabled", False))
        if wm and self.logo_paths.get("wm"):
            w = {**(v.get("watermark") or {}), **(wm if isinstance(wm, dict) else {})}
            self.logo(main, self.logo_paths["wm"], w.get("surface", "footage"), float(w.get("width", 0.14)),
                      {"top-left": "tl", "top-right": "tr", "bottom-left": "bl"}.get(w.get("position"), "br"), 0, total)
            self.prop(main, "Transform>Opacity", value=round(100 * float(w.get("opacity", 0.85)), 1))
        aud = spec.get("audio") or {}
        if aud.get("music"):
            it = self.item(aud["music"])
            self.place(main, it, 0, float(aud.get("music_in", 0)), total + ec_dur, name="Music", audio=True)
            g = float(aud.get("music_gain_db", 0))
            fo = float(aud.get("fade_out", 1.5))
            end = total + ec_dur
            self.prop(main, "ADBE Audio Group>ADBE Audio Levels", keyframes=[
                {"time": end - fo, "value": [g, g]}, {"time": end, "value": [-48, -48]}], ease="linear")
            self.notes.append("music level is set in AE; loudness isn't normalised (−14 LUFS was the ffmpeg default)")
        has_text = bool(spec.get("text") or spec.get("scrims"))
        if has_text:
            # everything so far is the clean edit; text goes on top of it
            self.step("precomposeLayers", compName=main, layerIndices=list(range(1, self.nlayers[main] + 1)),
                      newCompName=clean)
            self.step("moveItemsToFolder", itemNames=[clean], folderName=COMPS_FOLDER)
            self.nlayers[main] = 1
        styles = brandkit.TextStyles(self.brand, self.W, self.H, self.preset.get("safe"), "overlay", "footage")
        for sc in spec.get("scrims", []):
            self.scrim(main, sc, snap(sc.get("start", 0), fps), snap(sc.get("end", total), fps) - snap(sc.get("start", 0), fps))
        for cue in spec.get("text", []):
            self.text(main, cue, snap(cue["start"], fps), snap(cue["end"], fps), styles)
        out = spec.get("output") or f"_social/{spec['platform']}/{spec['platform']}"
        self.queue(main, out + ".mp4", H264)
        if has_text:
            self.queue(clean, out + "_clean.mp4", H264)
        if spec.get("cover_at") is not None:
            self.notes.append(f"cover frame: {spec['cover_at']}s in '{main}' (Composition > Save Frame As)")
        return [main, clean] if has_text else [main]

    def carousel(self, label):
        spec, fps, W, H = self.spec, self.fps, self.W, self.H
        slides = spec.get("slides") or die("carousel has no slides")
        n = len(slides)
        fmt = spec.get("counter_format", "{i:02d} / {n:02d}")
        made = []
        one = 1 / fps
        for i, s in enumerate(slides, 1):
            typ = s.get("type", "still")
            name = f"{label} {i:02d} {s.get('name', typ)}"
            is_video = typ == "video" or (typ == "compare" and s.get("dur") is not None)
            if is_video and s.get("beats"):
                spans, dur = self.timeline(s["beats"])
            else:
                dur = snap(s.get("dur", 5), fps) if is_video else one
            self.comp(name, dur, COMPS_FOLDER)
            self.cur_comp = name
            surface = "footage"
            if is_video and s.get("beats"):
                self.edit(name, s["beats"], spans, name, tag="S")
                if s.get("dim"):
                    self.solid(name, self.brand["c"]["dark"], "dim", 0, dur, 100 * float(s["dim"]))
            elif typ in ("still", "video", "file"):
                b = dict(s)
                if typ != "video":
                    b["in"] = s.get("at", 0)
                    b.pop("speed", None)
                if typ == "file":
                    b.setdefault("framing", {"mode": (s.get("framing") or {}).get("mode", "crop")})
                self.picture(name, b, 0, dur, f"S{i:02d}")
            elif typ == "compare":
                bg = brandkit.color_value(self.brand, s.get("bg"), self.brand["c"]["dark"]) if s.get("bg") else self.brand["c"]["dark"]
                self.solid(name, bg, "bg", 0, dur)
                f = min(W, H) / 1080
                rt = int(s.get("reserve_top", 140 * f if spec.get("header") and s.get("header", True) else 0))
                rb = int(s.get("reserve_bottom", 220 * f if s.get("text") else 0))
                rects = panel_rects(W, H, 2, "rows" if H >= W else "cols", int(s.get("gap", 8)), rt, rb)
                st = brandkit.TextStyles(self.brand, W, H, None, "slide", "footage")
                a1 = s.get("in", s.get("at", 0))
                for k, (src, at, x) in enumerate(((s["src"], a1, s.get("x", 0.5)),
                                                  (s["src2"], s.get("in2", s.get("at2", a1)), s.get("x2", 0.5)))):
                    it = self.item(src)
                    sc, ps = cover(it, W, H, x, 0.5, rect=rects[k])
                    self.place(name, it, 0, float(at), dur, name=f"panel {k + 1}", scale=sc, pos=ps)
                    self.mask_to(name, it, sc, ps, rects[k])
                    if s.get("labels"):
                        r = rects[k]
                        self.text(name, {"style": "label", "text": s["labels"][k], "pos": [r[0] + r[2] / 2, r[1] + r[3] - 28 * f], "an": 2},
                                  0, dur, st, fade=False)
            elif typ in ("text", "cta"):
                bg = s.get("bg") or {"surface": "background"}
                if isinstance(bg, dict) and bg.get("src"):
                    self.picture(name, {"src": bg["src"], "in": bg.get("at", 0), "framing": bg.get("framing"),
                                        "dim": bg.get("dim", 0.5)}, 0, dur, f"S{i:02d}")
                else:
                    hexc = brandkit.color_value(self.brand, bg.get("color"), None) if isinstance(bg, dict) and bg.get("color") else \
                        self.brand["c"].get({"light": "light", "dark": "dark"}.get(bg.get("surface"), "background")) \
                        or self.brand["c"]["dark"]
                    self.solid(name, hexc, "bg", 0, dur)
                    surface = "light" if brandkit._lum(hexc) > 0.5 else "dark"
                if typ == "cta":
                    if s.get("logo", True) and self.logo_paths.get("cta"):
                        self.logo(name, self.logo_paths["cta"], surface, 0.36, "center", 0, dur)
                    if not s.get("text"):
                        lines = [{"style": "body", "text": self.brand.get("cta") or "Follow for more"}]
                        if self.brand.get("handle"):
                            lines.append({"style": "small", "text": self.brand["handle"]})
                        s = {**s, "text": [{"lines": lines}]}
            else:
                die(f"slide type '{typ}' isn't supported in After Effects builds")
            self.on_scrim = bool(s.get("scrim")) and s.get("shadow") is not True
            if s.get("scrim"):
                self.scrim(name, s["scrim"], 0, dur)
            for k, ov in enumerate(s.get("overlays") or []):
                oit = self.item(ov)
                sc, ps = contain(oit, (0, 0, W, H))
                self.place(name, oit, 0, 0, dur, name=f"overlay {k + 1} {Path(ov).name}", scale=sc, pos=ps)
            st = brandkit.TextStyles(self.brand, W, H, self.preset.get("safe"), "slide", surface)
            for cue in s.get("text") or []:
                self.text(name, cue, float(cue.get("start", 0)), float(cue.get("end", dur)) if is_video else dur, st,
                          fade=is_video)
            if spec.get("header") and s.get("header", True) and typ != "cta":
                hs = brandkit.TextStyles(self.brand, W, H, None, "slide", surface)
                if self.brand.get("handle") and not s.get("counter"):
                    self.text(name, {"style": "meta", "text": self.brand["handle"]}, 0, dur, hs, fade=False)
                self.text(name, {"style": "counter", "text": fmt.format(i=i, n=n)}, 0, dur, hs, fade=False)
            out_dir = spec.get("out_dir") or f"_social/{spec['platform']}"
            base = f"{out_dir}/{i:02d}_{s.get('name', typ)}"
            if is_video:
                self.queue(name, base + ".mp4", H264)
            else:
                self.queue(name, base + "_[#].png", self.opts.still_template)
            made.append(name)
        if spec.get("pdf"):
            self.notes.append("the PDF isn't made in AE: after rendering, run carousel.py's PDF step or combine the PNGs")
        return made

    def queue(self, comp, rel_out, template):
        if self.opts.no_queue:
            return
        a = {"compName": comp, "outputPath": device_join(self.out_root, rel_out), "replace": True}
        if template:
            a["outputModuleTemplate"] = template
        self.step("addToRenderQueue", **a)



# ------------------------------------------------------------------ dry run

def simulate(steps, fps):
    """Replay the steps against a model of the comps' layer stacks. Returns (outline markdown, errors)."""
    comps, order, errors, queue = {}, [], [], []
    items = set()

    def lay(comp, a, i):
        L = comps.get(comp)
        if L is None:
            errors.append(f"step {i}: no comp '{comp}'")
            return None
        if "layerIndex" in a:
            k = a["layerIndex"]
            if not 1 <= k <= len(L):
                errors.append(f"step {i}: layer {k} out of range in '{comp}' ({len(L)} layers)")
                return None
            return L[k - 1]
        hit = [x for x in L if x["name"] == a.get("layerName")]
        if not hit:
            errors.append(f"step {i}: no layer '{a.get('layerName')}' in '{comp}'")
        return hit[0] if hit else None

    def add(comp, layer, i):
        if comp not in comps:
            errors.append(f"step {i}: no comp '{comp}'")
            return
        comps[comp].insert(0, layer)

    for i, st in enumerate(steps, 1):
        c, a = st["command"], st["args"]
        comp = a.get("compName")
        if c == "createComp":
            comps[a["name"]] = []
            order.append(a["name"])
            items.add(a["name"])
        elif c == "placeClip":
            t, d = a["startTime"], a.get("duration", 0)
            add(comp, {"name": a.get("layerName", f"item {a.get('itemId')}"), "in": t, "out": t + d, "fx": [],
                       "keys": [], "speed": a.get("speed", 1), "src_in": a.get("sourceIn", 0)}, i)
        elif c in ("createSolidLayer", "createShapeLayer"):
            t = a.get("startTime", 0)
            add(comp, {"name": a.get("name"), "in": t, "out": t + a.get("duration", 5), "fx": [], "keys": []}, i)
        elif c == "createStyledText":
            t = a.get("startTime", 0)
            add(comp, {"name": a.get("layerName"), "in": t, "out": t + a.get("duration", 0), "fx": [], "keys": [],
                       "text": "".join(r["text"] for r in a["runs"]).replace("\n", " / ")}, i)
        elif c == "precomposeLayers":
            L = comps.get(comp, [])
            idx = sorted(a["layerIndices"])
            if idx[-1] > len(L):
                errors.append(f"step {i}: precompose {idx} but '{comp}' has {len(L)} layers")
                continue
            moved = [L[k - 1] for k in idx]
            for k in reversed(idx):
                del L[k - 1]
            comps[a["newCompName"]] = moved
            items.add(a["newCompName"])
            order.append(a["newCompName"])
            L.insert(idx[0] - 1, {"name": a["newCompName"], "in": 0, "out": None, "fx": [], "keys": [], "nested": True})
        elif c == "setLayerTiming":
            x = lay(comp, a, i)
            if x:
                x["in"], x["out"] = a.get("inPoint", x["in"]), a.get("outPoint", x["out"])
        elif c in ("setPropertyValue", "addEffect", "setLayerMask"):
            x = lay(comp, a, i)
            if x is not None:
                if c == "addEffect":
                    x["fx"].append(a.get("matchName") or a.get("effectName"))
                elif c == "setLayerMask":
                    x["fx"].append("mask")
                else:
                    tag = a["propertyPath"].split(">")[-1].replace("ADBE ", "")
                    x["keys"].append(tag + ("(expr)" if "expression" in a else f"×{len(a['keyframes'])}" if a.get("keyframes") else ""))
        elif c == "reorderLayer":
            L = comps.get(comp, [])
            x = lay(comp, a, i)
            ref = [y for y in L if y["name"] == a.get("below")]
            if x and ref:
                L.remove(x)
                L.insert(L.index(ref[0]) + 1, x)
            elif x:
                errors.append(f"step {i}: reorder below unknown layer '{a.get('below')}'")
        elif c == "moveItemsToFolder":
            for n in a.get("itemNames", []):
                if n not in items:
                    errors.append(f"step {i}: no project item '{n}' to move")
        elif c == "addToRenderQueue":
            if comp not in comps:
                errors.append(f"step {i}: queue unknown comp '{comp}'")
            queue.append(f"{comp} → {a.get('outputPath')}" + (f"  [{a['outputModuleTemplate']}]" if a.get("outputModuleTemplate") else ""))

    out = []
    for name in order:
        out.append(f"### {name}")
        for k, x in enumerate(comps[name], 1):
            span = f"{x['in']:.2f}–{x['out']:.2f}s" if x.get("out") is not None else "full"
            extra = []
            if x.get("text"):
                extra.append(f'"{x["text"]}"')
            if x.get("speed", 1) != 1:
                extra.append(f"speed {x['speed']}")
            if "src_in" in x:
                extra.append(f"src@{x['src_in']:.2f}")
            if x["fx"]:
                extra.append("fx " + ", ".join(x["fx"]))
            if x["keys"]:
                extra.append("anim " + ", ".join(x["keys"]))
            out.append(f"{k:>3}. {x['name']}  {span}  " + "  ".join(extra))
        out.append("")
    if queue:
        out.append("### Render Queue (not rendered)")
        out += [f"- {q}" for q in queue]
    return "\n".join(out), errors

# ------------------------------------------------------------------ CLI

def parse_items(path):
    data = load_json(path)
    found = {}

    def walk(o):
        if isinstance(o, dict):
            if "id" in o and "file" in o:
                found[norm_key(o["file"])] = o
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and o.strip().startswith("{"):
            try:
                walk(json.loads(o))
            except ValueError:
                pass
    walk(data)
    if not found:
        die(f"no imported items with ids and file paths in {path}")
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", help="plan.json or carousel.json")
    ap.add_argument("stage", choices=["imports", "steps"])
    ap.add_argument("--device-root", required=True,
                    help="the spec's root folder as After Effects sees it, e.g. E:\\Work\\Project")
    ap.add_argument("--brand-device-dir", help="the brand kit folder as After Effects sees it (for logos)")
    ap.add_argument("--items", help="saved answer of import-files (steps stage)")
    ap.add_argument("--name", help="comp name prefix (default from the platform, e.g. 'IG Reel')")
    ap.add_argument("--still-template", default="PNG Sequence",
                    help="output-module template for still slides (default 'PNG Sequence')")
    ap.add_argument("--no-queue", action="store_true", help="don't add anything to the Render Queue")
    ap.add_argument("--save", help="save the project to this .aep path (on the AE computer) after the build")
    ap.add_argument("--analysis", help="analyze.py results for the cut check (default: _social/analysis)")
    ap.add_argument("--shot-log", help="shot log for the cut check (default: _social/shot_log.json)")
    ap.add_argument("--force", action="store_true", help="build even if the cut check fails")
    ap.add_argument("--folder", help="put this deliverable's comps in this project folder instead of "
                                     "'Social · Deliverables' (nested parts go in '<folder> · Parts'), e.g. for a v2 of the edits")
    a = ap.parse_args()
    global COMPS_FOLDER, PARTS_FOLDER
    if a.folder:
        COMPS_FOLDER, PARTS_FOLDER = a.folder, f"{a.folder} · Parts"

    spec_path = Path(a.spec).resolve()
    spec, kind, preset, W, H, fps, brand = load_spec(spec_path)
    spec_root = spec.get("root", ".")
    # paths in the spec are relative to root; root is relative to the spec file's folder. Map that onto the device.
    rel_root = Path(spec_root)
    out_dir = spec_path.parent / "ae"
    out_dir.mkdir(parents=True, exist_ok=True)
    # where the spec file sits, relative to its root: the device root plus that
    device_root = a.device_root.rstrip("\\/")
    label = a.name or label_for(spec, kind)

    logos = {}
    for key, surface in logo_needs(spec, kind, brand):
        p = brand_logo(brand, surface)
        if p and a.brand_device_dir:
            logos[key] = device_join(a.brand_device_dir, Path(p).relative_to(brand["dir"]).as_posix())
        elif p:
            warn("the brand has a logo but --brand-device-dir wasn't given, so it's left out")

    if a.stage == "imports":
        paths = [device_join(device_root, r) for r in media_refs(spec, kind)] + list(dict.fromkeys(logos.values()))
        bad = [p for p in paths if re.search(r"%0?\d*d", p)]
        if bad:
            warn("image-sequence sources need their first frame's path and \"sequence\": true: " + ", ".join(bad))
        data = {"paths": paths, "folderName": FOOTAGE_FOLDER}
        (out_dir / "import.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(json.dumps(data, indent=2))
        print(f"\nwrote {out_dir / 'import.json'}: call import-files with it and save the answer to {out_dir / 'items.json'}",
              file=sys.stderr)
        return

    if not a.items:
        die("steps needs --items (the saved answer of import-files)")
    import cutcheck
    ck = cutcheck.check(str(spec_path), a.analysis, a.shot_log, quiet=True)
    print(f"cut check: {ck.fails} fail, {ck.warns} warn (see {spec_path.parent / 'cutcheck.md'})", file=sys.stderr)
    if ck.fails and not a.force:
        for r in ck.rows:
            if r["level"] == "FAIL":
                print(f"FAIL  {r['where']}: {r['msg']}", file=sys.stderr)
        die("the cut check failed: fix the plan (or pass --force after deciding the cut is intended)")
    items = parse_items(a.items)
    b = Builder(spec, kind, W, H, fps, brand, items, device_root, ".", device_root, a)
    b.preset = preset
    b.logo_paths = logos
    # media refs are relative to the spec root, which --device-root already is
    made = b.video(label) if kind == "video" else b.carousel(label)
    if a.save:
        b.step("saveProject", path=a.save)
    # drop placeholder Nones from conditional expressions
    steps = [s for s in b.steps if s]
    for old in out_dir.glob("steps_*.json"):
        old.unlink()
    files = []
    for k in range(0, len(steps), BATCH_SIZE):
        f = out_dir / f"steps_{k // BATCH_SIZE + 1:02d}.json"
        f.write_text(json.dumps(steps[k:k + BATCH_SIZE], indent=1), encoding="utf-8")
        files.append(f)
    outline, errors = simulate(steps, fps)
    (out_dir / "outline.md").write_text(f"# After Effects build: {label}\n\n" + outline + "\n", encoding="utf-8")
    if errors:
        for e in errors:
            warn(e)
        die(f"{len(errors)} problem(s) in the generated steps; nothing to send to After Effects yet")
    summary = {"comps": made, "steps": len(steps), "batches": [str(f) for f in files], "outline": str(out_dir / "outline.md"),
               "fonts": sorted(b.fonts), "notes": b.notes, "size": [W, H], "fps": fps}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

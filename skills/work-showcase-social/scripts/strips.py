#!/usr/bin/env python3
"""Timestamped frame strips to look at, built from analyze.py's results. Coarse first, then dense where it matters.

  coarse   one row per shot: its first and last usable frames, its motion events and even fill between them
           python3 strips.py <analysis.json> coarse [--per-shot 7]
  dense    every frame (or every --step frames) in a window around given times, to pick an exact in/out
           point or confirm morphing
           python3 strips.py <analysis.json> dense --at 13.9 [--at 6.0 …] [--window 0.5] [--step 1]
  auto     dense strips around every detected shot change (is it a real cut, and where exactly?) and every
           warp hint (is it morphing?)
           python3 strips.py <analysis.json> auto

Every tile is labelled with its source time and frame number, so the shot log and plans can cite exact
points. Frames come from one decoding pass per sheet (exact frames, not keyframes).
Output: <analysis dir>/../strips/<name>/*.jpg (or --out).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die  # noqa: E402

TILE_W = 300


def font(size):
    from PIL import ImageFont
    for f in ("DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "arial.ttf",
              "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def grab(path, frames, fps, tile_w):
    """Exact frames by index, in one pass. Returns {index: PIL image}."""
    from PIL import Image
    import io
    frames = sorted(set(int(f) for f in frames if f >= 0))
    if not frames:
        return {}
    lo, hi = frames[0], frames[-1]
    t0 = max(0.0, lo / fps - 1.0)
    first = int(round(t0 * fps))
    expr = "+".join(f"eq(n\\,{f - first})" for f in frames)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t0:.4f}", "-i", str(path), "-an", "-vf",
           f"select='{expr}',scale={tile_w}:-2:flags=bicubic", "-fps_mode", "passthrough",
           "-f", "image2pipe", "-vcodec", "png", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    imgs, i = [], 0
    sig = b"\x89PNG\r\n\x1a\n"
    while True:
        j = raw.find(sig, i + 1)
        chunk = raw[i:j if j > 0 else len(raw)]
        if chunk.startswith(sig):
            imgs.append(Image.open(io.BytesIO(chunk)).convert("RGB"))
        if j < 0:
            break
        i = j
    return dict(zip(frames, imgs))


def tile(img, label, mark=None):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    f = font(15)
    w, h = img.size
    d.rectangle([0, h - 22, w, h], fill=(0, 0, 0))
    d.text((5, h - 20), label, fill=(255, 255, 255), font=f)
    if mark:
        col = {"cut": (255, 70, 70), "event": (255, 210, 60), "center": (80, 200, 255), "warp": (255, 60, 180)}[mark]
        d.rectangle([0, 0, w - 1, h - 1], outline=col, width=4)
    return img


def sheet(rows, title, out, tile_w):
    """rows: [(row_label, [(img, label, mark)])]"""
    from PIL import Image, ImageDraw
    if not rows:
        return None
    th = max((r[1][0][0].size[1] for r in rows if r[1]), default=170)
    ncol = max(len(r[1]) for r in rows)
    lab_h, pad = 26, 6
    W = ncol * (tile_w + pad) + pad
    H = 34 + len(rows) * (th + lab_h + pad)
    im = Image.new("RGB", (W, H), (22, 22, 26))
    d = ImageDraw.Draw(im)
    d.text((pad, 8), title, fill=(235, 235, 235), font=font(17))
    y = 34
    for rl, tiles in rows:
        d.text((pad, y + 3), rl, fill=(200, 200, 210), font=font(15))
        y += lab_h
        for k, (img, lab, mark) in enumerate(tiles):
            im.paste(tile(img, lab, mark), (pad + k * (tile_w + pad), y))
        y += th + pad
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=86)
    return out


def coarse(res, per_shot, out_dir, tile_w):
    fps = res["fps"]
    f1 = 1.0 / fps
    plans = []
    for sh in res["shots"]:
        a, b = sh["start"] + 2 * f1, sh["end"] - 2 * f1
        ev = sh["events"]
        marks = {}
        for k in ("starts", "peaks", "settles"):
            for t in ev[k]:
                if a < t < b:
                    marks[round(t * fps)] = (k[:-1] if k != "peaks" else "peak")
        must = sorted({round(a * fps), round(b * fps)} | set(marks))
        n = max(per_shot, len(must))
        fill = [round((a + (b - a) * i / (n - 1)) * fps) for i in range(n)] if n > 1 else []
        chosen = sorted(set(must))
        for f in fill:
            if len(chosen) >= n:
                break
            if all(abs(f - c) > 2 for c in chosen):
                chosen.append(f)
        chosen = sorted(chosen)[:max(n, len(must))]
        plans.append((sh, chosen, marks))
    files = []
    for k in range(0, len(plans), 6):
        part = plans[k:k + 6]
        imgs = grab(res["file"], [f for _, ch, _ in part for f in ch], fps, tile_w)
        rows = []
        for sh, ch, marks in part:
            e = sh["events"]
            lab = (f"S{sh['n']:02d}  {sh['start']:.2f}–{sh['end']:.2f} s ({sh['dur']:.2f})  {e['class']}, camera {sh['camera']}"
                   f"  enter {sh['enter_motion']} / exit {sh['exit_motion']}")
            tiles = []
            for f in ch:
                if f in imgs:
                    m = marks.get(f)
                    tiles.append((imgs[f].copy(), f"{f / fps:6.2f}s  f{f}" + (f"  {m}" if m else ""), "event" if m else None))
            rows.append((lab, tiles))
        p = out_dir / f"coarse_{k // 6 + 1:02d}.jpg"
        sheet(rows, f"{res['name']}: shots {part[0][0]['n']}–{part[-1][0]['n']} (coarse)", p, tile_w)
        files.append(str(p))
    return files


def dense(res, times, window, step, out_dir, tile_w, kinds=None):
    fps = res["fps"]
    cuts = {round(s["start"] * fps) for s in res["shots"][1:]}
    files = []
    for i, t in enumerate(times):
        c = round(t * fps)
        w = round(window * fps)
        fr = list(range(max(0, c - w), c + w + 1, max(1, step)))
        if c not in fr:
            fr.append(c)
            fr.sort()
        imgs = grab(res["file"], fr, fps, tile_w)
        tiles = []
        for f in fr:
            if f in imgs:
                mark = "center" if f == c else ("cut" if f in cuts else None)
                if kinds and kinds[i] == "warp" and f == c:
                    mark = "warp"
                tiles.append((imgs[f].copy(), f"{f / fps:6.3f}s  f{f}", mark))
        rows = [(f"{(kinds[i] if kinds else 'around')} {t:.3f} s", tiles[r:r + 8]) for r in range(0, len(tiles), 8)]
        rows = [(rl if k == 0 else "", tl) for k, (rl, tl) in enumerate(rows)]
        tag = (kinds[i] if kinds else "at")
        p = out_dir / f"dense_{tag}_{t:07.3f}.jpg"
        sheet(rows, f"{res['name']}: every {'frame' if step == 1 else str(step) + ' frames'} around {t:.3f} s "
                    f"(blue = centre, red = detected shot change)", p, tile_w)
        files.append(str(p))
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("analysis")
    ap.add_argument("mode", choices=["coarse", "dense", "auto"])
    ap.add_argument("--per-shot", type=int, default=7)
    ap.add_argument("--at", type=float, action="append", default=[])
    ap.add_argument("--window", type=float, default=0.5)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--tile-width", type=int, default=TILE_W)
    ap.add_argument("--out")
    a = ap.parse_args()
    res = json.loads(Path(a.analysis).read_text(encoding="utf-8"))
    if not res.get("shots"):
        die("no video shots in this analysis")
    stem = Path(a.analysis).stem
    out_dir = Path(a.out) if a.out else Path(a.analysis).resolve().parent.parent / "strips" / stem
    if a.mode == "coarse":
        files = coarse(res, a.per_shot, out_dir, a.tile_width)
    elif a.mode == "dense":
        if not a.at:
            die("dense needs --at <seconds> (repeatable)")
        files = dense(res, a.at, a.window, a.step, out_dir, a.tile_width)
    else:
        times = [s["start"] for s in res["shots"][1:]] + [h["peak"] for h in res["warp_hints"]]
        kinds = ["cut"] * (len(res["shots"]) - 1) + ["warp"] * len(res["warp_hints"])
        files = dense(res, times, min(a.window, 0.25) if a.window == 0.5 else a.window, a.step, out_dir,
                      min(a.tile_width, 220), kinds)
    print("\n".join(files))


if __name__ == "__main__":
    main()

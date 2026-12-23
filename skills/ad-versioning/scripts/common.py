#!/usr/bin/env python3
"""Shared helpers for the work-showcase-social scripts.

Standard library only (plus ffmpeg/ffprobe on PATH), so the scripts folder can be
copied to any machine that has Python 3.8+ and ffmpeg.
"""
import glob
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE_VERSION = "2.2"   # bump when rendering code changes so cached segments are rebuilt

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mxf", ".mts", ".m2ts", ".gif"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".webp", ".bmp", ".tga", ".dpx"}
AUDIO_EXT = {".wav", ".mp3", ".aac", ".m4a", ".flac", ".ogg", ".aif", ".aiff"}



# ---------------------------------------------------------------- basics

def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def warn(msg):
    print(f"warning: {msg}", file=sys.stderr)


def need_ffmpeg():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            die(f"{tool} not found on PATH. Install ffmpeg first "
                "(apt install ffmpeg / brew install ffmpeg / winget install ffmpeg).")


def run_ffmpeg(args, cwd=None, check=True):
    """Run ffmpeg quietly; on failure show the command and ffmpeg's error."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + [str(a) for a in args]
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and res.returncode != 0:
        printable = " ".join(f'"{c}"' if " " in c else c for c in cmd)
        raise RuntimeError(f"ffmpeg failed:\n  {printable}\n{res.stderr.strip()[-3000:]}")
    return res


def ffmpeg_stderr(args, cwd=None):
    """Run ffmpeg at info level and return stderr (for showinfo/ebur128/blackdetect parsing)."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-y"] + [str(a) for a in args]
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return res.stderr


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def stable_hash(obj):
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def load_presets():
    data = load_json(HERE / "presets.json")
    return {k: v for k, v in data.items() if not k.startswith("_")}


def get_preset(name):
    presets = load_presets()
    if name not in presets or name.startswith("_"):
        die(f"unknown platform '{name}'. Known: {', '.join(k for k in presets if not k.startswith('_'))}")
    p = dict(presets[name])
    p["name"] = name
    return p


def even(n):
    return max(2, int(round(n / 2.0)) * 2)


def fnum(x):
    return f"{float(x):.4f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- probing

def _rate(s):
    try:
        if "/" in s:
            a, b = s.split("/")
            return float(a) / float(b) if float(b) else 0.0
        return float(s)
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(path):
    """Return a compact description of a media file (or None if ffprobe can't read it)."""
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True)
    if res.returncode != 0:
        return None
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    info = {"path": str(path), "has_video": v is not None, "has_audio": a is not None}
    dur = fmt.get("duration") or (v or {}).get("duration")
    info["duration"] = float(dur) if dur not in (None, "N/A") else None
    if v:
        w, h = int(v.get("width", 0)), int(v.get("height", 0))
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(float(sd["rotation"]))
        if not rot and "rotate" in (v.get("tags") or {}):
            rot = int(float(v["tags"]["rotate"]))
        if abs(rot) % 180 == 90:
            w, h = h, w
        avg, rr = _rate(v.get("avg_frame_rate", "0/0")), _rate(v.get("r_frame_rate", "0/0"))
        info.update({
            "width": w, "height": h, "rotation": rot,
            "fps": round(avg or rr, 3), "r_fps": round(rr, 3),
            "vcodec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"),
            "sar": v.get("sample_aspect_ratio", "1:1"),
            "color_transfer": v.get("color_transfer"),
            "nb_frames": v.get("nb_frames"),
        })
    if a:
        info.update({"acodec": a.get("codec_name"), "channels": a.get("channels"),
                     "sample_rate": a.get("sample_rate")})
    return info


# ---------------------------------------------------------------- sources

SEQ_RE = re.compile(r"%0?(\d*)d")


def resolve_source(root, src):
    """Classify a plan source: video file, single image, or image sequence pattern (%04d)."""
    if src is None:
        die("a beat/slide is missing 'src'")
    p = Path(src)
    if not p.is_absolute():
        p = Path(root) / p
    s = str(p)
    if SEQ_RE.search(s):
        files = sorted(glob.glob(SEQ_RE.sub(lambda m: "[0-9]" * int(m.group(1) or 1) if m.group(1) else "*", s)))
        if not files:
            die(f"image sequence not found: {s}")
        digits = re.findall(r"(\d+)\D*$", Path(files[0]).name)
        start = int(digits[0]) if digits else 0
        info = probe(files[0]) or {}
        return {"kind": "sequence", "path": s, "start_number": start, "frames": len(files),
                "width": info.get("width"), "height": info.get("height"), "has_audio": False}
    if not p.exists():
        die(f"source not found: {s}")
    info = probe(p)
    if info is None or not info.get("has_video"):
        die(f"not a readable image/video: {s}")
    kind = "image" if p.suffix.lower() in IMAGE_EXT else "video"
    info["kind"] = kind
    return info


def input_args(srcinfo, start, length, fps, seq_fps=None):
    """ffmpeg input options that read `length` seconds from `start`."""
    kind = srcinfo["kind"]
    if kind == "image":
        return ["-loop", "1", "-framerate", fps, "-t", fnum(length), "-i", srcinfo["path"]]
    if kind == "sequence":
        sf = seq_fps or fps
        args = ["-framerate", sf, "-start_number", srcinfo["start_number"]]
        if start:
            args += ["-ss", fnum(start)]
        return args + ["-t", fnum(length), "-i", srcinfo["path"]]
    args = []
    if start:
        args += ["-ss", fnum(start)]
    return args + ["-t", fnum(length), "-i", srcinfo["path"]]


# ---------------------------------------------------------------- framing

def _crop_expr(R, zoom, x_expr, y_expr):
    return (f"crop=w='min(iw,ih*{R:.6f})/{fnum(zoom)}':h='min(ih,iw/{R:.6f})/{fnum(zoom)}'"
            f":x='{x_expr}':y='{y_expr}'")


def hex_to_ffmpeg(color, default="0x101010"):
    if not color:
        return default
    c = color.strip().lstrip("#")
    return "0x" + c if re.fullmatch(r"[0-9a-fA-F]{6}", c) else color


def framing_graph(fr, inp, out, W, H, dur, fps):
    """Filter graph fragment taking label `inp` to `out` at exactly W x H.

    Single-input modes: crop (default), pan, zoom, fill, fit, native.
    """
    fr = fr or {}
    mode = fr.get("mode", "crop")
    R = W / H
    x, y = float(fr.get("x", 0.5)), float(fr.get("y", 0.5))
    if mode == "crop":
        return f"{inp}{_crop_expr(R, 1, f'(iw-ow)*{fnum(x)}', f'(ih-oh)*{fnum(y)}')},scale={W}:{H}{out}"
    if mode == "pan":
        x0, x1 = float(fr.get("x_from", fr.get("x", 0.3))), float(fr.get("x_to", fr.get("x", 0.7)))
        y0, y1 = float(fr.get("y_from", fr.get("y", 0.5))), float(fr.get("y_to", fr.get("y", 0.5)))
        k = f"min(t/{fnum(max(dur, 0.01))},1)"
        xe = f"(iw-ow)*({fnum(x0)}+({fnum(x1 - x0)})*{k})"
        ye = f"(ih-oh)*({fnum(y0)}+({fnum(y1 - y0)})*{k})"
        return f"{inp}{_crop_expr(R, 1, xe, ye)},scale={W}:{H}{out}"
    if mode == "zoom":
        z = float(fr.get("amount", 1.15))
        if fr.get("animate"):
            z0 = float(fr.get("from", 1.0))
            n = max(1, int(round(dur * fps)))
            return (f"{inp}{_crop_expr(R, 1, f'(iw-ow)*{fnum(x)}', f'(ih-oh)*{fnum(y)}')},"
                    f"zoompan=z='{fnum(z0)}+({fnum(z - z0)})*min(on/{n},1)'"
                    f":x='(iw-iw/zoom)*{fnum(x)}':y='(ih-ih/zoom)*{fnum(y)}'"
                    f":d=1:s={W}x{H}:fps={fps}{out}")
        return f"{inp}{_crop_expr(R, z, f'(iw-ow)*{fnum(x)}', f'(ih-oh)*{fnum(y)}')},scale={W}:{H}{out}"
    if mode == "fill":
        dim = float(fr.get("bg_dim", 0.12))
        qw, qh = even(W / 4), even(H / 4)
        return (f"{inp}split[_fa][_fb];"
                f"[_fa]scale={qw}:{qh}:force_original_aspect_ratio=increase,crop={qw}:{qh},"
                f"boxblur=10:2,eq=brightness=-{fnum(dim)},scale={W}:{H}[_fbg];"
                f"[_fb]scale={W}:{H}:force_original_aspect_ratio=decrease[_ffg];"
                f"[_fbg][_ffg]overlay=(W-w)/2:(H-h)/2{out}")
    if mode == "fit":
        bg = hex_to_ffmpeg(fr.get("bg"), "0x000000")
        return (f"{inp}scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={bg}{out}")
    if mode == "native":
        return f"{inp}scale={W}:{H}{out}"
    die(f"unknown framing mode '{mode}' (use crop, pan, zoom, fill, fit, native, stack, wipe)")


def stack_geometry(W, H, aw, ah, bw, bh, gap=8, reserve_bottom=0, vertical=None, reserve_top=0):
    """Panel rects [(x, y, w, h), (x, y, w, h)] for a two-up comparison.

    Portrait/square canvases stack vertically, landscape canvases side by side.
    Panels keep the source aspect where they fit, centred on the canvas.
    reserve_bottom keeps a band free at the bottom (for a caption under the comparison).
    """
    if reserve_bottom or reserve_top:
        v, rects = stack_geometry(W, H - int(reserve_bottom) - int(reserve_top), aw, ah, bw, bh, gap, 0, H >= W)
        return v, [(x, y + int(reserve_top), w, h) for x, y, w, h in rects]
    vertical = H >= W if vertical is None else vertical
    src_r = ((aw / ah) + (bw / bh)) / 2 if ah and bh else 16 / 9
    if vertical:
        pw, ph = W, even(W / src_r)
        if 2 * ph + gap > H:                      # too tall: shrink, keep the source shape
            ph = even((H - gap) / 2)
            pw = min(W, even(ph * src_r))
        x0, y0 = (W - pw) // 2, (H - (2 * ph + gap)) // 2
        return vertical, [(x0, y0, pw, ph), (x0, y0 + ph + gap, pw, ph)]
    pw, ph = even((W - gap) / 2), H
    ph = min(H, even(pw / src_r))                 # keep the source shape, letterbox the rest
    pw = min(pw, even(ph * src_r))
    x0, y0 = (W - (2 * pw + gap)) // 2, (H - ph) // 2
    return vertical, [(x0, y0, pw, ph), (x0 + pw + gap, y0, pw, ph)]


# ---------------------------------------------------------------- segment render

def panel_rects(W, H, n, layout="auto", gap=8, reserve_top=0, reserve_bottom=0):
    """Equal panels filling the canvas (below/above any reserved bands): rows, cols or a 2x2 grid."""
    top, avail = int(reserve_top), H - int(reserve_top) - int(reserve_bottom)
    if layout == "auto":
        layout = "grid" if n == 4 else ("rows" if H >= W else "cols")
    if layout == "grid":
        cols, rows = 2, (n + 1) // 2
    elif layout == "rows":
        cols, rows = 1, n
    else:
        cols, rows = n, 1
    pw = even((W - gap * (cols - 1)) / cols)
    ph = even((avail - gap * (rows - 1)) / rows)
    rects = []
    for i in range(n):
        c, r = i % cols, i // cols
        rects.append((c * (pw + gap), top + r * (ph + gap), pw, ph))
    return rects


def atempo_chain(speed):
    parts, s = [], float(speed)
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={fnum(s)}")
    return ",".join(parts)


def render_segment(beat, W, H, fps, root, out_path, still_at=None):
    """Render one beat to a normalised clip (or a single JPG when still_at is set).

    Every clip gets: W x H, `fps`, yuv420p, square pixels, a 48 kHz stereo AAC track
    (source audio if beat["audio"] is true and present, otherwise silence).
    """
    dur = float(beat["dur"])
    speed = float(beat.get("speed", 1.0))
    start = float(beat.get("in", 0.0))
    fr = dict(beat.get("framing") or {})
    mode = fr.get("mode", "crop")
    read_len = dur * speed + 0.05
    src_a = resolve_source(root, beat.get("src"))
    if src_a["kind"] == "video" and src_a.get("duration"):
        if start + dur * speed > src_a["duration"] + 0.05:
            warn(f"{Path(src_a['path']).name}: beat asks for {start:.2f}-{start + dur * speed:.2f}s "
                 f"but the clip is {src_a['duration']:.2f}s; the last frame will be held")

    args = input_args(src_a, start, read_len, fps, beat.get("seq_fps"))
    pre = (f"setpts=(PTS-STARTPTS)/{fnum(speed)},fps={fps},"
           f"tpad=stop_mode=clone:stop_duration={fnum(dur + 0.1)}")
    graph = []

    if mode == "stack" and fr.get("panels"):
        # 2-4 synced panels (rows, cols or a 2x2 grid), each cover-cropped to its cell
        panels = fr["panels"]
        if not 2 <= len(panels) <= 4:
            die("stack panels: give 2 to 4 panels")
        bg = hex_to_ffmpeg(fr.get("bg"), "0x101010")
        rects = panel_rects(W, H, len(panels), fr.get("layout", "auto"), int(fr.get("gap", 8)),
                            int(fr.get("reserve_top", 0)), int(fr.get("reserve_bottom", 0)))
        args = []
        for k, p in enumerate(panels):
            sp = resolve_source(root, p.get("src") or beat.get("src"))
            args += input_args(sp, float(p.get("in", start)), read_len, fps, p.get("seq_fps", beat.get("seq_fps")))
            graph.append(f"[{k}:v]{pre}[s{k}]")
            x, y, pw, ph = rects[k]
            graph.append(framing_graph({"mode": "crop", "x": p.get("x", 0.5), "y": p.get("y", 0.5)},
                                       f"[s{k}]", f"[p{k}]", pw, ph, dur, fps))
        graph.append(f"color=c={bg}:s={W}x{H}:r={fps}[cv]")
        cur = "[cv]"
        for k, (x, y, pw, ph) in enumerate(rects):
            graph.append(f"{cur}[p{k}]overlay={x}:{y}:shortest=1[o{k}]")
            cur = f"[o{k}]"
        graph.append(f"{cur}null[fv]")
        src_a = resolve_source(root, panels[0].get("src") or beat.get("src"))
    elif mode in ("stack", "wipe"):
        src_b = resolve_source(root, fr.get("src2") or beat.get("src"))
        start_b = float(fr.get("in2", start))
        args += input_args(src_b, start_b, read_len, fps, fr.get("seq_fps2", beat.get("seq_fps")))
        graph.append(f"[0:v]{pre}[s0]")
        graph.append(f"[1:v]{pre}[s1]")
        if mode == "stack":
            gap = int(fr.get("gap", 8))
            bg = hex_to_ffmpeg(fr.get("bg"), "0x101010")
            vertical, rects = stack_geometry(W, H, src_a.get("width") or 16, src_a.get("height") or 9,
                                             src_b.get("width") or 16, src_b.get("height") or 9, gap,
                                             int(fr.get("reserve_bottom", 0)), None, int(fr.get("reserve_top", 0)))
            (ax, ay, pw, ph), (bx, by, _, _) = rects
            fa = {"mode": "crop", "x": fr.get("x", 0.5), "y": fr.get("y", 0.5)}
            fb = {"mode": "crop", "x": fr.get("x2", fr.get("x", 0.5)), "y": fr.get("y2", fr.get("y", 0.5))}
            graph.append(framing_graph(fa, "[s0]", "[pa]", pw, ph, dur, fps))
            graph.append(framing_graph(fb, "[s1]", "[pb]", pw, ph, dur, fps))
            graph.append(f"color=c={bg}:s={W}x{H}:r={fps}[cv]")
            graph.append(f"[cv][pa]overlay={ax}:{ay}:shortest=1[o1]")
            graph.append(f"[o1][pb]overlay={bx}:{by}:shortest=1[fv]")
        else:
            at = float(fr.get("at", dur * 0.35))
            wd = float(fr.get("wipe_dur", min(0.8, max(0.1, dur - at - 0.05))))
            if at + wd > dur:
                die(f"wipe beat: at ({at}) + wipe_dur ({wd}) must be within dur ({dur})")
            base = {k: v for k, v in fr.items() if k in ("x", "y", "amount", "bg", "bg_dim")}
            base["mode"] = fr.get("base", "crop")
            graph.append(framing_graph(base, "[s0]", "[wa]", W, H, dur, fps))
            graph.append(framing_graph(base, "[s1]", "[wb0]", W, H, dur, fps))
            graph.append(f"[wb0]trim=start={fnum(at)},setpts=PTS-STARTPTS[wb]")
            graph.append(f"[wa][wb]xfade=transition={fr.get('transition', 'wiperight')}"
                         f":duration={fnum(wd)}:offset={fnum(at)}[fv]")
    else:
        graph.append(f"[0:v]{pre}[s0]")
        graph.append(framing_graph(fr, "[s0]", "[fv]", W, H, dur, fps))

    look = []
    if beat.get("dim"):
        look.append(f"eq=brightness=-{fnum(beat['dim'])}")
    graph.append(f"[fv]{','.join(look + ['format=yuv420p', 'setsar=1'])}[v]")

    if still_at is not None:
        run_ffmpeg(args + ["-filter_complex", ";".join(graph), "-map", "[v]",
                           "-ss", fnum(max(0.0, min(still_at, dur - 0.05))),
                           "-frames:v", "1", "-q:v", "2", str(out_path)])
        return out_path

    if beat.get("audio") and src_a.get("has_audio") and src_a["kind"] == "video":
        vol = f",volume={fnum(beat['volume_db'])}dB" if beat.get("volume_db") else ""
        graph.append(f"[0:a]asetpts=PTS-STARTPTS,{atempo_chain(speed)},aresample=48000,"
                     f"aformat=sample_fmts=fltp:channel_layouts=stereo{vol},apad[a]")
    else:
        graph.append("anullsrc=r=48000:cl=stereo[a]")
    run_ffmpeg(args + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
                       "-t", fnum(dur), "-r", fps,
                       "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out_path)])
    return out_path


def tile_images(images, out_path, cols=None, thumb_w=360):
    """Tile a list of same-size images into one contact sheet."""
    images = [Path(i) for i in images]
    if not images:
        return None
    n = len(images)
    cols = cols or min(n, 6)
    rows = math.ceil(n / cols)
    first = probe(images[0]) or {}
    thumb_h = even(thumb_w * (first.get("height") or 9) / (first.get("width") or 16))
    box = (f"scale={thumb_w}:{thumb_h}:force_original_aspect_ratio=decrease,"
           f"pad={thumb_w}:{thumb_h}:(ow-iw)/2:(oh-ih)/2:color=0x202020,format=yuvj420p")  # one pix_fmt or tile blanks frames
    tmp = Path(out_path).parent / f".tile_{Path(out_path).stem}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        for i, img in enumerate(images):
            run_ffmpeg(["-i", str(img), "-vf", box, "-frames:v", "1", "-q:v", "3", str(tmp / f"t_{i:03d}.jpg")])
        run_ffmpeg(["-framerate", "1", "-i", str(tmp / "t_%03d.jpg"),
                    "-vf", f"tile={cols}x{rows}:padding=6:color=0x202020", "-frames:v", "1",
                    "-update", "1", "-q:v", "3", str(out_path)])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out_path


def load_ad_tiers():
    """Length tiers for ad versions (presets.json _ad_tiers)."""
    return load_json(HERE / "presets.json").get("_ad_tiers", {})

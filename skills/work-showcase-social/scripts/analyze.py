#!/usr/bin/env python3
"""Measure the footage so cuts can be placed for a reason.

For every video (and audio file) it finds:
  shots    where the picture changes (PySceneDetect if installed, else FFmpeg's scene score)
  motion   per-frame movement from frame differencing, plus optical flow (OpenCV) for camera direction,
           zoom and local deformation; per shot: when movement starts, peaks and settles
  warp     moments where local, non-rigid motion spikes: hints of AI morphing to check by eye
  speech   word-level timestamps (faster-whisper, WhisperX or openai-whisper, whichever is installed)
  music    beats, strong beats and energy (librosa), and silences (FFmpeg)
and turns that into cut candidates per shot: good in points, good out points, and ranges to avoid.

  python3 analyze.py <folder or files…> [--out _social/analysis] [--speech auto|off|faster-whisper|whisperx|whisper]
                     [--model small] [--language en] [--no-flow] [--scene-threshold 27]

Writes <out>/<name>.json (data for cutcheck.py and strips.py), <name>.md (summary to read) and
<name>_timeline.png (motion, flow, audio, beats and words on one time axis, to look at).
Nothing here judges the content: that's the shot log, which Claude writes after looking at the strips.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import probe, warn, die  # noqa: E402

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mxf", ".mpg", ".mpeg"}
AUDIO_EXT = {".wav", ".mp3", ".aac", ".m4a", ".flac", ".ogg", ".aif", ".aiff"}
ANALYSIS_W = 256          # frames are analysed at this width
FLOW_W = 192              # optical flow at this width


def have(mod):
    try:
        __import__(mod)
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ decoding

def decode_gray(path, fps, width):
    """All frames as small grayscale uint8 arrays (numpy), sampled at `fps`."""
    import numpy as np
    info = probe(path)
    w, h = info["width"], info["height"]   # probe() already accounts for rotation, as ffmpeg's autorotate does
    W = width
    H = max(2, int(round(h * W / w / 2)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", f"fps={fps},scale={W}:{H}:flags=area,format=gray",
           "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H)
    return np.frombuffer(raw[: n * W * H], np.uint8).reshape(n, H, W), (W, H)


# ------------------------------------------------------------------ shots

def shots_scenedetect(path, threshold):
    from scenedetect import detect, ContentDetector
    scenes = detect(str(path), ContentDetector(threshold=threshold, min_scene_len=6), show_progress=False)
    return [round(float(s[0].seconds if hasattr(s[0], "seconds") else s[0].get_seconds()), 4) for s in scenes[1:]], "PySceneDetect ContentDetector"


def shots_ffmpeg(path, threshold=0.3):
    cmd = ["ffmpeg", "-v", "info", "-i", str(path), "-an", "-vf",
           f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    return [round(float(m), 4) for m in re.findall(r"pts_time:([0-9.]+)", err)], f"FFmpeg scene score > {threshold}"


# ------------------------------------------------------------------ motion

def smooth(x, n):
    import numpy as np
    if n <= 1 or len(x) < 3:
        return np.asarray(x, float)
    k = np.ones(n) / n
    pad = n // 2
    xp = np.pad(np.asarray(x, float), (pad, n - 1 - pad), mode="edge")
    return np.convolve(xp, k, mode="valid")


def motion_curves(frames, fps, do_flow):
    """Per frame-pair: diff (frame differencing), and with flow: global vector, zoom, flow magnitude and
    'unexplained' change: how much of the frame differs from the previous frame moved along the flow.
    Real movement (camera or subject) is explained by the flow; morphing, popping, melting shapes and
    hidden cuts are not. Errors on edges are discounted by texture, and fast motion by its speed."""
    import numpy as np
    n = len(frames)
    diff = np.zeros(n)
    gx = np.zeros(n)
    gy = np.zeros(n)
    zoom = np.zeros(n)
    unexpl = np.zeros(n)
    mag = np.zeros(n)
    cv2 = None
    if do_flow:
        try:
            import cv2 as _cv2
            cv2 = _cv2
        except Exception:
            cv2 = None
    small = None
    if cv2 is not None:
        H, W = frames.shape[1:]
        fw = FLOW_W
        fh = max(12, int(round(H * fw / W)))
        small = [cv2.resize(f, (fw, fh), interpolation=cv2.INTER_AREA) for f in frames]
        ys, xs = np.mgrid[0:fh, 0:fw].astype(np.float32)
        cx, cy = (fw - 1) / 2, (fh - 1) / 2
        rx, ry = xs - cx, ys - cy
        rnorm = np.sqrt(rx ** 2 + ry ** 2) + 1e-6
        bh, bw = fh // 6, fw // 8
    for i in range(1, n):
        a = frames[i - 1].astype(np.int16)
        b = frames[i].astype(np.int16)
        diff[i] = float(np.mean(np.abs(b - a))) / 255.0
        if small is not None:
            prev, cur = small[i - 1], small[i]
            # flow from the current frame back to the previous one: where each pixel came from
            fl = cv2.calcOpticalFlowFarneback(cur, prev, None, 0.5, 3, 13, 3, 5, 1.1, 0)
            fx, fy = -fl[..., 0], -fl[..., 1]          # content motion, previous -> current
            mx, my = float(np.median(fx)), float(np.median(fy))
            zr = float(np.mean((fx * rx + fy * ry) / rnorm))
            pxmag = float(np.mean(np.sqrt(fx ** 2 + fy ** 2)))
            gx[i], gy[i] = mx * fps / fw, my * fps / fw   # frame-widths per second
            zoom[i] = zr * fps / fw
            mag[i] = pxmag * fps / fw
            pred = cv2.remap(prev.astype(np.float32), xs + fl[..., 0], ys + fl[..., 1], cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
            c32 = cur.astype(np.float32)
            err = np.abs(pred - c32) / 255.0
            tex = np.sqrt(cv2.Sobel(c32, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(c32, cv2.CV_32F, 0, 1) ** 2) / 255.0
            e = err / (0.05 + tex)
            blocks = np.array([e[r * bh:(r + 1) * bh, c * bw:(c + 1) * bw].mean() for r in range(6) for c in range(8)])
            local = float(np.percentile(blocks, 95) - np.median(blocks))   # localized, not global flicker
            unexpl[i] = local / (1.0 + pxmag / 3.0)                         # fast motion blurs and occludes
    return {"diff": diff, "gx": gx, "gy": gy, "zoom": zoom, "resid": unexpl, "mag": mag, "flow": small is not None}


def refine_cuts(cuts, t, cur, fps):
    """Check the detector's shot changes against the frame-to-frame measurements.
    A hard cut is a one-frame jump in picture change (several times its neighbours), or, inside fast motion,
    a one-frame jump in change the motion can't explain. Detectors also fire on whip pans and motion blur,
    sometimes on both sides of one real cut, and they can miss a cut inside fast motion."""
    import numpy as np
    d = np.asarray(cur["diff"], float)
    u = np.asarray(cur["resid"], float)
    n = len(d)
    notes = []

    def ratio(x, k):
        nb = [x[j] for j in range(max(1, k - 4), min(n, k + 5)) if j != k]
        return x[k] / (float(np.median(nb)) + 0.01) if nb else 0.0

    def cutness(k):
        if k < 1 or k >= n or d[k] < 0.1:
            return 0.0
        r = ratio(d, k)
        return max(r / 4.0, r / 2.5 if d[k] >= 0.2 else 0.0, min(u[k] / 1.2, ratio(u, k) / 2.5))

    def best(lo, hi):
        ks = list(range(max(1, lo), min(n, hi + 1)))
        return max(ks, key=cutness) if ks else None

    out, soft = [], []
    for g in sorted(int(round(c * fps)) for c in cuts):
        k = best(g - 2, g + 2)
        if k is not None and cutness(k) >= 1:
            if k != g:
                notes.append(f"cut at {g / fps:.3f} s moved to {t[k]:.3f} s (sharpest change)")
            out.append(k)
            continue
        k = best(g - round(0.4 * fps), g + round(0.4 * fps))
        if k is not None and cutness(k) >= 1:
            notes.append(f"{g / fps:.3f} s is motion; the cut is at {t[k]:.3f} s")
            out.append(k)
            continue
        soft.append(g)
    # soft detections: whip pans, blur or a cut into fast motion. Two close together usually straddle one cut.
    i = 0
    while i < len(soft):
        g = soft[i]
        if i + 1 < len(soft) and soft[i + 1] - g <= round(0.6 * fps):
            h = soft[i + 1]
            k = max(range(g, h + 1), key=lambda j: d[j])
            notes.append(f"{g / fps:.3f} and {h / fps:.3f} s look like motion around one cut, put at {t[k]:.3f} s "
                         f"(largest change; check the dense strip)")
            out.append(k)
            i += 2
            continue
        notes.append(f"{g / fps:.3f} s is a soft change (whip, blur or a cut into motion; check the dense strip)")
        out.append(g)
        i += 1
    # cuts the detector missed
    for k in range(2, n - 1):
        if cutness(k) >= 1.5 and all(abs(k - o) > round(0.3 * fps) for o in out):
            out.append(k)
            notes.append(f"added a cut at {t[k]:.3f} s that the detector missed")
    out = sorted(set(out))
    return [round(k / fps, 4) for k in out], notes


def describe_camera(gx, gy, zoom):
    """Dominant camera movement over a span, in frame-widths per second."""
    import numpy as np
    if len(gx) == 0:
        return "static", 0.0
    mx, my, mz = float(np.mean(gx)), float(np.mean(gy)), float(np.mean(zoom))
    sp = math.hypot(mx, my)
    if max(sp, abs(mz)) < 0.015:
        return "static", round(sp, 3)
    if abs(mz) > sp * 0.8 and abs(mz) > 0.015:
        return ("push in" if mz > 0 else "pull out"), round(abs(mz), 3)
    # image content moving left means the camera pans right
    if abs(mx) >= abs(my):
        return ("pan right" if mx < 0 else "pan left"), round(sp, 3)
    return ("tilt down" if my < 0 else "tilt up"), round(sp, 3)


def shot_events(t, curve, fps):
    """Rising edges (movement starts), peaks and falling edges (movement settles) in one shot."""
    import numpy as np
    if len(curve) < 4:
        return {"class": "too short", "starts": [], "peaks": [], "settles": []}
    s = smooth(curve, max(3, int(fps * 0.25)))
    lo, hi = float(np.percentile(s, 10)), float(np.percentile(s, 95))
    rng = hi - lo
    mean = float(np.mean(s))
    if hi < 0.004:
        cls = "still"
    elif rng < max(0.25 * mean, 0.003):
        cls = "constant motion"
    else:
        cls = "action"
    out = {"class": cls, "starts": [], "peaks": [], "settles": []}
    if cls != "action":
        return out
    thr = lo + 0.35 * rng
    active = s > thr
    for i in range(1, len(s)):
        if active[i] and not active[i - 1]:
            out["starts"].append(round(float(t[i]), 3))
        if active[i - 1] and not active[i]:
            out["settles"].append(round(float(t[i]), 3))
    # peaks: local maxima above 60% of the range, at least 0.5 s apart
    min_gap = int(fps * 0.5)
    idx = [i for i in range(1, len(s) - 1) if s[i] >= s[i - 1] and s[i] >= s[i + 1] and s[i] > lo + 0.6 * rng]
    kept = []
    for i in sorted(idx, key=lambda k: -s[k]):
        if all(abs(i - j) >= min_gap for j in kept):
            kept.append(i)
    out["peaks"] = sorted(round(float(t[i]), 3) for i in kept)
    return out


WARP_THRESHOLD = 0.8


def warp_hints(t, unexpl, mag, fps, shot_ranges):
    """Moments of change the motion can't explain: places to check for morphing, warping, popping or a missed cut.
    They are hints for a dense look, not verdicts."""
    hints = []
    for (a, b) in shot_ranges:
        idx = [i for i in range(len(t)) if a + 3.0 / fps <= t[i] < b - 2.0 / fps]
        run = []
        for i in idx + [None]:
            if i is not None and unexpl[i] > WARP_THRESHOLD:
                run.append(i)
                continue
            if run:
                t0, t1 = float(t[run[0]]), float(t[run[-1]])
                peak = max(run, key=lambda k: unexpl[k])
                hints.append({"start": round(max(a, t0 - 0.15), 3), "end": round(min(b, t1 + 0.15), 3),
                              "peak": round(float(t[peak]), 3), "score": round(float(unexpl[peak]), 2),
                              "note": "change the motion doesn't explain: check for morphing, warping, a pop or a missed cut"})
                run = []
    # merge hints closer than 0.3 s
    merged = []
    for h in sorted(hints, key=lambda h: h["start"]):
        if merged and h["start"] - merged[-1]["end"] < 0.3:
            m = merged[-1]
            m["end"] = max(m["end"], h["end"])
            if h["score"] > m["score"]:
                m["score"], m["peak"] = h["score"], h["peak"]
        else:
            merged.append(h)
    return merged


# ------------------------------------------------------------------ audio

def extract_wav(path, sr=22050):
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), tmp],
                       capture_output=True)
    if r.returncode != 0 or os.path.getsize(tmp) < 1000:
        os.unlink(tmp)
        return None
    return tmp


def silences(path, noise="-35dB", dur=0.25):
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vn", "-af", f"silencedetect=noise={noise}:d={dur}",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    out, start = [], None
    for line in err.splitlines():
        m = re.search(r"silence_start: ([0-9.]+)", line)
        if m:
            start = float(m.group(1))
        m = re.search(r"silence_end: ([0-9.]+)", line)
        if m and start is not None:
            out.append([round(start, 3), round(float(m.group(1)), 3)])
            start = None
    return out


def music_analysis(wav):
    if not have("librosa"):
        return {"available": False, "reason": "librosa not installed (pip install librosa)"}
    import numpy as np
    import librosa
    y, sr = librosa.load(wav, sr=22050, mono=True)
    if len(y) < sr * 1.5 or float(np.max(np.abs(y))) < 1e-3:
        return {"available": False, "reason": "no audible audio"}
    hop = 512
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    tempo, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, units="frames")
    tempo = float(np.atleast_1d(tempo)[0])
    bt = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    strength = onset[beats] if len(beats) else np.array([])
    strong = []
    if len(beats) >= 4:
        # bar phase: the 1-in-4 phase with the most onset energy, plus any beat in the top 25% of strength
        phase = int(np.argmax([strength[p::4].mean() for p in range(4)]))
        q = float(np.percentile(strength, 75))
        strong = [round(float(bt[i]), 3) for i in range(len(bt)) if (i - phase) % 4 == 0 or strength[i] >= q]
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    rt = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    # energy changes: big moves in smoothed loudness (drops, builds, section changes)
    sm = smooth(rms, 43)
    d = np.diff(sm)
    thr = float(np.percentile(np.abs(d), 99)) if len(d) else 0
    changes, last = [], -9
    for i in np.where(np.abs(d) >= thr)[0] if thr > 0 else []:
        if rt[i] - last > 1.0:
            changes.append({"t": round(float(rt[i]), 3), "kind": "rise" if d[i] > 0 else "drop"})
            last = rt[i]
    step = max(1, int(0.1 * sr / hop))
    env = [[round(float(rt[i]), 2), round(float(rms[i]), 4)] for i in range(0, len(rms), step)]
    return {"available": True, "tempo": round(tempo, 1), "beats": [round(float(x), 3) for x in bt],
            "strong_beats": strong, "energy_changes": changes, "energy": env}


def speech_analysis(path, wav, engine, model, language, model_dir=None):
    """Word-level timestamps from whichever Whisper is installed (setup_speech.py installs and checks one)."""
    tried = []
    order = [engine] if engine not in ("auto", None) else ["whisperx", "faster-whisper", "whisper"]
    for eng in order:
        try:
            if eng == "faster-whisper" and have("faster_whisper"):
                from setup_speech import load_model
                m = load_model(model, model_dir)
                segs, info = m.transcribe(wav, word_timestamps=True, vad_filter=True, language=language)
                words = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3),
                          "p": round(w.probability, 2)} for s in segs for w in (s.words or [])]
                return {"available": True, "engine": "faster-whisper " + model, "language": info.language, "words": words}
            if eng == "whisperx" and have("whisperx"):
                import whisperx
                m = whisperx.load_model(model, "cpu", compute_type="int8", language=language)
                audio = whisperx.load_audio(wav)
                res = m.transcribe(audio)
                am, meta = whisperx.load_align_model(language_code=res["language"], device="cpu")
                res = whisperx.align(res["segments"], am, meta, audio, "cpu")
                words = [{"w": w["word"], "start": round(w["start"], 3), "end": round(w["end"], 3),
                          "p": round(w.get("score", 0), 2)} for s in res["segments"] for w in s.get("words", []) if "start" in w]
                return {"available": True, "engine": "whisperx " + model, "language": res["language"], "words": words}
            if eng == "whisper" and have("whisper"):
                import whisper
                m = whisper.load_model(model)
                res = m.transcribe(wav, word_timestamps=True, language=language)
                words = [{"w": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3),
                          "p": round(w.get("probability", 0), 2)} for s in res["segments"] for w in s.get("words", [])]
                return {"available": True, "engine": "whisper " + model, "language": res.get("language"), "words": words}
            tried.append(f"{eng}: not installed")
        except Exception as e:  # model download blocked, out of memory, …
            tried.append(f"{eng}: {type(e).__name__}: {str(e)[:120]}")
    return {"available": False, "reason": "; ".join(tried) or "no engine",
            "install": "python3 scripts/setup_speech.py   (installs faster-whisper, downloads the model, checks it)"}


def phrases(words, gap=0.35):
    """Spoken lines: split at pauses, and at sentence ends followed by any breath."""
    out, cur = [], []
    for w in words:
        if cur:
            pause = w["start"] - cur[-1]["end"]
            sentence_end = cur[-1]["w"].rstrip().endswith((".", "?", "!", "。", "？", "！"))
            if pause > gap or (sentence_end and pause > 0.08):
                out.append(cur)
                cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"start": p[0]["start"], "end": p[-1]["end"], "text": " ".join(x["w"] for x in p).strip()} for p in out]


# ------------------------------------------------------------------ candidates

def near(ts, t, tol):
    return any(abs(x - t) <= tol for x in ts)


def candidates_for_shot(shot, ev, fps, beats, strong, phr, words):
    """In and out points with reasons. Times are source times."""
    a, b = shot["start"], shot["end"]
    f = 1.0 / fps
    ins, outs = [], []
    edge = 2 * f
    ins.append({"t": round(a + edge, 3), "why": "shot start" + (" (already in motion)" if ev["class"] in ("constant motion", "action") else "")})
    for s in ev["starts"]:
        if a + 3 * f < s < b - 0.5:
            ins.append({"t": round(s + 2 * f, 3), "why": "just after movement starts"})
    for s in ev["settles"]:
        if a + 0.5 < s < b - edge:
            outs.append({"t": round(s, 3), "why": "movement settles / action completes"})
    for p in ev["peaks"]:
        if a + 0.5 < p < b - edge:
            outs.append({"t": round(p, 3), "why": "movement peak (cut on action, match motion into the next shot)"})
    for p in phr:
        if a + 0.3 < p["end"] + 0.1 < b - edge:
            outs.append({"t": round(p["end"] + 0.12, 3), "why": f"phrase ends: \"{p['text'][-40:]}\""})
        if a + edge < p["start"] - 0.12 < b - 0.5:
            ins.append({"t": round(p["start"] - 0.12, 3), "why": f"breath before: \"{p['text'][:40]}\""})
    outs.append({"t": round(b - edge, 3), "why": "end of shot"})
    for lst in (ins, outs):
        for c in lst:
            tags = []
            if near(strong, c["t"], 1.5 * f):
                tags.append("on a strong beat")
            elif near(beats, c["t"], 1.5 * f):
                tags.append("on a beat")
            if tags:
                c["why"] += "; " + ", ".join(tags)
    # dedupe by time
    def dedupe(lst):
        lst = sorted(lst, key=lambda c: c["t"])
        out = []
        for c in lst:
            if out and abs(out[-1]["t"] - c["t"]) < 2 * f:
                out[-1]["why"] += " | " + c["why"]
            else:
                out.append(c)
        return out
    return dedupe(ins), dedupe(outs)


# ------------------------------------------------------------------ timeline image

def draw_timeline(path, res, out_png):
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return None
    import numpy as np
    dur = res["duration"]
    W, row = 1600, 90
    rows = ["motion", "flow"] if res["motion"].get("flow") else ["motion"]
    rows += ["audio"] if res.get("music", {}).get("available") else []
    rows += ["speech"] if res.get("speech", {}).get("available") else []
    H = 40 + row * len(rows) + 30
    im = Image.new("RGB", (W, H), (18, 18, 20))
    d = ImageDraw.Draw(im)
    X = lambda t: int(60 + (W - 80) * t / max(dur, 1e-6))  # noqa: E731
    for s in range(int(dur) + 1):
        d.line([(X(s), 30), (X(s), H - 25)], fill=(40, 40, 46))
        d.text((X(s) - 4, H - 22), str(s), fill=(150, 150, 160))
    d.text((10, 8), Path(path).name + f"   shots: {len(res['shots'])}", fill=(230, 230, 230))
    for sh in res["shots"]:
        d.line([(X(sh["start"]), 30), (X(sh["start"]), H - 25)], fill=(220, 70, 70), width=2)
        d.text((X(sh["start"]) + 3, 30), f"S{sh['n']:02d}", fill=(220, 110, 110))
    m = res["motion"]
    t = np.array(m["t"])

    def plot(y0, series, color, scale=None):
        s = np.array(series, float)
        mx = scale or (float(np.percentile(s, 99)) if len(s) else 1) or 1
        pts = [(X(tt), y0 + row - 10 - int((row - 25) * min(v / mx, 1))) for tt, v in zip(t, s)]
        if len(pts) > 1:
            d.line(pts, fill=color, width=1)
    y = 40
    for r in rows:
        d.text((6, y + 4), r, fill=(160, 160, 170))
        if r == "motion":
            plot(y, m["diff"], (90, 200, 255))
            for sh in res["shots"]:
                for k, col in (("starts", (80, 220, 120)), ("peaks", (250, 220, 80)), ("settles", (250, 140, 60))):
                    for tt in sh["events"][k]:
                        d.ellipse([X(tt) - 3, y + 10 - 3, X(tt) + 3, y + 10 + 3], fill=col)
        elif r == "flow":
            plot(y, m["mag"], (160, 160, 255))
            plot(y, m["resid"], (255, 110, 200), scale=WARP_THRESHOLD * 2)
            for wh in res["warp_hints"]:
                d.rectangle([X(wh["start"]), y + 2, X(wh["end"]), y + 8], fill=(255, 60, 160))
        elif r == "audio":
            mu = res["music"]
            env = mu["energy"]
            mx = max([e[1] for e in env] or [1]) or 1
            pts = [(X(e[0]), y + row - 10 - int((row - 25) * e[1] / mx)) for e in env]
            if len(pts) > 1:
                d.line(pts, fill=(120, 230, 160))
            for b in mu["beats"]:
                d.line([(X(b), y + 2), (X(b), y + 10)], fill=(200, 200, 200))
            for b in mu["strong_beats"]:
                d.line([(X(b), y + 2), (X(b), y + 18)], fill=(255, 255, 255), width=2)
            for s0, s1 in res.get("silences", []):
                d.rectangle([X(s0), y + row - 12, X(s1), y + row - 8], fill=(90, 90, 90))
        elif r == "speech":
            for wd in res["speech"]["words"]:
                d.rectangle([X(wd["start"]), y + 30, max(X(wd["start"]) + 1, X(wd["end"])), y + 50], outline=(255, 210, 120))
            for p in res["speech"].get("phrases", []):
                d.text((X(p["start"]), y + 55), p["text"][:30], fill=(255, 210, 120))
        y += row
    d.text((10, H - 22), "", fill=(0, 0, 0))
    im.save(out_png)
    return out_png


# ------------------------------------------------------------------ main

def analyze_file(path, a):
    info = probe(path)
    if info is None:
        die(f"can't read {path}")
    is_video = info.get("has_video") and Path(path).suffix.lower() not in AUDIO_EXT
    res = {"file": str(path), "name": Path(path).name, "duration": round(info["duration"], 3)}
    if is_video:
        src_fps = float(info.get("fps") or 25)
        fps = src_fps if info["duration"] <= 180 else min(src_fps, 12.0)
        res.update({"width": info["width"], "height": info["height"], "fps": round(src_fps, 3), "analysis_fps": round(fps, 3)})
        # shots
        cuts, method = [], ""
        if have("scenedetect"):
            try:
                cuts, method = shots_scenedetect(path, a.scene_threshold)
            except Exception as e:
                warn(f"PySceneDetect failed on {Path(path).name} ({e}); using FFmpeg")
        if not method:
            cuts, method = shots_ffmpeg(path)
        res["shot_method"] = method
        # motion
        frames, _ = decode_gray(path, fps, ANALYSIS_W)
        cur = motion_curves(frames, fps, not a.no_flow)
        t = [round(i / fps, 4) for i in range(len(frames))]
        cuts, notes = refine_cuts([c for c in cuts if 0.2 < c < info["duration"] - 0.2], t, cur, fps)
        res["shot_notes"] = notes
        bounds = [0.0] + cuts + [info["duration"]]
        # zero the measurements across shot changes so cuts don't read as motion
        for c in bounds[1:-1]:
            k = int(round(c * fps))
            for key in ("diff", "gx", "gy", "zoom", "resid", "mag"):
                for j in (k - 1, k, k + 1):
                    if 0 <= j < len(cur[key]):
                        cur[key][j] = cur[key][j - 1] if j > 0 and j != k else 0.0
        res["motion"] = {"t": t, "flow": cur["flow"],
                         **{k: [round(float(v), 4) for v in cur[k]] for k in ("diff", "mag", "resid", "gx", "gy", "zoom")}}
        shots = []
        for i in range(len(bounds) - 1):
            s0, s1 = bounds[i], bounds[i + 1]
            idx = [j for j, tt in enumerate(t) if s0 + 1.5 / fps <= tt < s1 - 0.5 / fps]
            ev = shot_events([t[j] for j in idx], [cur["diff"][j] for j in idx], fps)
            cam, speed = describe_camera([cur["gx"][j] for j in idx], [cur["gy"][j] for j in idx],
                                         [cur["zoom"][j] for j in idx]) if cur["flow"] else ("unknown", 0)
            # direction at the start and end (for carrying motion across a cut)
            def end_dir(js):
                if not cur["flow"] or not js:
                    return None
                c, _ = describe_camera([cur["gx"][j] for j in js], [cur["gy"][j] for j in js], [cur["zoom"][j] for j in js])
                return c
            k = max(1, int(fps * 0.4))
            shots.append({"n": i + 1, "start": round(s0, 3), "end": round(s1, 3), "dur": round(s1 - s0, 3),
                          "events": ev, "camera": cam, "camera_speed": speed,
                          "enter_motion": end_dir(idx[:k]), "exit_motion": end_dir(idx[-k:])})
        res["shots"] = shots
        res["warp_hints"] = warp_hints(t, cur["resid"], cur["mag"], fps, [(s["start"], s["end"]) for s in shots]) if cur["flow"] else []
    else:
        res["shots"], res["warp_hints"] = [], []
        res["motion"] = {"t": [], "flow": False, "diff": [], "mag": [], "resid": [], "gx": [], "gy": [], "zoom": []}
        fps = 25.0
    # audio
    has_audio = info.get("has_audio")
    wav = extract_wav(path) if has_audio else None
    if wav:
        try:
            res["silences"] = silences(path)
            res["music"] = music_analysis(wav)
            if a.speech != "off":
                sp = speech_analysis(path, wav, a.speech, a.model, a.language, a.model_dir)
                if sp.get("available"):
                    sp["phrases"] = phrases(sp["words"])
                res["speech"] = sp
            else:
                res["speech"] = {"available": False, "reason": "--speech off"}
        finally:
            os.unlink(wav)
    else:
        res["silences"], res["music"], res["speech"] = [], {"available": False, "reason": "no audio"}, {"available": False, "reason": "no audio"}
    # candidates
    beats = res["music"].get("beats", []) if res["music"].get("available") else []
    strong = res["music"].get("strong_beats", []) if res["music"].get("available") else []
    phr = res["speech"].get("phrases", []) if res["speech"].get("available") else []
    words = res["speech"].get("words", []) if res["speech"].get("available") else []
    for sh in res["shots"]:
        sh["in_candidates"], sh["out_candidates"] = candidates_for_shot(sh, sh["events"], res.get("fps", fps), beats, strong, phr, words)
    res["avoid"] = ([{"start": w["start"], "end": w["end"], "why": f"mid-word \"{w['w']}\""} for w in words] +
                    [{"start": h["start"], "end": h["end"], "why": "warp hint (check)"} for h in res["warp_hints"]])
    return res


def write_md(res, md):
    L = [f"# {res['name']}", ""]
    if res.get("width"):
        L.append(f"{res['width']}x{res['height']}, {res['fps']} fps, {res['duration']} s. Shots by {res['shot_method']}.")
    else:
        L.append(f"audio, {res['duration']} s")
    mu, sp = res.get("music", {}), res.get("speech", {})
    L.append(f"Music: {'tempo ' + str(mu['tempo']) + ' bpm, ' + str(len(mu['beats'])) + ' beats' if mu.get('available') else mu.get('reason')}. "
             f"Speech: {str(len(sp['words'])) + ' words (' + sp['engine'] + ')' if sp.get('available') else sp.get('reason')}. "
             f"Silences: {len(res.get('silences', []))}.")
    if res.get("shot_notes"):
        L += ["", "Shot changes checked against motion: " + "; ".join(res["shot_notes"]) + "."]
    if res["shots"]:
        L += ["", "| shot | in–out (s) | dur | motion | camera | starts | peaks | settles | enter → exit |", "|---|---|---|---|---|---|---|---|---|"]
        for s in res["shots"]:
            e = s["events"]
            L.append(f"| S{s['n']:02d} | {s['start']:.2f}–{s['end']:.2f} | {s['dur']:.2f} | {e['class']} | {s['camera']} | "
                     f"{', '.join(f'{x:.2f}' for x in e['starts']) or '–'} | {', '.join(f'{x:.2f}' for x in e['peaks']) or '–'} | "
                     f"{', '.join(f'{x:.2f}' for x in e['settles']) or '–'} | {s['enter_motion']} → {s['exit_motion']} |")
        L += ["", "## Cut candidates (source time)"]
        for s in res["shots"]:
            L.append(f"- **S{s['n']:02d}** in: " + "; ".join(f"{c['t']:.2f} ({c['why']})" for c in s["in_candidates"]))
            L.append("  out: " + "; ".join(f"{c['t']:.2f} ({c['why']})" for c in s["out_candidates"]))
    if res["warp_hints"]:
        L += ["", "## Warp hints (change the motion doesn't explain; check in dense strips: morph, warp, pop or a missed cut)"]
        L += [f"- {h['start']:.2f}–{h['end']:.2f} s, peak {h['peak']:.2f}, score {h['score']}" for h in res["warp_hints"]]
    if sp.get("available") and sp.get("phrases"):
        L += ["", "## Phrases"] + [f"- {p['start']:.2f}–{p['end']:.2f}: {p['text']}" for p in sp["phrases"]]
    Path(md).write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", help="output folder (default: _social/analysis beside the first input)")
    ap.add_argument("--speech", default="auto", choices=["auto", "off", "faster-whisper", "whisperx", "whisper"])
    ap.add_argument("--model", default=None, help="Whisper model size (tiny, base, small, medium, large-v3); "
                                                  "default: the one setup_speech.py saved, else small")
    ap.add_argument("--model-dir", default=None, help="folder holding Whisper models (default: setup_speech.py's)")
    ap.add_argument("--language", default=None)
    ap.add_argument("--no-flow", action="store_true", help="skip optical flow (faster; no camera direction or warp hints)")
    ap.add_argument("--scene-threshold", type=float, default=27.0)
    a = ap.parse_args()
    try:
        from setup_speech import load_config
        cfg = load_config()
    except Exception:
        cfg = {}
    a.model = a.model or cfg.get("model") or "small"
    a.model_dir = a.model_dir or cfg.get("model_dir")
    if not shutil.which("ffmpeg"):
        die("ffmpeg is needed")
    files = []
    for p in a.inputs:
        p = Path(p)
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in VIDEO_EXT | AUDIO_EXT and "_social" not in f.parts)
        elif p.exists():
            files.append(p)
        else:
            warn(f"missing: {p}")
    if not files:
        die("no video or audio files found")
    root = Path(a.inputs[0])
    out = Path(a.out) if a.out else (root if root.is_dir() else root.parent) / "_social" / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    have_flow = have("cv2")
    if not have_flow and not a.no_flow:
        warn("OpenCV not installed (pip install opencv-python-headless): no camera direction or warp hints")
    if not have("scenedetect"):
        warn("PySceneDetect not installed (pip install scenedetect): using FFmpeg's scene score")
    if not have("librosa"):
        warn("librosa not installed (pip install librosa): no beats or energy; silences only")
    summary = []
    for f in files:
        print(f"analysing {f.name} …", file=sys.stderr)
        res = analyze_file(f, a)
        stem = re.sub(r"[^\w\-]+", "_", f.stem)
        (out / f"{stem}.json").write_text(json.dumps(res), encoding="utf-8")
        write_md(res, out / f"{stem}.md")
        draw_timeline(f, res, out / f"{stem}_timeline.png")
        summary.append({"file": str(f), "json": str(out / f"{stem}.json"), "shots": len(res["shots"]),
                        "warp_hints": len(res["warp_hints"]),
                        "music": res["music"].get("available"), "speech": res["speech"].get("available"),
                        "speech_note": None if res["speech"].get("available") else res["speech"].get("reason")})
    (out / "index.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()

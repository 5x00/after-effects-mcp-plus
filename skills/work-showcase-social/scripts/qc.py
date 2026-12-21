#!/usr/bin/env python3
"""Check finished outputs against a platform preset and pull frames for a visual review.

    python3 qc.py --platform ig-reel _social/ig-reel/reel_9x16.mp4
    python3 qc.py --platform ig-carousel _social/ig-carousel        # a folder of slides

For each video: codec, pixel format, size, frame rate, square pixels, duration limits, audio,
black frames and loudness. Writes first-frame, 1-second and contact-sheet images to <dir>/qc/
so the hook frame and text placement can be checked by eye. Exit code 1 if anything FAILs.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ffmpeg_stderr, get_preset, need_ffmpeg, probe, run_ffmpeg, tile_images  # noqa: E402

RESULTS = []


def report(level, name, msg):
    RESULTS.append((level, name, msg))
    print(f"  {level:<4} {name}: {msg}")


def check_video(path, preset, slide=False):
    name = path.name
    info = probe(path)
    if not info or not info.get("has_video"):
        report("FAIL", name, "unreadable")
        return
    W, H = preset["width"], preset["height"]
    (report("PASS", name, f"{W}x{H}") if (info["width"], info["height"]) == (W, H)
     else report("FAIL", name, f"size {info['width']}x{info['height']}, expected {W}x{H}"))
    (report("PASS", name, "h264") if info.get("vcodec") == "h264"
     else report("FAIL", name, f"codec {info.get('vcodec')}, expected h264"))
    (report("PASS", name, "yuv420p") if info.get("pix_fmt") == "yuv420p"
     else report("FAIL", name, f"pix_fmt {info.get('pix_fmt')}, expected yuv420p"))
    if info.get("sar") not in ("1:1", "0:1", None, "N/A"):
        report("FAIL", name, f"non-square pixels (SAR {info['sar']})")
    fps = info.get("fps") or 0
    if fps > preset.get("max_fps", 60) + 0.01:
        report("FAIL", name, f"{fps} fps exceeds {preset.get('max_fps')}")
    elif abs(fps - preset.get("fps", 30)) > 0.5:
        report("WARN", name, f"{fps} fps (preset {preset.get('fps')})")
    dur = info.get("duration") or 0
    if slide:
        lim = preset.get("max_slide_video_dur", 60)
        if lim == 0:
            report("FAIL", name, f"{preset['name']} posts can't hold video")
        else:
            (report("PASS", name, f"{dur:.1f}s") if dur <= lim else report("FAIL", name, f"{dur:.1f}s > {lim}s"))
    else:
        lo, hi = preset.get("min_dur", 0), preset.get("max_dur", 1e9)
        if not (lo <= dur <= hi):
            report("FAIL", name, f"duration {dur:.1f}s outside {lo}-{hi}s")
        else:
            rec = preset.get("rec_dur")
            if rec and not (rec[0] <= dur <= rec[1]):
                report("WARN", name, f"duration {dur:.1f}s (recommended {rec[0]}-{rec[1]}s)")
            else:
                report("PASS", name, f"duration {dur:.1f}s")
    if not info.get("has_audio"):
        report("WARN", name, "no audio track (some uploaders reject this)")
    elif info.get("acodec") != "aac":
        report("WARN", name, f"audio codec {info.get('acodec')}, aac preferred")
    err = ffmpeg_stderr(["-i", str(path), "-an", "-vf", "blackdetect=d=0.1:pix_th=0.05", "-f", "null", "-"])
    blacks = re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", err)
    if blacks:
        spans = ", ".join(f"{float(s):.2f}-{float(e):.2f}s" for s, e in blacks[:5])
        lvl = "FAIL" if float(blacks[0][0]) < 0.05 else "WARN"
        report(lvl, name, f"black frames at {spans}" + (" (opens on black)" if lvl == "FAIL" else ""))
    if info.get("has_audio"):
        err = ffmpeg_stderr(["-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"])
        m = re.findall(r"I:\s+(-?[0-9.]+|-inf) LUFS", err)
        if m:
            val = m[-1]
            if val == "-inf" or float(val) < -60:
                report("INFO", name, "audio is silent (add music/trending audio at upload, or in the plan)")
            elif not (-17 <= float(val) <= -11):
                report("WARN", name, f"loudness {val} LUFS (aim for about -14)")
            else:
                report("PASS", name, f"loudness {val} LUFS")
    qc = path.parent / "qc"
    qc.mkdir(exist_ok=True)
    run_ffmpeg(["-i", str(path), "-frames:v", "1", "-q:v", "2", str(qc / f"{path.stem}_0s.jpg")])
    if dur > 1.2:
        run_ffmpeg(["-ss", "1.0", "-i", str(path), "-frames:v", "1", "-q:v", "2", str(qc / f"{path.stem}_1s.jpg")])
    n = 12
    shots = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = qc / f".{path.stem}_{i:02d}.jpg"
        run_ffmpeg(["-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", "-q:v", "3", str(p)])
        shots.append(p)
    tile_images(shots, qc / f"{path.stem}_sheet.jpg", cols=6 if H >= W else 4, thumb_w=240 if H >= W else 360)
    for p in shots:
        p.unlink(missing_ok=True)
    print(f"  review frames: {qc}/{path.stem}_0s.jpg, _1s.jpg, _sheet.jpg")


def check_image(path, preset):
    info = probe(path) or {}
    W, H = preset["width"], preset["height"]
    if (info.get("width"), info.get("height")) == (W, H):
        report("PASS", path.name, f"{W}x{H}")
    else:
        report("FAIL", path.name, f"size {info.get('width')}x{info.get('height')}, expected {W}x{H}")
    if path.stat().st_size > 30 * 1024 * 1024:
        report("FAIL", path.name, "image over 30 MB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform", required=True)
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args()
    need_ffmpeg()
    preset = get_preset(a.platform)
    for raw in a.paths:
        p = Path(raw).resolve()
        if p.is_dir():
            slides = sorted(x for x in p.iterdir() if re.match(r"^\d{2}_", x.name)
                            and x.suffix.lower() in (".jpg", ".jpeg", ".png", ".mp4"))
            print(f"{p.name}: {len(slides)} slides")
            mx = preset.get("max_slides", 20)
            (report("PASS", p.name, f"{len(slides)} slides") if 2 <= len(slides) <= mx
             else report("FAIL", p.name, f"{len(slides)} slides (allowed 2-{mx})"))
            for s in slides:
                check_video(s, preset, slide=True) if s.suffix.lower() == ".mp4" else check_image(s, preset)
        elif p.exists():
            print(p.name)
            if p.suffix.lower() in (".jpg", ".jpeg", ".png"):
                check_image(p, preset)
            else:
                check_video(p, preset)
        else:
            report("FAIL", raw, "not found")
    fails = sum(1 for r in RESULTS if r[0] == "FAIL")
    warns = sum(1 for r in RESULTS if r[0] == "WARN")
    print(f"\n{fails} fail, {warns} warn")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

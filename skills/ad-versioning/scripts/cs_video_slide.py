#!/usr/bin/env python3
"""Composite live footage into a Carousel Studio slide rendered as layers by cs_layers.mjs.

    python3 cs_video_slide.py --layers <dir> --clip v1=clip_a.mp4 [--clip v2=clip_b.mp4 ...] \\
        [--dur 6] [--fps 30] --out slide.mp4

Each clip fills its card (cover-crop to the card's shape), gets the card's rounded corners and tilt,
and sits between the slide's base layer and its "over" layer (folders, cursors, chips stay on top).
Clips shorter than the slide loop. The result is an H.264 MP4 with a silent AAC track.
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die, even, fnum, need_ffmpeg, probe, run_ffmpeg  # noqa: E402


def rounded_mask(w, h, radii, out):
    """Grey mask (255 inside) of a w x h rectangle with per-corner radii [tl, tr, br, bl], anti-aliased."""
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * 4
    tl, tr, br, bl = [max(0.0, min(float(r), w / 2, h / 2)) for r in radii]
    if not any((tl, tr, br, bl)):
        run_ffmpeg(["-f", "lavfi", "-i", f"color=c=white:s={w}x{h}:d=1", "-vf", "format=gray",
                    "-frames:v", "1", str(out)])
        return out
    R = (f"if(lt(X,{w / 2}),if(lt(Y,{h / 2}),{fnum(tl)},{fnum(bl)}),"
         f"if(lt(Y,{h / 2}),{fnum(tr)},{fnum(br)}))")
    dx = f"max(max({R}-X,X-({w - 1}-{R})),0)"
    dy = f"max(max({R}-Y,Y-({h - 1}-{R})),0)"
    expr = f"255*clip({R}+0.5-hypot({dx},{dy}),0,1)"
    run_ffmpeg(["-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:d=1", "-vf", f"format=gray,geq=lum='{expr}'",
                "-frames:v", "1", str(out)])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--layers", required=True)
    ap.add_argument("--clip", action="append", default=[], help="<data-video id>=<video file>")
    ap.add_argument("--dur", type=float)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=15, help="H.264 quality (lower = better; platforms re-compress)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    need_ffmpeg()
    L = Path(a.layers)
    geo = {g["id"]: g for g in json.loads((L / "geometry.json").read_text())}
    clips = dict(c.split("=", 1) for c in a.clip)
    missing = set(geo) - set(clips)
    if missing:
        die(f"no clip given for card(s): {', '.join(sorted(missing))}")
    base = probe(L / "base.png")
    W, H = base["width"], base["height"]
    durs = [probe(p)["duration"] or 0 for p in clips.values()]
    dur = a.dur or max(durs)

    args = ["-loop", "1", "-framerate", str(a.fps), "-t", fnum(dur), "-i", str(L / "base.png")]
    graph, cur = [f"[0:v]format=rgba[b0]"], "[b0]"
    idx = 1
    for n, (vid, g) in enumerate(geo.items()):
        w, h = even(g["w"]), even(g["h"])
        mask = rounded_mask(w, h, g.get("radii") or g["radius"], L / f"mask_{vid}.png")
        args += ["-stream_loop", "-1", "-t", fnum(dur), "-i", clips[vid],
                 "-loop", "1", "-framerate", str(a.fps), "-t", fnum(dur), "-i", str(mask)]
        ci, mi = idx, idx + 1
        idx += 2
        ang = math.radians(g["angle"])
        ow = even(abs(w * math.cos(ang)) + abs(h * math.sin(ang)) + 4)
        oh = even(abs(w * math.sin(ang)) + abs(h * math.cos(ang)) + 4)
        x, y = int(round(g["cx"] - ow / 2)), int(round(g["cy"] - oh / 2))
        graph.append(f"[{ci}:v]fps={a.fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                     f"setsar=1,format=rgba[c{n}]")
        graph.append(f"[{mi}:v]format=gray,scale={w}:{h}[m{n}]")
        graph.append(f"[c{n}][m{n}]alphamerge"
                     + (f",rotate={fnum(ang)}:c=none:ow={ow}:oh={oh}" if g["angle"] else "") + f"[r{n}]")
        graph.append(f"{cur}[r{n}]overlay={x}:{y}:format=auto[b{n + 1}]")
        cur = f"[b{n + 1}]"
    args += ["-loop", "1", "-framerate", str(a.fps), "-t", fnum(dur), "-i", str(L / "over.png")]
    graph.append(f"{cur}[{idx}:v]overlay=0:0:format=auto,format=yuv420p,setsar=1[v]")
    graph.append("anullsrc=r=48000:cl=stereo[a]")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(args + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-t", fnum(dur),
                       "-r", str(a.fps), "-c:v", "libx264", "-crf", str(a.crf), "-preset", "veryfast",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                       str(out)])
    print(f"video slide: {out} ({dur:.1f}s, {W}x{H})")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

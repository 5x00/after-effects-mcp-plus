#!/usr/bin/env python3
"""Render one platform edit from a JSON edit plan.

    python3 render_video.py path/to/plan.json            # full render
    python3 render_video.py path/to/plan.json --stills   # storyboard preview only (fast)
    python3 render_video.py path/to/plan.json --force    # ignore cached segments

Outputs (next to plan["output"], which has no extension):
    <output>.mp4          final, text burned in (or the only version if there is no text)
    <output>_clean.mp4    same edit without text (only when the plan has text)
    <output>.ass / .srt   editable overlay + caption file (LinkedIn accepts the .srt)
    <output>_cover.jpg    when plan["cover_at"] is set
    work/<stem>/          cached segments, assembly, storyboard.jpg

Segments are cached by a hash of their beat, so changing only text or audio re-renders in seconds.
See references/plan-schema.md for the plan format.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CACHE_VERSION, die, even, fnum, get_preset, load_json, need_ffmpeg, probe,  # noqa: E402
                    render_segment, run_ffmpeg, save_json, stable_hash, tile_images, warn)
from brandkit import (TextStyles, brand_dir_from, color_value, cue_plain_text, ground_image,  # noqa: E402
                      load_brand, logo_overlay_args, logo_png, write_srt)


def resolve_root(plan_path, plan):
    base = Path(plan_path).resolve().parent
    return (base / plan.get("root", ".")).resolve()


def timeline(beats, durs):
    """Start time of each beat on the output timeline, accounting for transitions."""
    starts, t = [], 0.0
    for i, b in enumerate(beats):
        tr = float((b.get("transition") or {}).get("dur", 0)) if i else 0.0
        t = t - tr if i else 0.0
        starts.append(t)
        t += durs[i]
    return starts, t


def check_plan(plan, preset):
    beats = plan.get("beats") or die("plan has no beats")
    for i, b in enumerate(beats, 1):
        if "dur" not in b:
            die(f"beat {i} has no 'dur'")
        tr = b.get("transition")
        if tr and i > 1 and float(tr.get("dur", 0)) >= min(float(b["dur"]), float(beats[i - 2]["dur"])):
            die(f"beat {i}: transition is as long as a neighbouring beat")
    durs = [float(b["dur"]) for b in beats]
    _, total = timeline(beats, durs)
    lo, hi = preset.get("min_dur", 0), preset.get("max_dur", 1e9)
    if total < lo or total > hi:
        warn(f"edit runs {total:.1f}s; {preset['name']} allows {lo}-{hi}s")
    rec = preset.get("rec_dur")
    if rec and not (rec[0] <= total <= rec[1]):
        warn(f"edit runs {total:.1f}s; recommended for {preset['name']} is {rec[0]}-{rec[1]}s")
    for c in plan.get("text", []):
        words = len(cue_plain_text(c).split())
        need = 1.0 + 0.3 * words
        if float(c["end"]) - float(c["start"]) < need - 0.05:
            warn(f"text '{cue_plain_text(c)[:40]}' is on screen {float(c['end']) - float(c['start']):.1f}s; "
                 f"~{need:.1f}s needed to read {words} words")
        if float(c["end"]) > total + 0.05:
            warn(f"text '{cue_plain_text(c)[:40]}' ends after the edit ({total:.1f}s)")
    return total


def end_card_beat(plan, brand):
    """The brand end card as a synthetic last beat, if the plan or the brand's video.json asks for one."""
    want = plan.get("end_card", brand["video"]["end_card"].get("enabled", False))
    if not want:
        return None
    spec = dict(brand["video"]["end_card"])
    if isinstance(want, dict):
        spec.update(want)
    text = spec.get("text") or brand.get("cta") or brand.get("handle") or brand.get("name")
    return {"type": "end_card", "dur": float(spec.get("duration", 2.5)), "surface": spec.get("surface", "dark"),
            "text": text, "handle": spec.get("handle", brand.get("handle") if text != brand.get("handle") else None),
            "logo": spec.get("logo", True), "transition": spec.get("transition", {"type": "fade", "dur": 0.4})}


def render_end_card(beat, brand, W, H, fps, safe, work, out_path, still=False):
    surface = beat.get("surface", "dark")
    bg = color_value(brand, surface if surface not in ("dark", "light") else None,
                     brand["c"]["dark"] if surface != "light" else brand["c"]["light"])
    surf = "light" if surface == "light" or (surface not in ("dark",) and _is_light(bg)) else "dark"
    st = TextStyles(brand, W, H, safe, "overlay", surf)
    dur = float(beat["dur"])
    ground = ground_image(brand, bg, W, H, Path(work) / f"ground_{bg.lstrip('#')}_{W}x{H}.png")
    args = ["-loop", "1", "-framerate", str(fps), "-t", fnum(dur), "-i", str(ground)]
    logo = logo_png(brand, surf, min(W, H) * 0.22, work / "logo") if beat.get("logo", True) else None
    graph = "[0:v]null[base]"
    if logo:
        args += ["-i", str(logo)]
        graph = ("[0:v]null[bg];[1:v]format=rgba[lg];"
                 f"[bg][lg]overlay=(W-w)/2:(H-h)/2-{int(H * 0.08)}:format=auto[base]")
    cues = []
    if beat.get("text"):
        cues.append({"start": 0, "end": dur + 1, "style": "Body", "text": beat["text"],
                     "an": 5, "pos": [W // 2, int(H * 0.5 + (H * 0.08 if logo else 0))]})
    if beat.get("handle"):
        cues.append({"start": 0, "end": dur + 1, "style": "Meta", "text": beat["handle"],
                     "an": 2, "pos": [W // 2, H - st.margins[3]], "fade": False})
    ass = work / "end_card.ass"
    st.write_ass(ass, cues)
    graph += f";[base]{st.filter(ass.name)},format=yuv420p,setsar=1,fps={fps}[v]"
    if still:
        run_ffmpeg(args + ["-filter_complex", graph, "-map", "[v]", "-ss", fnum(dur / 2), "-frames:v", "1",
                           "-q:v", "2", str(Path(out_path).resolve())], cwd=str(work))
        return out_path
    graph += ";anullsrc=r=48000:cl=stereo[a]"
    run_ffmpeg(args + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", fnum(dur), "-r", fps,
                       "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(Path(out_path).resolve())],
               cwd=str(work))
    return out_path


def _is_light(hexc):
    from brandkit import _lum
    return _lum(hexc) > 0.4


def render_segments(plan, root, work, W, H, fps, force, brand, safe):
    paths = []
    for i, b in enumerate(plan["beats"], 1):
        key = stable_hash({"b": b, "W": W, "H": H, "fps": fps, "root": str(root), "v": CACHE_VERSION,
                           "brand": stable_hash(brand) if b.get("type") == "end_card" else None})
        seg = work / f"seg_{i:02d}_{key}.mp4"
        if force or not seg.exists():
            for old in work.glob(f"seg_{i:02d}_*.mp4"):
                old.unlink()
            tmp = seg.with_name(".tmp_" + seg.name)
            if b.get("type") == "end_card":
                print(f"  segment {i}/{len(plan['beats'])}: brand end card {b['dur']}s")
                render_end_card(b, brand, W, H, fps, safe, work, tmp)
            else:
                print(f"  segment {i}/{len(plan['beats'])}: {Path(str(b.get('src'))).name} "
                      f"[{(b.get('framing') or {}).get('mode', 'crop')}] {b['dur']}s")
                render_segment(b, W, H, fps, root, tmp)
            tmp.replace(seg)  # only a finished segment lands in the cache
        paths.append(seg)
    return paths


def assemble(plan, segs, work, fps):
    beats = plan["beats"]
    durs = [probe(s)["duration"] for s in segs]
    key = stable_hash({"segs": [s.name for s in segs], "tr": [b.get("transition") for b in beats]})
    out = work / f"assembled_{key}.mp4"
    if out.exists():
        return out, durs
    for old in list(work.glob("assembled_*.mp4")) + list(work.glob(".tmp_*")):
        old.unlink()
    if not any(b.get("transition") for b in beats[1:]):
        lst = work / "concat.txt"
        lst.write_text("".join(f"file '{s.name}'\n" for s in segs), encoding="utf-8")
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst.name, "-c", "copy", ".tmp_" + out.name],
                   cwd=str(work))
        (work / (".tmp_" + out.name)).replace(out)
        return out, durs
    args, graph = [], []
    for k, s in enumerate(segs):
        args += ["-i", s.name]
        # one shared timebase, otherwise xfade refuses inputs that came out of concat
        graph.append(f"[{k}:v]settb=AVTB,setpts=PTS-STARTPTS[iv{k}]")
        graph.append(f"[{k}:a]asetpts=PTS-STARTPTS[ia{k}]")
    cur_v, cur_a, length = "[iv0]", "[ia0]", durs[0]
    for k in range(1, len(segs)):
        tr = beats[k].get("transition")
        nv, na = f"[v{k}]", f"[a{k}]"
        if tr:
            T = float(tr.get("dur", 0.3))
            graph.append(f"{cur_v}[iv{k}]xfade=transition={tr.get('type', 'fade')}:duration={fnum(T)}"
                         f":offset={fnum(length - T)}{nv}")
            graph.append(f"{cur_a}[ia{k}]acrossfade=d={fnum(T)}{na}")
            length += durs[k] - T
        else:
            graph.append(f"{cur_v}{cur_a}[iv{k}][ia{k}]concat=n=2:v=1:a=1{nv}{na}")
            length += durs[k]
        cur_v, cur_a = nv, na
    run_ffmpeg(args + ["-filter_complex", ";".join(graph), "-map", cur_v, "-map", cur_a, "-r", fps,
                       "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", ".tmp_" + out.name], cwd=str(work))
    (work / (".tmp_" + out.name)).replace(out)
    return out, durs


def audio_args(plan, root, length):
    """Extra inputs and filter for the final audio mix. Input 0 is the assembled edit."""
    au = plan.get("audio") or {}
    has_src = any(b.get("audio") for b in plan["beats"])
    music = au.get("music")
    loud = float(au.get("loudness", -14))
    fade_out = float(au.get("fade_out", 1.5))
    if not music:
        if has_src:
            return [], f"[0:a]loudnorm=I={fnum(loud)}:TP=-1.5:LRA=11[aout]"
        return [], "[0:a]anull[aout]"
    mp = Path(music)
    mp = mp if mp.is_absolute() else root / mp
    if not mp.exists():
        die(f"music not found: {mp}")
    extra = []
    if au.get("music_in"):
        extra += ["-ss", fnum(au["music_in"])]
    extra += ["-i", str(mp)]
    m = (f"[1:a]atrim=0:{fnum(length)},asetpts=PTS-STARTPTS,aresample=48000,"
         f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
         f"volume={fnum(au.get('music_gain_db', 0))}dB,afade=t=in:d=0.15,"
         f"afade=t=out:st={fnum(max(0, length - fade_out))}:d={fnum(fade_out)}[m]")
    if has_src:
        s = f"[0:a]volume={fnum(au.get('source_gain_db', 0))}dB[s]"
        mix = "[s][m]amix=inputs=2:duration=first:normalize=0"
        return extra, f"{m};{s};{mix},loudnorm=I={fnum(loud)}:TP=-1.5:LRA=11[aout]"
    return extra, f"{m};[m]loudnorm=I={fnum(loud)}:TP=-1.5:LRA=11,apad[aout]"


def finalize(plan, root, assembled, total, out_base, W, H, safe, brand, styles, work):
    out_dir = out_base.parent
    cues = plan.get("text", [])
    extra, afilter = audio_args(plan, root, total)
    common_out = ["-map", "[aout]", "-t", fnum(total), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                  "-ac", "2", "-movflags", "+faststart"]
    clean = out_dir / (out_base.name + ("_clean.mp4" if cues else ".mp4"))
    wm = dict(brand["video"]["watermark"])
    if isinstance(plan.get("watermark"), dict):
        wm.update(plan["watermark"])
    elif plan.get("watermark") is not None:
        wm["enabled"] = bool(plan["watermark"])
    # surface: what the logo sits on. "dark" (default) uses the light logo variant, "light" the dark one
    logo = logo_png(brand, wm.get("surface", "dark"), min(W, H) * wm.get("width", 110) / 1080.0, work / "logo") \
        if wm.get("enabled") else None
    if logo:
        # watermark: the logo goes on the end card's beats too, but not over the end card itself
        margin = styles.margins[0] if "left" in wm.get("position", "") else styles.margins[1]
        has_end = plan["beats"][-1].get("type") == "end_card"
        until = total - float(plan["beats"][-1]["dur"]) if has_end else None
        vgraph = "[0:v]null[base];" + logo_overlay_args(logo, W, H, min(W, H) * wm.get("width", 110) / 1080.0,
                                                        wm.get("position", "top-left"), margin,
                                                        float(wm.get("opacity", 0.85)), until)
        afilter_w = afilter.replace("[1:a]", "[2:a]")   # music moves to input 2 behind the logo
        run_ffmpeg(["-i", str(assembled), "-i", str(logo)] + extra + ["-filter_complex", vgraph + ";" + afilter_w,
                   "-map", "[vo]", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
                   + common_out + [str(clean)])
    else:
        run_ffmpeg(["-i", str(assembled)] + extra + ["-filter_complex", afilter, "-map", "0:v", "-c:v", "copy"]
                   + common_out + [str(clean)])
    outputs = [clean]
    if cues:
        ass = out_dir / (out_base.name + ".ass")
        styles.write_ass(ass, cues)
        write_srt(out_dir / (out_base.name + ".srt"), cues)
        final = out_dir / (out_base.name + ".mp4")
        run_ffmpeg(["-i", str(clean), "-vf", styles.filter(ass.name), "-map", "0:v",
                    "-map", "0:a", "-c:v", "libx264", "-profile:v", "high", "-crf", "18",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy",
                    "-movflags", "+faststart", final.name], cwd=str(out_dir))
        outputs.insert(0, final)
    if plan.get("cover_at") is not None:
        cover = out_dir / (out_base.name + "_cover.jpg")
        run_ffmpeg(["-ss", fnum(plan["cover_at"]), "-i", str(clean), "-frames:v", "1", "-q:v", "2", str(cover)])
        outputs.append(cover)
    return outputs


def storyboard(plan, root, work, W, H, fps, safe, brand, styles):
    """One still per beat (at its midpoint) with the text that is on screen then."""
    beats = plan["beats"]
    durs = [float(b["dur"]) for b in beats]
    starts, _ = timeline(beats, durs)
    stills = []
    for i, b in enumerate(beats, 1):
        mid = durs[i - 1] / 2
        raw = work / f"sb_{i:02d}_raw.jpg"
        if b.get("type") == "end_card":
            render_end_card(b, brand, W, H, fps, safe, work, raw, still=True)
        else:
            render_segment(b, W, H, fps, root, raw, still_at=mid)
        t = starts[i - 1] + mid
        cues = [c for c in plan.get("text", []) if float(c["start"]) <= t < float(c["end"])]
        cues.append({"start": 0, "end": 10, "style": "Counter", "text": f"#{i}  t={t:.1f}s", "fade": False})
        ass_name = f"sb_{i:02d}.ass"
        styles.write_ass(work / ass_name, [dict(c, start=0, end=10, fade=False) for c in cues])
        out = work / f"sb_{i:02d}.jpg"
        run_ffmpeg(["-loop", "1", "-t", "1", "-i", raw.name, "-vf", styles.filter(ass_name),
                    "-frames:v", "1", "-q:v", "3", out.name], cwd=str(work))
        stills.append(out)
    sheet = work / "storyboard.jpg"
    tile_images(stills, sheet, cols=min(len(stills), 6 if H >= W else 4), thumb_w=300 if H >= W else 420)
    return sheet


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--stills", action="store_true", help="only render a storyboard preview")
    ap.add_argument("--force", action="store_true", help="re-render all segments")
    a = ap.parse_args()
    need_ffmpeg()
    plan = load_json(a.plan)
    preset = get_preset(plan.get("platform") or die("plan needs 'platform'"))
    if preset["kind"] != "video":
        die(f"{preset['name']} is a carousel preset; use carousel.py")
    W, H = int(plan.get("width", preset["width"])), int(plan.get("height", preset["height"]))
    fps = int(plan.get("fps", preset["fps"]))
    safe = preset["safe"]
    root = resolve_root(a.plan, plan)
    out_base = Path(plan.get("output") or die("plan needs 'output'"))
    out_base = out_base if out_base.is_absolute() else root / out_base
    out_base = out_base.with_suffix("") if out_base.suffix == ".mp4" else out_base
    work = out_base.parent / "work" / out_base.name
    work.mkdir(parents=True, exist_ok=True)
    brand = load_brand(brand_dir_from(plan.get("brand"), root))
    if brand["slug"]:
        print(f"brand: {brand['name'] or brand['slug']} ({brand['dir']})")
    styles = TextStyles(brand, W, H, safe, "overlay", "footage")
    ec = end_card_beat(plan, brand)
    if ec:
        plan["beats"] = [b for b in plan["beats"] if b.get("type") != "end_card"] + [ec]
    total = check_plan(plan, preset)

    if a.stills:
        sheet = storyboard(plan, root, work, W, H, fps, safe, brand, styles)
        print(f"storyboard: {sheet}")
        return
    print(f"rendering {preset['name']} {W}x{H}@{fps} ({len(plan['beats'])} beats, ~{total:.1f}s)")
    segs = render_segments(plan, root, work, W, H, fps, a.force, brand, safe)
    assembled, durs = assemble(plan, segs, work, fps)
    _, total = timeline(plan["beats"], durs)
    outputs = finalize(plan, root, assembled, total, out_base, W, H, safe, brand, styles, work)
    save_json(work / "render.json", {"total": total, "segments": [s.name for s in segs],
                                     "outputs": [str(o) for o in outputs]})
    for o in outputs:
        print(f"  -> {o}")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

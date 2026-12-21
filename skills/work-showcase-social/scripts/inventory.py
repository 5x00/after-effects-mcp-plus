#!/usr/bin/env python3
"""Inventory a footage folder: probe every clip, make timestamped contact sheets, flag issues and
likely matched pairs (the same shot as viewport / passes / final).

    python3 inventory.py "/path/to/footage"               # writes <footage>/_social/inventory.{json,md}
    python3 inventory.py "/path/to/footage" --scenes      # also list scene cuts inside each clip (slower)
    python3 inventory.py "/path/to/footage" --out /elsewhere

Source files are only read, never changed. Folders starting with '_' or '.' are skipped.
"""
import argparse
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (AUDIO_EXT, IMAGE_EXT, VIDEO_EXT, ffmpeg_stderr, need_ffmpeg, probe,  # noqa: E402
                    run_ffmpeg, save_json)

ROLE_HINTS = [
    ("VIEWPORT", r"viewport|vp\b|playblast|blockout|block|clay|wire|layout|preview|draft|eevee"),
    ("PASSES", r"pass|aov|depth|normal|crypto|mask|matte|z\b|ao\b|diffuse|spec|emission|controlnet|canny|lineart"),
    ("PROCESS", r"screen|capture|rec|node|graph|comfy|ui|timeline|obs|workflow"),
    ("BTS", r"bts|behind|making|phone|setup"),
    ("COMPARE", r"before|after|compare|vs|split|plate|raw"),
    ("HERO", r"final|master|hero|beauty|grade|graded|comp|out|render|delivery"),
]
STEM_NOISE = re.compile(r"(viewport|vp|playblast|blockout|clay|wire|final|master|hero|beauty|grade[d]?|comp|"
                        r"render|pass|aov|depth|normal|mask|matte|before|after|raw|v\d+|\d{3,}|_+|-+|\s+)",
                        re.I)


def guess_role(name):
    low = name.lower()
    for role, pat in ROLE_HINTS:
        if re.search(pat, low):
            return role
    return "?"


def flags_for(info):
    f = []
    pf = info.get("pix_fmt") or ""
    if any(b in pf for b in ("10", "12", "16")):
        f.append("high-bit-depth")
    if pf.startswith(("yuv422", "yuv444", "gbr", "rgb")):
        f.append(pf.split("p")[0] if "p" in pf else pf)
    if (info.get("color_transfer") or "") in ("smpte2084", "arib-std-b67"):
        f.append("HDR")
    if info.get("rotation"):
        f.append(f"rotated {info['rotation']}")
    if info.get("fps") and info.get("r_fps") and abs(info["fps"] - info["r_fps"]) > 0.5:
        f.append("variable-fps")
    if min(info.get("width") or 0, info.get("height") or 0) < 1080:
        f.append("below-1080p")
    if info.get("vcodec") in ("prores", "dnxhd", "cfhd", "ffv1", "rawvideo", "exr", "png"):
        f.append(f"{info['vcodec']} (heavy)")
    return f


def find_sequences(files):
    """Group numbered image files (shot_0001.png ...) into sequences."""
    groups = defaultdict(list)
    singles = []
    for p in files:
        m = re.match(r"^(.*?)(\d{3,})(\.[^.]+)$", p.name)
        if m and p.suffix.lower() in IMAGE_EXT:
            groups[(p.parent, m.group(1), len(m.group(2)), m.group(3))].append((int(m.group(2)), p))
        else:
            singles.append(p)
    seqs = []
    for (parent, prefix, width, ext), items in groups.items():
        if len(items) < 5:
            singles += [p for _, p in items]
            continue
        items.sort()
        seqs.append({"pattern": str(parent / f"{prefix}%0{width}d{ext}"), "first": items[0][0],
                     "last": items[-1][0], "count": len(items), "files": [p for _, p in items]})
    return seqs, singles


def contact_sheet(src, duration, out, n=16, is_seq_files=None):
    tmp = out.parent / f".thumbs_{out.stem}"
    tmp.mkdir(parents=True, exist_ok=True)
    cols = 4
    try:
        if is_seq_files:
            picks = [is_seq_files[int(i * (len(is_seq_files) - 1) / max(1, n - 1))] for i in range(n)]
            for i, p in enumerate(picks):
                run_ffmpeg(["-i", str(p), "-vf", "scale=400:-2,format=yuvj420p", "-frames:v", "1", "-q:v", "3",
                            str(tmp / f"t_{i:02d}.jpg")])
            times = None
        else:
            if duration < 4:
                n = 8
            times = [duration * (i + 0.5) / n for i in range(n)]
            for i, t in enumerate(times):
                dst = tmp / f"t_{i:02d}.jpg"
                label = (f",drawtext=text='{t:.1f}s':x=10:y=10:fontsize=24:fontcolor=white:"
                         f"box=1:boxcolor=black@0.6:boxborderw=6")
                res = run_ffmpeg(["-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                                  "-vf", "scale=400:-2" + label, "-q:v", "3", str(dst)], check=False)
                if res.returncode != 0 or not dst.exists():
                    run_ffmpeg(["-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                                "-vf", "scale=400:-2", "-q:v", "3", str(dst)])
        rows = (n + cols - 1) // cols
        run_ffmpeg(["-framerate", "1", "-i", str(tmp / "t_%02d.jpg"),
                    "-vf", f"tile={cols}x{rows}:padding=4:color=0x202020", "-frames:v", "1",
                    "-update", "1", "-q:v", "3", str(out)])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return times


def scene_cuts(src):
    err = ffmpeg_stderr(["-i", str(src), "-an", "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo",
                         "-f", "null", "-"])
    return [round(float(t), 2) for t in re.findall(r"pts_time:([0-9.]+)", err)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--out", help="output folder (default <folder>/_social)")
    ap.add_argument("--scenes", action="store_true", help="detect scene cuts inside clips")
    a = ap.parse_args()
    need_ffmpeg()
    root = Path(a.folder).resolve()
    if not root.is_dir():
        sys.exit(f"error: not a folder: {root}")
    out = Path(a.out).resolve() if a.out else root / "_social"
    sheets = out / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)

    files = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part.startswith(("_", ".")) for part in rel.parts[:-1]) or p.name.startswith("."):
            continue
        if p.is_file() and p.suffix.lower() in VIDEO_EXT | IMAGE_EXT | AUDIO_EXT:
            files.append(p)
    seqs, singles = find_sequences(files)

    items = []
    for p in singles:
        ext = p.suffix.lower()
        rel = str(p.relative_to(root))
        if ext in AUDIO_EXT:
            info = probe(p) or {}
            items.append({"file": rel, "type": "audio", "duration": info.get("duration")})
            continue
        info = probe(p)
        if not info or not info.get("has_video"):
            items.append({"file": rel, "type": "unreadable"})
            continue
        kind = "image" if ext in IMAGE_EXT else "video"
        item = {"file": rel, "type": kind, "role_guess": guess_role(p.stem),
                "width": info.get("width"), "height": info.get("height"), "flags": flags_for(info)}
        if kind == "video":
            item.update({"duration": round(info["duration"] or 0, 3), "fps": info.get("fps"),
                         "codec": info.get("vcodec"), "pix_fmt": info.get("pix_fmt"),
                         "audio": bool(info.get("has_audio"))})
            if not info.get("has_audio"):
                item["flags"].append("no-audio")
            sheet = sheets / (re.sub(r"[^\w.-]+", "_", rel) + ".jpg")
            print(f"  sheet: {rel}")
            item["sheet_times"] = [round(t, 2) for t in contact_sheet(p, item["duration"] or 1, sheet) or []]
            item["sheet"] = str(sheet.relative_to(out))
            if a.scenes:
                item["scene_cuts"] = scene_cuts(p)
        items.append(item)

    for s in seqs:
        first = probe(s["files"][0]) or {}
        rel = str(Path(s["pattern"]).relative_to(root))
        sheet = sheets / (re.sub(r"[^\w.%-]+", "_", rel).replace("%", "") + ".jpg")
        print(f"  sheet: {rel}")
        contact_sheet(None, 0, sheet, is_seq_files=s["files"])
        items.append({"file": rel, "type": "sequence", "role_guess": guess_role(Path(rel).stem),
                      "frames": s["count"], "first_frame": s["first"], "last_frame": s["last"],
                      "width": first.get("width"), "height": first.get("height"),
                      "flags": flags_for(first) + ["fps unknown: ask or assume 24/25/30"],
                      "sheet": str(sheet.relative_to(out))})

    imgs = [i for i in items if i["type"] == "image"]
    if imgs:
        from common import tile_images
        print("  sheet: all images")
        tile_images([root / i["file"] for i in imgs], sheets / "_images.jpg", cols=min(len(imgs), 4), thumb_w=420)
        for k, i in enumerate(imgs, 1):
            i["sheet"] = f"sheets/_images.jpg #{k}"

    # likely matched pairs: same length (videos) or same frame count, or same name once state words are removed
    pairs = []
    vids = [i for i in items if i["type"] in ("video", "sequence")]
    by_len = defaultdict(list)
    by_stem = defaultdict(list)
    for i in vids:
        key = round(i.get("duration") or (i.get("frames") or 0) / 24.0, 1)
        by_len[key].append(i["file"])
    for i in items:
        if i["type"] in ("video", "sequence", "image"):
            stem = STEM_NOISE.sub("", Path(i["file"]).stem.lower())
            if stem:
                by_stem[stem].append(i["file"])
    for key, group in by_len.items():
        if len(group) > 1 and key > 0:
            pairs.append({"reason": f"same length ({key}s)", "files": group})
    for stem, group in by_stem.items():
        if len(group) > 1:
            same = next((p for p in pairs if sorted(p["files"]) == sorted(group)), None)
            if same:
                same["reason"] += f" + same name stem '{stem}'"
            else:
                pairs.append({"reason": f"same name stem '{stem}'", "files": group})

    n_vid = sum(1 for i in items if i["type"] in ("video", "sequence"))
    n_img = sum(1 for i in items if i["type"] == "image")
    if n_vid and n_img:
        content = "mixed"
    elif n_vid:
        content = "video"
    elif n_img:
        content = "images"
    else:
        content = "none"
    routes = {
        "video": "Reels/Shorts, video carousels (IG), LinkedIn video (+ optional PDF of frames), X video or "
                 "multi-video post",
        "mixed": "Reels from the video; carousels can mix video slides and the images; LinkedIn video or "
                 "image/document post; X video or multi-media post",
        "images": "image carousels only: IG carousel, LinkedIn multi-image or document (PDF) post, X multi-image "
                  "post (2-4) or thread. No Reels",
        "none": "no usable media found",
    }
    data = {"folder": str(root), "content": content, "videos": n_vid, "images": n_img,
            "deliverables": routes[content], "items": items, "possible_pairs": pairs}
    save_json(out / "inventory.json", data)

    lines = [f"# Footage inventory\n", f"Folder: `{root}`\n",
             f"**Content: {content}** ({n_vid} video/sequence, {n_img} image). "
             f"Fits: {routes[content]}.\n",
             "| file | type | role guess | dur (s) | res | fps | codec / pix_fmt | audio | flags | sheet |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for i in items:
        res = f"{i.get('width')}x{i.get('height')}" if i.get("width") else ""
        dur = i.get("duration") if i.get("duration") is not None else (
            f"{i['frames']} fr" if i.get("frames") else "")
        codec = "/".join(x for x in (i.get("codec"), i.get("pix_fmt")) if x)
        lines.append(f"| {i['file']} | {i['type']} | {i.get('role_guess', '')} | {dur} | {res} | "
                     f"{i.get('fps', '')} | {codec} | {'yes' if i.get('audio') else ''} | "
                     f"{', '.join(i.get('flags', []))} | {i.get('sheet', '')} |")
    if pairs:
        lines += ["", "## Possible matched pairs (verify by eye)", ""]
        lines += [f"- {p['reason']}: " + ", ".join(f"`{f}`" for f in p["files"]) for p in pairs]
    cuts = [i for i in items if i.get("scene_cuts")]
    if cuts:
        lines += ["", "## Scene cuts inside clips", ""]
        lines += [f"- `{i['file']}`: " + ", ".join(f"{t}s" for t in i["scene_cuts"][:40]) for i in cuts]
    lines += ["", "Role guesses come from file names only. Confirm every role by viewing the sheets.", ""]
    (out / "inventory.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"inventory: {out / 'inventory.md'} ({len(items)} items, content: {content}, "
          f"{len(pairs)} possible pairs)")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        sys.exit(2)

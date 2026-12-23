#!/usr/bin/env python3
"""Ad versions: turn one master ad into a matrix of cut-downs and variants, one edit plan per placement.

  lines   python3 versions.py lines <analysis.json> [--shot-log _social/shot_log.json]
          the spoken lines (from Whisper) and shots of a clip, with times: the raw material for choosing cuts
  expand  python3 versions.py expand <versions.json> [--out <folder>] [--only ID ...]
          writes one plan per version and placement, with reframing, word-synced captions and CTA end cards,
          then runs the cut check on each and writes matrix.md

versions.json (written by Claude after reviewing the footage; see references/versions-schema.md):

  {"campaign": "SPRING", "root": "../..", "brand": "acme", "source": "renders/master.mp4", "fps": 25,
   "placements": ["9x16", "4x5", "1x1", "16x9"],
   "captions": {"enabled": true, "max_words": 5},
   "ctas": {"shop": "Shop the range", "learn": "See how it works"},
   "end_card": {"duration": 1.5},
   "versions": [
     {"id": "06-H1", "tier": "6s", "hook": "H1", "order": "product", "cta": "shop",
      "beats": [{"in": 12.04, "dur": 1.6, "audio": true, "why": "lid snaps shut"}, …]}]}

Plans land in <out>/<name>/plan.json (default out: _social/ads/<campaign>), named
<campaign>_<tier>_<hook>_<order>_<cta>_<placement>, so each can be built with ae_build.py on its own.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die, load_json, get_preset, load_ad_tiers  # noqa: E402

PLACEMENTS = {"9x16": "ad-9x16", "4x5": "ad-4x5", "1x1": "ad-1x1", "16x9": "ad-16x9"}
PLACEMENT_SIZES = {"9x16": (1080, 1920), "4x5": (1080, 1350), "1x1": (1080, 1080), "16x9": (1920, 1080)}


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", str(s)).strip("-")


# ------------------------------------------------------------------ analysis lookup

class Sources:
    def __init__(self, analysis_dir, shot_log):
        self.by_name = {}
        if analysis_dir and Path(analysis_dir).exists():
            for j in Path(analysis_dir).glob("*.json"):
                if j.name == "index.json":
                    continue
                try:
                    d = json.loads(j.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if "file" in d:
                    self.by_name.setdefault(Path(d["file"]).name.lower(), d)
        self.log = []
        if shot_log and Path(shot_log).exists():
            d = load_json(shot_log)
            self.log = d.get("shots", d if isinstance(d, list) else [])

    def analysis(self, src):
        return self.by_name.get(Path(src).name.lower())

    def log_for(self, src, t):
        name = Path(src).name.lower()
        for s in self.log:
            if Path(str(s.get("src", ""))).name.lower() == name and float(s.get("start", 0)) - 1e-3 <= t < float(s.get("end", 1e9)):
                return s
        return None


def subject_x(entry, default=0.5):
    if not entry:
        return default
    if isinstance(entry.get("x"), (int, float)):
        return float(entry["x"])
    pos = str(entry.get("subject_pos", "")).lower()
    if "left" in pos:
        return 0.35
    if "right" in pos:
        return 0.65
    return default


# ------------------------------------------------------------------ captions

def caption_cues(beats, spans, srcs, default_src, cfg, W, H, safe):
    """Burned-in captions from Whisper words, only where a beat keeps its sound."""
    max_words = int(cfg.get("max_words", 5))
    max_chars = int(cfg.get("max_chars", 32))
    style = cfg.get("style", "caption")
    y = H - int((safe or {}).get("bottom", 0)) - int(cfg.get("gap", 24))
    cues = []
    for b, (t0, dur) in zip(beats, spans):
        if not b.get("audio") or b.get("comp"):
            continue
        an = srcs.analysis(b.get("src", default_src))
        sp = (an or {}).get("speech", {})
        if not sp.get("available"):
            continue
        a0 = float(b.get("in", 0))
        a1 = a0 + dur * float(b.get("speed", 1.0) or 1.0)
        words = [w for w in sp.get("words", []) if w["start"] >= a0 - 0.02 and w["end"] <= a1 + 0.02]
        chunk = []

        def flush():
            if not chunk:
                return
            s = t0 + (chunk[0]["start"] - a0)
            e = t0 + (chunk[-1]["end"] - a0) + 0.12
            cues.append({"start": round(max(t0, s - 0.04), 3), "end": round(min(t0 + dur, e), 3), "style": style,
                         "text": " ".join(w["w"].strip() for w in chunk).strip(), "pos": [W // 2, y], "an": 2,
                         "fade": False, "role": "caption"})
            chunk.clear()

        for w in words:
            if chunk:
                gap = w["start"] - chunk[-1]["end"]
                text = " ".join(x["w"].strip() for x in chunk + [w])
                if (len(chunk) >= max_words or len(text) > max_chars or gap > 0.35
                        or chunk[-1]["w"].rstrip().endswith((".", "?", "!", ",", "。", "？", "！", "、"))):
                    flush()
            chunk.append(w)
        flush()
    # no overlaps, and long enough to read
    for i, c in enumerate(cues):
        if i + 1 < len(cues):
            c["end"] = min(c["end"], cues[i + 1]["start"])
        c["end"] = round(max(c["end"], c["start"] + 0.5), 3)
    return cues


# ------------------------------------------------------------------ expand

def version_name(campaign, v, tiers, placement):
    t = tiers.get(v.get("tier", "full"), {})
    parts = [campaign, t.get("label", v.get("tier", "")), v.get("hook"), v.get("order"), v.get("cta"), placement]
    return "_".join(slug(p) for p in parts if p)


def beat_framing(b, placement, srcs, default_src, default_x):
    fr = b.get("framing")
    if isinstance(fr, dict) and placement in fr:
        return fr[placement]
    if isinstance(fr, dict) and "mode" in fr:
        f = dict(fr)
        if f.get("mode") in ("crop", "wipe", "pan") and "x" not in f and "x_from" not in f:
            f["x"] = b.get("x", default_x)
        return f
    src = b.get("src", default_src)
    keep = b.get("keep_whole", bool(b.get("brand")))
    if keep and keep != "crop":
        an = srcs.analysis(src) or {}
        sw, sh = an.get("width"), an.get("height")
        pw, ph = PLACEMENT_SIZES.get(placement, (0, 0))
        # a wordmark or a whole product shot shouldn't be cropped: show it whole over a blurred fill
        if not (sw and sh and pw and ph) or abs((sw / sh) / (pw / ph) - 1) > 0.05:
            return {"mode": "fill"}
    x = b.get("x")
    if x is None:
        x = subject_x(srcs.log_for(src, float(b.get("in", 0)) + 0.05), default_x)
    return {"mode": "crop", "x": round(float(x), 3)}


def expand(vpath, out=None, only=None):
    vpath = Path(vpath).resolve()
    V = load_json(vpath)
    tiers = load_ad_tiers()
    campaign = slug(V.get("campaign") or vpath.stem)
    root = (vpath.parent / V.get("root", ".")).resolve()
    social = vpath.parent if vpath.parent.name == "_social" else (root / "_social")
    out = Path(out).resolve() if out else (social / "ads" / campaign)
    an_dir, log_path = srcs_dir(V, vpath, social, "analysis"), srcs_dir(V, vpath, social, "shot_log.json")
    srcs = Sources(an_dir, log_path)
    default_src = V.get("source")
    fps = V.get("fps")
    brand = V.get("brand")
    if isinstance(brand, dict) and brand.get("brand_dir") and not Path(brand["brand_dir"]).is_absolute():
        brand = {**brand, "brand_dir": str((vpath.parent / brand["brand_dir"]).resolve())}
    ctas = V.get("ctas", {})
    cap_cfg = V.get("captions", {"enabled": True})
    ec_default = V.get("end_card", {"duration": 1.5})
    default_x = float(V.get("framing", {}).get("default_x", 0.5))
    rows, made = [], []
    import cutcheck
    for v in V.get("versions", []):
        if only and v.get("id") not in only:
            continue
        beats_in = v.get("beats") or die(f"version {v.get('id')} has no beats")
        places = v.get("placements") or V.get("placements") or ["9x16"]
        tier = v.get("tier", "full")
        for pl in places:
            plat = PLACEMENTS.get(pl) or die(f"unknown placement '{pl}' (use {', '.join(PLACEMENTS)})")
            pre = get_preset(plat)
            name = version_name(campaign, v, tiers, pl)
            d = out / name
            d.mkdir(parents=True, exist_ok=True)
            beats = []
            for b in beats_in:
                nb = {k: val for k, val in b.items() if k not in ("framing", "x")}
                if not nb.get("comp"):
                    nb.setdefault("src", default_src or die(f"{v.get('id')}: a beat has no src and there is no default source"))
                    nb["framing"] = beat_framing(b, pl, srcs, default_src, default_x)
                beats.append(nb)
            spans, t = [], 0.0
            for b in beats:
                spans.append((t, float(b.get("dur", 0))))
                t += float(b.get("dur", 0))
            plan = {"platform": plat, "tier": tier, "root": os.path.relpath(root, d), "ae_name": name,
                    "output": os.path.relpath(out / "renders" / name, root).replace("\\", "/"),
                    "beats": beats, "version": {k: v.get(k) for k in ("id", "tier", "hook", "order", "cta")}}
            if fps:
                plan["fps"] = fps
            if brand:
                plan["brand"] = brand
            an = srcs.analysis(default_src) if default_src else None
            if an and tier == "full":
                plan["source_duration"] = an.get("duration")
            text = [dict(c) for c in v.get("text", [])]
            want_caps = v.get("captions", cap_cfg.get("enabled", True))
            if want_caps:
                text += caption_cues(beats, spans, srcs, default_src, cap_cfg, pre["width"], pre["height"], pre.get("safe"))
            if text:
                plan["text"] = text
            ec = v.get("end_card", ec_default if (v.get("cta") or V.get("end_card")) else False)
            if ec:
                ec = dict(ec) if isinstance(ec, dict) else dict(ec_default)
                if v.get("cta") and "text" not in ec:
                    ec["text"] = ctas.get(v["cta"], v["cta"])
                plan["end_card"] = ec
            for k in ("audio", "audio_fade_frames", "scrims", "cover_at", "watermark"):
                if k in v:
                    plan[k] = v[k]
                elif k in V:
                    plan[k] = V[k]
            plan.setdefault("watermark", False)  # ads carry the brand in the edit and end card, not a corner logo
            (d / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
            ck = cutcheck.check(str(d / "plan.json"), str(an_dir), str(log_path), quiet=True)
            ec_d = float(ec.get("duration", 2.0)) if ec else 0.0
            caps = sum(1 for c in text if c.get("role") == "caption")
            rows.append((name, v, pl, t + ec_d, len(beats), caps, ck.fails, ck.warns))
            made.append(d / "plan.json")
    write_matrix(out, campaign, rows)
    return out, made, rows


def srcs_dir(V, vpath, social, what):
    key = "analysis" if what == "analysis" else "shot_log"
    return (vpath.parent / V[key]) if V.get(key) else social / what


def write_matrix(out, campaign, rows):
    L = [f"# {campaign}: ad versions", "",
         f"{len(rows)} deliverables from {len({r[1].get('id') for r in rows})} edits.", "",
         "| deliverable | tier | hook | order | CTA | placement | length | beats | captions | check |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for name, v, pl, total, nb, caps, f, w in rows:
        chk = "FAIL" if f else (f"{w} warn" if w else "ok")
        L.append(f"| `{name}` | {v.get('tier', '')} | {v.get('hook', '')} | {v.get('order', '')} | {v.get('cta', '')} | "
                 f"{pl} | {total:.2f} s | {nb} | {caps} | {chk} |")
    L += ["", "Each deliverable has its own folder with `plan.json` and `cutcheck.md`. Build one with:", "",
          "    python3 scripts/ae_build.py <folder>/plan.json imports --device-root <project>",
          "    python3 scripts/ae_build.py <folder>/plan.json steps --device-root <project> --items <items.json> "
          f"--folder \"Ads · {campaign}\""]
    out.mkdir(parents=True, exist_ok=True)
    (out / "matrix.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ lines

def lines(apath, shot_log=None):
    an = load_json(apath)
    srcs = Sources(None, shot_log)
    print(f"# {an.get('name')}  ({an.get('duration', 0):.2f} s, {an.get('fps')} fps)\n")
    sp = an.get("speech", {})
    if sp.get("available"):
        print(f"## Spoken lines ({sp.get('engine')}, language {sp.get('language')})")
        for i, p in enumerate(sp.get("phrases", []), 1):
            sh = next((s["n"] for s in an["shots"] if s["start"] <= p["start"] < s["end"]), "?")
            print(f"L{i:02d}  {p['start']:6.2f}–{p['end']:6.2f}  S{sh:>02}  {p['text']}")
    else:
        print("## Spoken lines: none (" + sp.get("reason", "speech analysis off") + "); run setup_speech.py, then analyze.py")
    print("\n## Shots")
    for s in an.get("shots", []):
        lg = srcs.log_for(an["file"], s["start"] + 0.05) or {}
        what = lg.get("what") or ""
        ev = s.get("events", {})
        print(f"S{s['n']:02d}  {s['start']:6.2f}–{s['end']:6.2f}  {s['dur']:5.2f} s  {ev.get('class', ''):14} "
              f"camera {s.get('camera', ''):18} {what}")
    mu = an.get("music", {})
    if mu.get("available"):
        print(f"\n## Music: {mu.get('tempo', 0):.0f} bpm; strong beats: " +
              ", ".join(f"{x:.2f}" for x in mu.get("strong_beats", [])[:24]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("lines")
    a1.add_argument("analysis")
    a1.add_argument("--shot-log")
    a2 = sub.add_parser("expand")
    a2.add_argument("versions")
    a2.add_argument("--out")
    a2.add_argument("--only", nargs="*")
    a = ap.parse_args()
    if a.cmd == "lines":
        lines(a.analysis, a.shot_log)
        return
    out, made, rows = expand(a.versions, a.out, a.only)
    for name, v, pl, total, nb, caps, f, w in rows:
        print(f"{'FAIL' if f else 'ok  '}  {name:48} {total:6.2f} s  {nb} beats  {caps} captions  {w} warn")
    print(f"\n{len(made)} plans in {out}; see matrix.md")
    if any(r[6] for r in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()

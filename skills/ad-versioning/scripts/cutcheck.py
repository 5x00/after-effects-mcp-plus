#!/usr/bin/env python3
"""Check an edit plan or carousel spec against the footage analysis and the shot log, before building.

  python3 cutcheck.py <plan.json | carousel.json> [--analysis _social/analysis] [--shot-log _social/shot_log.json]

Every cut has to have a reason. For each beat it reports which source shot it uses, why it starts and ends
where it does (movement starts/peaks/settles, a phrase ends, a music beat, the shot log's best in/out, or
the beat's own "why"), and what's wrong:

  FAIL  a beat runs across a cut inside the source (an accidental jump), a cut lands mid-word in kept audio,
        a beat shows a flaw logged in the shot log (morph, warp, flicker, artifact)
  WARN  a warp hint from analysis.py in the beat (check it), a hold too short for the platform, a short
        payoff, a cut with no reason found (with the nearest candidates), motion reversing across a cut,
        a jump cut (same shot, similar framing), a transition with no "why", length outside the platform's
        target, carousel slide count outside 5–8, a video slide with several shots, a hook starting still

Writes <spec dir>/cutcheck.md and cutcheck.json. Exits 1 on any FAIL; ae_build.py runs this and stops on FAIL
unless --force. A beat can carry "why" (the reason for its out point), "burst": true (a deliberate run of
very short shots), "role" (hook / context / development / payoff / cta) and "allow": ["warp", …] to accept
a known warning after looking at it.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import die, load_json, get_preset, load_ad_tiers  # noqa: E402

TOL = 0.13            # seconds: how close a cut has to be to a candidate to count as that reason

# Pacing by platform, from the content guide
RULES = {
    "reel":     {"min_hold": 1.5, "payoff": (3.0, 5.0), "total": (15, 30), "max_total": 180},
    "linkedin": {"min_hold": 2.0, "payoff": (3.0, 6.0), "total": (30, 90), "max_total": 600},
    "carousel": {"slide_dur": (6.0, 10.0), "slides": (5, 8), "max_slides": 20, "max_slide_dur": 60},
    "other":    {"min_hold": 1.0, "payoff": (2.0, 6.0), "total": (5, 180), "max_total": 1200},
}


def family(platform, kind):
    if kind == "carousel":
        return "carousel"
    if platform.startswith("ad-"):
        return "ad"
    if platform == "ig-reel":
        return "reel"
    if platform.startswith("linkedin"):
        return "linkedin"
    return "other"


# ------------------------------------------------------------------ inputs

class Analyses:
    def __init__(self, folder):
        self.by_path, self.by_name = {}, {}
        self.folder = Path(folder) if folder else None
        if not self.folder or not self.folder.exists():
            return
        for j in self.folder.glob("*.json"):
            if j.name in ("index.json",) or j.name.startswith("cutcheck"):
                continue
            try:
                d = json.loads(j.read_text(encoding="utf-8"))
            except Exception:
                continue
            if "shots" not in d or "file" not in d:
                continue
            self.by_path[str(Path(d["file"]).resolve()).lower()] = d
            self.by_name.setdefault(Path(d["file"]).name.lower(), []).append(d)

    def get(self, abs_path):
        d = self.by_path.get(str(Path(abs_path).resolve()).lower())
        if d:
            return d
        same = self.by_name.get(Path(abs_path).name.lower(), [])
        if len(same) == 1:
            return same[0]
        # same name in several folders: match the parent folder name too
        for c in same:
            if Path(c["file"]).parent.name.lower() == Path(abs_path).parent.name.lower():
                return c
        return None


class ShotLog:
    def __init__(self, path, root):
        self.items = []
        self.not_cuts, self.extra_cuts = [], []
        if path and Path(path).exists():
            d = load_json(path)
            self.items = d.get("shots", d if isinstance(d, list) else [])
            if isinstance(d, dict):
                self.not_cuts = d.get("not_cuts", [])
                self.extra_cuts = d.get("extra_cuts", [])
        self.root = root

    @staticmethod
    def _same(a, b):
        a, b = Path(str(a)).as_posix().lower(), Path(str(b)).as_posix().lower()
        return a == b or a.endswith("/" + b) or b.endswith("/" + a) or Path(a).name == Path(b).name

    def fix_cuts(self, rel, cuts, fps):
        """Apply the reviewer's corrections: detected changes that aren't cuts, and cuts the scripts missed."""
        drop = [float(c["t"]) for c in self.not_cuts if self._same(c.get("src", ""), rel)]
        add = [float(c["t"]) for c in self.extra_cuts if self._same(c.get("src", ""), rel)]
        out = [c for c in cuts if all(abs(c - d) > 2.5 / fps for d in drop)]
        return sorted(set(out + add))

    def for_src(self, rel):
        key = Path(rel).as_posix().lower()
        out = []
        for s in self.items:
            sp = Path(str(s.get("src", ""))).as_posix().lower()
            if sp == key or sp.endswith("/" + key) or key.endswith("/" + sp) or Path(sp).name == Path(key).name:
                out.append(s)
        return out


def find_default(spec_path, name):
    """_social/<name> above the spec."""
    p = Path(spec_path).resolve().parent
    for _ in range(4):
        if (p / name).exists():
            return p / name
        if p.name == "_social" and (p / name).exists():
            return p / name
        p = p.parent
    return None


# ------------------------------------------------------------------ helpers

def shot_at(an, t):
    for s in an["shots"]:
        if s["start"] - 1e-6 <= t < s["end"]:
            return s
    return an["shots"][-1] if an["shots"] else None


def internal_cuts(an, a, b):
    fps = an.get("fps", 25)
    return [s["start"] for s in an["shots"][1:] if a + 1.5 / fps < s["start"] < b - 0.5 / fps]


def camera_between(an, a, b):
    """Mean camera vector (frame-widths/s) and zoom over a source range."""
    m = an.get("motion", {})
    if not m.get("flow"):
        return None
    ts = m["t"]
    idx = [i for i, t in enumerate(ts) if a <= t <= b]
    if not idx:
        return None
    gx = sum(m["gx"][i] for i in idx) / len(idx)
    gy = sum(m["gy"][i] for i in idx) / len(idx)
    z = sum(m["zoom"][i] for i in idx) / len(idx)
    return gx, gy, z


def direction(v):
    if v is None:
        return None
    gx, gy, z = v
    parts = []
    if abs(gx) > 0.04 and abs(gx) >= abs(gy):
        parts.append("content moving right" if gx > 0 else "content moving left")
    elif abs(gy) > 0.04:
        parts.append("content moving down" if gy > 0 else "content moving up")
    if abs(z) > 0.03:
        parts.append("push in" if z > 0 else "pull out")
    return ", ".join(parts) or "still"


def reversed_motion(v1, v2):
    if v1 is None or v2 is None:
        return None
    (x1, y1, z1), (x2, y2, z2) = v1, v2
    if abs(x1) > 0.06 and abs(x2) > 0.06 and x1 * x2 < 0:
        return "horizontal motion reverses"
    if abs(y1) > 0.06 and abs(y2) > 0.06 and y1 * y2 < 0:
        return "vertical motion reverses"
    if abs(z1) > 0.05 and abs(z2) > 0.05 and z1 * z2 < 0:
        return "push in meets pull out"
    return None


def moving_at(an, t, window=0.25):
    m = an.get("motion", {})
    ts, d = m.get("t", []), m.get("diff", [])
    if not ts:
        return None
    sh = shot_at(an, t)
    idx = [i for i, x in enumerate(ts) if sh and sh["start"] <= x < sh["end"]]
    if not idx:
        return None
    vals = sorted(d[i] for i in idx)
    med = vals[len(vals) // 2]
    near = [d[i] for i, x in enumerate(ts) if t <= x <= t + window]
    return (sum(near) / len(near) if near else 0) > max(0.004, med * 0.6)


def phrase_cut(an, t):
    """The spoken line a cut at t interrupts (inside a phrase, not in a word gap), if any."""
    sp = an.get("speech", {})
    if not sp.get("available"):
        return None
    for ph in sp.get("phrases", []):
        if ph["start"] + 0.08 < t < ph["end"] - 0.05:
            return ph
    return None


def words_cut(an, t):
    sp = an.get("speech", {})
    if not sp.get("available"):
        return None
    for w in sp.get("words", []):
        if w["start"] + 0.02 < t < w["end"] - 0.02:
            return w
    return None


def split_why(why, beat):
    """A candidate's reasons, one by one. Beat tags from the source's own soundtrack only count when
    the beat keeps that audio."""
    parts = [p.strip() for p in why.split(";") if p.strip()]
    return [p for p in parts if beat.get("audio") or "beat" not in p]


def in_reasons(an, sh, t, log_items, beat):
    r = []
    if abs(t - sh["start"]) <= 3.0 / an.get("fps", 25):
        r.append("start of the shot")
    for c in sh.get("in_candidates", []):
        if abs(c["t"] - t) <= TOL:
            r += split_why(c["why"], beat)
    for s in log_items:
        if s.get("best_in") is not None and abs(float(s["best_in"]) - t) <= TOL:
            r.append("shot log: best in")
    if beat.get("why_in"):
        r.append(beat["why_in"])
    if "start of the shot" in r and any(x.startswith("shot start") for x in r):
        r.remove("start of the shot")
    return list(dict.fromkeys(r))


def out_reasons(an, sh, t, log_items, beat):
    r = []
    if abs(t - sh["end"]) <= 3.0 / an.get("fps", 25):
        r.append("end of the shot")
    for c in sh.get("out_candidates", []):
        if abs(c["t"] - t) <= TOL:
            r += split_why(c["why"], beat)
    for s in log_items:
        if s.get("best_out") is not None and abs(float(s["best_out"]) - t) <= TOL:
            r.append("shot log: best out")
    if beat.get("why"):
        r.append(beat["why"])
    if "end of the shot" in r and "end of shot" in r:
        r.remove("end of shot")
    return list(dict.fromkeys(r))


def nearest(cands, t, k=2):
    c = sorted(cands, key=lambda c: abs(c["t"] - t))[:k]
    return "; ".join(f"{x['t']:.2f} ({x['why']})" for x in c)


# ------------------------------------------------------------------ the check

class Checker:
    def __init__(self, spec, spec_path, analyses, shotlog, fam):
        self.spec, self.spec_path, self.A, self.L, self.fam = spec, spec_path, analyses, shotlog, fam
        self.root = (Path(spec_path).resolve().parent / spec.get("root", ".")).resolve()
        self.rows, self.fails, self.warns, self.missing = [], 0, 0, set()

    def add(self, where, level, msg):
        self.rows.append({"where": where, "level": level, "msg": msg})
        if level == "FAIL":
            self.fails += 1
        elif level == "WARN":
            self.warns += 1

    def analysis_for(self, rel):
        if not rel:
            return None
        an = self.A.get(self.root / rel)
        if an is None:
            self.missing.add(rel)
        return an

    def beat_sources(self, b):
        """(src, in, read length) for everything a beat shows."""
        speed = float(b.get("speed", 1.0) or 1.0)
        dur = float(b.get("dur", 0))
        read = dur * speed
        fr = b.get("framing") or {}
        out = [(b.get("src"), float(b.get("in", 0)), read, "main")]
        if fr.get("src2"):
            out.append((fr["src2"], float(fr.get("in2", b.get("in", 0))), read, "wipe target"))
        for p in fr.get("panels") or []:
            if isinstance(p, dict):
                out.append((p.get("src"), float(p.get("in", b.get("in", 0))), read, "panel"))
            else:
                out.append((p, float(b.get("in", 0)), read, "panel"))
        return out

    def check_beat(self, where, b, edit_t, is_first, is_last, hold_rule=True, source_edit=False):
        """Checks one beat; returns info for neighbour checks."""
        info = {"where": where, "src": b.get("src"), "in": float(b.get("in", 0)), "dur": float(b.get("dur", 0)),
                "edit_t": edit_t, "shot": None, "enter": None, "exit": None, "reasons_out": []}
        if b.get("comp"):
            self.add(where, "INFO", f"nests comp “{b['comp']}”; its own spec is checked separately")
            return info
        allow = set(b.get("allow", []))
        warps = []
        for (src, a0, read, what) in self.beat_sources(b):
            an = self.analysis_for(src)
            if an is None or not an.get("shots"):
                continue
            a1 = a0 + read
            label = "" if what == "main" else f" ({what} {Path(src).name})"
            fps_ = an.get("fps", 25)
            ic = [c for c in self.L.fix_cuts(src, [s_["start"] for s_ in an["shots"][1:]], fps_)
                  if a0 + 1.5 / fps_ < c < a1 - 0.5 / fps_]
            if ic and source_edit:
                self.add(where, "INFO", f"plays the source's own cuts at {', '.join(f'{c:.2f}' for c in ic)} s{label}")
            elif ic and "internal_cut" not in allow:
                self.add(where, "FAIL", f"runs across a cut inside the source at {', '.join(f'{c:.2f}' for c in ic)} s{label}: "
                                        f"it reads as an accidental jump. End the beat before it, or start after it")
            for h in an.get("warp_hints", []):
                if h["start"] < a1 and h["end"] > a0 and "warp" not in allow:
                    warps.append(f"{Path(src).name} {h['start']:.2f}–{h['end']:.2f} s")
            for s in self.L.for_src(src):
                for f in s.get("flaws", []) or []:
                    t0, t1 = float(f.get("t0", 0)), float(f.get("t1", 0))
                    if t0 < a1 and t1 > a0 and f.get("kind", "flaw") not in allow:
                        self.add(where, "WARN" if f.get("severity") == "minor" else "FAIL", f"shows a logged {f.get('kind', 'flaw')} at {t0:.2f}–{t1:.2f} s{label}"
                                                f"{': ' + f['note'] if f.get('note') else ''}. Cut before it or start after it")
            if what != "main":
                continue
            sh = shot_at(an, a0 + 0.01)
            info["shot"] = sh["n"] if sh else None
            info["an"] = an
            logs = [s for s in self.L.for_src(src) if s.get("shot") in (None, sh["n"])] if sh else []
            info["log"] = logs
            # reasons
            ri = in_reasons(an, sh, a0, logs, b) if sh else []
            sh_out = shot_at(an, max(a0, a1 - 0.01))
            ro = out_reasons(an, sh_out, a1, logs, b) if sh_out else []
            mus = self.music_reason(edit_t + info["dur"])
            if mus:
                ro.append(mus)
            info["reasons_out"] = ro
            info["reasons_in"] = ri
            if not ro and not is_last:
                self.add(where, "WARN", f"no reason found for the cut at source {a1:.2f} s. Nearest: "
                                        f"{nearest(sh_out.get('out_candidates', []), a1) if sh_out else 'none'}. "
                                        f"Move it there, or give the beat a \"why\"")
            # mid-word in kept audio
            if b.get("audio"):
                for t, side in ((a0, "starts"), (a1, "ends")):
                    w = words_cut(an, t)
                    if w:
                        self.add(where, "FAIL", f"{side} mid-word (“{w['w']}” {w['start']:.2f}–{w['end']:.2f} s). "
                                                f"Leave a few frames of breath around the phrase")
                    elif self.fam == "ad" and "mid_line" not in allow:
                        ph = phrase_cut(an, t)
                        if ph:
                            self.add(where, "WARN", f"{side} in the middle of a spoken line (“{ph['text'][:60]}” "
                                                    f"{ph['start']:.2f}–{ph['end']:.2f} s): cut between lines, or add "
                                                    f"\"allow\": [\"mid_line\"] if the part kept stands on its own")
            # motion at the edges
            info["enter"] = camera_between(an, a0, min(a1, a0 + 0.4))
            info["exit"] = camera_between(an, max(a0, a1 - 0.4), a1)
            # hook in motion
            if is_first and self.fam in ("reel", "ad"):
                mv = moving_at(an, a0)
                if mv is False:
                    self.add(where, "WARN", "the hook starts on a still stretch: enter just after movement starts")
        if warps:
            self.add(where, "WARN", f"warp hint{'s' if len(warps) > 1 else ''} ({'; '.join(warps)}): look at the dense strip. "
                                    f"Log a real flaw in the shot log, or add \"allow\": [\"warp\"] if it's clean")
        # holds
        r = RULES[self.fam]
        if hold_rule and self.fam in ("reel", "linkedin", "other", "ad"):
            d = info["dur"]
            if d < r["min_hold"] and not b.get("burst"):
                self.add(where, "WARN", f"held {d:.2f} s: under {r['min_hold']} s reads as rushed. "
                                        f"Hold it longer, or mark a deliberate run of short shots with \"burst\": true")
        # transitions
        tr = b.get("transition")
        fr = b.get("framing") or {}
        if tr and (tr.get("type") if isinstance(tr, dict) else tr) not in (None, "cut") and not b.get("transition_why"):
            self.add(where, "WARN", "a transition with no \"transition_why\": default to a hard cut unless it explains something")
        if fr.get("mode") == "wipe" and not (b.get("transition_why") or fr.get("why")) and not self.wipe_explains(b):
            self.add(where, "WARN", "a wipe with no reason: keep wipes for reveals that explain (viewport → final). "
                                    "Add \"transition_why\" if this is one")
        return info

    def wipe_explains(self, b):
        fr = b.get("framing") or {}
        roles = []
        for src in (b.get("src"), fr.get("src2")):
            rs = {str(s.get("role", "")).upper() for s in self.L.for_src(src or "")}
            roles.append(rs)
        return bool(roles[0] & {"VIEWPORT", "PASSES", "PROCESS"}) and bool(roles[1] & {"HERO"})

    music = None

    def music_reason(self, edit_time):
        mu = self.music
        if not mu:
            return None
        off = float(self.spec.get("audio", {}).get("music_in", 0))
        t = edit_time + off
        for s in mu.get("strong_beats", []):
            if abs(s - t) <= TOL:
                return "on a strong music beat"
        for e in mu.get("energy_changes", []):
            et = e["t"] if isinstance(e, dict) else e
            if abs(et - t) <= 0.2:
                return "music changes"
        for s in mu.get("beats", []):
            if abs(s - t) <= TOL * 0.7:
                return "on a music beat"
        return None

    def neighbours(self, infos):
        for p, q in zip(infos, infos[1:]):
            if p.get("an") is None or q.get("an") is None:
                continue
            rv = reversed_motion(p["exit"], q["enter"])
            if rv and not q.get("why_motion"):
                self.add(q["where"], "WARN", f"{rv} across the cut ({direction(p['exit'])} → {direction(q['enter'])}): "
                                             f"carry direction, speed and shape across cuts unless the break is the point")
            same_src = Path(str(p["src"])).name == Path(str(q["src"])).name and p["shot"] == q["shot"]
            if same_src:
                f1 = [s.get("framing") for s in p.get("log", [])]
                f2 = [s.get("framing") for s in q.get("log", [])]
                self.add(q["where"], "WARN", "same shot as the previous beat"
                         + (f" with the same framing ({f1[0]})" if f1 and f2 and f1[0] == f2[0] else "")
                         + ": a jump cut. Change the framing clearly or use another shot")

    # ---------------------------------------------------------------- per kind

    def run_video(self):
        beats = self.spec.get("beats", [])
        fam = self.fam
        r = RULES[fam]
        infos, t = [], 0.0
        for i, b in enumerate(beats):
            tr = b.get("transition") or {}
            if i and isinstance(tr, dict) and tr.get("dur"):
                t -= float(tr["dur"])
            where = f"beat {i + 1} @ {t:.2f} s"
            info = self.check_beat(where, b, t, i == 0, i == len(beats) - 1)
            infos.append(info)
            t += float(b.get("dur", 0))
        self.neighbours(infos)
        total = t
        if self.spec.get("end_card"):
            ec = self.spec["end_card"]
            total += float(ec.get("duration", 2.0)) if isinstance(ec, dict) else 2.0
        if fam == "ad":
            self.ad_totals(beats, total)
            self.total, self.infos = total, infos
            return
        lo, hi = r["total"]
        if total > r["max_total"]:
            self.add("edit", "FAIL", f"{total:.1f} s is over the platform limit of {r['max_total']} s")
        elif not lo <= total <= hi:
            self.add("edit", "WARN", f"{total:.1f} s is outside the {lo}–{hi} s target for this format")
        if beats and fam in ("reel", "linkedin") and not beats[-1].get("comp"):
            last = float(beats[-1].get("dur", 0))
            plo, _ = r["payoff"]
            if last < plo:
                self.add(f"beat {len(beats)}", "WARN", f"the payoff is held {last:.2f} s: hold the hero shot {plo:g}+ s")
            longest = max(float(b.get("dur", 0)) for b in beats)
            if last + 0.05 < longest and fam == "reel":
                self.add(f"beat {len(beats)}", "WARN", f"the payoff ({last:.2f} s) isn't the longest hold ({longest:.2f} s)")
        self.total = total
        self.infos = infos

    def ad_totals(self, beats, total):
        r = RULES["ad"]
        tier = r.get("tier_name", "?")
        lo, hi = r.get("min"), r.get("max")
        if hi is not None and total > hi + 1e-3:
            lvl = "FAIL" if r.get("hard_max") else "WARN"
            self.add("edit", lvl, f"{total:.2f} s is over the {tier} limit of {hi:g} s")
        elif lo is not None and total < lo - 1e-3:
            self.add("edit", "WARN", f"{total:.2f} s is under the {tier} range ({lo:g}–{hi:g} s)")
        ec = self.spec.get("end_card")
        last = beats[-1] if beats else {}
        if not ec and not last.get("brand") and not last.get("comp"):
            self.add("edit", "WARN", "no brand or CTA moment at the end: add an end card, or mark the last beat "
                                     "\"brand\": true if the product and brand are on screen")
        if beats and not ec and float(last.get("dur", 0)) < r.get("payoff", 1.0):
            self.add(f"beat {len(beats)}", "WARN", f"the final beat is held {float(last.get('dur', 0)):.2f} s: "
                                                   f"give the brand/CTA moment {r.get('payoff', 1.0):g} s or more")
        if source_dur := self.spec.get("source_duration"):
            if tier == "full" and total > float(source_dur) + 0.05:
                self.add("edit", "WARN", f"the re-cut ({total:.2f} s) is longer than the original ({float(source_dur):.2f} s)")

    def run_carousel(self):
        slides = self.spec.get("slides", [])
        r = dict(RULES["carousel"])
        try:
            pre = get_preset(self.spec.get("platform", "ig-carousel"))
            r["slides"] = tuple(pre.get("rec_slides", r["slides"]))
            r["max_slides"] = pre.get("max_slides", r["max_slides"])
            r["slide_dur"] = tuple(pre.get("rec_slide_video_dur", r["slide_dur"]))
        except SystemExit:
            pass
        n = len(slides)
        lo, hi = r["slides"]
        if n > r["max_slides"]:
            self.add("carousel", "FAIL", f"{n} slides: the limit is {r['max_slides']}")
        elif not lo <= n <= hi:
            self.add("carousel", "WARN", f"{n} slides: aim for {lo}–{hi} (cut repeats; if removing a slide loses nothing, remove it)")
        for i, s in enumerate(slides):
            where = f"slide {i + 1:02d} {s.get('name', '')}".strip()
            if s.get("type") == "compare" and s.get("dur") is not None:
                s = dict(s, framing={"mode": "stack", "panels": [{"src": s["src2"], "in": s.get("in2", s.get("in", 0))}]})
            elif s.get("type") != "video":
                self.add(where, "WARN", "a still slide in a video carousel: make it a 6-10 s video slide unless the project is stills only")
                continue
            beats = s.get("beats") or [{k: s[k] for k in ("src", "in", "dur", "speed", "framing", "audio", "allow", "why") if k in s}]
            dur = sum(float(b.get("dur", 0)) for b in beats)
            dlo, dhi = r["slide_dur"]
            if dur > r["max_slide_dur"]:
                self.add(where, "FAIL", f"{dur:.1f} s: video slides can be at most {r['max_slide_dur']} s")
            elif not dlo <= dur <= dhi:
                self.add(where, "WARN", f"{dur:.2f} s: video slides read best at {dlo:g}–{dhi:g} s")
            if len(beats) > 1 and not s.get("why_multi"):
                self.add(where, "WARN", f"{len(beats)} shots in one slide: one shot or action per slide reads cleaner "
                                        f"(or give \"why_multi\" for a deliberate sequence)")
            infos, t = [], 0.0
            for j, b in enumerate(beats):
                info = self.check_beat(f"{where} · shot {j + 1}" if len(beats) > 1 else where, b, t, False,
                                       j == len(beats) - 1, hold_rule=False, source_edit=True)
                infos.append(info)
                t += float(b.get("dur", 0))
            self.neighbours(infos)
            # loops cleanly: end close to how it starts
            if infos and infos[0].get("an") is not None and infos[-1].get("an") is not None:
                rv = reversed_motion(infos[-1]["exit"], infos[0]["enter"])
                if rv:
                    self.add(where, "WARN", f"the loop point jars ({rv} from the last frame back to the first)")
        self.total = None
        self.infos = []


def write_report(ck, spec_path, fam):
    out_dir = Path(spec_path).resolve().parent
    L = [f"# Cut check: {Path(spec_path).name}", "",
         f"Platform family: {fam}. {ck.fails} fail, {ck.warns} warn."]
    if getattr(ck, "total", None):
        L.append(f"Edit length: {ck.total:.2f} s.")
    if ck.missing:
        L.append("No analysis for: " + ", ".join(sorted(ck.missing)) + " (run analyze.py on them).")
    if ck.infos:
        L += ["", "## Cuts and their reasons", "", "| beat | source | shot | in → out (s) | why it starts | why it ends |",
              "|---|---|---|---|---|---|"]
        for i in ck.infos:
            if i.get("an") is None:
                continue
            L.append(f"| {i['where']} | {Path(str(i['src'])).name} | S{i['shot']:02d} | {i['in']:.2f} → {i['in'] + i['dur']:.2f} | "
                     f"{'; '.join(i.get('reasons_in') or []) or '–'} | {'; '.join(i.get('reasons_out') or []) or '**none found**'} |")
    if ck.rows:
        L += ["", "## Findings", ""]
        for r in sorted(ck.rows, key=lambda r: {"FAIL": 0, "WARN": 1, "INFO": 2}[r["level"]]):
            L.append(f"- **{r['level']}** {r['where']}: {r['msg']}")
    else:
        L += ["", "No findings."]
    (out_dir / "cutcheck.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out_dir / "cutcheck.json").write_text(json.dumps({"fails": ck.fails, "warns": ck.warns, "rows": ck.rows,
                                                       "missing_analysis": sorted(ck.missing)}, indent=1), encoding="utf-8")
    return out_dir / "cutcheck.md"


def check(spec_path, analysis=None, shot_log=None, quiet=False):
    spec = load_json(spec_path)
    kind = "carousel" if "slides" in spec else "video"
    fam = family(spec.get("platform", ""), kind)
    an_dir = Path(analysis) if analysis else find_default(spec_path, "analysis")
    log = Path(shot_log) if shot_log else find_default(spec_path, "shot_log.json")
    A = Analyses(an_dir)
    if fam == "ad":
        tiers = load_ad_tiers()
        tname = spec.get("tier") or "full"
        t = tiers.get(tname) or tiers.get("full") or {}
        RULES["ad"] = {"min_hold": t.get("min_hold", 1.0), "payoff": t.get("payoff", 1.5), "min": t.get("min"),
                       "max": t.get("max"), "hard_max": t.get("hard_max", False), "tier_name": tname,
                       "total": (t.get("min") or 0, t.get("max") or 9999), "max_total": 9999}
    ck = Checker(spec, spec_path, A, ShotLog(log, None), fam)
    mus = spec.get("audio", {}).get("music") if isinstance(spec.get("audio"), dict) else None
    if mus:
        man = ck.analysis_for(mus)
        if man and man.get("music", {}).get("available"):
            ck.music = man["music"]
    if not A.by_path:
        ck.add("setup", "WARN", f"no analysis found{' in ' + str(an_dir) if an_dir else ''}: run analyze.py first; "
                                f"only length, slide and transition rules were checked")
    if kind == "carousel":
        ck.run_carousel()
    else:
        ck.run_video()
    md = write_report(ck, spec_path, fam)
    if not quiet:
        for r in ck.rows:
            if r["level"] != "INFO":
                print(f"{r['level']:4}  {r['where']}: {r['msg']}")
        print(f"{ck.fails} fail, {ck.warns} warn. Report: {md}")
    return ck


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--analysis", help="folder of analyze.py results (default: _social/analysis)")
    ap.add_argument("--shot-log", help="shot log JSON (default: _social/shot_log.json)")
    a = ap.parse_args()
    if not Path(a.spec).exists():
        die(f"no such spec: {a.spec}")
    ck = check(a.spec, a.analysis, a.shot_log)
    sys.exit(1 if ck.fails else 0)


if __name__ == "__main__":
    main()

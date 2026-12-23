#!/usr/bin/env python3
"""Set up speech recognition (Whisper) for analyze.py, so cuts can follow spoken words.

  python3 setup_speech.py                 install faster-whisper, download the default model (small), test it
  python3 setup_speech.py --check         report what is installed and which model analyze.py will use
  python3 setup_speech.py --model medium  use another size: tiny, base, small, medium, large-v3 (bigger = slower, better)
  python3 setup_speech.py --model-dir D:/whisper-models
                                          keep the model in a folder you choose (copy that folder to use it on
                                          another machine or in a session that can't download)
  python3 setup_speech.py --test clip.mp4 transcribe the first 30 s of a clip with word timestamps

It installs faster-whisper (CTranslate2: no PyTorch needed, runs on CPU, uses a GPU if CUDA is set up),
downloads the model once (small is about 0.5 GB), runs a short check, and saves the choice in
~/.video-skills/speech.json, which analyze.py reads as its default. Nothing is sent anywhere: transcription
runs on this machine. WhisperX (better word timing, needs PyTorch) is used instead if you install it yourself.

Model downloads come from Hugging Face. Where that site is blocked, download the model on a machine that can
reach it (this script with --model-dir), then point --model-dir at the copied folder.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SIZES = ("tiny", "base", "small", "medium", "large-v3", "large-v2", "distil-large-v3",
         "tiny.en", "base.en", "small.en", "medium.en")


def config_path():
    return Path(os.environ.get("VIDEO_SKILLS_SPEECH") or Path.home() / ".video-skills" / "speech.json")


def load_config():
    p = config_path()
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg):
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return p


def importable(name):
    import importlib.util
    return importlib.util.find_spec(name) is not None


def pip_install(pkgs):
    base = [sys.executable, "-m", "pip", "install", "--upgrade"]
    for extra in ([], ["--user"], ["--break-system-packages"]):
        r = subprocess.run(base + extra + pkgs)
        if r.returncode == 0:
            return True
    return False


def model_ref(model, model_dir):
    """What to hand WhisperModel: a folder that already holds the converted model, or the size name."""
    if model_dir:
        d = Path(model_dir)
        for cand in (d, d / model, d / f"faster-whisper-{model}"):
            if (cand / "model.bin").exists():
                return str(cand), None
        return model, str(d)          # size name + download_root
    return model, None


def load_model(model, model_dir=None):
    from faster_whisper import WhisperModel
    ref, root = model_ref(model, model_dir)
    kw = {"download_root": root} if root else {}
    try:
        return WhisperModel(ref, device="auto", compute_type="int8", **kw)
    except Exception:
        return WhisperModel(ref, device="cpu", compute_type="int8", **kw)


def check(cfg):
    print(f"config:          {config_path()}  {'(found)' if cfg else '(none yet)'}")
    print(f"ffmpeg:          {shutil.which('ffmpeg') or 'NOT FOUND (needed)'}")
    for mod, label in (("faster_whisper", "faster-whisper"), ("whisperx", "whisperx"), ("whisper", "openai-whisper")):
        print(f"{label + ':':17}{'installed' if importable(mod) else 'not installed'}")
    if cfg:
        print(f"model:           {cfg.get('model')}  dir: {cfg.get('model_dir') or 'Hugging Face cache'}")
        print(f"last check:      {cfg.get('checked', 'never')}")
    ok = importable("faster_whisper") or importable("whisperx") or importable("whisper")
    print("\nspeech: " + ("ready" if ok and cfg.get("ok") else "not set up: run setup_speech.py"))
    return ok


def tone_wav(path):
    """A second of quiet audio, enough to make the model load and run."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "1.5", str(path)],
                   check=True)


def test(model, model_dir, clip=None, language=None):
    import tempfile
    t0 = time.time()
    m = load_model(model, model_dir)
    print(f"model {model} loaded in {time.time() - t0:.1f} s")
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        if clip:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-t", "30", "-vn", "-ac", "1", "-ar", "16000",
                            str(wav)], check=True)
        else:
            tone_wav(wav)
        t1 = time.time()
        segs, info = m.transcribe(str(wav), word_timestamps=True, vad_filter=True, language=language)
        words = [w for s in segs for w in (s.words or [])]
        print(f"transcribed in {time.time() - t1:.1f} s, language {info.language} ({info.language_probability:.2f})")
        for w in words[:40]:
            print(f"  {w.start:6.2f}-{w.end:6.2f}  {w.word.strip()}")
        if clip and not words:
            print("  (no words found: no speech in the first 30 s, or the language needs --language)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--model", default=None, help="model size (default: the saved one, else small)")
    ap.add_argument("--model-dir", default=None, help="folder to keep models in (default: Hugging Face cache)")
    ap.add_argument("--test", metavar="CLIP", help="transcribe the first 30 s of this clip")
    ap.add_argument("--language", default=None, help="force a language code (en, hi, ja, th, …); default: detect")
    ap.add_argument("--no-install", action="store_true", help="don't pip install anything")
    a = ap.parse_args()
    cfg = load_config()
    if a.check:
        sys.exit(0 if check(cfg) else 1)
    model = a.model or cfg.get("model") or "small"
    if model not in SIZES and not Path(model).exists():
        print(f"unknown model '{model}'; use one of {', '.join(SIZES)} or a folder", file=sys.stderr)
        sys.exit(2)
    model_dir = a.model_dir or cfg.get("model_dir")
    if not shutil.which("ffmpeg"):
        print("ffmpeg isn't on PATH: install it first (https://ffmpeg.org/download.html)", file=sys.stderr)
        sys.exit(1)
    if not importable("faster_whisper"):
        if a.no_install:
            print("faster-whisper isn't installed (pip install faster-whisper)", file=sys.stderr)
            sys.exit(1)
        print("installing faster-whisper …")
        if not pip_install(["faster-whisper"]):
            print("pip couldn't install faster-whisper; install it by hand: pip install faster-whisper", file=sys.stderr)
            sys.exit(1)
    print(f"loading model '{model}' (downloads once{' into ' + model_dir if model_dir else ''}) …")
    try:
        test(model, model_dir, a.test, a.language)
    except Exception as e:
        print(f"\nthe model didn't load: {type(e).__name__}: {e}", file=sys.stderr)
        print("If downloads are blocked here, run this script with --model-dir on a machine that can reach "
              "huggingface.co, copy the folder over and run it again with --model-dir pointing at the copy.",
              file=sys.stderr)
        save_config({**cfg, "engine": "faster-whisper", "model": model, "model_dir": model_dir, "ok": False})
        sys.exit(1)
    p = save_config({"engine": "faster-whisper", "model": model, "model_dir": model_dir, "ok": True,
                     "checked": time.strftime("%Y-%m-%d %H:%M")})
    print(f"\nspeech is ready; analyze.py will use '{model}' by default (saved in {p})")


if __name__ == "__main__":
    main()

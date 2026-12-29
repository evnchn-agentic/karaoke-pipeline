#!/usr/bin/env python3
"""Score word timing on the 79 hand-timed songs of JamendoLyrics MultiLang.

  .venv/bin/python timing/run.py practice    # 40 songs, for trying ideas
  .venv/bin/python timing/run.py heldout     # 39 songs, only to report a final score

First run downloads 400 MB and separates the vocals (about 15 s a song on an M4). Songs are Creative
Commons, many of them NC or ND, so they stay in timing/data/ and are not committed.
"""
import csv
import json
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "bin"))
BASE = "https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/de188c963fd4539bc769b3feb83582e5a9595e36/"
FOLDER = {"English": "en", "French": "fr", "German": "de", "Spanish": "es"}


def fetch(path, dest):
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(urllib.request.urlopen(BASE + urllib.parse.quote(path), timeout=120).read())
    return dest


def songs(which):
    """The split: per language, sorted by file name, even = practice, odd = held out."""
    rows = list(csv.DictReader(fetch("JamendoLyrics.csv", DATA / "JamendoLyrics.csv").open()))
    for lang, folder in sorted(FOLDER.items()):
        names = sorted(r["Filepath"] for r in rows if r["Language"] == lang)
        for i, name in enumerate(names):
            if which == ("practice", "heldout")[i % 2]:
                yield f"{lang[:2].lower()}{i:02d}", folder, name


def main():
    which = sys.argv[1]
    assert which in ("practice", "heldout"), __doc__
    import soundfile as sf
    import torch
    import torchaudio.functional as F

    import align_lyrics
    device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    out = HERE / "out" / which
    out.mkdir(parents=True, exist_ok=True)
    model = align_lyrics.MMS_FA.get_model(with_star=True).to(device)  # load once, not once a song
    align_lyrics.MMS_FA.get_model = lambda **_: model
    for sid, folder, name in songs(which):
        stem = name[:-4]
        mp3 = fetch(f"subsets/{folder}/mp3/{name}", DATA / "mp3" / f"{sid}.mp3")
        fetch(f"annotations/words/{stem}.csv", DATA / which / f"{sid}.csv")
        fetch(f"lyrics/{stem}.words.txt", DATA / "lyrics" / f"{sid}.words.txt")
        lyrics = fetch(f"lyrics/{stem}.txt", DATA / "lyrics" / f"{sid}.txt")
        vocals = DATA / "vocals" / f"{sid}.wav"
        if not vocals.exists():
            subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-d", device,
                            "-o", DATA / "demucs", mp3], check=True, stderr=subprocess.DEVNULL)
            stems = DATA / "demucs" / "htdemucs" / sid
            vocals.parent.mkdir(exist_ok=True)
            audio, rate = sf.read(stems / "vocals.wav", dtype="float32")
            sf.write(vocals, F.resample(torch.from_numpy(audio.mean(1)), rate, 16000).numpy(), 16000)
            for f in stems.iterdir():
                f.unlink()
        wav = torch.from_numpy(sf.read(vocals, dtype="float32")[0])
        lines = [x.strip() for x in lyrics.read_text().split("\n") if x.strip()]
        segments = align_lyrics.align(wav, lines, device=device)
        (out / f"{sid}.json").write_text(json.dumps({"segments": segments}, ensure_ascii=False))
        print("timed", sid, name, file=sys.stderr, flush=True)
    subprocess.run([sys.executable, HERE / "score.py", out, DATA / which, DATA / "lyrics"], check=True)


if __name__ == "__main__":
    main()

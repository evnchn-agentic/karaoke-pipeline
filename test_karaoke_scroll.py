"""Run: python3 test_karaoke_scroll.py"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

BIN = pathlib.Path(__file__).parent / "bin"


def active_lines(segments):
    """Whisper-shaped segments -> cues -> .ass; returns the swept lines"""
    with tempfile.TemporaryDirectory() as tmp:
        src, cues, ass = (f"{tmp}/{n}" for n in ("in.json", "cues.json", "out.ass"))
        pathlib.Path(src).write_text(json.dumps({"segments": segments}))
        subprocess.run([sys.executable, BIN / "whisper_to_cues.py", src, cues], check=True, capture_output=True)
        subprocess.run([sys.executable, BIN / "karaoke_scroll.py", cues, ass], check=True, capture_output=True)
        return [x for x in pathlib.Path(ass).read_text().splitlines() if "\\kf" in x]


def lit(line):
    """[(second after the line starts, text)] for each swept piece, as libass adds up the \\kf times"""
    t, out = 0, []
    for dur, text in re.findall(r"\{(?:[^{}]*)\\kf(\d+)\}([^{]*)", line):
        if text.strip():
            out.append((t / 100, text.strip()))
        t += int(dur)
    return out


word = lambda w, s, e: {"word": w, "start": s, "end": e}
held = {"start": 9.0, "end": 14.0, "text": "舍 不得",
        "words": [word(" 舍", 10.0, 10.5), word(" 不", 13.0, 13.2), word("得", 13.2, 14.0)]}
plain = {"start": 20.0, "end": 22.0, "text": "ab"}
a, b = active_lines([held, plain])
assert "0:00:09.00" in a
assert lit(a) == [(1.0, "舍"), (4.0, "不"), (4.2, "得")], lit(a)  # each at its own time, not evenly
assert lit(b) == [(0.0, "a"), (1.0, "b")], lit(b)  # no word times: spread evenly, as before
print("ok")

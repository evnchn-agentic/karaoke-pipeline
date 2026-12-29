"""Run: .venv/bin/python test_align_lyrics.py   (no model download, takes about 2 seconds)"""
import pathlib
import sys

import torch

sys.path.insert(0, str(pathlib.Path(__file__).parent / "bin"))
import align_lyrics
from align_lyrics import align, spell, split_words

IDS = align_lyrics.MMS_FA.get_dict(star="*")


def heard(events, frames):
    """Fake model output: the given letters at the given frames, silence elsewhere."""
    em = torch.full((frames, len(IDS)), -12.0)
    em[:, 0] = -0.01
    em[:, IDS["*"]] = -3.0
    for frame, letter in events:
        em[frame, 0], em[frame, IDS[letter]] = -12.0, -0.01
    return em


assert split_words("say 你好 now") == [" say", " 你", "好", " now"]
assert split_words("愛,baby") == [" 愛", ",baby"]
assert spell([" für", " don't", " –"], None) == ["fuer", "don't", ""]
assert spell([" 回", "頭", " oh"], "yue") == ["wui", "tau", "oh"]  # Cantonese, not Mandarin "huitou"

# Two lines, 5 s apart, with an ad-lib ("a") between them that is not in the lyrics
# brackets and dashes make no sound and stay with a neighbour
events = [(50, "h"), (52, "i"), (100, "y"), (102, "o"), (200, "a"), (350, "n"), (352, "o")]
align_lyrics.emissions = lambda wav, device: heard(events, 500)
segs = align(None, ["hi – yo", "(no)", "..."])
assert [s["text"] for s in segs] == ["hi – yo", "(no)"]  # a line with nothing to sing is left out
assert [w["word"] for w in segs[0]["words"]] == [" hi –", " yo"]
starts = [w["start"] for s in segs for w in s["words"]]
assert starts == [1.0, 2.0, 7.0], starts
print("ok")

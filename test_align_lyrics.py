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
assert spell([" 一", "千", "零", "一", "夜"], "zh") == ["yi", "qian", "ling", "yi", "ye"]  # not "1", "1000"
assert spell([" 一", "千"], "yue") == ["jat", "cin"]

for words, lang in ([" 回"], None), ([" 回"], "auto"), ([" 私"], "ja"), ([" one", " 2"], "en"), ([" 2", "人"], "yue"):
    try:
        spell(words, lang)
    except SystemExit:
        continue
    raise AssertionError(f"{words} with --lang {lang} should be refused, not mistimed")


class FrameNumbers:
    """Fake model with the real one's frame geometry; column 1 says which frame of the song it heard."""
    def to(self, device): return self
    def eval(self): return self
    def __call__(self, x):
        n = (x.shape[1] - 400) // 320 + 1
        e = torch.zeros(1, n, len(IDS))
        e[0, :, 1] = x[0, :n * 320:320]
        return e, None


# Every frame of the song is heard at its own time, across windows and up to the very end
real = align_lyrics.MMS_FA
for samples in 16000, 480000, 480001, 1000123:
    song = (torch.arange(samples) // 320 + 1).float()  # rising, so only the first tenth is "quiet"
    align_lyrics.MMS_FA = type("Fake", (), {"get_model": lambda **_: FrameNumbers(), "get_dict": real.get_dict})
    em = align_lyrics.emissions(song, "cpu")
    align_lyrics.MMS_FA = real
    assert len(em) == samples // 320
    late = torch.arange(len(em) // 2, len(em))
    assert torch.allclose(em[late, 1], late + 1.0, atol=0.01), samples

# Two lines, 5 s apart, with an ad-lib ("a") between them that is not in the lyrics
# brackets and dashes make no sound and stay with a neighbour
events = [(50, "h"), (52, "i"), (100, "y"), (102, "o"), (200, "a"), (350, "n"), (352, "o")]
align_lyrics.emissions = lambda wav, device: heard(events, 500)
segs = align(None, ["hi – yo", "(no)", "..."])
assert [s["text"] for s in segs] == ["hi – yo", "(no)"]  # a line with nothing to sing is left out
assert [w["word"] for w in segs[0]["words"]] == [" hi –", " yo"]
starts = [w["start"] for s in segs for w in s["words"]]
assert starts == [1.0, 2.0, 7.0], starts
# doubled letters stay two targets
align_lyrics.emissions = lambda wav, device: heard([(50, "a"), (52, "l"), (54, "l")], 100)
assert [(w["start"], w["end"]) for w in align(None, ["all"])[0]["words"]] == [(1.0, 1.1)]

# A method that missed the first chorus is not blamed for the second
sys.path.insert(0, str(pathlib.Path(__file__).parent / "timing"))
from score import score_song
go = [{"word": " Go", "start": 10.1}, {"word": " go!", "start": 11.0}]
assert score_song(go, ["go"] * 4, [0, 1, 10, 11])[:2] == (0.5, 0.5)
assert score_song([], ["go"], [0])[:2] == (0, 0)
print("ok")

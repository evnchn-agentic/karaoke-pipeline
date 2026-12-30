#!/usr/bin/env python3
"""Time the lyrics you already have against the vocals, instead of letting Whisper guess the words.

Writes the same JSON shape as Whisper, one segment per lyric line, so whisper_to_ass.py and
whisper_to_cues.py work on it unchanged.

The acoustic model (torchaudio MMS_FA, 1.2 GB, downloaded on first use) is CC BY-NC 4.0:
non-commercial use only.

Usage: align_lyrics.py <vocals.wav> <lyrics.txt|song.lrc> <out.json> [--lang yue] [--device mps]
"""
import argparse
import json
import re
import sys

import soundfile as sf
import torch
import torchaudio.functional as F
import uroman
from torchaudio.pipelines import MMS_FA

import lrc_to_cues

RATE = 16000
HOP = 320          # samples per output frame of the model
# Seconds heard at a time, plus padding on both sides that is thrown away. In loud music the model
# goes deaf for whole stretches, and rarely for the same stretch at both sizes, so average the two.
WINDOWS = [(30, 4), (10, 3)]
QUIET = 0.1        # a frame this much quieter than the loud parts has no singing in it ...
QUIET_COST = 3.0   # ... so a letter there costs this much extra (log probability)
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")

# uroman turns these characters into digits ("一" -> 1), so they need their Mandarin sound spelled out
MANDARIN = str.maketrans(dict(zip(
    "一二三四五六七八九十百千零嗯陌漆幺仨廿",
    "yi er san si wu liu qi ba jiu shi bai qian ling en mo qi yao sa nian".split())))


def split_words(line):
    """'say 你好 now' -> [' say', ' 你', '好', ' now'], with Whisper's leading space at word starts."""
    words = []
    for chunk in line.split():
        parts = re.findall(rf"{CJK.pattern}|(?:(?!{CJK.pattern}).)+", chunk)
        words += [" " + parts[0], *parts[1:]]
    return words


def spell(words, lang):
    """The sound of each word in the model's 26 letters and apostrophe; '' if it has none."""
    if lang not in ("yue", "zh") and HAN.search("".join(words)):
        sys.exit("The lyrics contain Chinese characters, which sound different in each language: "
                 "pass --lang yue or --lang zh. Japanese works in kana only.")
    if lang == "yue":
        import ToJyutping
        text = "".join(words)
        said = [""] * len(words)
        ends, n = [], 0
        for w in words:
            n += len(w)
            ends.append(n)
        pos = 0
        for char, jyutping in ToJyutping.get_jyutping_list(text):
            i = next(k for k, e in enumerate(ends) if pos < e)
            said[i] += re.sub(r"\d", "", jyutping) if jyutping else char  # wui4 -> wui
            pos += len(char)
    elif lang == "zh":
        said = [w.translate(MANDARIN) for w in words]
    else:
        said = words
    roman = uroman.Uroman()
    said = [roman.romanize_string(s).lower() for s in said]
    numbers = [w.strip() for w, s in zip(words, said) if re.search(r"\d", s)]
    if numbers:
        sys.exit(f"Write numbers the way they are sung (2 -> two): {', '.join(numbers)}")
    return [re.sub(r"[^a-z']", "", s) for s in said]


def emissions(wav, device):
    """How likely each letter is in each frame, as log probabilities (frames x letters)."""
    model = MMS_FA.get_model(with_star=True).to(device).eval()
    frames = len(wav) // HOP
    wav = torch.nn.functional.pad(wav, (0, HOP))  # the model needs a little sound after the last frame
    heard = torch.zeros(len(WINDOWS), frames, len(MMS_FA.get_dict(star="*")))
    with torch.inference_mode():
        for w, (chunk, pad) in enumerate(WINDOWS):
            step, pad = chunk * RATE, pad * RATE
            for a in range(0, frames * HOP, step):
                left = min(a, pad)
                e, _ = model(wav[None, a - left:a + step + pad + HOP].to(device))
                e = e[0, left // HOP:(left + step) // HOP].cpu()[:frames - a // HOP]
                heard[w, a // HOP:a // HOP + len(e)] = e
    em = heard.logsumexp(0) - torch.log(torch.tensor(float(len(WINDOWS))))

    # Loudness over half a second around each frame, on the separated vocals
    power = wav[:frames * HOP].view(frames, HOP).pow(2).mean(1)
    loud = torch.nn.functional.avg_pool1d(power[None], 25, 1, 12, count_include_pad=False)[0].sqrt()
    em[loud <= QUIET * loud.quantile(0.95), 1:-1] -= QUIET_COST  # not column 0 (blank) or the last (star)
    return em


def align(wav, lines, lang=None, device="cpu"):
    """lines: list of str -> Whisper-shaped segments"""
    ids = MMS_FA.get_dict(star="*")
    segs = [split_words(line) for line in lines]
    said = spell([w for s in segs for w in s], lang)
    # A star between lines soaks up humming, ad-libs and noise that are not in the lyrics.
    targets, owner, k = [ids["*"]], [None], 0
    for s in segs:
        for _ in s:
            targets += [ids[c] for c in said[k]]
            owner += [k] * len(said[k])
            k += 1
        targets.append(ids["*"])
        owner.append(None)
    em = emissions(wav, device)
    path, scores = F.forced_align(em[None], torch.tensor([targets]), blank=0)
    spans = F.merge_tokens(path[0], scores[0].exp())
    sec = HOP / RATE
    times = {}
    for span, k in zip(spans, owner, strict=True):
        if k is not None:
            start, _ = times.get(k, (span.start * sec, 0))
            times[k] = (start, span.end * sec)
    out, k = [], 0
    for line, s in zip(lines, segs):
        words, bare = [], ""
        for w in s:
            if k in times:
                words.append({"word": bare + w, "start": round(times[k][0], 3), "end": round(times[k][1], 3)})
                bare = ""
            elif words:  # no sound of its own (a dash, a bracket): show it with the word before ...
                words[-1]["word"] += w
            else:        # ... or, at the start of a line, with the word after
                bare += w
            k += 1
        if words:
            out.append({"start": words[0]["start"], "end": words[-1]["end"], "text": line, "words": words})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vocals")
    ap.add_argument("lyrics")
    ap.add_argument("out")
    ap.add_argument("--lang")
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()
    audio, rate = sf.read(args.vocals, dtype="float32", always_2d=True)
    wav = F.resample(torch.from_numpy(audio.mean(1)), rate, RATE)
    if args.lyrics.endswith(".lrc"):
        lines = [cue["text"] for cue in lrc_to_cues.parse(args.lyrics)]
    else:
        lines = [x.strip() for x in open(args.lyrics, encoding="utf-8-sig") if x.strip()]
    if not lines:
        sys.exit(f"no lyrics in {args.lyrics}")
    segments = align(wav, lines, args.lang, args.device)
    json.dump({"segments": segments}, open(args.out, "w"), ensure_ascii=False, indent=1)
    print(f"timed {sum(len(s['words']) for s in segments)} words in {len(segments)} lines -> {args.out}",
          file=sys.stderr)


if __name__ == "__main__":
    main()

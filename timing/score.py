#!/usr/bin/env python3
"""How many sung words light up on time? Compares word timings with hand-made ones.

Every word a person marked counts. A word that is missing or misheard counts as wrong, because the
singer does not see it light up. Scores are averaged per song, as in the published results.

Usage: score.py <hyp-dir with ID.json> <truth-dir with ID.csv> <lyrics-dir with ID.words.txt> [en]
"""
import csv
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

TOLERANCE = 0.3  # seconds, the published tolerance


def norm(word):
    word = unicodedata.normalize("NFKD", word.lower())
    return re.sub(r"[^\w]", "", "".join(c for c in word if not unicodedata.combining(c)))


def score_song(hyp_words, truth_words, truth_starts):
    """-> (share of true words on time, share found, absolute errors in seconds of the found ones)

    Pairs up as many words as possible in order. Where a repeated word leaves a choice, it takes the
    pairing with the most words on time, so a method that missed one chorus is not blamed for the next.
    """
    assert len(truth_words) == len(truth_starts), (len(truth_words), len(truth_starts))
    a, b = [norm(w) for w in truth_words], [norm(w["word"]) for w in hyp_words]
    starts = [w["start"] for w in hyp_words]
    # best[i][j] = (words paired, words on time) using truth from i on and hypothesis from j on
    best = [[(0, 0)] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in reversed(range(len(a))):
        for j in reversed(range(len(b))):
            best[i][j] = max(best[i + 1][j], best[i][j + 1])
            if a[i] == b[j]:
                pairs, good = best[i + 1][j + 1]
                on_time = abs(truth_starts[i] - starts[j]) <= TOLERANCE
                best[i][j] = max(best[i][j], (pairs + 1, good + on_time))
    errors, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if best[i][j] == best[i + 1][j]:
            i += 1
        elif best[i][j] == best[i][j + 1]:
            j += 1
        else:
            errors.append(abs(truth_starts[i] - starts[j]))
            i, j = i + 1, j + 1
    return best[0][0][1] / len(a), len(errors) / len(a), errors


def main():
    hyp_dir, truth_dir, lyrics_dir = map(Path, sys.argv[1:4])
    only = sys.argv[4] if len(sys.argv) > 4 else ""
    rows = []
    for truth in sorted(truth_dir.glob(f"{only}*.csv")):
        hyp = hyp_dir / f"{truth.stem}.json"
        words = [w for w in (lyrics_dir / f"{truth.stem}.words.txt").read_text().split("\n") if w.strip()]
        starts = [float(r["word_start"]) for r in csv.DictReader(truth.open())]
        segments = json.loads(hyp.read_text())["segments"] if hyp.exists() else []  # no output: nothing on time
        on_time, found, errors = score_song([w for s in segments for w in s.get("words", [])], words, starts)
        rows.append((truth.stem, on_time, found, errors))
        print(truth.stem, summary([rows[-1]]))
    for lang in sorted({r[0][:2] for r in rows}) + [""]:
        sel = [r for r in rows if r[0].startswith(lang)]
        print("%-4s %2d songs %s" % (lang or "all", len(sel), summary(sel)))


def summary(rows):
    text = "ON TIME %5.1f%%  found %5.1f%%" % tuple(100 * statistics.mean(r[i] for r in rows) for i in (1, 2))
    found = [r[3] for r in rows if r[3]]
    if found:
        text += "  of the found: mean error %.2f s, median %.2f s" % tuple(
            statistics.mean(f(e) for e in found) for f in (statistics.mean, statistics.median))
    return text


if __name__ == "__main__":
    main()

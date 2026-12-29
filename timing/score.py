#!/usr/bin/env python3
"""How many sung words light up on time? Compares word timings with hand-made ones.

Every word a person marked counts. A word that is missing or misheard counts as wrong, because the
singer does not see it light up. Scores are averaged per song, as in the published results.

Usage: score.py <hyp-dir with ID.json> <truth-dir with ID.csv> <lyrics-dir with ID.words.txt>
"""
import csv
import difflib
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
    """-> (share of true words on time, share found, absolute errors in seconds of the found ones)"""
    assert len(truth_words) == len(truth_starts), (len(truth_words), len(truth_starts))
    a, b = [norm(w) for w in truth_words], [norm(w["word"]) for w in hyp_words]
    errors = []
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        errors += [abs(truth_starts[i + k] - hyp_words[j + k]["start"]) for k in range(n)]
    return sum(e <= TOLERANCE for e in errors) / len(a), len(errors) / len(a), errors


def main():
    hyp_dir, truth_dir, lyrics_dir = map(Path, sys.argv[1:4])
    rows = []
    for truth in sorted(truth_dir.glob("*.csv")):
        hyp = hyp_dir / f"{truth.stem}.json"
        if not hyp.exists():
            continue
        words = [w for w in (lyrics_dir / f"{truth.stem}.words.txt").read_text().split("\n") if w.strip()]
        starts = [float(r["word_start"]) for r in csv.DictReader(truth.open())]
        segments = json.loads(hyp.read_text())["segments"]
        on_time, found, errors = score_song([w for s in segments for w in s.get("words", [])], words, starts)
        rows.append((truth.stem, on_time, found, statistics.mean(errors or [0]), statistics.median(errors or [0])))
        print("%s  on time %5.1f%%  found %5.1f%%  mean error %6.2f s  median %.2f s" % (
            truth.stem, 100 * on_time, 100 * found, *rows[-1][3:]))
    for lang in sorted({r[0][:2] for r in rows}) + [""]:
        sel = [r for r in rows if r[0].startswith(lang)]
        print("%-4s %2d songs  ON TIME %5.1f%%  found %5.1f%%  mean error %.2f s  median %.2f s" % (
            lang or "all", len(sel), *(100 * statistics.mean(r[i] for r in sel) for i in (1, 2)),
            *(statistics.mean(r[i] for r in sel) for i in (3, 4))))


if __name__ == "__main__":
    main()

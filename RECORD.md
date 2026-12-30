# RECORD: does each word light up when it is sung?

Done when: 95% of the words in every language light up within 0.3 s of a person's timing, on songs not used for tuning.

Score now, 39 held-out songs, lyrics given: **95.1%**  |  command: `.venv/bin/python timing/run.py heldout`  |  measured: 2026-12-30, M4 MacBook

| words on time | English | French | German | Spanish | all |
|---|---|---|---|---|---|
| **`--lyrics`, held out (39 songs)** | **91.1%** | 98.2% | 97.2% | 94.4% | **95.1%** |
| `--lyrics`, practice (40 songs) | 87.0% | 90.0% | 99.4% | 97.9% | 93.6% |
| Whisper, no lyrics given, held out | 68.5% | not run | not run | not run | |
| Whisper, no lyrics given, practice | 64.9% | not run | not run | not run | |
| Floor: right words spread evenly over the singing, held out | 6.2% | 7.0% | 7.8% | 6.3% | 6.8% |

Published best on all 20 English songs: 94% ([Durand et al. 2023](https://arxiv.org/abs/2306.07744), table 2).
Ours on the same 20: 89.0%, and half of those were used for tuning.

Frozen: `timing/score.py`, the split in `timing/run.py` and the dataset version it downloads. Try ideas on `practice`; run `heldout` only to report.

What the score does not tell:

- The two rows answer different questions. Whisper has to guess the words, and a wrong word counts as not on time: it found 81% of them, and 85% of those were on time.
- Whisper was run with the flags of `bin/karaoke.sh` and `--lang en`, on the same separated vocals.
- The held-out songs were scored twice: 95.3% first, 95.1% after review fixes that touch the last frames of each song. No setting was changed in between.
- No Cantonese, Mandarin or Japanese song in the set. Checked instead on 7 songs of a Cantonese CD
  against the line stamps of web lyrics files, which are not hand-checked: with one constant shift per song removed, 75% of line starts
  agree within 0.3 s. The shifts reach 1.2 s, and Whisper's word times put the same song's file 1.1 s early too, so much of
  the disagreement is in the files. Cantonese and Mandarin spelling came out about equal there.
- Lyrics in the set match the singing. Lyrics from the web often do not, and nobody has measured that.

## Attempts (newest first, never edit an old row)

| date | model | practice score | what it tried | where it got stuck |
|---|---|---|---|---|
| 2026-12-30 | Claude Opus 5.6 | 93.6% | letters cost more where the vocals are quiet, so words stop landing in guitar solos | three English songs with screaming or "aw ah aw" lines |
| 2026-12-30 | Claude Opus 5.6 | 92.7% | listen in 30 s and in 10 s pieces and average. The model goes deaf for whole stretches of loud music, rarely the same ones at both sizes | same |
| 2026-12-30 | Claude Opus 5.6 | 89.7% | align the given lyrics with `MMS_FA`, 30 s pieces, free filler between lines | when the model goes deaf, whole lines slide by seconds |
| 2026-07-19 | Whisper large-v3-turbo | 64.9% (English) | transcribe, use its word times | 1 word in 5 misheard or missing |

Tried on practice songs and dropped: a penalty on silence, a cost on the filler, a cap on the cost of one letter,
listening to the full mix (alone worse; as an extra view about 1 point for 1.5 times the work).

## What Evan disagreed with

Nothing yet, not reviewed.

## Not tried yet

- The three worst songs: en10 (61%), en00 (63%), fr00 (73%). Lines like "aw ah aw" are never heard as letters.
- Using the line stamps of an `.lrc` as a hint. They would stop every slide of more than a second or two.
- A model trained on singing. `MMS_FA` was trained on speech, and its licence forbids commercial use.
- Saying which lines it is unsure of, so a person knows where to look.

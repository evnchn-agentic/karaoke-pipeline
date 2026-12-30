# karaoke-pipeline

Turn **one legally-owned audio file** into a karaoke lyrics video — in two
formats (original mix + no-vocal instrumental) — fully local, no paid APIs.

```
[audio] ──demucs──► vocals.wav + no_vocals.wav
                       │              │
              whisper (word ts)       │
                       │              │
                  .ass  \kf  ──► ffmpeg burn-in ──► <name>.original.mp4
                                                └─► <name>.karaoke.mp4  (+ .no_vocal.wav)
```

![Scrolling karaoke view — active line sweeps green, context lines dim above/below](demo.gif)

*Scrolling multi-line view (`bin/karaoke_scroll.py`), rendered from Jonathan
Coulton's "Code Monkey" — [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/).*

## Legal note (read first)

This tool does **not** acquire music. Feed it audio **you already own the right
to use** — your own CD rips, purchased downloads, or Creative-Commons tracks.
For a legally-clear test track, *Code Monkey* by Jonathan Coulton is **CC BY-NC
3.0** (free for non-commercial use with attribution) and is available from the
Internet Archive. No commercial recordings are bundled with this repo, and
`.gitignore` deliberately keeps all audio/video and transcribed-lyric JSON out of
version control. The one media file included — `demo.gif` — is a CC BY-NC 3.0
derivative of *Code Monkey*, licensed **separately from the code**; see
[License](#license) below.

## Usage

```bash
bin/karaoke.sh <input-audio> [--lang en|yue|zh|auto] [--res 1280x720]
                             [--device mps|cpu] [--model large-v3-turbo]
                             [--lyrics words.txt|song.lrc]
```

**Have the lyrics? Pass them with `--lyrics`.** The words are then right by definition, and far more of
them light up on time: 91.1% of words within 0.3 s of a person's timing, against 68.5% when Whisper
transcribes (10 English songs that were not used for tuning, see [RECORD.md](RECORD.md)).

- One sung line per text line. An `.lrc` works too: its text is used, its stamps are not.
- Chinese lyrics need `--lang yue` or `--lang zh`, because the same characters sound different.
  Japanese works in kana only. Write numbers the way they are sung (`2` → `two`).
- The model behind it (torchaudio `MMS_FA`, 1.2 GB, downloaded on first use) is
  [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): **non-commercial use only**.

- `--lang` — Whisper language. `en` for English; `yue` for Cantonese (Cantopop),
  `zh` for Mandarin. `auto` = detect.
- `--device` — Demucs device. `mps` (Apple GPU, default) or `cpu`. Auto-falls
  back to cpu if mps errors. (Whisper runs on cpu — openai-whisper's MPS path is
  unreliable.)
- Outputs land in `out/`.

### Batch a folder

```bash
for f in ~/Music/album/*.flac; do bin/karaoke.sh "$f" --lang en; done
```

## What each piece does

| Step | Tool | Output |
|------|------|--------|
| Stem split | Demucs `htdemucs --two-stems=vocals` | `vocals.wav`, `no_vocals.wav` |
| Lyric timing | openai-whisper (`--word_timestamps`) on the **vocals** stem | `vocals.json` |
| Lyric timing with `--lyrics` | `align_lyrics.py` (torchaudio `MMS_FA`) on the **vocals** stem | `vocals.json` |
| Karaoke subs | `whisper_to_ass.py` (`\kf` fill-sweep per word) | `track.ass` |
| Render | `ffmpeg-full` + libass `ass=` filter | two `.mp4` + `.no_vocal.wav` |

Intermediate artifacts live in `work/<hash>/` (per song, ascii-safe dir so the
`ass=` filter never trips over spaces/CJK in real titles).

`bin/` also carries a few extras used to build richer outputs: `karaoke_scroll.py`
(scrolling multi-line view — past/active/future lines, lyrics persist through
interludes), `lrc_to_cues.py` / `whisper_to_cues.py` + `cues_to_ass.py` (drive the
same view from a timed `.lrc` or from Whisper), and `ocr_hardsubs.py` / `bench.py` /
`ssm.py` (OCR burned-in subs, benchmark ASR-vs-OCR, chroma self-similarity).

To make the scrolling view follow the voice, give it word times:
`whisper_to_cues.py vocals.json cues.json && karaoke_scroll.py cues.json out.ass`, where
`vocals.json` is from Whisper or `align_lyrics.py`. Cues from an `.lrc` file still sweep evenly.
Leave unsung lines such as titles or "(MUSIC)" out of the lyrics, or they are timed as if sung.

## Requirements

- `ffmpeg-full` (has libass): `brew install ffmpeg-full`
- `uv` + a sibling `.venv` (demucs/torch, Python 3.11)
- `uvx` for openai-whisper (ephemeral env, downloads model on first run)

## Tuning for CJK (no-space languages)

- Cantonese/Mandarin have no spaces; `whisper_to_ass.py` treats each whisper
  "word" token as a sweep unit, which for CJK is per-character-ish — generally
  fine for karaoke feel.
- Whisper `large-v3-turbo` handles Cantonese but timing on dense/fast lines can
  drift — if a line's sweep lags, `medium` sometimes aligns better; try both.
- If you have an official timed `.lrc`, prefer feeding that (via `lrc_to_cues.py`)
  over ASR — cleaner timing, no transcription errors. For per-character sweeps from it, pass it with
  `--lyrics song.lrc --lang yue`.

## Extending

- **Album-art backdrop**: swap the solid `color=` source for the embedded cover
  art, blurred (`boxblur`), for a nicer background.
- **GPU node**: for large batches, run Demucs on a CUDA machine; the render step
  stays cheap and local.

## License

- **Code** — everything except `demo.gif` — is [MIT](LICENSE).
- **`demo.gif`** is a scrolling-lyrics render derived from *Code Monkey* by
  Jonathan Coulton, and is licensed **separately** under
  [CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/) (attribution,
  **non-commercial only**). It is **not** covered by the MIT license — do not
  reuse it commercially.

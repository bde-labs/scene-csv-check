# scene-csv-check

Prove that a PySceneDetect scene list CSV is self-consistent before you cut video with it.

[![Checks](https://github.com/bde-labs/scene-csv-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/scene-csv-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/scene-csv-check scene-csv-check path/to/bad.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/scene-csv-check
scene-csv-check path/to/bad.csv

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/scene-csv-check.git && cd scene-csv-check
python3 -B -m scene_csv_check samples/bad.csv
python3 -B -m scene_csv_check --frames 285 --cuts samples/clean-2997.csv
bash check
```

Output of `python3 -B -m scene_csv_check samples/bad.csv` (exit code 1):

```text
samples/bad.csv 2 gap error: 1 frame missing after scene 1 (End Frame 90, then Start Frame 92)
samples/bad.csv 2 start-time error: Start Time (seconds) 3.003, expected 3.0364 = (Start Frame - 1) / 30000/1001
samples/bad.csv 2 length-seconds error: Length (seconds) 2.502, expected 2.4691 = Length (frames) / 30000/1001
samples/bad.csv result scenes=3 rate=30000/1001 rate_source=fit errors=3 warnings=0 infos=0
not checked: whether the cuts are good, the video itself, PySceneDetect versions other than 0.6.6 and 0.7.3, variable frame rate video; PySceneDetect's own behaviour wins
```

An offline checker for the scene list CSV that PySceneDetect `list-scenes` writes. It checks that the file's numbers agree with each other: scene numbers, start and end frames, lengths, the seconds and timecode columns, and that the scenes follow each other with no gap or overlap.

**Engineering demo.** It checks the CSV's arithmetic, not whether the cuts are good. It never opens the video, never runs ffmpeg and never uses the network. PySceneDetect's own behaviour wins over this tool. Rules were measured with PySceneDetect 0.6.6 and 0.7.3 on made-up colour clips only.

## Run

    python3 -B -m scene_csv_check [--fps N/D] [--frames N] [--cuts] [--json] SCENES.csv

- `--fps N/D`: the frame rate as whole numbers, for example `30000/1001` or `25`. Without it, the tool picks the best fit among 24000/1001, 24, 25, 30000/1001, 30, 50, 60000/1001 and 60.
- `--frames N`: the video's frame count; the last scene must end on frame N.
- `--cuts`: print each scene's zero-based frame range and the seconds for `ffmpeg -ss <start> -to <end>` (only when the file has no errors).
- `--json`: one JSON object instead of text lines.

Exit 0 when there is no error finding, 1 when there is one, 2 for a usage error or an unreadable file.

## What the file means

- `Start Frame` counts from 1 and `End Frame` is the last frame of the scene (inclusive). The zero-based inclusive range is `Start Frame - 1` to `End Frame - 1`. Do not use the CSV numbers as zero-based ffmpeg `select` numbers: that is off by one.
- `End Time (seconds)` and `End Timecode` are where the next scene starts (exclusive).
- The default file starts with a `Timecode List:` row. pandas and `csv.DictReader` read that row as the header. `list-scenes --skip-cuts` leaves it out.
- Versions round differently: 0.6.6 and 0.7.3 differ by 1 ms on the same clip, so every time check allows 1.1 ms.
- A trimmed run keeps absolute frame numbers, so `--frames` only fits a run over the whole video.

## Checks

| Check | Severity | Rule |
|---|---|---|
| `cut-list-row` | info | the first row is the `Timecode List:` row |
| `header` | error | the header is not the 10 PySceneDetect columns (checks stop) |
| `row-format` | error | a row does not have 10 fields in the expected formats (checks stop) |
| `no-scenes` | error | the header has no scene rows |
| `rate-unknown` | error | no standard rate fits; pass `--fps` |
| `rate-ambiguous` | warning | two or more rates fit equally; the first is used |
| `scene-number` | error | scene numbers are not 1, 2, 3, ... |
| `start-below-1` | error | a start frame is below 1 |
| `end-before-start` | error | an end frame is before its start frame |
| `length-frames` | error | Length (frames) is not End Frame - Start Frame + 1 |
| `gap`, `overlap` | error | a scene does not start right after the previous one ends |
| `start-time` | error | Start Time is not (Start Frame - 1) / rate |
| `end-time` | error | End Time is not End Frame / rate |
| `length-seconds` | error | Length (seconds) is not Length (frames) / rate |
| `timecode-text` | error | a timecode differs from its seconds column |
| `last-frame` | error | with `--frames N`, the last End Frame is not N |

Time checks allow 1.1 ms.

## Test

    bash check

The tests build small made-up CSV files in memory. The samples are made-up: `samples/clean-2997.csv` is the scene list of a 9.5-second clip of three solid colour blocks at 30000/1001 frames per second; `samples/bad.csv` has a one-frame gap.

## Contributing

Bug reports, new synthetic samples and rule corrections with a cited source are welcome.
Open an issue at https://github.com/bde-labs/scene-csv-check/issues or start a thread at https://github.com/bde-labs/scene-csv-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.

# FluteScore

Turn a recording into a single melody for concert flute. FluteScore accepts audio or video, estimates the lead line and exports a printable PDF, editable MusicXML and MIDI. A review sheet points you to moments worth checking by ear.

![Four-note test phrase engraved by FluteScore](assets/example.svg)

*Example output from the included test. Four synthesized notes, C–D–E–G, scored for flute.*

## Run locally

Use Python 3.12 with FFmpeg on your PATH and Cairo installed. Run the following commands in a virtual environment.

```sh
git clone https://github.com/yuyang071220/FluteScore.git flutescore
cd flutescore
python -m pip install -r scripts/requirements.txt
python scripts/score.py solo.wav output/solo --mode flute
python scripts/score.py song.mp4 output/chorus --mode pop --start 42 --end 60
```

Replace the example paths with your own recordings. Use a fresh output folder for each pass. The core transcription pipeline runs locally and requires no API key.

## Use as a skill

For an agent that supports SKILL.md, place this repository in its skills directory under the folder name `flutescore`. Install the dependencies in the environment that runs the scripts. Attach a recording and try this prompt.

> Use $flutescore to transcribe the chorus for concert flute. Keep the original key, suggest breaths and flag uncertain notes.

## Choose a mode

| Mode | Input |
| --- | --- |
| auto | Let the script choose a starting point |
| flute | Solo flute |
| solo | Another single melodic instrument |
| pop | A vocal melody over accompaniment |
| mix | Other recordings with multiple parts |

Use `--plain` to omit phrasing suggestions or `--original-octave` to preserve register. Set a known tempo and meter with `--bpm 120 --meter 4/4`. See `python scripts/score.py --help` for more options.

## Review a transcription

1. Compare `score.pdf` with the recording. Check the pickup, repeated attacks and phrase endings.
2. Find flagged intervals in `review.csv` and source pitches in `notes.csv`. Inspect unflagged sections for omissions too.
3. For dense pop mixes, supply an aligned stem with `--vocals lead.wav`. If you have verified syllable times, pass a CSV with `start_s,end_s` columns to `--syllables`. Times refer to the original recording in seconds.
4. Edit `score.musicxml` in a notation editor. Use `score.mid` for a pitch and rhythm preview.

The result is a draft. Prominent backing parts can displace the lead, and the default 4/4 meter may need correction. The CLI does not generate synchronized videos or rendered flute audio. See [transcription checks](references/checks.md) and [phrasing](references/phrasing.md) for the review workflow.

## Smoke test

Run `python tests/smoke.py` to synthesize a short test phrase and verify the export without downloading any recordings.

## License

[MIT](LICENSE)

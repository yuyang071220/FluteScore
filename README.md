# FluteScore

Attach audio or video to get a single melody for concert flute directly in chat. Optional tools export PDF, MusicXML, MIDI and practice media.

[![FluteScore following the sixth note of a practice phrase](assets/practice.png)](examples/follow.mp4)

[Download the 9-second video](https://raw.githubusercontent.com/yuyang071220/FluteScore/main/examples/follow.mp4) · [Open the review score](examples/review.pdf) · [Read the skill](SKILL.md)

**Try listening for note six.** The generated input plays it 34 cents sharp. The amber note in the review PDF marks the tuning issue. The video plays the transcribed pitch on a simulated flute. The [test](tests/practice.py) includes the source generator.

## Use in chat

Attach a recording and ask **“Write the lead melody here.”** Follow up with **“Check the second-to-last note”** or **“Show numbered notation.”** The default response fits a phone screen. No command line or separate web app is required for inline listening.

- In a chat with FluteScore enabled, simply attach the audio and ask.
- In another audio-capable chat, paste the [English instructions](SKILL.md) with the recording. A GitHub link alone does not install or run a skill. Audio access and pitch accuracy depend on the host.
- For printable files and synchronized playback, request the full export in an environment with the bundled tools installed.

## Browser edition · beta

[Download the standalone HTML](https://github.com/yuyang071220/FluteScore/raw/refs/heads/main/web/index.html) and open it in a modern browser. No installation or network connection is required after downloading. Try the demo or select a short recording. Click a note to replay its source, adjust pitch or delete it. Export CSV or MusicXML, or copy the draft for an AI review.

The lightweight browser detector is designed for clear single lines. Dense mixes may produce extra notes. The on-screen sketch shows pitch with equal spacing. MusicXML uses a user-set tempo and a 4/4 grid. Check the key, rhythm and octave before performing. Audio stays local. Only share copied data deliberately.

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

## Practice mode

```sh
python scripts/score.py song.mp4 output/practice --mode pop --practice
```

Keep the clean performance score and add any of these exports. Use `--practice` for all of them.

| Flag | Files | What to look for |
| --- | --- | --- |
| `--preview` | `flute.mp3` | Simulated flute following the detected attacks, rests and slurs |
| `--video` | `follow.mp4` and `flute.mp3` | One staff at a time, orange for tongued attacks and teal for slurred notes |
| `--review-score` | `review.pdf` and `note_checks.csv` | Colored noteheads with source timestamps and reasons in the CSV |

**Review colors** indicate listening priorities. Green means no local warning. Amber marks checks such as short notes, repeated attacks or pitch near a semitone boundary. Red flags pitch-track conflicts or notes outside the usual flute range. A green note can still be wrong. Check `review.csv` separately for gaps and key uncertainty.

**Playback** uses the source recording's timing with score pitches. Printed durations follow the notation grid. The excerpt starts at video time zero, while CSV timestamps remain relative to the full input. Tied heads share a single attack. Regenerate previews after correcting the transcription. Edits to an exported MusicXML file do not automatically update existing media.

Use FFmpeg with MP3, H.264 and AAC encoding support. Built-in synthesis needs no samples. For sampled playback install the FluidSynth system library and `pyfluidsynth`, then append `--soundfont /path/to/GM.sf2` to a playback command. Supply a General MIDI bank containing flute program 73 (zero-based).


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

The result is a draft. Prominent backing parts can displace the lead, and the default 4/4 meter may need correction. See [transcription checks](references/checks.md) and [phrasing](references/phrasing.md) for the review workflow.

## Smoke test

Run `python tests/smoke.py` to synthesize a short test phrase and verify the export without downloading any recordings.

Run `python tests/practice.py` to check a 16-note excerpt, including tied notation, review flags, decoded audio pitch, video frames and timing.

## License

[MIT](LICENSE)

## Experimental foreground fusion

Run `python scripts/score.py song.wav output/compare --mode pop --fusion --practice` and compare with the normal pass. Also available in mix mode. Use separate passes for vocal stems or aligned syllables. The experimental path attenuates persistent spectral components, checks foreground pitch by normalized autocorrelation and falls back to the standard path when coverage drops or fragmentation increases. Sustained leads and quiet attacks can still be lost. This runs locally without neural weights.

## Compare transcription systems

[FluteBench](benchmarks/FluteBench) provides a three-clip pilot, a shared prompt and a per-clip scorer for external systems.

Run `python tests/benchmark.py output/bench` with a fresh output path. It generates 24 synthetic WAV clips, an answer key and a baseline versus fusion report. The first three scenarios use the same flute detector in both columns. The others use pop mode at 120 BPM before octave adaptation. This is a development set used to tune the fallback, so results cannot estimate accuracy on new recordings.

Give each system only the WAV files. Collect one CSV per clip (for example `clip_01.csv`) with columns `start_s,source_midi` in original concert pitch. Run `python tests/benchmark.py output/comparison --predictions responses`. Matching requires the exact MIDI note and onset within 50 ms. Precision penalizes extra notes, recall penalizes misses, and F1 combines both. Durations and articulation are outside this test.

# FluteBench

A small, public development benchmark for lead melody transcription. The 24 synthetic clips cover eight conditions at three transpositions. This set was used during FluteScore development. Scores do not estimate real-song accuracy.

## Browser edition

[Download FluteBench HTML](https://github.com/yuyang071220/FluteScore/raw/refs/heads/main/benchmarks/FluteBench/index.html) and open it in your browser. No installation or archive required. Choose three or 24 clips, download each WAV, copy the prompt into the AI web chat, then paste its CSV reply back to score. Export results before reloading. Share only the WAV and prompt with the tested model.

## Optional command-line pilot

From the repository root with NumPy and SciPy installed, run

```sh
python benchmarks/FluteBench/run.py prepare output/pilot --pilot
python benchmarks/FluteBench/run.py score output/responses --pilot > pilot.csv
```

Collect responses between the two commands. Use the first command with a fresh directory. The pilot uses clip_02, clip_14 and clip_17 for clean audio, strong accompaniment and rests over backing. Omit both pilot flags to run all 24 clips. The original [benchmark](../../tests/benchmark.py) remains the source of the audio and reference events.

## Manual or desktop-assisted collection

1. Use one new conversation per WAV. Submit only that WAV and the exact [prompt](PROMPT.txt). Keep the generator, reference labels, other model responses and repository links out of the native test.
2. Save the original reply separately. Save the CSV as output/responses/clip_02.csv and so on. Strip only Markdown fences. Do not correct notes, reorder attacks or provide feedback. Keep each model and condition in a separate folder.
3. Log the model label, date, audio support, available tools, elapsed time and failures. A header-only CSV declares zero detected notes. Missing files stop scoring. Record refusal, unsupported audio and invalid format separately. Report completion counts alongside scores.
4. For an assisted run, enable FluteScore only where the service supports executing it. Use the same inputs, prompt and fresh conversations. Return source pitches from notes.csv before octave adaptation. Record the skill revision and settings. Keep tool-assisted results separate from native audio results.

The scorer requires exact MIDI pitch and an onset within 50 ms. Reference windows never overlap. Duplicate predictions increase the prediction count without earning extra hits. The micro row pools counts across clips. Duration, breathing and slur quality are outside this score except for onset tolerance.

Do not send account data, private recordings or credentials. Stay within each service's usage limits. No account login, cloud upload or external model call is performed by this script.

# Transcription checks

## Setup and scope

Install FFmpeg, Cairo and the packages in `scripts/requirements.txt`. Use a fresh output folder for each pass. For example, run `python scripts/score.py /input/song.mp4 /output/pass1 --mode pop`. Check the recording against the requested passage. Preserve the timing of any leading silence.

In pop mode, follow the lead singer through verses and choruses. Include instrumental breaks only on request. Transcribe those passages separately and place them in the same voice at their original times. Prefer a supplied, aligned stem. If Demucs and its weights are already available locally, optionally run `python -m demucs --two-stems=vocals -o OUTPUT INPUT`. Check the stem for backing vocals. A mix estimate cannot identify a singer reliably.

## Review the draft

- Compare review.csv and notes.csv with the original timestamps. Check repeated pitches for new attacks and energy dips. Merge vibrato and breath fluctuations. Preserve fast alternation between stable pitch centers when it forms part of the melody. Recheck suspected omissions locally in solo mode.
- Keep rests where only backing instruments remain. Follow the target line across unisons, octave overlaps and changes of singer. Check both the onset and the landing of slides against repeated phrases, especially before a cadence. Preserve the intended pitch contour.
- For dense mixes, compare the baseline and background-suppressed tracks. Consider duration coverage, short-note frequency and consistency. Inspect the fundamental and harmonics around conflicts, accounting for global tuning drift. Compare nearby repetitions. Avoid combining the tracks into chords. Check quiet passages even if both tracks agree.
- Inspect pickups, syncopation, final notes and key changes. Compare the pulse with half and double tempo. Set known values with `--bpm` and `--meter`. Label an assumed 4/4 meter. Use the melody, cadences and phrase structure to assess key. Correlation only ranks candidates. Preserve chromatic notes. Use `--key G` or `--key e` for spelling. Use `--transpose` in semitones only on request and adjust the key accordingly. Check range by phrase before moving individual notes.

## Syllable alignment

1. Locate consonants, stable vowels and releases in the audio. Check display lag. Use captions for text and approximate boundaries only. Avoid evenly dividing a lyric line.
2. When boundaries are reliable, create a temporary CSV with header `start_s,end_s` and increasing, nonoverlapping intervals in absolute source seconds. Allow gaps. Use one window per stable note, splitting a syllable only for a distinct rhythmic pitch change. Omit pitch labels. Otherwise use the unaligned pass.
3. Rerun with `--mode pop --syllables FILE`. Compare mix and center estimates in crosscheck.csv when stereo evidence is available. The center can retain bass and drums. Do not claim independent stereo evidence for mono input. Resolve disagreements using harmonic structure, timing and repeated lines. Flag remaining uncertainty by source time.
4. For requested lyrics, align supplied syllables beneath notes, leave tied continuations blank and label each system with its source start time. Check glyphs and spacing after rendering.

## Export and evaluation

Keep MusicXML and MIDI synchronized after edits. Render the corrected PDF with the render function in score.py. Inspect ties, rests, bar lengths, lyrics and page breaks. Check note onsets separately from pitch. With reference annotations, use one-to-one matching in mir_eval.transcription with 50 ms onset and 50 cent pitch tolerances. Evaluate offsets separately. Report synthetic tests separately and limit claims to the evaluated material.

## Further reading

- [Flute transcription and annotated data](https://praig.ua.es/2018/09/11/estudio-de-sistemas-de-transcripcion-automatica-para-la-flauta/)
- [Mauch and Dixon on pYIN](https://www.eecs.qmul.ac.uk/~simond/pub/2014/MauchDixon-PYIN-ICASSP2014.pdf)
- [Salamon on melody extraction](https://www.justinsalamon.com/melody-extraction.html)
- [Note evaluation with mir_eval](https://mir-eval.readthedocs.io/stable/api/transcription.html)
- [POP909 dataset](https://arxiv.org/abs/2008.07142)
- [Demucs](https://github.com/facebookresearch/demucs)

The scripts use spectral candidates, pitch paths and segmentation costs. They do not implement the full pYIN or MELODIA algorithms.

---
name: flutescore
description: "Transcribe an audio or video recording into single-line flute sheet music. Use for flute solos, pop vocals, lead melodies in dense mixes, chorus excerpts, flute phrasing, simulated flute previews, synchronized score videos and color-coded note review."
---

# FluteScore

Turn the supplied recording into a playable score for concert flute. Follow the language of the request. Carry forward the approved settings for revisions. Ask for a recording only if none is available.

1. Run `python scripts/score.py INPUT NEW_OUTPUT_DIR --practice` by default from this folder with absolute paths. For a narrower request, omit `--practice` and generate only the relevant extras. Use `--mode flute` for solo flute, `solo` for other monophonic sources, `pop` for songs or `mix` for other ensembles. Prefer an aligned vocal stem with `--vocals FILE` in pop mode. For an excerpt, confirm its boundaries and use `--start` and `--end` in seconds.
2. Keep one lead line in the original key. Preserve rests, repeated attacks and short melodic notes. Remove backing parts and incidental pitch fluctuations. Use `--detailed` for requested ornaments and `--original-octave` to retain register. Otherwise move the whole line by octaves as needed.
3. Follow [Transcription checks](references/checks.md). Review every flagged interval and check for omissions. For verified syllable boundaries, rerun with `--syllables FILE` and resolve differences in crosscheck.csv when available. Check caption lag against the actual audio before assigning syllable boundaries. Check the beat, pickup, octave, phrase endings and modulations before engraving.
4. Apply [Flute phrasing](references/phrasing.md) unless the user wants a plain score. Keep approved pitches and rhythms intact. Check every rendered page and compare playback with the final notes.
5. The practice command generates flute.mp3, follow.mp4, review.pdf and note_checks.csv. For individual outputs use `--preview`, `--video` (includes MP3) or `--review-score`. Use a local GM SF2 with `--soundfont FILE` when available with FluidSynth and pyFluidSynth. Otherwise use built-in synthesis. Preview timing follows source attacks. Orange means tongued and teal means slurred in video. Green, amber and red on the review score indicate no local flag, check and priority respectively. Explain specific flags without implying calibrated confidence. Regenerate practice materials from final events after corrections. Verify pitches and timing before delivery.
6. By default deliver score.pdf, score.musicxml, flute.mp3, follow.mp4, review.pdf and note_checks.csv. Group the last two under review. If the user asks for fewer formats, deliver only those. For a score-only request omit all practice files. For a plain score use `--plain`. For a question about one note, check that passage first and preserve unaffected notes. Report the key, meter, estimated tempo, octave shift and any unresolved timestamps. Distinguish estimates from confirmed values. Never infer an accuracy percentage from agreement between detectors.

## Dense backing
When sustained backing masks the lead, compare the standard draft against a second run with `--mode pop --fusion` or `--mode mix --fusion` in a separate folder. Check new rests, lost attacks, register changes and long notes against the recording. Favor the better supported phrase. Fusion combines spectral tracking, suppressed stationary energy and periodicity checks. It can mistake a held lead for backing. Use the normal workflow for isolated stems and verified syllable windows.

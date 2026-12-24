---
name: flutescore
description: "Transcribe an audio or video recording into single-line flute sheet music. Use for flute solos, pop vocals, lead melodies in dense mixes, chorus excerpts, and flute slurs, tonguing or breath marks."
---

# FluteScore

Turn the supplied recording into a playable score for concert flute. Follow the language of the request. Carry forward the approved settings for revisions. Ask for a recording only if none is available.

1. Run `python scripts/score.py INPUT NEW_OUTPUT_DIR` from this folder with absolute paths. Use `--mode flute` for solo flute, `solo` for other monophonic sources, `pop` for songs or `mix` for other ensembles. Prefer an aligned vocal stem with `--vocals FILE` in pop mode. For an excerpt, confirm its boundaries and use `--start` and `--end` in seconds.
2. Keep one lead line in the original key. Preserve rests, repeated attacks and short melodic notes. Remove backing parts and incidental pitch fluctuations. Use `--detailed` for requested ornaments and `--original-octave` to retain register. Otherwise move the whole line by octaves as needed.
3. Follow [Transcription checks](references/checks.md). Review every flagged interval and check for omissions. For verified syllable boundaries, rerun with `--syllables FILE` and resolve differences in crosscheck.csv. Check the beat, pickup, octave, phrase endings and modulations before engraving.
4. Apply [Flute phrasing](references/phrasing.md) unless the user wants a plain score. Keep approved pitches and rhythms intact. Check every rendered page and compare playback with the final notes.
5. Deliver the PDF. Include editable MusicXML, simulated flute audio or a synchronized score video when requested or established by the conversation. Respect narrower format requests. Report the key, meter, estimated tempo, octave shift and any unresolved timestamps. Distinguish estimates from confirmed values. Never infer an accuracy percentage from agreement between detectors.

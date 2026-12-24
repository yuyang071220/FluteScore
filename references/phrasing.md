# Flute phrasing

Treat articulation as an editorial suggestion. Preserve approved pitches, onsets and measures. Distinguish ties from slurs. Use `--plain` for an unmarked score.

- Lightly tongue the first note of a slur and sustain the air through the group. Rearticulate repeated notes on new syllables. Avoid staccato dots for ordinary tonguing. Leave tied continuations unarticulated.
- Group notes by phrase, breathing and contour. Break at rests and breaths. Review large leaps and difficult finger changes. Use existing gaps for optional breaths before long phrases. Shape dynamics across phrases. Reserve double tonguing for passages that need it.
- For custom markings, call `plan(xml, times, groups, breaths, marks)` from scripts/phrasing.py on a fresh single-voice MusicXML file. Use one start/end pair per attack. Omit tied continuations. Supply inclusive one-based slur pairs, note indices after which to breathe and a dictionary mapping attack indices to dynamics. Run `selfcheck.validate(xml, expected)` with the approved MIDI pitch sequence. Render again and inspect slurs, lyrics and dynamics.
- For playback, drive `perform(rows, sample, sr, length, levels)` from scripts/expression.py with the matching phrasing CSV read through csv.DictReader. Supply normalized mono flute samples of sufficient length. Soften connected attacks and taper phrase endings. Match every simulated pitch to the score. For video, highlight tongued attacks in orange and slurred notes in teal. Explain the colors to the listener.

## Further reading

- [Flute finger movement and acoustic transitions](https://pubmed.ncbi.nlm.nih.gov/19739765/)
- [Breathing and long phrases](https://dael.euracoustics.org/landing_pages/aaua/52021.html)
- [Light tonguing](https://flutecentric.com/notes-flute-topics-playing/flute-articulation/)
- [Seattle Public Schools flute articulation exercise](https://www.seattleschools.org/wp-content/uploads/2021/07/EIM-4-5-Flute-Articulation.pdf)

Grouping thresholds and playback envelopes are editorial choices.

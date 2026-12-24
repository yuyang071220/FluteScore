"""Exercise the CLI with a generated four-note phrase."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np
from scipy.io.wavfile import write

root = Path(__file__).resolve().parents[1]
rate = 16000
t = np.arange(7200) / rate
envelope = np.minimum(1, np.minimum(t, t[-1] - t) / 0.02)
phrase = []
for midi in (72, 74, 76, 79):
    hz = 440 * 2 ** ((midi - 69) / 12)
    phrase.extend([envelope * np.sin(2 * np.pi * hz * t), np.zeros(800)])

with TemporaryDirectory() as tmp:
    source = Path(tmp) / "phrase.wav"
    out = Path(tmp) / "output"
    write(source, rate, (np.concatenate(phrase) * 20000).astype(np.int16))
    subprocess.run([sys.executable, str(root / "scripts/score.py"), str(source),
                    str(out), "--mode", "flute", "--bpm", "120"], check=True)
    score = ET.parse(out / "score.musicxml")
    assert len(score.findall("part")) == 1
    assert [p.text for p in score.findall(".//pitch/step")] == list("CDEG")
    assert (out / "score.pdf").read_bytes().startswith(b"%PDF")
    assert (out / "score.mid").read_bytes().startswith(b"MThd")
    print("Smoke test passed.")

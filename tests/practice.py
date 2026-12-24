"""Check the source clock, ties, review warnings, audio pitch and video streams."""
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np
from scipy.io.wavfile import write

ROOT = Path(__file__).resolve().parents[1]
NOTES = [74, 78, 81, 83, 81, 78, 76, 74, 76, 79, 83, 86, 85, 81, 78, 74]


def example(path):
    phrase = [np.zeros(16000)]
    for i, n in enumerate(NOTES):
        size = 2 if i % 8 == 7 else 1
        t = np.arange(7200 * size) / 16000
        # A deliberately sharp sixth note should trigger a tuning warning.
        hz = 440 * 2 ** ((n - 69 + (.34 if i == 5 else 0)) / 12)
        h = 2 * np.pi * t * hz
        env = np.minimum(1, np.minimum(t, t[-1] - t) / .025)
        tone = env * (np.sin(h) + .13*np.sin(h*2) + .03*np.sin(h*3))
        phrase.extend([tone, np.zeros(800 * size)])
    write(path, 16000, np.int16(np.concatenate(phrase) * 18000))


def practice(folder):
    source = folder/'phrase.wav'
    example(source)
    cmd = [sys.executable, str(ROOT/'scripts/score.py'), str(source), str(folder),
           '--mode', 'flute', '--start', '1', '--bpm', '120']
    subprocess.run(cmd + ['--practice'], check=True)
    with (folder/'note_checks.csv').open() as stream:
        checks = list(csv.DictReader(stream))
    assert [int(row['midi']) for row in checks] == NOTES
    assert checks[5]['status'] == 'check' and checks[0]['status'] == 'clear'
    assert len(ET.parse(folder/'score.musicxml').findall('.//pitch')) > len(NOTES)
    assert (folder/'review.pdf').read_bytes().startswith(b'%PDF')
    for name in ('flute.mp3', 'follow.mp4'):
        data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(folder/name),
                                       '-vn', '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'])
        audio = np.frombuffer(data, dtype='<f4')
        assert abs(len(audio)/16000 - 9) < .05
        for row in checks:
            offset = round((float(row['start_s']) - 1 + .08) * 16000)
            y = audio[offset:offset+4800]
            f = np.argmax(abs(np.fft.rfft(y * np.hanning(len(y)), 16000)))
            assert f and round(69 + 12*np.log2(f/440)) == int(row['midi'])
    video = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(folder/'follow.mp4'),
                                     '-an', '-vf', 'scale=128:40', '-pix_fmt', 'rgb24',
                                     '-f', 'rawvideo', '-'])
    frames = np.frombuffer(video, dtype='uint8').reshape(-1, 40, 128, 3)
    assert len(frames) == 225
    assert not np.array_equal(frames[4, 8:32], frames[17, 8:32])
    subprocess.run(cmd + ['--plain', '--preview'], check=True)
    print('Practice checks passed.')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        practice(Path(tmp))

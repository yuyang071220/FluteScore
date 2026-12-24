"""Optional listening, visually guided practice and editorial review exports."""
import csv
import io
import math
import re
import subprocess
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from scipy.io.wavfile import write
from scipy.signal import lfilter

from expression import perform

RATE = 44100
FPS = 25
COLORS = {'clear': '#08745C', 'check': '#AC6400', 'priority': '#C33140'}


def flute(midi, seconds):
    """Simple breath noise, partials and delayed vibrato, with a deterministic seed."""
    t = np.arange(math.ceil(RATE * seconds)) / RATE
    f = 440 * 2 ** ((midi - 69) / 12)
    vib = np.clip((t - .18) / .30, 0, 1) * np.sin(2*np.pi*5.1*t)
    phase = np.cumsum(2*np.pi*f/RATE * (1 + .0023*vib - .004*np.exp(-t*50)))
    air = np.random.default_rng(midi).standard_normal(t.size)
    air = lfilter([.5, 0, -.5], [1, -.7], air)
    tone = np.sin(phase)
    for k, weight in enumerate((.23, .095, .038, .018), 2):
        if k*f < RATE*.48:
            tone += weight * np.sin(k*phase + k*.7)
    return tone*(1+.025*vib) + air*(.014+.08*np.exp(-t*40))


def soundfont(path):
    """Load the user's GM flute patch without opening an audio device."""
    import fluidsynth
    synth = fluidsynth.Synth(samplerate=float(RATE))
    bank = synth.sfload(str(path.resolve()))
    if bank < 0 or synth.program_select(0, bank, 0, 73) != 0:
        synth.delete()
        raise ValueError('A GM SoundFont with a flute patch is required')
    cache = {}

    def sample(midi, sec):
        size = math.ceil(RATE * sec)
        if midi not in cache or len(cache[midi]) < size:
            synth.noteon(0, midi, 81)
            data = synth.get_samples(max(size, RATE)).reshape(-1, 2).mean(1)
            synth.noteoff(0, midi)
            synth.get_samples(RATE)
            if not data.any():
                raise ValueError('Silent SoundFont patch')
            cache[midi] = data / max(1, data.std())
        return cache[midi]
    return sample, synth.delete


def review_notes(rows, flags, path):
    """Use actual local review signals. A clear note has no detected warning."""
    levels = []
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['index', 'start_s', 'end_s', 'midi', 'status', 'reasons'])
        for row in rows:
            a, b = row['start_s'], row['end_s']
            issues = [text for left, right, text in flags if min(b, right)-max(a, left) > .0001]
            high = any(msg.startswith(('Pitch tracks disagree', 'Octave disagreement',
                                        'Center and mix disagree')) or
                       'Outside the usual flute range' in msg for msg in issues)
            level = 'priority' if high else 'check' if issues else 'clear'
            levels.append(level)
            writer.writerow([row['index'], a, b, row['midi'], level, ' | '.join(issues)])
    return levels


def segments(xml, rows):
    """Map engraved heads, including tie continuations, to one sounded attack."""
    groups = []
    for n in ET.parse(xml).findall('part/measure/note'):
        if n.find('pitch') is None:
            continue
        if n.find("tie[@type='stop']") is None:
            groups.append([])
        groups[-1].append(int(n.findtext('duration')))
    result = []
    for i, (row, weights) in enumerate(zip(rows, groups, strict=True)):
        a, b = row['start_s'], row['end_s']
        if i+1 < len(rows) and rows[i+1]['attack'] == 'slur':
            b = rows[i+1]['start_s']
        pos = a
        for weight in weights:
            end = pos + (b-a)*weight/sum(weights)
            result.append((i, pos, end))
            pos = end
    return result


def review_pdf(xml, heads, levels, render):
    cursor = 0

    def decorate(svg):
        nonlocal cursor
        root = ET.fromstring(svg)
        for head in root.findall('.//*[@class="notehead"]'):
            color = COLORS[levels[heads[cursor][0]]]
            head.attrib.update(fill=color, color=color, stroke=color)
            cursor += 1
        canvas = root.find('.//*[@class="definition-scale"]')
        width, height = map(int, canvas.get('viewBox').split()[-2:])
        for i, (level, label) in enumerate(zip(COLORS, ('No flag', 'Check', 'Priority'))):
            ET.SubElement(canvas, 'text', x=str(width*(.23+.21*i)), y=str(height-320),
                          fill=COLORS[level], style='font: 340px sans-serif',
                          **{'font-size': '340px'}).text = label
        return ET.tostring(root, encoding='unicode')

    render(xml, xml.with_name('review.pdf'), decorate)
    if cursor != len(heads):
        raise ValueError('Mismatch between review heads and notation')


def export(xml, args, events, flags, length, pages, render):
    folder = xml.parent
    rows = [dict(index=i, start_s=a, end_s=b, midi=p+args.transpose,
                 attack='soft', breath_after='0')
            for i, (a,b,p,_) in enumerate(events, 1)]
    if not args.plain:
        with xml.with_suffix('.phrasing.csv').open() as stream:
            for row, plan in zip(rows, csv.DictReader(stream), strict=True):
                row.update(attack=plan['attack'], breath_after=plan['breath_after'])
    heads = segments(xml, rows)
    if args.review_score or args.practice:
        levels = review_notes(rows, flags, folder/'note_checks.csv')
        review_pdf(xml, heads, levels, render)
    if not (args.preview or args.video or args.practice):
        return
    for row in rows:
        for key in ('start_s', 'end_s'):
            row[key] = max(0, row[key]-args.start)
    sample, close = soundfont(args.soundfont) if args.soundfont else (flute, lambda: None)
    try:
        signal = perform(rows, sample, RATE, length, {})
    finally:
        close()
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp)/'flute.wav'
        write(wav, RATE, np.int16(signal * (27500/max(abs(signal).max(), 1e-8))))
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(wav),'-b:a','192k',
                        str(folder/'flute.mp3')], check=True)
        if args.video or args.practice:
            movie(pages(xml), heads, rows, args.start, length, wav, folder/'follow.mp4')


def systems(pages):
    """Yield one isolated line of notation at a time in Verovio viewBox units."""
    import cairosvg
    from PIL import Image

    def xy(node):
        match = re.search(r'translate\(([-.\d]+)[, ]+([-.\d]+)', node.get('transform', ''))
        if not match:
            raise ValueError('Missing Verovio coordinates')
        return tuple(map(float, match.groups()))

    for svg in pages:
        root = ET.fromstring(svg)
        canvas = root.find('.//*[@class="definition-scale"]')
        width = float(canvas.get('viewBox').split()[2])
        margin = canvas.find('.//*[@class="page-margin"]')
        left, top = xy(margin)
        lines = margin.findall('./*[@class="system"]')
        for node in list(margin):
            margin.remove(node)
        for line in lines:
            points = [xy(head[0]) for head in line.findall('.//*[@class="notehead"]')]
            if not points:
                continue
            staff = line.find('.//*[@class="staff"]/{*}path')
            middle = float(staff.get('d').split()[1]) + 360
            scale = 1280 / width
            y0 = middle + top - 130 / scale
            canvas.set('viewBox', f'0 {y0} {width} {260/scale}')
            root.attrib.update(width='1280px', height='260px')
            margin.append(line)
            raw = cairosvg.svg2png(bytestring=ET.tostring(root), background_color='white')
            margin.remove(line)
            yield Image.open(io.BytesIO(raw)).convert('RGB'), [
                (round((x+left+110)*scale), round((y+top-y0)*scale)+70)
                for x,y in points]


def movie(pages, heads, rows, start, length, wav, out):
    from PIL import Image, ImageDraw, ImageFont
    title = ImageFont.load_default(size=27)
    font = ImageFont.load_default(size=22)
    frames = math.ceil(length*FPS)
    cmd = ['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
           '-s','1280x400','-r',str(FPS),'-i','pipe:0','-i',str(wav),
           '-c:v','libx264','-threads','3','-preset','veryfast','-crf','17',
           '-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)]
    pos = frame = 0
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        def show(base, end):
            nonlocal frame
            data = base.tobytes()
            while frame < min(frames, math.ceil((end-start)*FPS)):
                proc.stdin.write(data)
                frame += 1

        for number, (strip, points) in enumerate(systems(pages), 1):
            base = Image.new('RGB', (1280,400), '#112F39')
            base.paste(strip, (0,70))
            d = ImageDraw.Draw(base)
            d.text((34,18), 'FluteScore', font=title, fill='white')
            d.text((1190,22), f'{number:02d}', font=font, fill='white')
            d.text((34,351), 'Tongue', font=font, fill='#FFB96A')
            d.text((160,351), 'Slur', font=font, fill='#5FE2C6')
            for x, y in points:
                i, a, b = heads[pos]
                pos += 1
                show(base, a)
                active = base.copy()
                d = ImageDraw.Draw(active, 'RGBA')
                color = (0,162,134) if rows[i]['attack']=='slur' else (234,132,22)
                d.rounded_rectangle((x-15, min(y-20,155), x+15, max(y+20,245)),
                                    radius=8, fill=color+(65,))
                d.ellipse((x-7,y-29,x+7,y-15), fill=color+(255,))
                d.text((1010,351), f'Note {i+1} / {len(rows)}', fill='white', font=font)
                d.rectangle((0,395,1279*(i+1)/len(rows),399), fill=color+(255,))
                show(active, b)
        if pos != len(heads):
            raise ValueError('Mismatch between video and notation')
        show(base, start+length)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Video encoding failed. Check FFmpeg H.264 and AAC support.')

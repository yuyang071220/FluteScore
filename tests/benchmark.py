"""Generate a reproducible listening set or score external model responses."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np
from scipy.io.wavfile import write

SR = 16000
CASES = ('clean','vibrato','repeat','light','loud','rests','moving','sustain')


def tone(n, t, v=0):
    h = np.cumsum(2*np.pi*440/SR*2**((n-69+v*np.sin(2*np.pi*5.3*t))/12))
    return np.sin(h)+.23*np.sin(2*h)+.08*np.sin(3*h)


def generate(case, shift):
    notes = [74,78,81,83,81,78,76,74,76,79,83,86,85,81,78,74]
    if case == 'repeat':
        notes[1::2] = notes[::2]
    lengths = [8,1,2,1,4,3,1,4,8] if case == 'sustain' else [2]*16
    ref, parts = [], []
    start = 0
    for i, ticks in enumerate(lengths):
        t = np.arange(SR*ticks//4)/SR
        p = notes[i]+shift
        env = np.clip(np.minimum(t,ticks/4-.052-t)/.018,0,1)
        if case == 'rests' and i%4 == 3:
            env *= 0
        else:
            ref.append((start,p))
        parts.append(env*tone(p,t,.4 if case=='vibrato' else 0))
        start += ticks/4
    x = np.concatenate(parts)
    if case in CASES[3:]:
        chords = [(50,57,66),(47,54,62),(43,50,59),(45,52,61)]
        if case in ('moving','sustain'):
            t = np.arange(SR//4)/SR
            x += .7*np.concatenate([tone(chords[i//8][i%3]+shift,t)*
                                    np.exp(-7*t) for i in range(32)])
        else:
            t = np.arange(2*SR)/SR
            x += (.5 if case=='loud' else .18)*np.concatenate([
                sum(tone(n+shift,t) for n in chord)*np.clip(np.minimum(t,2-t)/.04,0,1)
                for chord in chords])
    return np.int16(x/np.max(abs(x))*26000), ref


def run(folder, predictions):
    if predictions is None:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from score import track
        from fusion import fuse
        from lead import reduce_mix
    folder.mkdir(parents=True,exist_ok=False)
    inputs = folder/'inputs'
    inputs.mkdir()
    summary, answers = [], []
    for k,case in enumerate(CASES):
        counts = {}
        for j,shift in enumerate((-2,0,3)):
            name = f'clip_{3*k+j+1:02d}'
            pcm, ref = generate(case,shift)
            write(inputs/(name+'.wav'),SR,pcm)
            answers.extend((name,t,n) for t,n in ref)
            if predictions is not None:
                with (predictions/(name+'.csv')).open(encoding='utf-8-sig') as f:
                    candidates = {'external':[(float(r['start_s']),int(r['source_midi']))
                                               for r in csv.DictReader(f)]}
            else:
                x = pcm.astype('float32')/32768
                mode = 'pop' if k>=3 else 'flute'
                raw = track(x,mode)
                alt = fuse(x,SR,raw,lambda y:track(y,'solo'),[],0) if k>=3 else raw
                candidates = {}
                for key, events in [('baseline',raw),('fusion',alt)]:
                    if k>=3:
                        events = reduce_mix(events,120,x,SR,0)[0]
                    candidates[key] = [(a,p) for a,b,p,c in events]
            for key, pred in candidates.items():
                # Reference attacks are >=250 ms apart, so 50 ms windows never overlap.
                hits = sum(any(abs(a-t)<=.0500001 and p==n for a,p in pred) for t,n in ref)
                counts.setdefault(key,np.zeros(3,int))[:] += [len(ref),len(pred),hits]
        for key,(n,m,h) in counts.items():
            row = [case,key,int(n),int(m),int(h),round(float(h/max(m,1)),4),
                   round(float(h/n),4),round(float(2*h/(n+m)),4)]
            print(*row)
            summary.append(row)
    for filename,header,rows in [('answers','clip,start_s,source_midi',answers),
                                 ('results','case,method,expected,predicted,hits,precision,recall,f1',summary)]:
        with (folder/(filename+'.csv')).open('w',newline='') as f:
            csv.writer(f).writerows([header.split(','),*rows])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--predictions',type=Path)
    args = parser.parse_args()
    run(args.output,args.predictions)

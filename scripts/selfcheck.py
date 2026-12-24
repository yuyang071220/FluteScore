"""Independent mix/center votes over verified intervals and score export checks."""
import csv
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
import numpy as np
from scipy.signal import stft,istft
from lead import aligned

def center_signal(path,sr,start,end):
    data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(Path(path).resolve()),'-vn','-ac','2','-ar',str(sr),'-f','f32le','pipe:1'])
    x=np.frombuffer(data,dtype='<f4').reshape(-1,2)[round(sr*start):None if end is None else round(sr*end)]
    mid=x.mean(axis=1)
    side=(x[:,0]-x[:,1])*.5
    if len(mid)<1280 or np.std(side)<.015*np.std(mid): return None
    # Overlap blocks so long recordings do not require a full-song spectrogram.
    out=np.zeros_like(mid)
    for i in range(0,len(mid),sr*12):
        j=min(len(mid),i+sr*12)
        l=max(0,i-3200)
        r=min(len(mid),j+3200)
        opts=dict(fs=sr,nperseg=1280,noverlap=1120,nfft=4096)
        a=stft(mid[l:r],**opts)[2]
        b=stft(side[l:r],**opts)[2]
        c=a*(abs(a)/(abs(a)+2.8*abs(b)+1e-9))**2
        c[:28]=0
        out[i:j]=istft(c,**opts)[1][i-l:j-l]
    return out if np.std(out)>.02*np.std(mid) else None

def compare(source,events,sr,start,end,windows,folder):
    audio=center_signal(source,sr,start,end)
    if audio is None: return []
    try: alt,other=aligned(audio,sr,start,windows)
    except ValueError:
        return [(start,events[-1][1],'Center signal unavailable. Check the original.')]
    flags=[]
    with (Path(folder)/'crosscheck.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['index','start_s','end_s','mix_midi','center_midi','difference'])
        for i,((a,b,n,c),(_,_,k,d)) in enumerate(zip(events,alt,strict=True),1):
            diff=abs(n-k)
            w.writerow([i,a,b,n,k,diff])
            if diff: flags.append([a,b,'Octave disagreement. Check the phrase register.' if diff==12 else 'Center and mix disagree. Check harmony and slides.'])
    return flags

def validate(xml,expected):
    root=ET.parse(xml)
    actual=[]
    if len(root.findall('part'))!=1 or root.findall('.//chord'):
        raise ValueError('Expected a single melody')
    for el in root.findall('.//note'):
        p=el.find('pitch')
        if p is None or el.find("tie[@type='stop']") is not None: continue
        actual.append(12*(int(p.findtext('octave'))+1)+'C D EF G A B'.index(p.findtext('step'))+int(float(p.findtext('alter','0'))))
    if actual!=list(expected): raise ValueError('Pitch or note count changed on export. Inspect XML before delivery.')
    return actual

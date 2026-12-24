"""Reduce transient ornaments without discarding aligned syllable attacks."""
import csv
import numpy as np
from scipy.ndimage import gaussian_filter1d

def simplify(events,bpm):
    # Only collapse short, connected neighbour tones in a slower context.
    if len(events)<3: return events
    bound=min(.16, 19/bpm, .60*np.median(np.diff([e[0] for e in events])))
    out=[]
    for i,event in enumerate(events):
        a,b,n,c=event
        if out and i+1<len(events) and b-a<bound:
            x,y,p,d=out[-1]
            u,v,q,_=events[i+1]
            if (a-y<=.025 and u-b<=.025 and p!=n!=q and
                min(y-x,v-u)>=max(bound*1.2,1.7*(b-a)) and
                (abs(n-p)<=2 or abs(n-q)<=2)):
                if p==q:
                    # Preserve separate attacks when there is an actual gap.
                    if max(a-y,u-b)<.009:
                        out[-1]=(x,u,p,d)
                        continue
                elif min(p,q)<n<max(p,q) and abs(p-q)<=5:
                    out[-1]=(x,u,p,d)
                    continue
        if out and out[-1][2]==n and out[-1][1]==a and events[i-1][2]!=n:
            x,y,p,d=out.pop()
            out.append((x,b,n,d if y-x>b-a else c))
        else:
            out.append(event)
    return out

def aligned(x,sr,offset,path):
    """Vote for a stable center using harmonic evidence within timed syllables."""
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if not rows: raise ValueError('No syllables')
    grid=np.arange(36.,85.,.1)
    hz=440*2**((grid-69)/12)
    harmonics=np.arange(1,15)
    freqs=hz[:,None]*harmonics
    bins=np.rint(freqs*4096/sr).astype(int)
    valid=freqs<sr*.47
    bins[~valid]=0
    votes=[]
    last=offset
    for row in rows:
        a,b=float(row['start_s']),float(row['end_s'])
        if not last<=a<b<=offset+len(x)/sr+.01:
            raise ValueError('Syllable times must be ordered within the source clip')
        last=b
        segment=x[round((a-offset)*sr):round((b-offset)*sr)]
        if len(segment)<sr*.04 or np.max(abs(segment))<1e-6:
            raise ValueError(f'Check empty or too short syllable at {a}s')
        width=min(1024,len(segment))
        frames=np.lib.stride_tricks.sliding_window_view(segment,width)[::240]
        frames=frames[::max(1,len(frames)//120)]
        mag=abs(np.fft.rfft(frames*np.hanning(width),4096))
        log=np.log1p(100*mag/(np.percentile(mag.max(axis=1),90)+1e-8))
        peaks=np.maximum(0,log-gaussian_filter1d(log,11,axis=1))
        # De-emphasize sustained chord tones that also sound outside the syllable.
        before=x[max(0,round((a-offset-.26)*sr)):round((a-offset)*sr)]
        after=x[round((b-offset)*sr):round((b-offset+.26)*sr)]
        context=[np.lib.stride_tricks.sliding_window_view(y,width)[::240] for y in (before,after) if len(y)>=width]
        if context:
            bg=np.median(abs(np.fft.rfft(np.vstack(context)*np.hanning(width),4096)),axis=0)
            peaks*=mag/(mag+bg*3+1e-9)
        evidence=(peaks[:,bins]*valid*(.35+.65*np.minimum(freqs/1700,1))).sum(axis=2)
        evidence*=np.minimum(hz/345,1)**.96
        # Require a fundamental and reduce the vote of harmonics shared with chords.
        evidence*=.2+.8*np.minimum(1,mag[:,bins[:,0]]/(mag.max(axis=1,keepdims=True)*.22+1e-9))
        vote=gaussian_filter1d(evidence.mean(axis=0),1.5)
        votes.append((a,b,vote))
    centers=np.array([grid[v.argmax()] for _,_,v in votes])
    phase=np.exp(2j*np.pi*centers).mean()
    tuning=np.angle(phase)/(2*np.pi) if len(votes)>=6 and abs(phase)>.35 else 0
    result=[]; flags=[]
    for (a,b,v),pitch in zip(votes,centers):
        n=int(round(pitch-tuning))
        alt=np.where(abs(grid-pitch)>.85,v,0)
        if alt.max()>=v.max()*.82 or abs(pitch-tuning-n)>.36:
            flags.append([a,b,'Close pitch candidates. Check the vowel and resolution.'])
        result.append((a,b,n,round(100*(pitch-n))))
    return result,flags

def reduce_mix(events,bpm,x,sr,offset):
    """Absorb fragments only in noisy mixtures with many sub-beat interruptions."""
    events=simplify(events,bpm)
    limit=min(.19,21/bpm)
    if len(events)<10 or np.mean([b-a<limit for a,b,_,_ in events])<.23:
        return events,[]
    kept=[]; review=[]
    spans=np.array([b-a for a,b,_,_ in events])
    for i,(a,b,p,c) in enumerate(events):
        if not i or i==len(events)-1 or spans[i]>=limit:
            kept.append((a,b,p,c))
            continue
        prev,nxt=events[i-1],events[i+1]
        # Fast runs, separate repeated attacks and isolated notes are structural.
        if (p in (prev[2],nxt[2]) or min(a-prev[1],nxt[0]-b)>.022
            or (max(spans[i-1],spans[i+1])<limit and spans[i]>.7*limit)):
            kept.append((a,b,p,c))
            continue
        # Keep clear attacks after an energy dip.
        cut=round((a-offset)*sr)
        pre=x[max(0,cut-int(.03*sr)):cut]
        post=x[cut:cut+int(.04*sr)]
        if len(pre) and len(post) and np.mean(post**2)>3*np.mean(pre**2):
            kept.append((a,b,p,c))
            continue
        review.append([a,b,'Short fluctuations merged. Check syllable changes and fast notes.'])
        if a-kept[-1][1]<.025 and abs(p-kept[-1][2])<=4:
            kept[-1]=(kept[-1][0],b,*kept[-1][2:])
    return kept,review

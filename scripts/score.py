"""Local monophonic transcription. Times in seconds, grid in sixteenth notes."""
import argparse, csv, io, subprocess
from pathlib import Path
import numpy as np
from scipy.ndimage import median_filter, maximum_filter1d
from scipy.signal import find_peaks

SR, HOP, SIZE = 16000, 160, 4096

def melody_path(candidates, weights, amplitude):
    """Follow one pitch contour, discounting sustained backing and short jumps."""
    midi=69+12*np.log2(candidates*SR/SIZE/440)
    bins=np.rint(midi).astype(int)
    occupancy=np.bincount(bins.ravel(),weights=(weights>.18).ravel())/len(bins)
    strength=weights/(1+2.5*np.maximum(0,occupancy[bins]-.32))
    value=strength[0]
    history=[]
    for t in range(1,len(midi)):
        distance=abs(midi[t-1,:,None]-midi[t,None,:])
        options=value[:,None]-np.minimum(2.5,np.maximum(0,distance-.45)*.28)
        history.append(options.argmax(axis=0))
        value=options.max(axis=0)+strength[t]
    path=[value.argmax()]
    for prev in reversed(history):
        path.append(prev[path[-1]])
    rows=np.arange(len(weights)),path[::-1]
    # A steady tone audible under other leads is likely backing in a gap.
    chosen=bins[rows]
    confidence=strength[rows].copy()
    for n in np.unique(chosen):
        simultaneous=(bins==n)&(weights>.18)&(chosen[:,None]!=n)
        if np.mean(simultaneous.any(axis=1))>.42:
            bed=np.median(amplitude[simultaneous])
            confidence[(chosen==n)&(amplitude[rows]<1.5*bed)]=0
    return candidates[rows],confidence


def stable_notes(p, labels, dips):
    """Find a low-cost note sequence within each continuous attack."""
    starts=np.unique(np.r_[0,dips,np.where(np.diff(labels!=0))[0]+1,len(p)])
    for a,b in zip(starts,starts[1:]):
        if not labels[a] or b-a<6:
            continue
        # Minimise pitch residual plus a cost for every note boundary.
        tones=np.unique(labels[a:b])
        if tones.size==1:
            continue
        cost=np.minimum((p[a:b,None]-tones)**2,2.)
        value=cost[0]
        back=[]
        for row in cost[1:]:
            best=value.argmin()
            switch=value>value[best]+3.25
            back.append((best,switch))
            value=row+np.minimum(value,value[best]+3.25)
        j=value.argmin()
        labels[b-1]=tones[j]
        for i,(best,switch) in enumerate(reversed(back)):
            if switch[j]: j=best
            labels[b-2-i]=tones[j]
    return labels


def choose_mode(x):
    """Estimate polyphony from strong peaks outside one harmonic series."""
    windows=np.lib.stride_tricks.sliding_window_view(x, min(1600,len(x)))
    sample=windows[np.linspace(0,len(windows)-1,min(240,len(windows)),dtype=int)]
    spec=abs(np.fft.rfft(sample*np.hanning(sample.shape[1]),SIZE))
    strength=spec.max(axis=1)
    mixed=[]
    roots=[]
    for row in spec[strength>np.percentile(strength,90)*.12]:
        peaks=find_peaks(row,height=row.max()*.23,distance=7)[0]
        hz=peaks*SR/SIZE
        hz=hz[(hz>=85)&(hz<4000)]
        if len(hz)==0: continue
        ratio=hz/hz[0]
        mixed.append(np.any(abs(ratio-np.rint(ratio))>.08))
        roots.append(hz[0])
    if not roots: return 'solo'
    if np.mean(mixed)>.23: return 'pop'
    return 'flute' if np.percentile(roots,5)>=245 else 'solo'


def decode(path,start=0,end=None):
    data = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path.resolve()),
        '-vn','-ac','1','-ar',str(SR),'-f','f32le','pipe:1'])
    x = np.frombuffer(data,dtype='<f4')
    x=x[round(start*SR):None if end is None else round(end*SR)]
    if len(x)<800 or not np.isfinite(x).all() or np.max(abs(x))<1e-6:
        raise SystemExit('Silent, invalid or too short recording')
    return x


def _track(path,mode,enhanced):
    x=decode(path) if isinstance(path,Path) else path
    if mode=='auto': mode=choose_mode(x)
    low,high = (235,2300) if mode=='flute' else (95,1750)
    k=np.arange(round(low*SIZE/SR),round(high*SIZE/SR))
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(x,480),960)[::HOP]
    pitch=[]; levels=[]; clarity=[]
    pools=[]; features=[]; salience=[]; support=[]
    for i in range(0,len(frames),500):
        frame=frames[i:i+500]
        a=abs(np.fft.rfft(frame*np.hanning(960),SIZE))
        peaks=maximum_filter1d(a,5,axis=1)
        score=a[:,k]+.52*peaks[:,2*k]+.32*peaks[:,3*k]
        score[a[:,k]<.14*a[:,k].max(axis=1,keepdims=True)]=-1
        if mode in ('mix','pop'):
            if enhanced:
                from foreground import foreground
                score=foreground(a,k,SR,SIZE)
            elif mode=='pop':
                # Keep low voices competitive. Reduce bass and high overtone bias.
                hz=k*SR/SIZE
                score*=np.minimum(1,hz/165)**1.6*np.minimum(1,930/hz)
            else:
                score*=np.minimum(1,k*SR/SIZE/330)**1.4
            score[score<maximum_filter1d(score,9,axis=1)]=0
            idx=k[np.argpartition(score,-6,axis=1)[:,-6:]]
            rows=np.arange(len(frame))[:,None]
            pools.append(idx)
            support.append(score[rows,idx-k[0]])
            salience.append(np.maximum(0,score[rows,idx-k[0]]))
            features.append(np.stack([a[rows,idx-1],a[rows,idx],a[rows,idx+1],
                                      np.broadcast_to((a*a).sum(axis=1)[:,None],idx.shape)],axis=2))
            continue
        idx=k[score.argmax(axis=1)]
        left,mid,right=np.log(a[np.arange(len(a))[:,None],idx[:,None]+[-1,0,1]]+1e-10).T
        shift=np.clip(.5*(left-right)/np.minimum(left-2*mid+right,-1e-9),-.5,.5)
        pitch.extend(69+12*np.log2((idx+shift)*SR/SIZE/440))
        levels.extend(np.exp(mid))
        clarity.extend(np.exp(2*mid)/(a*a).sum(axis=1).clip(1e-12))
    if mode in ('mix','pop'):
        weights=np.vstack(salience)
        weights/=np.maximum(weights.max(axis=1,keepdims=True),np.percentile(weights.max(axis=1),90)*.15+1e-9)
        pool=np.vstack(pools)
        idx,confidence=melody_path(pool,weights,np.vstack(features)[:,:,1])
        selected=np.vstack(features)[np.arange(len(idx)),(pool==idx[:,None]).argmax(axis=1)]
        left,mid,right=np.log(selected[:,:3]+1e-10).T
        shift=np.clip(.5*(left-right)/np.minimum(left-2*mid+right,-1e-9),-.5,.5)
        pitch=69+12*np.log2((idx+shift)*SR/SIZE/440)
        levels=selected[:,1]
        power=np.vstack(support)[np.arange(len(idx)),(pool==idx[:,None]).argmax(axis=1)]
        # Combine harmonic support with local level. Low support is a rest candidate.
        evidence=power*np.sqrt(np.minimum(1,levels/(np.percentile(levels,80)+1e-8)))
        weight=median_filter(evidence,7)/(np.percentile(evidence,85)+1e-8)
        valid=(weight>.38)|((weight>.215)&(maximum_filter1d(weight,27)>.51))
        if enhanced: confidence[~valid]=0
        clarity=np.where(confidence>.18,levels**2/selected[:,3].clip(1e-12),0)
    levels=np.array(levels)
    p=median_filter(pitch,5)
    if enhanced and mode in ('mix','pop') and valid.sum()>100:
        phase=np.mean(np.exp(2j*np.pi*p[valid]))
        if abs(phase)>.35:
            p=p-np.angle(phase)/(2*np.pi)
    labels=np.rint(p).astype(int)
    labels[(levels<max(np.percentile(levels,95)*.035,levels.max()*.008))|
           (np.array(clarity)<(.004 if enhanced and mode in ("mix","pop") else .026))]=0
    # Split repeated attacks at deep local dips even if the pitch stays constant.
    dips=find_peaks(-np.log(levels+1e-9),prominence=1.25,distance=8)[0]
    labels=stable_notes(p,labels,dips)
    cuts=np.unique(np.r_[0,np.where(np.diff(labels)!=0)[0]+1,dips,len(labels)])
    events=[]
    for a,b in zip(cuts,cuts[1:]):
        if not labels[a] or b-a<6: continue
        if events and events[-1][2]==labels[a] and a-events[-1][1]<5 and not np.any(
                (dips>=events[-1][1]-1)&(dips<=a+1)):
            events[-1][1]=b
        else: events.append([a,b,int(labels[a])])
    if not events: raise SystemExit('No stable melody detected')
    return [(a/100,b/100,n,round(100*(np.median(p[a:b])-n))) for a,b,n in events]

def track(path,mode,warnings=None,offset=0):
    x=decode(path) if isinstance(path,Path) else path
    if mode=='auto': mode=choose_mode(x)
    if mode not in ('mix','pop'):
        return _track(x,mode,False)
    # Two independent salience calculations. Avoid replacing a well-supported
    # sparse track merely because the foreground pass finds quieter notes.
    def attempt(enhanced):
        try: return _track(x,mode,enhanced)
        except SystemExit as exc:
            if str(exc)!='No stable melody detected': raise
            return []
    candidate=attempt(True)
    original=attempt(False)
    if not candidate and not original: raise SystemExit('No stable melody detected')
    if not original or not candidate: return candidate or original
    size=len(x)//HOP+2
    def raster(events):
        pitches=np.zeros(size,dtype=int)
        for a,b,n,c in events: pitches[round(a*100):round(b*100)]=n
        return pitches
    old=raster(original)
    new=raster(candidate)
    agreement=np.mean(old[old>0]==new[old>0])
    sparse=np.mean([b-a<.16 for a,b,_,_ in original])<.15
    clean=sparse and np.mean(old>0)>.47 and agreement>.75
    if warnings is not None:
        uncertain=median_filter((old!=new).astype(int),13)>0
        edges=np.flatnonzero(np.diff(np.r_[0,uncertain,0]))
        for a,b in edges.reshape(-1,2):
            if b-a>=14:
                warnings.append([round(offset+a/100,3),round(offset+b/100,3),
                    'Pitch tracks disagree. Check backing parts, rests and register.'])
    return original if clean else candidate


def estimate(events):
    gaps=np.diff([e[0] for e in events])
    if not len(gaps): return 100
    def cost(b):
        units=gaps*b/60
        return np.mean((abs(units[:,None]-[.25,.5,.75,1,1.5,2,3,4])+
            [.12,.05,.08,0,.06,.04,.07,.08]).min(axis=1))+.02*abs(b-105)/60
    return min(range(55,181),key=cost)

def pages(xml):
    import verovio
    tk=verovio.toolkit()
    tk.setOptions({'pageWidth':2100,'pageHeight':2970,'scale':40,'breaks':'auto',
                   'footer':'none','svgViewBox':False})
    # Use plain text for tempo in print, avoiding SVG embedded font dependency.
    import xml.etree.ElementTree as ET
    root=ET.parse(xml).getroot()
    for mark in root.findall('.//metronome'):
        value=mark.findtext('per-minute')
        if value and mark.findtext('beat-unit')=='quarter':
            mark.clear()
            mark.tag='words'
            mark.text=f'{value} BPM'
    if not tk.loadData(ET.tostring(root, encoding='unicode')) or not tk.getPageCount(): raise ValueError('Cannot engrave score')
    for i in range(1,tk.getPageCount()+1):
        yield tk.renderToSVG(i)


def render(xml,pdf,decorate=None):
    from pypdf import PdfWriter, PdfReader
    import cairosvg
    out=PdfWriter()
    for svg in pages(xml):
        if decorate:
            svg = decorate(svg)
        page=PdfReader(io.BytesIO(cairosvg.svg2pdf(bytestring=svg.encode()))).pages[0]
        page.scale_to(595.28,841.89)
        out.add_page(page)
    out.write(str(pdf))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('audio',type=Path)
    ap.add_argument('output',type=Path,nargs='?')
    ap.add_argument('--chat',action='store_true',help='Return raw candidate notes as JSON without writing files')
    ap.add_argument('--mode',choices=['auto','solo','flute','mix','pop'],default='auto')
    ap.add_argument('--start',type=float,default=0)
    ap.add_argument('--end',type=float)
    ap.add_argument('--vocals',type=Path,help='Prefer an aligned isolated vocal stem in pop mode')
    ap.add_argument('--original-octave',action='store_true')
    ap.add_argument('--syllables',type=Path,help='CSV with verified start_s,end_s in original seconds')
    ap.add_argument('--detailed',action='store_true',help='Preserve detected ornaments')
    ap.add_argument('--meter',default='4/4')
    ap.add_argument('--bpm',type=int)
    ap.add_argument('--transpose',type=int,default=0)
    ap.add_argument('--key',help='music21 key, e.g. G, e, B-')
    ap.add_argument('--plain',action='store_true',help='Omit suggested phrasing')
    ap.add_argument('--preview', action='store_true', help='Export simulated flute MP3')
    ap.add_argument('--video', action='store_true', help='Export follow-along MP4 and MP3')
    ap.add_argument('--review-score', action='store_true', help='Export flagged PDF and note checks')
    ap.add_argument('--practice', action='store_true', help='Export all practice files')
    ap.add_argument('--soundfont', type=Path, help='Use a local General MIDI SF2 for playback')
    ap.add_argument('--fusion', action='store_true', help='Experimental periodic foreground check for pop/mix')
    args=ap.parse_args()
    if args.chat:
        if (args.output or args.practice or args.video or args.preview or args.review_score
                or args.soundfont or args.transpose or args.key or args.plain):
            ap.error('--chat returns source candidates only. Omit output and engraving options.')
    elif args.output is None:
        ap.error('output directory required unless using --chat')
    if args.soundfont and not (args.practice or args.video or args.preview):
        ap.error('--soundfont requires --preview, --video or --practice')
    if args.start<0 or (args.end is not None and args.end<=args.start):
        ap.error('Require 0 <= start < end in seconds')
    audio=decode(args.vocals or args.audio,args.start,args.end)
    if args.mode=='auto':
        args.mode='pop' if args.vocals else choose_mode(audio)
        if not args.chat: print('Estimated mode:',args.mode)
    if args.vocals and args.mode!='pop': ap.error('--vocals needs --mode pop')
    if args.fusion and (args.mode not in ('pop','mix') or args.syllables or args.vocals):
        ap.error('--fusion requires pop or mix without syllable windows or a stem')
    from lead import reduce_mix,aligned
    review=[]
    initial_bpm=None
    if args.syllables:
        if args.detailed: ap.error('Choose detailed or aligned melody')
        events,review=aligned(audio,SR,args.start,args.syllables)
    else:
        detected=track(audio,'solo' if args.vocals else args.mode,review,args.start)
        if args.fusion:
            from fusion import fuse
            detected=fuse(audio,SR,detected,lambda y:track(y,'solo'),review,args.start)
        events=[(round(a+args.start,4),round(b+args.start,4),n,c)
                for a,b,n,c in detected]
        if args.mode in ('pop','mix') and not args.detailed:
            raw=events
            initial_bpm=args.bpm or estimate(raw)
            events,fragment_flags=reduce_mix(raw,initial_bpm,audio,SR,args.start)
            review.extend(fragment_flags)
            if not args.chat: print('Main melody:',len(raw),'to',len(events),'events')
    if args.chat:
        import json
        names = 'C C# D D# E F F# G G# A A# B'.split()
        rows = []
        for a,b,p,cents in events:
            p = int(p)
            flags = [msg for left,right,msg in review if left < b and right > a]
            if abs(cents) >= 30:
                flags.append('Pitch near semitone boundary')
            if b-a < .105:
                flags.append('Short attack')
            rows.append(dict(start_sec=float(a),end_sec=float(b),
                             note=names[p%12]+str(p//12-1),midi_pitch=p,flags=flags))
        print(json.dumps(dict(mode=args.mode,source_start=args.start,
                              source_end=args.start+len(audio)/SR,
                              status='unverified_candidates',
                              check_source_identity=args.mode in ('pop','mix'),
                              notes=rows),allow_nan=False))
        return
    if args.syllables and not args.original_octave and args.mode!='pop':
        args.mode='pop'
    if args.mode=='pop':
        print('Source:', 'vocal stem' if args.vocals else 'estimated melody from mix')
        if not args.original_octave:
            def penalty(delta):
                outside=sum(b-a for a,b,p,_ in events if not 60<=p+args.transpose+delta<=96)
                center=abs(np.median([p for _,_,p,_ in events])+args.transpose+delta-72)
                return (outside/sum(b-a for a,b,_,_ in events)+max(0,center-6)*.035,abs(delta))
            shift=min([0,12,24,-12],key=penalty)
            print('Flute octave shift:',shift//12)
            args.transpose+=shift
    bpm=args.bpm or initial_bpm or estimate(events)
    if not 20<=bpm<=320: ap.error('BPM outside 20..320')
    folder=args.output.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    from selfcheck import compare,validate
    if args.syllables and not args.vocals:
        review.extend(compare(args.audio,events,SR,args.start,args.end,args.syllables,folder))
    with (folder/'notes.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['start_s','end_s','source_midi','cents']); w.writerows(events)
    for i,(a,b,n,cents) in enumerate(events):
        flags=[]
        if args.mode=='pop' and i and a-events[i-1][1]>=1.5:
            review.append([events[i-1][1],a,'Check for an interlude, section change or missed notes. Leave backing parts out.'])
        if 0<i<len(events)-1 and b-a<.4 and (n-events[i-1][2])*(n-events[i+1][2])>0 and max(abs(n-events[j][2]) for j in (i-1,i+1))>=7:
            flags.append('Rapid leap. Check for accompaniment bleed.')
        if abs(cents)>=30: flags.append('Pitch near a semitone boundary')
        if b-a<.105: flags.append('Short note or ornament')
        if i and abs(n-events[i-1][2])>=12: flags.append('Large leap or octave error')
        if i and n==events[i-1][2]: flags.append('Repeated attack')
        if not 60<=n+args.transpose<=96: flags.append('Outside the usual flute range')
        if flags: review.append([a,b,' | '.join(flags)])
    from music21 import stream, note, meter, instrument, tempo, clef, metadata, key
    s=stream.Score()
    s.metadata=metadata.Metadata()
    s.metadata.title='FluteScore'
    s.metadata.composer='Melody transcription'
    part=stream.Part()
    part.insert(0,instrument.Flute())
    part.insert(0,clef.TrebleClef())
    part.insert(0,meter.TimeSignature(args.meter))
    part.insert(0,tempo.MetronomeMark(number=bpm))
    cursor=0
    def tick(t): return round((t-events[0][0])*bpm/15)
    for i,(a,b,p,_) in enumerate(events):
        start=max(cursor,tick(a))
        if start>cursor: part.append(note.Rest(quarterLength=(start-cursor)/4))
        if i+1<len(events):
            nxt=events[i+1][0]
            if nxt-b<min(.115,10/bpm): b=nxt
        end=max(start+1,tick(b))
        n=note.Note(p+args.transpose,quarterLength=(end-start)/4)
        part.append(n)
        cursor=end
    note_flags=list(review)
    signature=None
    if args.key:
        signature=key.Key(args.key)
    elif len({n.pitch.pitchClass for n in part.notes})>=4:
        signature=part.analyze('key')
        alternatives=signature.alternateInterpretations
        if alternatives and signature.correlationCoefficient-alternatives[0].correlationCoefficient<.08:
            review.append([args.start,events[-1][1],f'Similar key scores. Compare {signature} / {alternatives[0]}'])
        print('Estimated key:' ,signature,'correlation',round(signature.correlationCoefficient,2))
    if signature is None:
        review.append([args.start,events[-1][1],'Weak key evidence. Using an open key signature.'])
        print('Key uncertain. Neutral signature.')
        signature=key.Key('C')
    with (folder/'review.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow(['start_s','end_s','review'])
        writer.writerows(review)
    spelling={p.pitchClass:p.name for p in signature.pitches}
    part.insert(0,key.KeySignature(signature.sharps))
    for n in part.notes:
        if n.pitch.pitchClass in spelling:
            midi=n.pitch.midi
            n.pitch.name=spelling[n.pitch.pitchClass]
            n.pitch.octave+=(midi-n.pitch.midi)//12
            continue
        if n.pitch.accidental and n.pitch.accidental.alter==0:
            n.pitch.accidental=None
        if n.pitch.accidental and n.pitch.accidental.alter*signature.sharps<0:
            n.pitch=n.pitch.getEnharmonic()
    s.insert(0,part)
    xml=folder/'score.musicxml'
    s.write('musicxml',fp=xml)
    if not args.plain:
        from phrasing import plan
        plan(xml,[(e[0],e[1]) for e in events])
    s.write('midi',fp=folder/'score.mid')
    print(len(events),'notes, quarter BPM',bpm,'meter',args.meter,'fifths',signature.sharps,flush=True)
    validate(xml,[e[2]+args.transpose for e in events])
    render(xml,folder/'score.pdf')
    if args.practice or args.review_score or args.preview or args.video:
        from practice import export
        export(xml, args, events, note_flags, len(audio)/SR, pages, render)

if __name__=='__main__': main()

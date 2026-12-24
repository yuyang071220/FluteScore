"""Shape a sampled flute callback using the same attack plan as the score."""
import numpy as np

def perform(rows,sample,sr,length,levels=None):
    # sample(pitch, seconds) supplies normalized mono samples.
    out=np.zeros(round(sr*length))
    levels=levels or {}
    level=.77
    for i,row in enumerate(rows):
        a,b=float(row['start_s']),float(row['end_s'])
        slur=row['attack']=='slur'
        nxt=rows[i+1] if i+1<len(rows) else None
        linked=nxt is not None and nxt['attack']=='slur'
        end=float(nxt['start_s']) if linked else b
        level=levels.get(i+1,level)
        overlap=min(.018,.12*(end-a))
        start=round(sr*(a-(overlap if slur else 0)))
        stop=min(len(out),round(sr*(end+(overlap if linked else 0))))
        n=stop-start
        if n<4 or start<0: raise ValueError('Invalid note timing')
        skip=round(sr*(.125 if slur else .006))
        tone=sample(int(row['midi']),(n+skip)/sr+.02)[skip:skip+n]
        ramp=np.ones(n)
        L=max(1,min(n//3,round(sr*(2*overlap if slur else .023))))
        release=.14 if row['breath_after']=='1' or not nxt else .054
        R=max(1,min(n//3,round(sr*(2*overlap if linked else release))))
        ramp[:L]=np.sin(np.linspace(0,np.pi/2,L))
        ramp[-R:]=np.cos(np.linspace(0,np.pi/2,R))
        u=np.linspace(0,1,n)
        shape=1+(.068 if end-a>.5 else .028)*np.sin(np.pi*u)
        if row['breath_after']=='1' or not nxt:
            shape*=1-.35*u**2
        out[start:stop]+=tone*ramp*shape*level
    return out

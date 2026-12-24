"""Foreground salience for dense mono mixes. No source separation required."""
import numpy as np
from scipy.ndimage import gaussian_filter1d,uniform_filter1d,maximum_filter1d

def foreground(mag,k,sr,size):
    hz=k*sr/size
    # Penalize persistent tones without forcing long lead notes to disappear.
    noise=uniform_filter1d(mag,121,axis=0,mode='reflect')
    local=mag/(mag+1.8*noise+1e-8)
    energy=np.log1p(140*mag/(np.maximum(mag.max(axis=1,keepdims=True),1e-7)))
    contrast=np.maximum(0,energy-gaussian_filter1d(energy,10,axis=1))
    peaks=maximum_filter1d(contrast*(.25+local),3,axis=1)
    total=peaks[:,k]*.65
    for h in range(2,13):
        idx=h*k
        ok=idx<mag.shape[1]
        total[:,ok]+=peaks[:,idx[ok]]*(.45+.55*np.minimum(1,hz[ok]*h/1600))
    level=mag[:,k]/(mag[:,k].max(axis=1,keepdims=True)+1e-9)
    total*=np.minimum(1,hz/310)**.72*np.minimum(1,950/hz)
    total*=np.minimum(1,level/.26)**.65
    total[mag[:,k]<maximum_filter1d(mag,7,axis=1)[:,k]]=0
    return total

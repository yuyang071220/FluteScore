"""Conservative fusion of the mixed lead path and a periodic foreground."""
import numpy as np
from scipy.signal import stft, istft, find_peaks
from scipy.ndimage import uniform_filter1d


def foreground_audio(audio, sr):
    # Penalize stationary accompaniment using a 1.6 second local mean.
    # Leave some energy in sustained notes. Bound STFT memory on long tracks.
    out = np.zeros_like(audio)
    for i in range(0, len(audio), 12*sr):
        end = min(len(audio), i+12*sr)
        left = max(i-sr, 0)
        block = audio[left:end+sr]
        opts = dict(fs=sr, nperseg=960, noverlap=800)
        z = stft(block, **opts)[2]
        mag = abs(z)
        floor = uniform_filter1d(mag, 161, axis=1, mode='nearest')
        z *= np.clip(1-floor/(mag+1e-8), .16, 1)
        y = istft(z, **opts)[1]
        out[i:end] = y[i-left:end-left]
    return out


def periodic_pitch(x, sr):
    """Independent time-domain pitch using normalized autocorrelation peaks."""
    x = x - x.mean()
    if len(x) < 256 or not np.any(x):
        return None
    c = np.correlate(x, x, 'full')[len(x)-1:]
    energy = np.r_[0., np.cumsum(x.astype(float)**2)]
    lag = np.arange(min(len(c)//2, sr//90+2))
    sim = 2*c[lag]/(energy[len(x)-lag]+energy[-1]-energy[lag]+1e-12)
    peaks = find_peaks(sim, height=.68)[0]
    peaks = peaks[peaks >= sr/1900]
    if not len(peaks):
        return None
    k = peaks[0]
    delta = .5*(sim[k-1]-sim[k+1])/min(-1e-10, sim[k-1]-2*sim[k]+sim[k+1])
    return 69+12*np.log2(sr/(k+delta)/440)


def fuse(audio, sr, baseline, solo, flags, offset):
    if len(audio) < sr:
        return baseline
    y = foreground_audio(audio, sr)
    try:
        candidates = solo(y)
    except SystemExit as exc:
        if str(exc) != 'No stable melody detected':
            raise
        return baseline
    levels = np.array([np.std(y[round(a*sr):round(b*sr)]) for a,b,*_ in candidates])
    ref = np.percentile(levels, 85)
    accepted = []
    for event, level in zip(candidates, levels):
        a,b,p,_ = event
        mid = round((a+b)*sr/2)
        vote = periodic_pitch(y[mid-480:mid+480], sr)
        if level >= .28*ref and vote is not None and abs(vote-p) < .65:
            accepted.append(event)
    # Switch paths only with broad support. Avoid filling rests with the bass.
    duration = lambda notes: sum(b-a for a,b,*_ in notes)
    # A busier residual often follows arpeggios or splits a sustained lead.
    if len(accepted) > len(baseline) or any(
            b-a >= .8 and sum(min(b,d)-max(a,c) > .06 for c,d,*_ in accepted) >= 3
            for a,b,*_ in baseline):
        return baseline
    if len(accepted) < 3 or duration(accepted) < .62*duration(baseline):
        return baseline
    for source, other in ((baseline, accepted), (accepted, baseline)):
        for a,b,p,_ in source:
            if not any(n == p and min(b,d)-max(a,c) >= .5*(b-a) for c,d,n,_ in other):
                flags.append([round(offset+a,4),round(offset+b,4),
                              'Pitch tracks disagree. Check foreground, sustain and rests.'])
    return accepted

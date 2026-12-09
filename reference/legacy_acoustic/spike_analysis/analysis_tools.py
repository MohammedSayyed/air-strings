import numpy as np, soundfile as sf, librosa, sys
def env_db(x, sr, hop_ms=2.0):
    hop = int(sr*hop_ms/1000); fr = hop*4
    m = x.mean(axis=1) if x.ndim == 2 else x
    rms = librosa.feature.rms(y=m, frame_length=fr, hop_length=hop, center=True)[0]
    return 20*np.log10(rms+1e-12), np.arange(len(rms))*hop/sr
def clicks(x, sr, times, win=0.012):
    """High-pass energy burst around event times vs. local baseline (dB). Big positive = click."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    from scipy.signal import butter, sosfilt
    sos = butter(4, 6000, 'hp', fs=sr, output='sos'); h = sosfilt(sos, m)
    out = []
    for t in times:
        a = int((t-0.002)*sr); b = int((t+win)*sr); a0 = int((t-0.06)*sr); b0 = int((t-0.01)*sr)
        e = np.sqrt(np.mean(h[a:b]**2))+1e-12; e0 = np.sqrt(np.mean(h[a0:b0]**2))+1e-12
        out.append(20*np.log10(e/e0))
    return out

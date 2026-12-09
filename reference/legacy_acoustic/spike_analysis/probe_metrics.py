import numpy as np, soundfile as sf, librosa
from scipy.signal import butter, sosfiltfilt
names = ['1_clip_reference', '2_koto', '3_nylon_guitar', '4_harp']
notes = [(0.2, 48), (4.2, 60), (8.2, 72)]
def band_env(m, sr, lo, hi, hop=240):
    sos = butter(4, [lo, hi], 'bp', fs=sr, output='sos'); y = sosfiltfilt(sos, m)
    e = librosa.feature.rms(y=y, frame_length=hop*4, hop_length=hop)[0]
    return 20*np.log10(e+1e-12), np.arange(len(e))*hop/sr
def t60(db, t, t0, lo_off=0.15, span=1.5):
    s = (t >= t0+lo_off) & (t <= t0+lo_off+span)
    k = np.polyfit(t[s], db[s], 1)[0]; return -60/k if k < 0 else np.inf
def run(n, suffix):
    x, sr = sf.read(f'renders/{n}_probe{suffix}.wav'); m = x.mean(axis=1)
    row = []
    for t0, midi in notes:
        f0 = librosa.midi_to_hz(midi)
        d1, tt = band_env(m, sr, f0*0.9, f0*1.1); d3, _ = band_env(m, sr, 2500, 4000)
        seg = m[int((t0+0.02)*sr):int((t0+0.12)*sr)]
        cen = librosa.feature.spectral_centroid(y=seg, sr=sr, n_fft=2048).mean()
        e_tot = np.sum(m[int(t0*sr):int((t0+3.5)*sr)]**2)
        row.append(dict(note=librosa.midi_to_note(midi), T60f=t60(d1, tt, t0), T60hf=t60(d3, tt, t0, 0.05, 0.4), cen=cen, E=e_tot))
    S = 0.5*(x[:,0]-x[:,1]); M = 0.5*(x[:,0]+x[:,1]); sm = 10*np.log10(np.mean(S**2)/np.mean(M**2)+1e-20)
    return row, sm
for n in names:
    d, smd = run(n, '_dry'); b, smb = run(n, '_body'); f, smf = run(n, '')
    print(f"\n== {n}")
    for i in range(3):
        print(f"  {d[i]['note']}: string T60 fund {d[i]['T60f']:4.1f}s, 2.5-4k {d[i]['T60hf']:4.2f}s | attack centroid string {d[i]['cen']:5.0f} Hz, +body {b[i]['cen']:5.0f}, full {f[i]['cen']:5.0f} | energy body/string {10*np.log10(b[i]['E']/d[i]['E']):+5.1f} dB, room adds {10*np.log10(f[i]['E']/b[i]['E']):+5.1f} dB")
    print(f"  side/mid: full {smf:5.1f} dB")

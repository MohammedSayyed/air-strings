import sys; sys.path.insert(0, '/home/claude/voice')
import numpy as np, soundfile as sf, librosa, pyloudnorm as pyln
from analysis_tools import env_db, clicks
names = ['1_clip_reference', '2_koto', '3_nylon_guitar', '4_harp']
exp_notes = [(0.40, 1.30, 'D4'), (1.50, 2.30, 'G3'), (2.50, 3.40, 'C5'),
             (6.20, 6.40, 'C4'), (6.50, 6.62, 'D4'), (6.70, 6.82, 'D#4'), (6.90, 7.02, 'G4'), (7.10, 7.22, 'G#4'),
             (7.30, 7.42, 'C5'), (7.50, 7.80, 'D5'), (8.30, 8.42, 'G4'), (8.90, 9.30, 'C4')]
def band_db(x, sr, a, b, lo, hi):
    seg = x[int(a*sr):int(b*sr)].mean(axis=1)
    S = np.abs(np.fft.rfft(seg*np.hanning(len(seg))))**2; f = np.fft.rfftfreq(len(seg), 1/sr)
    return 10*np.log10(S[(f>=lo)&(f<hi)].sum()+1e-20)
for n in names:
    x, sr = sf.read(f'renders/{n}.wav'); xd, _ = sf.read(f'renders/{n}_dry.wav')
    meter = pyln.Meter(sr); L = meter.integrated_loudness(x)
    pk = 20*np.log10(np.abs(x).max())
    m = x.mean(axis=1)
    f0, vf, vp = librosa.pyin(m, fmin=150, fmax=700, sr=sr, frame_length=4096, hop_length=256)
    tt = librosa.times_like(f0, sr=sr, hop_length=256)
    ok = []
    for a, b, e in exp_notes:
        s = (tt >= a) & (tt <= b); v = f0[s]; v = v[~np.isnan(v)]
        got = librosa.hz_to_note(np.median(v)).replace('♯', '#') if len(v) else 'nan'
        cents = 100*(librosa.hz_to_midi(np.median(v)) - librosa.note_to_midi(e)) if len(v) else np.nan
        ok.append(f"{e}:{'ok' if got==e else got}({cents:+.0f}c)")
    # choke on the DRY render (room tails would mask it): level 5.47-5.50 vs 5.40
    dbd, td = env_db(xd, sr, 2.0)
    lvl = lambda a, b: dbd[(td >= a) & (td <= b)].max()
    choke = lvl(5.50, 5.70) - lvl(5.30, 5.44)
    # decay: final chord window 14.5-18.3 (dry)
    s = (td >= 14.5) & (td <= 18.3); slope = np.polyfit(td[s], dbd[s], 1)[0]
    # re-tune transients (dry)
    cl = clicks(xd, sr, [6.45, 6.65, 6.85, 7.05, 7.25, 7.45, 7.85, 8.05, 8.25, 8.45, 8.65, 8.85])
    # brightness: spectral centroid 20-120 ms after the 2.4 s C5 pluck and after the 9.85 s C4 pluck
    cen = []
    for t0 in [2.4, 9.85]:
        seg = m[int((t0+0.02)*sr):int((t0+0.12)*sr)]
        cen.append(float(librosa.feature.spectral_centroid(y=seg, sr=sr, n_fft=2048).mean()))
    # stereo: side/mid
    S = 0.5*(x[:,0]-x[:,1]); M = 0.5*(x[:,0]+x[:,1])
    sm = 10*np.log10(np.mean(S**2)/np.mean(M**2))
    print(f"\n=== {n}: loudness {L:5.1f} LUFS, peak {pk:5.1f} dBFS, side/mid {sm:5.1f} dB")
    print("   pitches:", " ".join(ok))
    print(f"   choke (dry): {choke:5.1f} dB drop within 60 ms | final-chord decay {slope:5.1f} dB/s (T60≈{60/abs(slope):.1f}s)")
    print(f"   re-tune transient max/median: {max(cl):5.1f} / {np.median(cl):5.1f} dB | attack centroid C5-hard {cen[0]:6.0f} Hz, C4-mid {cen[1]:6.0f} Hz")
    if n != '1_clip_reference':
        bands = [(80,160),(160,320),(320,640),(640,1280),(1280,2560),(2560,5120),(5120,10240)]
        diff = [band_db(x,sr,9.4,12.7,lo,hi)-band_db(xd,sr,9.4,12.7,lo,hi) for lo,hi in bands]
        d0 = np.mean(diff)
        print("   body+room colour vs dry (octave bands 80..10k, rel. to mean):", " ".join(f"{d-d0:+.1f}" for d in diff))

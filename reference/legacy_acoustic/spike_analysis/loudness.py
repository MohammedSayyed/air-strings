import numpy as np, soundfile as sf, pyloudnorm as pyln, sys
names = ['1_clip_reference','2_koto','3_nylon_guitar','4_harp']
for n in names:
    x, sr = sf.read(f'/home/claude/voice/renders/{n}.wav'); L = pyln.Meter(sr).integrated_loudness(x)
    # crude true-peak: 4x oversampled peak
    from scipy.signal import resample_poly
    tp = 20*np.log10(np.abs(resample_poly(x, 4, 1, axis=0)).max())
    print(f"{n:18s} {L:6.1f} LUFS  true-peak {tp:5.1f} dBTP")

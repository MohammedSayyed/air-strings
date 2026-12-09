import numpy as np
SR = 48000
def resonz_H(f, freq, rq, sr=SR):
    w = 2*np.pi*freq/sr; B = w*rq; R = 1 - B*0.5; twoR = 2*R; R2 = R*R
    cost = (twoR*np.cos(w))/(1+R2); b1 = twoR*cost; b2 = -R2; a0 = (1-R2)*0.5
    z = np.exp(1j*2*np.pi*f/sr)
    return a0*(1 - z**-2)/(1 - b1*z**-1 - b2*z**-2)
def body_H(f, b):
    H = np.zeros_like(f, dtype=complex)
    for fr, a, rt in zip(b['freqs'], b['amps'], b['rings']):
        H += a*resonz_H(f, fr, 6.91/(np.pi*fr*rt))
    return b['dry'] + b['wet']*H
F = np.array([63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000], float)
def smooth_db(b, f=F):
    # 1/3-octave power average of |H|^2 around each centre
    out = []
    for fc in f:
        ff = np.geomspace(fc/2**(1/6), fc*2**(1/6), 64)
        out.append(10*np.log10(np.mean(np.abs(body_H(ff, b))**2)))
    return np.array(out)
if __name__ == '__main__':
    presets = {
     'koto':  dict(freqs=[92,148,205,268,330,410,520,650,820,1050,1350,1750,2300,2950,3700,4600], amps=[0.5,0.7,0.9,1.0,0.85,0.8,0.7,0.55,0.5,0.45,0.4,0.45,0.55,0.5,0.35,0.22], rings=[0.12,0.10,0.09,0.08,0.07,0.06,0.05,0.045,0.04,0.035,0.03,0.028,0.025,0.02,0.018,0.015], wet=1.6, dry=0.7),
     'nylon': dict(freqs=[98,196,247,392,455,560,690,860,1050,1300,1600,2000,2550,3200,4100,5200], amps=[1.0,0.9,0.55,0.7,0.6,0.5,0.45,0.4,0.38,0.33,0.3,0.26,0.22,0.18,0.12,0.08], rings=[0.16,0.12,0.09,0.07,0.065,0.055,0.05,0.045,0.04,0.035,0.03,0.026,0.022,0.018,0.015,0.012], wet=1.8, dry=0.65),
     'harp':  dict(freqs=[120,185,260,340,430,530,660,820,1010,1250,1550,1950,2450,3100], amps=[0.5,0.6,0.7,0.7,0.6,0.55,0.5,0.45,0.4,0.35,0.3,0.25,0.2,0.15], rings=[0.10,0.09,0.08,0.07,0.06,0.055,0.05,0.045,0.04,0.035,0.03,0.025,0.02,0.018], wet=1.0, dry=0.85)}
    print("Hz     " + " ".join(f"{int(x):>5}" for x in F))
    for n, b in presets.items():
        d = smooth_db(b); print(f"{n:6s} " + " ".join(f"{v:5.1f}" for v in d - d[F.tolist().index(1000)]))

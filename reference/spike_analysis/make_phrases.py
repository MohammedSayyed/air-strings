"""Write the electric test phrases as JSON (the same files ship in the pack as Phase 1 fixtures).

Format: {"name": str, "duration": float, "events": [{"t": float, "op": str, ...}, ...]}
ops: new(string, midi, pan) · tune(string, midi) · pan(string, pan) · pluck(string, pos, force)
     mute(string, release) · free(string) · bend(st) · growl(depth, w) · wobble(on, div) · tempo(bpm)
"""
import json, pathlib, sys

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "phrases")
OUT.mkdir(parents=True, exist_ok=True)
R = lambda v: round(float(v), 4)


class P:
    def __init__(self, name, duration):
        self.name, self.duration, self.ev = name, duration, []

    def add(self, t, op, **kw):
        self.ev.append({"t": R(t), "op": op, **{k: (R(v) if isinstance(v, float) else v) for k, v in kw.items()}})

    def new(self, t, s, midi, pan=0.0): self.add(t, "new", string=s, midi=midi, pan=float(pan))
    def tune(self, t, s, midi): self.add(t, "tune", string=s, midi=midi)
    def pluck(self, t, s, pos=0.15, force=0.75): self.add(t, "pluck", string=s, pos=float(pos), force=float(force))
    def mute(self, t, s, release=0.035): self.add(t, "mute", string=s, release=float(release))
    def bend(self, t, st): self.add(t, "bend", st=float(st))
    def growl(self, t, depth, w): self.add(t, "growl", depth=float(depth), w=float(w))
    def wobble(self, t, on, div=1): self.add(t, "wobble", on=int(on), div=int(div))
    def tempo(self, t, bpm): self.add(t, "tempo", bpm=float(bpm))

    def save(self):
        ev = sorted(self.ev, key=lambda e: e["t"])          # stable: same-time events keep insertion order
        (OUT / f"{self.name}.json").write_text(json.dumps({"name": self.name, "duration": self.duration, "events": ev}, indent=1))


def bend_ramp(p, t0, frm, to, dur, steps):
    for i in range(steps):
        k = i / (steps - 1)
        p.bend(t0 + k * dur, frm + (to - frm) * k ** 1.6)


# ---- audition: the 22 s phrase COBRA approved (electric B), as data --------------------------------
a = P("audition", 22.0)
for s, m, pan in [(0, 39, 0), (1, 39, -0.1), (2, 43, -0.15), (3, 44, 0.15), (4, 48, -0.2), (5, 55, 0.2), (6, 67, 0.25),
                  (10, 48, -0.5), (11, 50, -0.25), (12, 51, 0.0), (13, 55, 0.25), (14, 56, 0.5),
                  (20, 43, 0), (21, 39, 0), (22, 44, -0.3), (23, 51, 0), (24, 56, 0.3)]:
    a.new(0.0, s, m, pan)
a.pluck(0.2, 0, 0.12, 0.9); a.mute(1.35, 0)
chug = lambda t: (a.pluck(t, 1, 0.08, 0.85), a.mute(t + 0.11, 1, 0.03))
for t in [1.5, 1.7, 1.9, 2.1]: chug(t)
a.pluck(2.3, 2, 0.12, 0.85); a.mute(2.68, 2)
a.pluck(2.7, 3, 0.12, 0.85); a.mute(3.08, 3)
for t in [3.1, 3.3]: chug(t)
a.pluck(3.5, 4, 0.12, 0.9); a.pluck(3.51, 5, 0.12, 0.9); a.mute(4.6, 4); a.mute(4.6, 5)
a.pluck(4.8, 6, 0.2, 0.8)
a.tune(5.2, 6, 68); a.pluck(5.2, 6, 0.2, 0.8)
a.tune(5.6, 6, 72); a.pluck(5.6, 6, 0.2, 0.95)
bend_ramp(a, 6.2, 0, -12, 0.6, 30); bend_ramp(a, 6.85, -12, 0, 0.3, 15)          # dive bomb and back
a.mute(7.4, 6)
for i, s in enumerate(range(10, 15)): a.pluck(7.6 + i * 0.035, s, 0.18, 0.8)       # strum
for s in range(10, 15): a.mute(9.4, s)
a.pluck(9.8, 20, 0.12, 0.95); a.growl(9.85, 1, 0)                                   # manual growl
for i in range(30): a.growl(9.9 + 0.8 * i / 29, 1, i / 29)
for i in range(15): a.growl(10.75 + 0.4 * i / 14, 1, 1 - i / 14)
for j in range(2):
    t0 = 11.4 + 0.5 * j
    for i in range(8): a.growl(t0 + 0.12 * i / 7, 1, i / 7)
    for i in range(8): a.growl(t0 + 0.13 + 0.12 * i / 7, 1, 1 - i / 7)
a.mute(12.75, 20); a.growl(12.8, 0, 0)
a.pluck(13.0, 21, 0.12, 0.95); a.growl(13.02, 1, 0); a.wobble(13.02, 1, 1); a.tempo(13.0, 150)   # wobble 1/4
a.wobble(14.6, 1, 2)                                                                 # 1/8 (lands on the next beat)
a.wobble(16.2, 1, 3)                                                                 # 1/8 triplets
a.mute(17.4, 21); a.growl(17.45, 0, 0.6); a.wobble(17.45, 0, 3)
a.pluck(17.8, 22, 0.12, 0.9); a.pluck(17.815, 23, 0.12, 0.9); a.pluck(17.83, 24, 0.12, 0.9)
a.growl(17.85, 0.3, 0.6)
a.save()

# ---- probe: single notes across the range ----------------------------------------------------------
p = P("probe", 30.0)
for i, m in enumerate([39, 48, 60, 72, 84, 92]):
    p.new(0.0, i + 1, m, 0.0); p.pluck(0.2 + 5 * i, i + 1, 0.15, 0.7); p.mute(4.7 + 5 * i, i + 1)
p.save()

# ---- mute: long notes muted, then chugs --------------------------------------------------------------
mu = P("mute", 7.0)
mu.new(0, 1, 39); mu.new(0, 2, 60); mu.new(0, 3, 80); mu.new(0, 4, 39, -0.1)
mu.pluck(0.3, 1, 0.12, 0.9); mu.mute(1.3, 1)
mu.pluck(1.8, 2, 0.15, 0.8); mu.mute(2.8, 2)
mu.pluck(3.3, 3, 0.2, 0.8); mu.mute(4.3, 3)
for t in [5.0, 5.2, 5.4, 5.6]: mu.pluck(t, 4, 0.08, 0.85); mu.mute(t + 0.11, 4, 0.03)
mu.save()

# ---- retune: stepped re-tune while ringing (the reel's drag list) -----------------------------------
rt = P("retune", 6.0)
rt.new(0, 1, 62); rt.pluck(0.3, 1, 0.2, 0.8)
steps = [63, 67, 68, 72, 74, 75, 79, 80, 84, 80, 79, 75, 74, 72, 68, 67, 63, 62]
for i, m in enumerate(steps): rt.tune(1.0 + 0.2 * i, 1, m)
rt.mute(5.0, 1)
rt.save()

# ---- strum + solos (superposition test for amp-per-string) ------------------------------------------
notes = [48, 50, 51, 55, 56]; pans = [-0.5, -0.25, 0.0, 0.25, 0.5]
for k in [None, 0, 1, 2, 3, 4]:
    st = P("strum" if k is None else f"strum_solo_{k}", 3.0)
    for i, (m, pn) in enumerate(zip(notes, pans)): st.new(0, 10 + i, m, pn)
    for i in range(5):
        if k is None or k == i: st.pluck(0.5 + 0.035 * i, 10 + i, 0.18, 0.8)
    st.save()

# ---- whammy: dive an octave and back; a new pluck while bent starts bent ------------------------------
wh = P("whammy", 5.0)
wh.new(0, 1, 72, 0.0); wh.new(0, 2, 67, 0.0)
wh.pluck(0.3, 1, 0.2, 0.9)
bend_ramp(wh, 1.0, 0, -12, 0.6, 30); bend_ramp(wh, 2.0, -12, 0, 0.3, 15)
wh.mute(2.5, 1)
wh.bend(2.6, -5); wh.pluck(2.7, 2, 0.2, 0.9); wh.bend(3.6, 0); wh.mute(4.2, 2)
wh.save()

# ---- growl: vowel sweep in steps on a low note --------------------------------------------------------
gr = P("growl", 5.5)
gr.new(0, 1, 39); gr.pluck(0.2, 1, 0.12, 0.95); gr.growl(0.6, 1, 0.0)
for i in range(11): gr.growl(0.8 + 0.3 * i, 1, i / 10)
gr.growl(4.2, 0, 1.0); gr.mute(4.8, 1)
gr.save()
# same phrase with the growl never engaged: the reference for the growl response and level tests
import copy
go = copy.deepcopy(gr); go.name = "growl_off"
for e in go.ev:
    if e["op"] == "growl": e["depth"] = 0.0
go.save()

# ---- wobble: beat-locked LFO, rate changes requested off the beat, tempo change ------------------------
wb = P("wobble", 9.0)
wb.new(0, 1, 39); wb.pluck(0.2, 1, 0.12, 0.95); wb.tempo(0.0, 150); wb.growl(0.3, 1, 0)
wb.wobble(0.5, 1, 1)          # on (1/4)
wb.wobble(2.13, 1, 2)         # request 1/8 mid-beat -> takes effect at 2.4
wb.wobble(3.71, 1, 3)         # 1/8T -> 4.0
wb.pluck(4.0, 1, 0.12, 0.95)
wb.wobble(5.37, 1, 4)         # 1/16 -> 5.6
wb.tempo(6.5, 120)            # tempo change mid-beat, phase continuous
wb.wobble(8.0, 0, 4)          # off
wb.mute(8.6, 1)
wb.save()

# ---- CPU: 24 and 48 ringing voices -------------------------------------------------------------------
scale = [m for m in range(39, 93) if m % 12 in (0, 2, 3, 7, 8)]
for n, span in [(24, 0.5), (48, 1.0)]:
    c = P(f"cpu{n}", 11.0)
    for i in range(n):
        c.new(0, i + 1, scale[i % len(scale)], -0.7 + 1.4 * (i % 8) / 7)
        c.pluck(0.1 + span * i / n, i + 1, 0.15, 0.8)
    c.save()

# ---- dynamics: same note at four forces (does force still matter through the amp?) -------------------
dy = P("dynamics", 8.5)
dy.new(0, 1, 48)
for i, f in enumerate([0.1, 0.3, 0.6, 0.95]):
    dy.pluck(0.3 + 2 * i, 1, 0.15, f); dy.mute(1.8 + 2 * i, 1)
dy.save()
print("wrote", sorted(f.name for f in OUT.glob("*.json")))

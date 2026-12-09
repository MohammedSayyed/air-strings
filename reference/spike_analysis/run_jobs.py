import json, subprocess, os, sys, pathlib, re
HERE = pathlib.Path(__file__).resolve().parent
ENV = dict(os.environ, QT_QPA_PLATFORM="offscreen", QTWEBENGINE_DISABLE_SANDBOX="1",
           QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu", XDG_RUNTIME_DIR="/tmp/runtime-root")
def run(jobs, tag="jobs"):
    jf = HERE / f"_{tag}.json"; jf.write_text(json.dumps(jobs))
    r = subprocess.run(["sclang", str(HERE.parent / "sc_spike" / "render_jobs.scd"), str(jf)], capture_output=True, text=True, env=ENV, timeout=1800)
    done = re.findall(r"JOB_DONE (\S+) ([\d.]+) ([\d.]+)", r.stdout)
    if "ALL_JOBS_DONE" not in r.stdout:
        print(r.stdout[-3000:], r.stderr[-2000:]); raise SystemExit("render failed")
    return {pathlib.Path(o).stem: (float(t), float(d)) for o, t, d in done}
def job(preset, variant, phrase, out, seed=20261209, master=None):
    j = {"preset": preset, "variant": variant, "phrase": str(HERE.parent / "phrases" / f"{phrase}.json"), "out": str(HERE.parent / "renders" / f"{out}.wav"), "seed": seed}
    if master is not None: j["master"] = master
    return j

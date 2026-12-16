"""G2 replay check: the TD replay passes (td_replay/<run>_pass<N>.tsv, from g2_replay.py) must be identical to each
other and to the pure-Python replay of the same file (edges_<run>.txt, from tools/replay_report.py).

    .venv/bin/python docs/gates/G2/g2_replay_check.py > docs/gates/G2/replay_check.txt
"""
import csv
from pathlib import Path

G2 = Path(__file__).resolve().parent


def td_edges(path):
    rows = list(csv.reader(path.open(), delimiter="\t"))[1:]
    return [(f"{float(t):.4f}", i, k, e, p) for t, i, k, e, p in rows]


def py_edges(path):
    out = []
    for line in path.open():
        if line[:1].isdigit():
            t, i, k, e, p = line.split()
            out.append((f"{float(t):.4f}", i.split("=")[1], k, e, p))
    return out


def main():
    ok = True
    for p1 in sorted((G2 / "td_replay").glob("*_pass1.tsv")):
        run = p1.name[: -len("_pass1.tsv")]
        passes = [td_edges(p) for p in sorted((G2 / "td_replay").glob(f"{run}_pass*.tsv"))]
        py = py_edges(G2 / f"edges_{run}.txt")
        same_passes = all(x == passes[0] for x in passes)
        same_py = passes[0] == py
        ok &= same_passes and same_py
        print(f"{run}: {len(passes)} TD passes, {len(passes[0])} edges each; passes identical: {same_passes}; "
              f"same as the Python replay ({len(py)} edges): {same_py}")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()

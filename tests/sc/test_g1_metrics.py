"""tools/g1_metrics.py: the G1 report's measured-vs-calibration table (PRD §4 evidence)."""
import json

from tools.g1_metrics import CALIBRATION, markdown, rows


def test_rows_pair_measured_with_calibration():
    table = {name: (measured, reference) for name, measured, reference in rows()}
    cal = json.loads(CALIBRATION.read_text())
    assert table["B_audition_lufs"][1] == cal["B_audition_lufs"]
    assert abs(table["B_audition_lufs"][0] - cal["B_audition_lufs"]) <= 0.1   # the port matches the reference
    assert {"B_superposition_db", "A_superposition_db", "B_growl_ratio", "B_wobble_rate 1/8T@150",
            "B_mute_dry drop60 midi39", "C_dynamics peak spread"} <= set(table)


def test_markdown_has_one_row_per_metric():
    r = rows()
    md = markdown(r)
    assert md.count("\n|") == len(r) + 1                               # header separator + one line per metric

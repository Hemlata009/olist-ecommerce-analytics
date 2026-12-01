"""Static checks of the generated Power BI project and the DAX source (no Power BI Desktop needed)."""
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_pbip  # noqa: E402

PB = ROOT / "powerbi"
TMDL = PB / "OlistAnalytics.SemanticModel" / "definition" / "tables"
VISUALS = sorted((PB / "OlistAnalytics.Report" / "definition" / "pages").glob("*/visuals/*/visual.json"))


def model_objects():
    cols, meas = set(), set()
    for f in TMDL.glob("*.tmdl"):
        table = f.stem
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\t(column|measure) ('(?:[^']|'')+'|\S+)", line)
            if m:
                name = m.group(2).strip("'").replace("''", "'")
                (cols if m.group(1) == "column" else meas).add((table, name))
    return cols, meas


def test_dax_source_parses_with_unique_names():
    measures, calc_cols = make_pbip.parse_dax()
    names = [m["name"] for m in measures]
    assert len(names) == len(set(names))
    assert all(m["expr"] for m in measures)
    assert {c["name"] for c in calc_cols} >= {"Seller Revenue", "Revenue Rank", "Delivery Days Bin"}
    for m in measures + calc_cols:  # `id` is a reserved word in DAX and broke Revenue Rank once
        assert not re.search(r"\bVAR id\b", "\n".join(m["expr"]))


@pytest.mark.skipif(not VISUALS, reason="PBIP not generated")
def test_every_visual_field_exists_in_model():
    cols, meas = model_objects()
    missing = []
    for vf in VISUALS:
        state = json.loads(vf.read_text(encoding="utf-8"))["visual"].get("query", {}).get("queryState", {})
        for role in state.values():
            for p in role["projections"]:
                f = p["field"]
                k = "Measure" if "Measure" in f else "Column"
                key = (f[k]["Expression"]["SourceRef"]["Entity"], f[k]["Property"])
                if key not in (meas if k == "Measure" else cols):
                    missing.append((vf.parent.name, k, key))
    assert not missing


@pytest.mark.skipif(not VISUALS, reason="PBIP not generated")
def test_check_page_covers_every_kpi_and_measures_exist():
    _, meas = model_objects()
    ce = pd.read_csv(PB / "data" / "check_expected.csv")
    assert ce.check_id.is_unique
    assert set(ce.measure) <= {m for _, m in meas}
    kpis = {re.match(r"K\d+", m).group(0) for m in ce.measure if re.match(r"K\d+", m)}
    assert kpis >= {f"K{i}" for i in range(1, 18)}


@pytest.mark.skipif(not VISUALS, reason="PBIP not generated")
def test_no_visual_overlaps_or_leaves_canvas():
    for page in {v.parent.parent for v in VISUALS}:
        boxes = []
        for vf in page.glob("*/visual.json"):
            p = json.loads(vf.read_text(encoding="utf-8"))["position"]
            assert p["x"] >= 0 and p["y"] >= 0 and p["x"] + p["width"] <= 1280 and p["y"] + p["height"] <= 720, vf
            boxes.append((vf.parent.name, p["x"], p["y"], p["x"] + p["width"], p["y"] + p["height"]))
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                assert a[3] <= b[1] or b[3] <= a[1] or a[4] <= b[2] or b[4] <= a[2], (page.name, a[0], b[0])

"""Recalculate excel/olist_validation_kpi.xlsx with LibreOffice, check every status cell, save formula results.
Writes reports/results/excel_verification.json and excel_recalc_values.json (used to cache values in the final build)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import openpyxl

from common import RES, ROOT

XL = ROOT / "excel" / "olist_validation_kpi.xlsx"


def recalc():
    tmp = Path(tempfile.mkdtemp(prefix="xlcheck_"))
    prof = tmp / "profile"
    (prof / "user").mkdir(parents=True)
    (prof / "user" / "registrymodifications.xcu").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        '<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>')
    subprocess.run(["soffice", "-env:UserInstallation=file://" + str(prof), "--headless", "--convert-to", "xlsx", "--outdir", str(tmp / "out"), str(XL)],
                   check=True, capture_output=True, timeout=1200)
    return tmp / "out" / XL.name


def main():
    out = recalc()
    wb = openpyxl.load_workbook(out, data_only=True)
    cache, statuses, bad = {}, 0, []
    for name in ("KPI", "Monthly", "State", "Category", "Lookup_Check", "Data_Checks"):
        ws = wb[name]
        for row in ws.iter_rows(min_row=2):
            for c in row:
                if c.value is not None:
                    cache[name + "!" + c.coordinate] = c.value
        hdrs = [str(c.value).lower() for c in ws[1]]
        stat_cols = [i for i, h in enumerate(hdrs) if h == "status" or (name == "Lookup_Check" and h == "check")]
        for row in ws.iter_rows(min_row=2):
            for i in stat_cols:
                v = row[i].value
                statuses += 1
                if v is None or not str(v).startswith("OK"):
                    bad.append((name, row[i].coordinate, v))
    maxdiff = {}
    for name, col in (("Monthly K1", ("Monthly", "D")), ("Monthly K4", ("Monthly", "H")), ("State", ("State", "E")), ("Category", ("Category", "E")), ("KPI", ("KPI", "E"))):
        ws = wb[col[0]]
        vals = [ws[col[1] + str(r)].value for r in range(2, ws.max_row + 1)]
        maxdiff[name] = max(abs(v) for v in vals if isinstance(v, (int, float)))
    summary = {"status_cells": statuses, "not_ok": len(bad), "max_abs_diff": maxdiff, "bad": bad[:10],
               "engine": "LibreOffice headless full recalculation (OOXMLRecalcMode=0)"}
    (RES / "excel_verification.json").write_text(json.dumps(summary, indent=2, default=str))
    (RES / "excel_recalc_values.json").write_text(json.dumps(cache, default=str))
    print(summary)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

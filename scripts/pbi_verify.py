"""Verifies the PBIP inside a running Power BI Desktop (Windows): finds the local Analysis Services port,
optionally refreshes the model from the CSVs (--refresh), then runs DAX through ADOMD.NET:
- the check page: every row of check_expected must read OK ([Check Status]),
- row counts per table,
- a smoke query per report visual (same fields and measures as the visual) to catch DAX errors.
Writes reports/results/powerbi_dax_check.csv, powerbi_visual_smoke.csv and powerbi_verification.json."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

from common import RES
from make_pbip import PBI_BIN, RP, TABLES

PS = r"""
$ErrorActionPreference = 'Stop'
$d = '{tmp}'
Copy-Item '{bin}\Microsoft.PowerBI.Tabular.dll','{bin}\Microsoft.PowerBI.Tabular.Json.dll','{bin}\Microsoft.PowerBI.Amo.Core.dll','{bin}\Microsoft.PowerBI.AdomdClient.dll' $d
[void][Reflection.Assembly]::LoadFrom("$d\Microsoft.PowerBI.Tabular.dll")
[void][Reflection.Assembly]::LoadFrom("$d\Microsoft.PowerBI.AdomdClient.dll")
$port = $null
for ($w = 0; $w -lt 90 -and -not $port; $w++) {{  # wait up to 3 minutes for Desktop's engine to listen
  $p = Get-Process msmdsrv -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($p) {{ $port = (Get-NetTCPConnection -OwningProcess $p.Id -State Listen -ErrorAction SilentlyContinue | Where-Object LocalAddress -in '127.0.0.1','::1' | Select-Object -First 1).LocalPort }}
  if (-not $port) {{ Start-Sleep 2 }}
}}
if (-not $port) {{ throw "Power BI Desktop engine not found: open powerbi/OlistAnalytics.pbip first" }}
Start-Sleep 5
$srv = New-Object Microsoft.AnalysisServices.Tabular.Server
$srv.Connect("localhost:$port")
$db = $srv.Databases[0]
if ({refresh}) {{
  $t0 = Get-Date
  $db.Model.RequestRefresh([Microsoft.AnalysisServices.Tabular.RefreshType]::Full)
  [void]$db.Model.SaveChanges()
  [Console]::Error.WriteLine("refresh seconds: " + [int]((Get-Date) - $t0).TotalSeconds)
}}
$db.Refresh($true)
$errs = @()
foreach ($t in $db.Model.Tables) {{
  foreach ($m in $t.Measures) {{ if ($m.ErrorMessage) {{ $errs += "measure $($t.Name)[$($m.Name)]: $($m.ErrorMessage)" }} }}
  foreach ($k in $t.Columns) {{ if ($k.ErrorMessage) {{ $errs += "column $($t.Name)[$($k.Name)]: $($k.ErrorMessage)" }} }}
  foreach ($k in $t.Partitions) {{ if ($k.ErrorMessage) {{ $errs += "partition $($t.Name): $($k.ErrorMessage)" }} }}
}}
ConvertTo-Json @($errs) | Set-Content -Encoding utf8 '{efile}'
$cn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$port;Initial Catalog=$($db.Name)")
$cn.Open()
$queries = Get-Content '{qfile}' -Raw | ConvertFrom-Json
$out = @()
foreach ($q in $queries) {{
  $res = @{{ id = $q.id; ok = $true; rows = @(); error = $null }}
  try {{
    $cmd = $cn.CreateCommand(); $cmd.CommandText = $q.dax; $cmd.CommandTimeout = 600
    $r = $cmd.ExecuteReader()
    $n = 0
    while ($r.Read()) {{
      $row = @(); for ($i = 0; $i -lt $r.FieldCount; $i++) {{ $v = $r.GetValue($i); if ($v -is [DBNull]) {{ $v = $null }}; $row += ,$v }}
      if ($n -lt {maxrows}) {{ $res.rows += ,$row }}
      $n++
    }}
    $r.Close(); $res.count = $n
  }} catch {{ $res.ok = $false; $res.error = $_.Exception.Message }}
  $out += $res
}}
$cn.Close()
$out | ConvertTo-Json -Depth 6 -Compress | Set-Content -Encoding utf8 '{ofile}'
"""


def run(queries, refresh=False, maxrows=200):
    tmp = Path(tempfile.mkdtemp(prefix="pbiv_"))
    qf, of, ef = tmp / "q.json", tmp / "o.json", tmp / "e.json"
    qf.write_text(json.dumps(queries), encoding="utf-8")
    script = PS.format(tmp=tmp, bin=PBI_BIN / "bin", refresh="$true" if refresh else "$false", qfile=qf, ofile=of, efile=ef, maxrows=maxrows)
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=3600)
    if ef.exists():
        run.model_errors = json.loads(ef.read_text(encoding="utf-8-sig")) or []
        for e in run.model_errors:
            print("MODEL ERROR:", e)
    if r.returncode != 0 or not of.exists():
        sys.exit("PowerShell failed: " + r.stdout[-2000:] + r.stderr[-2000:])
    print(r.stderr.strip())
    res = json.loads(of.read_text(encoding="utf-8-sig"))
    return res if isinstance(res, list) else [res]


def ref(f):
    k = "Measure" if "Measure" in f else "Column"
    t, p = f[k]["Expression"]["SourceRef"]["Entity"], f[k]["Property"]
    return k, f"'{t}'[{p}]" if k == "Column" else f"[{p}]"


def visual_queries():
    qs = []
    for vf in sorted(RP.glob("definition/pages/*/visuals/*/visual.json")):
        v = json.loads(vf.read_text(encoding="utf-8"))
        state = v["visual"].get("query", {}).get("queryState", {})
        cols, meas = [], []
        for role in state.values():
            for pr in role["projections"]:
                k, r = ref(pr["field"])
                (cols if k == "Column" else meas).append(r)
        if not state:
            continue
        name = vf.parent.parent.parent.name + "/" + vf.parent.name
        body = ", ".join(dict.fromkeys(cols)) + (", " if cols and meas else "") + ", ".join('"m%d", %s' % (i, m) for i, m in enumerate(meas))
        qs.append({"id": name, "dax": f"EVALUATE TOPN ( 501, SUMMARIZECOLUMNS ( {body} ) )"})
    return qs


def main():
    refresh = "--refresh" in sys.argv
    counts = "EVALUATE {" + ", ".join('("%s", COUNTROWS ( \'%s\' ))' % (t, t) for t in TABLES) + "}"
    checks = ("EVALUATE ADDCOLUMNS ( SUMMARIZECOLUMNS ( check_expected[check_id], check_expected[measure], check_expected[filter_context], "
              "check_expected[expected_value], check_expected[tolerance] ), \"actual\", [Check Actual], \"status\", [Check Status] ) ORDER BY check_expected[check_id]")
    vq = visual_queries()
    res = run([{"id": "counts", "dax": counts}, {"id": "checks", "dax": checks}] + vq, refresh=refresh)
    by = {r["id"]: r for r in res}
    for k in ("counts", "checks"):
        if not by[k]["ok"]:
            sys.exit(f"{k} query failed: {by[k]['error']}")
    rc = dict((r[0], r[1]) for r in by["counts"]["rows"])
    ck = pd.DataFrame(by["checks"]["rows"], columns=["check_id", "measure", "filter_context", "expected_value", "tolerance", "actual", "status"])
    ck.to_csv(RES / "powerbi_dax_check.csv", index=False)
    smoke = pd.DataFrame([{"visual": q["id"], "ok": by[q["id"]]["ok"], "rows": by[q["id"]].get("count"), "error": (by[q["id"]]["error"] or "")[:300]} for q in vq])
    smoke.to_csv(RES / "powerbi_visual_smoke.csv", index=False)
    bad_checks = ck[ck.status != "OK"]
    bad_vis = smoke[~smoke.ok | (smoke.rows == 0)]
    summary = {"engine": "Power BI Desktop local Analysis Services via ADOMD.NET", "refreshed": refresh, "row_counts": rc,
               "checks": len(ck), "checks_not_ok": len(bad_checks), "visual_queries": len(smoke),
               "visual_queries_failed_or_empty": bad_vis.to_dict("records"), "bad_checks": bad_checks.to_dict("records")}
    (RES / "powerbi_verification.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))
    sys.exit(1 if len(bad_checks) or len(bad_vis) else 0)


if __name__ == "__main__":
    main()

"""Validates the generated PBIP before it is opened in Power BI Desktop:
1. every PBIR JSON file against the Microsoft JSON schema named in its $schema (schemas cached in powerbi/.schema_cache),
2. the TMDL folder with Microsoft's own TmdlSerializer (Microsoft.PowerBI.Tabular.dll from the Power BI Desktop install).
Exit code 1 on any error."""
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import jsonschema
from referencing import Registry, Resource

from common import ROOT
from make_pbip import NAME, PBI_BIN, RP, SM

CACHE = ROOT / "powerbi" / ".schema_cache"


def fetch(uri):
    f = CACHE / uri.split("://", 1)[1].replace("/", "_")
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(uri, timeout=30) as r:
            f.write_bytes(r.read())
    return Resource.from_contents(json.loads(f.read_text(encoding="utf-8-sig")))


def check_json():
    reg = Registry(retrieve=fetch)
    errors, n = [], 0
    for f in sorted(list(RP.rglob("*.json")) + [ROOT / "powerbi" / f"{NAME}.pbip"]):
        if "StaticResources" in f.parts:
            continue
        doc = json.loads(f.read_text(encoding="utf-8"))
        uri = doc.get("$schema")
        if not uri:
            continue
        n += 1
        schema = fetch(uri).contents
        v = jsonschema.validators.validator_for(schema)(schema, registry=reg)
        for e in v.iter_errors(doc):
            errors.append(f"{f.relative_to(ROOT)}: {'/'.join(map(str, e.absolute_path))}: {e.message[:300]}")
    return n, errors


PS = r"""
$ErrorActionPreference = 'Stop'
$d = '{tmp}'
Copy-Item '{bin}\Microsoft.PowerBI.Tabular.dll','{bin}\Microsoft.PowerBI.Tabular.Json.dll','{bin}\Microsoft.PowerBI.Amo.Core.dll' $d
Add-Type -Path "$d\Microsoft.PowerBI.Tabular.dll"
try {{
  $db = [Microsoft.AnalysisServices.Tabular.TmdlSerializer]::DeserializeDatabaseFromFolder('{folder}')
  $m = $db.Model
  "OK tables=$($m.Tables.Count) measures=$(($m.Tables | ForEach-Object {{ $_.Measures.Count }} | Measure-Object -Sum).Sum) relationships=$($m.Relationships.Count)"
}} catch {{
  $e = $_.Exception; while ($e.InnerException) {{ $e = $e.InnerException }}
  "ERROR " + $e.Message
  exit 1
}}
"""


def check_tmdl():
    tmp = tempfile.mkdtemp(prefix="tmdl_")
    script = PS.format(tmp=tmp, bin=PBI_BIN / "bin", folder=SM / "definition")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


if __name__ == "__main__":
    n, errs = check_json()
    print(f"PBIR JSON files validated: {n}, errors: {len(errs)}")
    for e in errs[:40]:
        print("  ", e)
    ok, msg = check_tmdl()
    print("TMDL:", msg)
    sys.exit(0 if ok and not errs else 1)

# Windows: rebuilds and verifies the Excel workbook and the Power BI project in one run.
# Needs Microsoft Excel and Power BI Desktop. Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File scripts\run_bi.ps1            (Excel + PBIP build + offline checks)
#   powershell -ExecutionPolicy Bypass -File scripts\run_bi.ps1 -Desktop   (also opens Power BI Desktop, refreshes and runs the DAX checks)
# Runs Excel and Power BI one after the other (never together) to keep memory use low.
param([switch]$Desktop, [string]$Python = "py")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
function Step($name, [scriptblock]$cmd) {
    Write-Host "== $name"
    & $cmd
    if ($LASTEXITCODE -ne 0) { throw "$name failed (exit $LASTEXITCODE)" }
}
Push-Location scripts
try {
    Step "Excel workbook (formulas)" { & $Python build_excel.py }
    Step "Excel pivots + full recalculation in Microsoft Excel" { & $Python excel_pivots.py }
    Step "Power BI project (TMDL + PBIR)" { & $Python make_pbip.py }
    Step "Power BI schema and TMDL validation" { & $Python validate_pbip.py }
    Step "Static tests" { & $Python -m pytest -q ..\tests }
    if ($Desktop) {
        Get-Process PBIDesktop, msmdsrv -ErrorAction SilentlyContinue | Stop-Process -Force
        $pbip = (Resolve-Path ..\powerbi\OlistAnalytics.pbip).Path
        $exe = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\PBIDesktopStore.exe"
        if (-not (Test-Path $exe)) { $exe = "C:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe" }
        Start-Process $exe -ArgumentList "`"$pbip`""
        Step "DAX checks inside Power BI Desktop" { & $Python pbi_verify.py --refresh }
    }
} finally { Pop-Location }
Write-Host "ALL BI STEPS PASSED"

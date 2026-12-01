"""Opens each report page in Power BI Desktop, refreshes the model, captures the window and crops it to the report page:
reports/figures/powerbi_<name>.png. Usage: pbi_snapshot.py [page_key ...] (default: the three dashboard pages). Never saves the report."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from common import FIG, ROOT

PAGES = {"p1_exec": "executive", "p2_ops": "operations", "p3_cx": "customer", "p4_check": "check"}
HERE = Path(__file__).parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "PBIDesktopStore.exe"


def ps(cmd):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], capture_output=True, text=True)


def main():
    for page in sys.argv[1:] or ["p1_exec", "p2_ops", "p3_cx"]:
        env = dict(os.environ, PBIP_ACTIVE_PAGE=page)
        subprocess.run([sys.executable, str(HERE / "make_pbip.py")], check=True, env=env, cwd=HERE)
        ps("Get-Process PBIDesktop,msmdsrv -ErrorAction SilentlyContinue | Stop-Process -Force")
        time.sleep(3)
        subprocess.Popen([str(EXE), str(ROOT / "powerbi" / "OlistAnalytics.pbip")])
        subprocess.run([sys.executable, str(HERE / "pbi_verify.py"), "--refresh"], cwd=HERE, capture_output=True)
        time.sleep(20)
        ps("Add-Type -Name U -Namespace W -MemberDefinition '[DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int c);';"
           "$p = Get-Process PBIDesktop | Where-Object MainWindowHandle -ne 0 | Select-Object -First 1; [void][W.U]::ShowWindow($p.MainWindowHandle, 3)")
        time.sleep(8)
        raw = Path(tempfile.mkdtemp()) / "window.png"
        r = ps(f"& '{HERE / 'capture_window.ps1'}' -Out '{raw}'")
        if not raw.exists():
            sys.exit(page + ": capture failed " + r.stdout + r.stderr)
        subprocess.run([sys.executable, str(HERE / "crop_report_page.py"), str(raw), str(FIG / f"powerbi_{PAGES[page]}.png")], check=True)
    subprocess.run([sys.executable, str(HERE / "make_pbip.py")], check=True, cwd=HERE)  # restore default active page


if __name__ == "__main__":
    main()

"""Opens each report page in Power BI Desktop, refreshes the model and saves a window screenshot to
reports/figures/powerbi_<page>.png. Usage: pbi_snapshot.py [page_key ...] (default: all pages). Closes Desktop without saving."""
import os
import subprocess
import sys
import time
from pathlib import Path

from common import FIG, ROOT

PAGES = ["p1_exec", "p2_ops", "p3_cx", "p4_check"]
HERE = Path(__file__).parent
EXE = Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "WindowsApps" / "PBIDesktopStore.exe"


def ps(cmd):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], capture_output=True, text=True)


def main():
    for page in sys.argv[1:] or PAGES:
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
        r = ps(f"& '{HERE / 'capture_window.ps1'}' -Out '{FIG / ('powerbi_' + page + '.png')}'")
        print(page, r.stdout.strip() or r.stderr.strip())
    subprocess.run([sys.executable, str(HERE / "make_pbip.py")], check=True, cwd=HERE)  # restore default active page


if __name__ == "__main__":
    main()

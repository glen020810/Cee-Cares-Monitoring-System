import os
import sys
import ctypes
import subprocess
from pathlib import Path

def is_running_as_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False

def relaunch_as_admin():
    params = " ".join([f'"{arg}"' for arg in sys.argv[1:]])  # skip python.exe
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    sys.exit(0)

def main():
    if not is_running_as_admin():
        relaunch_as_admin()

    if len(sys.argv) < 3:
        sys.exit(1)

    new_exe = Path(sys.argv[1])
    old_exe = Path(sys.argv[2])

    if not new_exe.exists():
        sys.exit(1)

    temp_dir = Path(os.environ['TEMP'])
    bat_path = temp_dir / "replace_update.bat"

    bat_content = f"""
@echo off
timeout /T 2 > nul
del "{old_exe}" > nul 2>&1
move "{new_exe}" "{old_exe}" > nul 2>&1
start "" "{old_exe}"
del "%~f0"
"""

    with open(bat_path, "w") as f:
        f.write(bat_content)

    subprocess.Popen(["cmd.exe", "/c", str(bat_path)], shell=False)
    sys.exit(0)

if __name__ == "__main__":
    main()

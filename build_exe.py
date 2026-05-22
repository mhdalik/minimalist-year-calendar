"""
build_exe.py — Run this on Windows to create YearCalendar.exe
Requirements: pip install pyinstaller pillow pystray
"""
import subprocess
import sys
import os
import time
import shutil

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    dist_exe  = os.path.join(base_dir, "dist", "YearCalendar.exe")
    spec_file = os.path.join(base_dir, "YearCalendar.spec")
    script    = os.path.join(base_dir, "year_calendar.py")

    print("=" * 56)
    print("  YearCalendar — EXE Builder")
    print("=" * 56)

    if not os.path.exists(script):
        print(f"\nERROR: year_calendar.py not found here:\n  {script}")
        input("\nPress Enter to exit...")
        sys.exit(1)

    # ── 1. Kill running instance ─────────────────────────────────────
    print("\n[1/4] Stopping any running YearCalendar.exe ...")
    for _ in range(3):
        subprocess.run(
            ["taskkill", "/F", "/IM", "YearCalendar.exe"],
            capture_output=True
        )
        time.sleep(1)

    # ── 2. Force-delete the locked EXE and stale spec ───────────────
    print("[2/4] Removing old build artifacts ...")
    for path in [dist_exe, spec_file]:
        if os.path.exists(path):
            try:
                os.remove(path)
                print(f"  Deleted: {path}")
            except PermissionError:
                print(f"  STILL LOCKED: {path}")
                print("  ➜ Please close YearCalendar.exe from Task Manager,")
                print("    then run this script again.")
                input("\nPress Enter to exit...")
                sys.exit(1)

    # Also wipe build/ cache for a clean compile
    build_dir = os.path.join(base_dir, "build", "YearCalendar")
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir, ignore_errors=True)

    # ── 3. Install / upgrade deps ────────────────────────────────────
    print("[3/4] Installing / upgrading dependencies ...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install",
         "pyinstaller", "pillow", "pystray",
         "--quiet", "--upgrade"],
        check=True
    )

    # ── 4. Build ─────────────────────────────────────────────────────
    print("[4/4] Building EXE  (this takes ~30 s) ...")
    subprocess.run([
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name",      "YearCalendar",
        "--clean",
        "--noconfirm",
        "--distpath",  os.path.join(base_dir, "dist"),
        "--workpath",  os.path.join(base_dir, "build"),
        "--specpath",  base_dir,
        script,
    ], check=True)

    print()
    print("=" * 56)
    print("  ✅  Done!")
    print(f"  EXE → {dist_exe}")
    print()
    print("  Double-click YearCalendar.exe to launch.")
    print("  It registers itself to run on Windows startup.")
    print("=" * 56)
    input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Read-only environment detection for AI-assisted installation.

Prints a JSON report: OS, architecture, available tools, Android emulators,
official PC game clients, and upstream automation tools already installed.
It never installs, launches, clicks, or modifies anything, and never reads
credentials. Paths under the home directory are shown as ~ to avoid exposing
the user name. Only the Python 3 standard library is used (macOS / Windows / Linux).
"""
import json
import os
import platform
import shutil
import sys

HOME = os.path.expanduser("~")
IS_WIN = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"


def short(path):
    if path and path.startswith(HOME):
        return "~" + path[len(HOME):]
    return path


def existing(paths):
    return [short(p) for p in paths if p and os.path.exists(p)]


def win_drives():
    roots = []
    for letter in "CDEFG":
        root = letter + ":\\"
        if os.path.exists(root):
            roots.append(root)
    return roots


def win_uninstall_entries():
    """Yield (display_name, install_location) from Windows uninstall registry keys."""
    if not IS_WIN:
        return
    try:
        import winreg
    except ImportError:
        return
    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, sub in roots:
        try:
            key = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    name = winreg.EnumKey(key, i)
                    with winreg.OpenKey(key, name) as item:
                        def val(field):
                            try:
                                return str(winreg.QueryValueEx(item, field)[0])
                            except OSError:
                                return ""
                        yield val("DisplayName"), val("InstallLocation")
                except OSError:
                    continue


def registry_matches(keywords):
    hits = []
    for display, location in win_uninstall_entries():
        low = display.lower()
        if display and any(k.lower() in low for k in keywords):
            hits.append({"name": display, "install_location": short(location) if location else ""})
    return hits


def tool_versions():
    import subprocess
    tools = {}
    for name in ["git", "python3", "python", "py", "adb", "swiftc", "uv", "conda", "brew", "winget", "node", "npx"]:
        path = shutil.which(name)
        info = {"found": bool(path), "path": short(path) if path else ""}
        if path and name in ("git", "python3", "python", "adb", "uv"):
            try:
                out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=10)
                info["version"] = (out.stdout or out.stderr).strip().splitlines()[0][:80]
            except Exception:
                pass
        tools[name] = info
    return tools


def find_emulators():
    found = {}
    if IS_MAC:
        found["MuMuPlayer Pro"] = existing(["/Applications/MuMuPlayer Pro.app"])
        found["MuMu Android Emulator (Mac)"] = existing(["/Applications/MuMu Android Emulator.app", "/Applications/MuMuPlayer.app"])
    candidates = {}
    if IS_MAC:
        bundled = "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
        if os.path.exists(bundled):
            found["MuMuPlayer Pro bundled adb"] = [bundled]
    if IS_WIN:
        roots = win_drives()
        pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
        for r in roots:
            pf += [os.path.join(r, "Program Files"), os.path.join(r, "Program Files (x86)")]
        candidates = {
            "MuMu Player 12 / MuMu": [os.path.join(p, d) for p in pf for d in ("MuMu Player 12", "MuMuPlayer-12.0", "MuMu", "Netease\\MuMuPlayer-12.0", "MuMuPlayer")],
            "LDPlayer": [os.path.join(p, d) for p in pf for d in ("LDPlayer", "LDPlayer9", "leidian\\LDPlayer9")],
            "BlueStacks": [os.path.join(p, "BlueStacks_nxt") for p in pf] + [os.path.join(r, "ProgramData\\BlueStacks_nxt") for r in roots],
            "NoxPlayer": [os.path.join(p, d) for p in pf for d in ("Nox", "Bignox\\BigNoxVM")],
            "MEmu": [os.path.join(p, "Microvirt\\MEmu") for p in pf],
        }
        reg = {
            "MuMu Player 12 / MuMu": ["MuMu"],
            "LDPlayer": ["LDPlayer", "雷电"],
            "BlueStacks": ["BlueStacks"],
            "NoxPlayer": ["NoxPlayer", "夜神"],
            "MEmu": ["MEmu", "逍遥"],
        }
        for name, kws in reg.items():
            hits = registry_matches(kws)
            if hits:
                found.setdefault(name, [])
                found[name] += [h["install_location"] or h["name"] for h in hits]
    for name, paths in candidates.items():
        hits = existing(sorted(set(paths)))
        if hits:
            found.setdefault(name, [])
            found[name] += hits
    return {k: sorted(set(v)) for k, v in found.items() if v}


def find_pc_clients():
    if not IS_WIN:
        return {"note": "PC clients of these games are Windows-only; skipped on this OS"}
    roots = win_drives()
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files")]
    for r in roots:
        pf.append(os.path.join(r, "Program Files"))
    games = {
        "Honkai: Star Rail": {
            "exe": ["Star Rail Games\\StarRail.exe", "Star Rail\\Games\\StarRail.exe", "Honkai Star Rail\\games\\StarRail.exe"],
            "reg": ["Star Rail", "星穹铁道"],
        },
        "Zenless Zone Zero": {
            "exe": ["ZenlessZoneZero Game\\ZenlessZoneZero.exe", "Zenless Zone Zero\\games\\ZenlessZoneZero.exe"],
            "reg": ["Zenless Zone Zero", "绝区零"],
        },
        "Reverse: 1999": {
            "exe": ["reverse1999_global\\reverse1999-launcher.exe", "Reverse1999\\Reverse1999.exe", "Reverse: 1999\\Reverse1999.exe"],
            "reg": ["Reverse: 1999", "Reverse1999", "重返未来"],
            "regkeys": [r"Software\\bluepoch\\Reverse: 1999"],
        },
    }
    launchers = existing([os.path.join(p, d) for p in pf for d in ("HoYoPlay", "miHoYo Launcher", "HoYoPlay\\launcher.exe")])
    result = {"HoYoPlay launcher": launchers}
    def regkey_exists(sub):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub):
                return True
        except OSError:
            return False
    for game, spec in games.items():
        paths = existing(sorted(set(os.path.join(p, e) for p in pf for e in spec["exe"])))
        reg = registry_matches(spec["reg"])
        keys = [k for k in spec.get("regkeys", []) if regkey_exists(k)]
        result[game] = {
            "found": bool(paths or reg or keys),
            "registry_keys": keys,
            "exe_candidates": paths,
            "uninstall_entries": reg,
        }
    result["hint"] = "found=false does not prove absence: the game may be installed on another drive or folder. Search other drives for StarRail.exe / ZenlessZoneZero.exe / reverse1999-launcher.exe before deciding."
    return result


def find_upstream_tools():
    names = ["StarRailCopilot", "M9A", "ZZZDaily", "ZenlessZoneZero-OneDragon"]
    bases = [HOME, os.path.join(HOME, "Desktop"), os.path.join(HOME, "Documents"), os.path.join(HOME, "Downloads")]
    if IS_WIN:
        bases += win_drives()
    found = {}
    for n in names:
        hits = existing([os.path.join(b, n) for b in bases])
        if hits:
            found[n] = hits
    return found


def main():
    report = {
        "os": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "architecture": platform.machine(),
        "python_running_this_script": platform.python_version(),
        "tools": tool_versions(),
        "emulators": find_emulators(),
        "pc_clients": find_pc_clients(),
        "upstream_tools_installed": find_upstream_tools(),
        "read_only": True,
    }
    if IS_MAC:
        report["macos_vision_ocr_buildable"] = bool(shutil.which("swiftc"))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

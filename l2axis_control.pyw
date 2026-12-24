"""L2Axis Control - floating panel to manage L2Axis (Lineage II) game clients.

Python backend (Windows API through ctypes) + an HTML/CSS interface styled after
the Lineage II windows, shown in a frameless window through pywebview.

It never interacts with the game itself (no automated input): it only opens,
arranges and monitors the windows, measures the network and tracks timers/votes.
"""
import base64
import calendar
import ctypes
import json
import math
import operator
import re
import os
import socket
import shutil
import struct
import subprocess
import threading
import time
import webbrowser
import winsound
import zlib
from collections import deque
from ctypes import wintypes
from pathlib import Path

import secrets
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import webview

APP_DIR = Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "data.json"
UI_FILE = APP_DIR / "ui.html"
LOG_FILE = APP_DIR / "errors.log"


def _anonymize(text):
    """Mask the Windows user and computer name (logs may be shared on the forum)."""
    text = re.sub(re.escape(str(Path.home())), "%USERPROFILE%", text, flags=re.IGNORECASE)
    for real, mask in ((os.environ.get("USERNAME", ""), "<user>"), (os.environ.get("COMPUTERNAME", ""), "<pc>")):
        if len(real) > 1:  # whole words only (a PC named "ANA" must not turn "BANANA" into "B<pc>NA")
            text = re.sub(r"\b" + re.escape(real) + r"\b", mask, text, flags=re.IGNORECASE)
    return text


def log_error(where, text):
    text = _anonymize(str(text))
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {where}: {text}\n")
    except OSError:
        pass
GAME_DIR = APP_DIR.parent / "system"
L2_EXE = GAME_DIR / "l2.exe"
# written by the modified BoardWnd (interface.u): HTML of every Alt+B page
BOARD_FILE = GAME_DIR / "bd.ini"
WARP_CLI = Path(r"C:\Program Files\Cloudflare\Cloudflare WARP\warp-cli.exe")

SERVER_IP = "148.251.46.248"
MAX_SLOTS = 5      # default number of account slots for a new install
SLOT_CAP = 10      # the player can add slots up to this (the server still limits clients per HWID)
HWID_LIMIT = 5
GROUP_CAP = 8   # named groups of accounts
WISH_CAP = 40   # items on the wish list of the Drops page
VOTE_COOLDOWN = 12 * 3600
PING_INTERVAL = 2.0
PING_HISTORY = 60
LAUNCH_SPACING = 5  # seconds between clients on "Open all"
WIN_W, WIN_H, COMPACT_H = 580, 800, 103   # default size (logical pixels); the user can resize
COMPACT_ROW, COMPACT_PAD = 21, 7           # compact window: one line per open client, and the space around them
UI_VERSION = 2                             # the look with the side rail and larger type
SIDE_W = 720                               # width of the side pane (map), added to the window when open
MIN_W, MIN_H, MAX_W, MAX_H = 470, 480, 1200, 1400
ASSETS_DIR = APP_DIR / "assets"
APP_ICON = ASSETS_DIR / "app.ico"
APP_ID = "L2Axis.Control"  # own taskbar identity, so Windows does not group the panel with Python
ASSETS = {"gm_96.png", "gm_256.png", "gm_512.png", "gm_px.png", "gm_px2.png", "fx_hydro.png", "px_sprites.png"}

# (key, name, url, main?) - the 4 main sites are the ones that count for .vote
VOTE_SITES = [
    ("topzone", "L2TopZone", "https://l2topzone.com/vote/id/18052", True),
    ("hopzone", "HopZone.net", "https://vgw.hopzone.net/site/vote/104740/1", True),
    ("l2network", "L2Network.eu", "https://l2network.eu/index.php?a=in&u=L2axis", True),
    ("l2topco", "L2Top.co", "https://l2top.co/vote/server/L2axis", True),
    ("xtremetop", "XtremeTop100", "https://www.xtremetop100.com/in.php?site=1132372054", False),
    ("hopzoneeu", "HopZone.eu", "https://hopzone.eu/vote/92", False),
    ("top100arena", "Top100Arena", "https://www.top100arena.com/category/lineage2?vote=98665", False),
    ("gtop100", "GTop100", "https://gtop100.com/topsites/Lineage-2/sitedetails/L2axis-100152?vote=1", False),
    ("topgamesites", "TopGameSites", "https://www.topgamesites.net/lineage2/vote51186", False),
    ("arenatop", "Arena-Top100", "https://www.arena-top100.com/index.php?a=in&u=L2axis", False),
    ("l2jbrasil", "Top L2JBrasil", "https://top.l2jbrasil.com/index.php?a=in&u=L2axis", False),
    ("l2jtop", "L2JTop", "https://l2jtop.com/server/l2axis/vote/", False),
    ("topg", "TopG", "https://topg.org/lineage2-private-servers/server-634775", False),
    ("mmtop200", "MMTop200", "https://mmtop200.com/vote/3636", False),
    ("gamingtop", "GamingTop100", "https://www.gamingtop100.net/in-18510", False),
    ("l2votes", "L2Votes", "https://l2votes.com/votes.php?sid=488", False),
    ("playl2", "PlayL2", "https://playl2.net/user/vote/79", False),
]

# (UI translation key, url)
LINKS = [
    ("linkSite", "https://l2axis.com/"),
    ("linkForum", "https://forum.l2axis.com/"),
    ("linkNews", "https://forum.l2axis.com/forums/news-and-announcements.2/"),
    ("linkDonate", "https://forum.l2axis.com/threads/donate-panel-update.695/"),
    ("linkRules", "https://forum.l2axis.com/threads/server-rules-enforced.18/"),
]
# About window credits (GM avatar used with permission): gm.json + assets/gm_*.png.
# Without gm.json the panel falls back to a plain "L2" in its place.
GM_FILE = APP_DIR / "gm.json"


def load_gm():
    try:
        gm = json.loads(GM_FILE.read_text(encoding="utf-8"))
        return {"name": str(gm["name"]), "email": str(gm.get("email", "")),
                "avatar": (ASSETS_DIR / "gm_96.png").exists() and (ASSETS_DIR / "gm_256.png").exists()}
    except (OSError, ValueError, KeyError):
        return None
FOLDERS = {"game": APP_DIR.parent, "system": GAME_DIR, "shots": APP_DIR.parent / "Screenshot"}

# ---------------------------------------------------------------- Win32
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
iphlpapi = ctypes.windll.iphlpapi

TH32CS_SNAPPROCESS = 0x2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_TERMINATE = 0x1
SW_MINIMIZE, SW_RESTORE = 6, 9
WM_CLOSE = 0x0010
SPI_GETWORKAREA = 0x30


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260),
    ]


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


class IP_OPTION_INFORMATION(ctypes.Structure):
    _fields_ = [("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]


class ICMP_ECHO_REPLY(ctypes.Structure):
    _fields_ = [("Address", ctypes.c_ulong), ("Status", ctypes.c_ulong),
                ("RoundTripTime", ctypes.c_ulong), ("DataSize", ctypes.c_ushort),
                ("Reserved", ctypes.c_ushort), ("Data", ctypes.c_void_p),
                ("Options", IP_OPTION_INFORMATION)]


kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.OpenProcess.restype = wintypes.HANDLE
iphlpapi.IcmpCreateFile.restype = wintypes.HANDLE
iphlpapi.IcmpSendEcho.argtypes = [wintypes.HANDLE, ctypes.c_ulong, ctypes.c_void_p, wintypes.WORD,
                                  ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
iphlpapi.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel32.GetProcessId.argtypes = [wintypes.HANDLE]
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
ctypes.windll.gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def list_l2_pids():
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    pids = []
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        if entry.szExeFile.lower() == "l2.exe":
            pids.append(entry.th32ProcessID)
        ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    kernel32.CloseHandle(snap)
    return pids


def process_memory_mb(pid):
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        c = PROCESS_MEMORY_COUNTERS()
        c.cb = ctypes.sizeof(c)
        if kernel32.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
            return c.WorkingSetSize / 1048576
        return None
    finally:
        kernel32.CloseHandle(h)


GAME_WINDOW_CLASS = "l2UnrealWWindowsViewportWindow"

# Server events, as listed in the server's "Server Features" post (forum.l2axis.com/threads/server-features.259/).
# "restart": first start N hours after a server restart, then every M hours.
# "weekly": (weekday 0=Mon, hour, minute) in GMT.
SERVER_EVENTS = [
    {"key": "pig", "name": "Super Lucky Pig", "aliases": ["Lucky Pig"], "restart": (1, 15),
     "drops": "Cloak of Lucky Pig, Earring of Pig, BEAS, BEWS, Golden Treasure Chest, Blessed Olf's Scroll, "
              "Hats, Neolithics, High Grade Raid Chest"},
    {"key": "iq", "name": "Ice Queen's Spirit", "restart": (3, 15), "drops": "BEAS, BEWS, Vesper armor parts"},
    {"key": "aq", "name": "Ant Queen's Spirit", "restart": (6, 17), "drops": "BEAS, BEWS, Vesper armor parts"},
    {"key": "pk", "name": "Pirate King's Spirit", "restart": (9, 19), "drops": "BEAS, BEWS, Vesper armor parts"},
    {"key": "zombie", "name": "Zombie Apocalypse", "aliases": ["zombie"], "weekly": [(5, 20, 0), (6, 20, 0)],
     "drops": "Cloak of Zombie, Zombie Hat, Ring of Zombie, A-S Cry Gems, A-S shot packs, Element Stones, "
              "Element Crystals, B-S Enchant Scrolls, Olf's Enchant Scrolls, Vesper Noble Stones"},
    # forum.l2axis.com/threads/new-events-border-blitz-battle-royale-fight-the-fakes.1258/ (server clock GMT+3)
    {"key": "blitz", "name": "Border Blitz", "daily": [(5, 30), (11, 0), (16, 30), (22, 30)], "tz": 3,
     "dur": 20, "reg": 30,
     "drops": "Winners: 1,000 Fame, 10,000 Knight's Epaulettes, 2 Blessed Enchant Weapon S, 4 Blessed Enchant Armor S. "
              "Losers: 40,000,000 Adena, 1,000 Knight's Epaulettes"},
    {"key": "royale", "name": "Battle Royale", "daily": [(0, 30), (7, 0), (12, 0), (17, 30)], "tz": 3,
     "dur": 30, "reg": 30,
     "drops": "Each round champion: 1,000 Fame. Grand Champion: +2,500 Fame, 1 High Level Raid Chest. "
              "Others (eligible): 40,000,000 Adena"},
    {"key": "fakes", "name": "Fight the Fakes", "aliases": ["fake players", "fakes"], "daily": [(2, 30), (9, 30), (14, 0), (21, 0)], "tz": 3,
     "dur": 30, "reg": 0,
     "drops": "Per fake: 175 Fame, 25,000,000 Adena, 150 Gold, 300 Silver, 600 Bronze Coins. "
              "Final duel of the top 2: one random grand prize"},
    # forum.l2axis.com/threads/new-giant-rats-pvp-zone-event.1074/ (EST)
    {"key": "rats", "name": "Giant Rats Invasion", "aliases": ["Giant Rats", "rats"], "daily": [(13, 0), (20, 0)], "tz": "us_eastern", "dur": 30, "reg": 30,
     "drops": "—"},
    # forum.l2axis.com/threads/treasure-hunt-event.993/ (5 times a day, times not published)
    {"key": "treasure", "name": "Treasure Hunt", "aliases": ["treasure"], "chat": True,
     "drops": "Adena, Gold/Silver/Bronze Coins, Medals of Glory (100 Fame)"},
]


def us_eastern_offset(day_utc):
    """Hours from GMT of US Eastern time on that day: -4 in summer time (2nd Sunday of March to
    1st Sunday of November), -5 otherwise."""
    y = time.gmtime(day_utc).tm_year

    def nth_sunday(month, n):
        first = calendar.timegm((y, month, 1, 0, 0, 0))
        wd = time.gmtime(first).tm_wday  # Monday = 0
        return first + ((6 - wd) % 7 + 7 * (n - 1)) * 86400

    return -4 if nth_sunday(3, 2) <= day_utc < nth_sunday(11, 1) else -5


def event_times(ev, restart_at, now=None, seen=None):
    """(last start, next start) in epoch seconds; None when unknown. `seen` = when the event was
    last seen starting in the announcements (better than the restart time)."""
    now = now or time.time()
    if seen and "restart" in ev:
        every = ev["restart"][1] * 3600
        n = max(0, int((now - seen) // every))
        return seen + n * every, seen + (n + 1) * every
    if ev.get("chat"):
        return None, None
    if "restart" in ev:
        if not restart_at:
            return None, None
        first, every = ev["restart"]
        t = restart_at + first * 3600
        if now < t:
            return None, t
        n = int((now - t) // (every * 3600))
        last = t + n * every * 3600
        return last, last + every * 3600
    starts = []
    day0 = (int(now) // 86400) * 86400  # midnight GMT today
    for back in range(-7, 8):
        d = day0 + back * 86400
        if "daily" in ev:  # times in the event's own time zone (hours from GMT)
            tz = us_eastern_offset(d) if ev.get("tz") == "us_eastern" else ev.get("tz", 0)
            starts += [d + (h - tz) * 3600 + m * 60 for h, m in ev["daily"]]
            continue
        wd = time.gmtime(d).tm_wday
        for w, h, m in ev["weekly"]:
            if w == wd:
                starts.append(d + h * 3600 + m * 60)
    past = [s for s in starts if s <= now]
    future = [s for s in starts if s > now]
    return (max(past) if past else None), (min(future) if future else None)


def main_windows_by_pid():
    """pid -> main window of that process: the game viewport when it exists (even minimized),
    otherwise the largest visible top-level window (the splash while the client loads)."""
    result = {}
    cls = ctypes.create_unicode_buffer(64)

    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # GW_OWNER
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        user32.GetClassNameW(hwnd, cls, 64)
        # the game window always wins, whatever its size (a minimized window is tiny)
        score = (cls.value == GAME_WINDOW_CLASS, (r.right - r.left) * (r.bottom - r.top))
        if pid.value not in result or score > result[pid.value][1]:
            result[pid.value] = (hwnd, score)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return {pid: v[0] for pid, v in result.items()}


def window_title(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    return buf.value


def focus_window(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    # a released ALT key lifts the Windows foreground lock
    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)


def terminate_pid(pid):
    h = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
    if h:
        kernel32.TerminateProcess(h, 0)
        kernel32.CloseHandle(h)


def process_cpu_seconds(pid):
    """CPU time (kernel + user, in seconds) a process has used so far, or None."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not kernel32.GetProcessTimes(h, *[ctypes.byref(x) for x in times]):
            return None
        kernel, user = times[2], times[3]
        return ((kernel.dwHighDateTime << 32 | kernel.dwLowDateTime) +
                (user.dwHighDateTime << 32 | user.dwLowDateTime)) / 1e7
    finally:
        kernel32.CloseHandle(h)


def wait_until_idle(pid, calm_seconds=5, threshold=0.3, mem_band=1.5, timeout=90):
    """Wait until a client stops loading. Both must hold for `calm_seconds` in a row:
    - CPU under `threshold` of one core (a loading client uses a whole core or more);
    - memory (working set) within `mem_band` MB: the client keeps loading data with a
      calm CPU for a while, and only then is the screen ready for typing.
    Returns False if the process is gone, None on timeout, True when ready."""
    deadline = time.time() + timeout
    last, calm, mems = process_cpu_seconds(pid), 0, []
    while calm < calm_seconds:
        if time.time() >= deadline:
            return None
        time.sleep(1)
        now, mem = process_cpu_seconds(pid), process_memory_mb(pid)
        if now is None or last is None or mem is None:
            return False  # process gone
        mems = (mems + [mem])[-(calm_seconds + 1):]
        steady = len(mems) > 1 and max(mems) - min(mems) < mem_band
        calm = calm + 1 if now - last < threshold and steady else 0
        if not steady:
            mems = mems[-1:]
        last = now
    return True


# ---------------------------------------------------------------- what each client is doing
# Read only from what Windows and the client already show: the TCP connections of each process
# and the client's own log file (system/l2.log for the first client, l2Second.log for the second).

# map square of the world -> region (the town you would respawn in), from the L2J datapack (GPL)
MAP_TILE_REGION = {
    "12_24": "Keucereus", "12_25": "Keucereus", "13_24": "Keucereus", "13_25": "Keucereus",
    "14_22": "Keucereus", "14_23": "Keucereus", "14_24": "Keucereus", "14_25": "Keucereus",
    "15_10": "Rune", "15_11": "Rune", "15_12": "Rune", "15_23": "Talking Island",
    "15_24": "Talking Island", "15_25": "Talking Island", "16_10": "Ironcastle Inner Oasis", "16_11": "Rune",
    "16_12": "Dimensional Rift", "16_19": "Soul Island", "16_20": "Gludin", "16_21": "Gludin",
    "16_22": "Gludin", "16_23": "Talking Island", "16_24": "Talking Island", "16_25": "Talking Island",
    "17_10": "Rune", "17_11": "Rune", "17_15": "Fantasy Island", "17_16": "Fantasy Island",
    "17_19": "Dark Elf Village", "17_20": "Gludin", "17_21": "Gludin", "17_22": "Gludin",
    "17_23": "Gludin", "17_24": "Talking Island", "17_25": "Talking Island", "18_10": "Dion",
    "18_14": "Orc Village", "18_15": "Fantasy Island", "18_16": "Fantasy Island", "18_18": "Dark Elf Village",
    "18_19": "Dark Elf Village", "18_20": "Dark Elf Village", "18_21": "Gludio", "18_22": "Gludin",
    "18_23": "Gludin", "18_24": "Gludin", "18_25": "Talking Island", "19_10": "Oren",
    "19_13": "Orc Village", "19_14": "Orc Village", "19_15": "Orc Village", "19_16": "Orc Village",
    "19_17": "Rune", "19_18": "Dark Elf Village", "19_19": "Dark Elf Village", "19_20": "Neutral Zone",
    "19_21": "Gludio", "19_22": "Gludio", "19_23": "Gludio", "19_24": "Gludin",
    "19_25": "Southern Wasteland", "19_26": "Gludio", "20_10": "Hunters Village", "20_13": "Orc Village",
    "20_14": "Orc Village", "20_15": "Orc Village", "20_16": "Rune", "20_17": "Primeval Island",
    "20_18": "Dark Elf Village", "20_19": "Elven Village", "20_20": "Elven Village", "20_21": "Dion",
    "20_22": "Dion", "20_23": "Floran", "20_24": "Giran Harbor", "20_25": "Southern Wasteland",
    "20_26": "Gludio", "21_14": "Schuttgart", "21_15": "Rune", "21_16": "Rune",
    "21_17": "Rune", "21_18": "Oren", "21_19": "Elven Village", "21_20": "Elven Village",
    "21_21": "Dion", "21_22": "Dion", "21_23": "Giran", "21_24": "Giran Harbor",
    "21_25": "Giran Harbor", "22_13": "Schuttgart", "22_14": "Schuttgart", "22_15": "Rune",
    "22_16": "Rune", "22_17": "Oren", "22_18": "Oren", "22_19": "Oren",
    "22_20": "Oren", "22_21": "Hunters Village", "22_22": "Giran", "22_23": "Heine",
    "22_24": "Heine", "22_25": "Heine", "23_10": "Dwarven Village", "23_11": "Dwarven Village",
    "23_12": "Dwarven Village", "23_13": "Schuttgart", "23_14": "Schuttgart", "23_15": "Rune",
    "23_16": "Goddard", "23_17": "Oren", "23_18": "Aden", "23_19": "Hunters Village",
    "23_20": "Hunters Village", "23_21": "Hunters Village", "23_22": "Giran", "23_23": "Heine",
    "23_24": "Heine", "23_25": "Heine", "24_10": "Dwarven Village", "24_11": "Dwarven Village",
    "24_12": "Dwarven Village", "24_14": "Goddard", "24_15": "Goddard", "24_16": "Goddard",
    "24_17": "Aden", "24_18": "Aden", "24_19": "Aden", "24_20": "Hunters Village",
    "24_21": "Hunters Village", "24_23": "Heine", "25_10": "Dwarven Village", "25_11": "Dwarven Village",
    "25_12": "Dwarven Village", "25_14": "Goddard", "25_15": "Goddard", "25_16": "Goddard",
    "25_17": "Aden", "25_18": "Aden", "25_19": "Aden", "25_20": "Hunters Village",
    "25_21": "Hunters Village", "26_14": "Goddard",
}
GAME_LOGS = ("l2.log", "l2Second.log")


def process_created(pid):
    """When a process was started (epoch seconds), or None."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return None
    try:
        t = [wintypes.FILETIME() for _ in range(4)]
        if not kernel32.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
            return None
        return (t[0].dwHighDateTime << 32 | t[0].dwLowDateTime) / 1e7 - 11644473600
    finally:
        kernel32.CloseHandle(h)


def tcp_by_pid():
    """pid -> list of (remote ip, remote port) of its established TCP connections (IPv4)."""
    iphlp = ctypes.windll.iphlpapi
    size = wintypes.DWORD(0)
    iphlp.GetExtendedTcpTable(None, ctypes.byref(size), False, 2, 5, 0)  # AF_INET, TCP_TABLE_OWNER_PID_ALL
    buf = ctypes.create_string_buffer(size.value + 4096)
    size = wintypes.DWORD(len(buf))
    if iphlp.GetExtendedTcpTable(buf, ctypes.byref(size), False, 2, 5, 0):
        return {}
    out = {}
    for k in range(struct.unpack_from("I", buf.raw, 0)[0]):
        state, _la, _lp, ra, rp, pid = struct.unpack_from("IIIIII", buf.raw, 4 + k * 24)
        if state == 5:  # ESTABLISHED
            out.setdefault(pid, []).append((socket.inet_ntoa(struct.pack("I", ra)), socket.ntohs(rp & 0xFFFF)))
    return out


class GameLog:
    """Follows one client log file and keeps what it says about the session."""
    _LINE = re.compile(r"\((\d\d):(\d\d):(\d\d)\) \w+: (.*)")

    def __init__(self, path):
        self.path = path
        self.pos = 0
        self.reset()

    def reset(self):
        self.opened = None      # epoch when the client opened the file (= client start)
        self.in_world = False
        self.entered = None     # epoch when the character entered the world
        self.tile = None
        self.loaded = []        # regions loaded around the character, oldest first
        self._day0 = None       # midnight of the day the log was opened
        self._last = 0

    def _when(self, h, m, s):
        if self._day0 is None:
            return time.time()
        secs = h * 3600 + m * 60 + s
        if secs + 3600 < self._last:  # passed midnight
            self._day0 += 86400
        self._last = secs
        return self._day0 + secs

    def update(self):
        try:
            size = self.path.stat().st_size
        except OSError:
            return
        if size < self.pos:  # a new session started over the file
            self.pos = 0
            self.reset()
        if size == self.pos:
            return
        try:
            with open(self.path, "rb") as f:
                f.seek(self.pos)
                data = f.read(size - self.pos)
        except OSError:
            return
        data = data[:len(data) - len(data) % 2]
        end = data.rfind("\n".encode("utf-16-le"))
        if end < 0:
            return
        if end % 2:
            end -= 1
        chunk, self.pos = data[:end + 2], self.pos + end + 2
        for line in chunk.decode("utf-16-le", "replace").lstrip("\ufeff").splitlines():
            self._line(line)

    def _line(self, line):
        if "Log file open," in line:
            m = re.search(r"open, (\d+)/(\d+)/(\d+) (\d+):(\d+):(\d+)", line)
            if m:
                mo, d, y, hh, mi, ss = map(int, m.groups())
                self.reset()
                self.opened = time.mktime((2000 + y % 100, mo, d, hh, mi, ss, 0, 0, -1))
                self._day0 = time.mktime((2000 + y % 100, mo, d, 0, 0, 0, 0, 0, -1))
                self._last = hh * 3600 + mi * 60 + ss
            return
        m = self._LINE.match(line)
        if not m:
            return
        text = m.group(4)
        # walking: the client loads the next region when the character gets near it and drops the
        # ones it moved away from
        sm = re.match(r"(?:Seamless Add Level|EndLoadSWLevel)\s+(\d+_\d+)", text)
        if sm and self.tile:
            if sm.group(1) not in self.loaded:
                self.loaded.append(sm.group(1))
            return
        sm = re.match(r"(?:Seamless Detach Level :|Removed Level|Moving to LevelPool, Distant level)\s+(\d+_\d+)", text)
        if sm:
            gone = sm.group(1)
            if gone in self.loaded:
                self.loaded.remove(gone)
            if gone == self.tile and self.loaded:  # it left that region: it is in the newest one
                self.tile = self.loaded[-1]
            return
        if text.startswith(("RequestEnterWorldPacket", "LoadMap:", "Teleport from", "Browse: Lobby")):
            when = self._when(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if text.startswith("RequestEnterWorldPacket"):
                self.in_world, self.entered = True, when
            elif text.startswith("Browse: Lobby"):  # back to the login screen
                self.in_world, self.entered, self.tile = False, None, None
            else:
                t = re.search(r"(\d+_\d+)(?:\.unr)?\s*$", text.split("?")[0])
                if t:
                    self.tile = t.group(1)
                    self.loaded = [self.tile]  # a teleport starts over in one region

    def position(self):
        """Best guess of where the character is: the middle of its region, pulled towards each
        neighbouring region the client has loaded (it is near that border). None if unknown."""
        if not self.tile:
            return None

        def centre(tile):
            tx, ty = map(int, tile.split("_"))
            return (tx - 20) * 32768 + 16384, (ty - 18) * 32768 + 16384

        cx, cy = centre(self.tile)
        x, y = cx, cy
        for other in self.loaded:
            if other != self.tile:
                ox, oy = centre(other)
                x += (ox - cx) * 0.35
                y += (oy - cy) * 0.35
        return [round(x), round(y)]


class ClientWatch:
    """Per client: connected to the game server or not (and when it dropped), and the log
    status (in game, region, time online)."""

    def __init__(self):
        self.logs = [GameLog(GAME_DIR / name) for name in GAME_LOGS]
        self._had_game = {}   # pid -> it was connected to the game server
        self._handles = {}    # pid -> process handle, to read the exit code when it ends
        self._in_world = {}   # pid -> it was in game (last poll)
        self._lost = {}       # pid -> since when the connection is gone
        self._created = {}

    def _match_logs(self, pids):
        """Each log belongs to the client started just before it was opened (one log each)."""
        pairs = []
        for pid in pids:
            made = self._created.get(pid)
            if made is None:
                made = self._created[pid] = process_created(pid) or 0
            for log in self.logs:
                if log.opened and -5 <= log.opened - made <= 180:
                    pairs.append((abs(log.opened - made), pid, log))
        # in order: the first client started takes the first log opened, and so on
        out, used = {}, set()
        for pid in sorted({p for _, p, _ in pairs}, key=lambda p: self._created[p]):
            free = [log for _, q, log in pairs if q == pid and id(log) not in used]
            if free:
                log = min(free, key=lambda lg: lg.opened)
                out[pid] = log
                used.add(id(log))
        return out

    def poll(self, pids):
        """Returns pid -> status, and the pids that just lost the connection to the game."""
        for log in self.logs:
            log.update()
        conns = tcp_by_pid()
        now, out, dropped = time.time(), {}, []
        logs = self._match_logs(pids)
        for pid in pids:
            game = any(ip == SERVER_IP and port not in (2106,) for ip, port in conns.get(pid, []))
            if game:
                self._had_game[pid] = True
                self._lost.pop(pid, None)
            elif self._had_game.get(pid):
                since = self._lost.setdefault(pid, now)
                if now - since >= 4 and self._had_game[pid] is True:  # 2 polls: not a blip
                    self._had_game[pid] = "lost"
                    dropped.append(pid)
            log = logs.get(pid)
            st = {"net": "game" if game else ("lost" if self._had_game.get(pid) == "lost" else None)}
            if log:
                st["inWorld"] = log.in_world and game
                st["region"] = MAP_TILE_REGION.get(log.tile) if log.in_world else None
                st["tile"] = log.tile if log.in_world and game else None
                st["pos"] = log.position() if log.in_world and game else None
                st["online"] = now - log.entered if log.in_world and log.entered and game else None
            out[pid] = st
        for pid in pids:
            if pid not in self._handles:
                self._handles[pid] = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            self._in_world[pid] = bool(out[pid].get("inWorld")) or out[pid]["net"] == "game"
        self.crashed = []
        for gone in [p for p in list(self._handles) if p not in pids]:
            h = self._handles.pop(gone)
            code = wintypes.DWORD(0)
            ok = h and kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            if h:
                kernel32.CloseHandle(h)
            # it was in game, the connection had not already dropped, and it did not end normally
            if self._in_world.get(gone) and self._had_game.get(gone) is True and ok and code.value not in (0, 259):
                self.crashed.append(gone)
            self._in_world.pop(gone, None)
        for gone in [p for p in self._had_game if p not in pids]:
            self._had_game.pop(gone, None)
            self._lost.pop(gone, None)
            self._created.pop(gone, None)
        return out, dropped


def work_area():
    r = wintypes.RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right - r.left, r.bottom - r.top


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


MonitorEnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)


def monitors():
    """Work area of every monitor (taskbar excluded), primary first, then left to right."""
    found = []

    def cb(hmon, _hdc, _rect, _data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            w = info.rcWork
            found.append({"x": w.left, "y": w.top, "w": w.right - w.left, "h": w.bottom - w.top,
                          "primary": bool(info.dwFlags & 1),
                          "res": f"{info.rcMonitor.right - info.rcMonitor.left}x"
                                 f"{info.rcMonitor.bottom - info.rcMonitor.top}"})
        return True

    user32.EnumDisplayMonitors(None, None, MonitorEnumProc(cb), 0)
    if not found:
        x, y, w, h = work_area()
        found = [{"x": x, "y": y, "w": w, "h": h, "primary": True, "res": f"{w}x{h}"}]
    return sorted(found, key=lambda m: (not m["primary"], m["x"], m["y"]))


def monitor_of(hwnd, mons):
    """Index of the monitor holding the centre of a window."""
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
    for k, m in enumerate(mons):
        if m["x"] <= cx < m["x"] + m["w"] and m["y"] - 50 <= cy < m["y"] + m["h"] + 50:
            return k
    return min(range(len(mons)), key=lambda k: abs(mons[k]["x"] + mons[k]["w"] // 2 - cx))


def grid(area, count):
    """Split an area into an even grid for `count` windows: (x, y, w, h) each, row by row."""
    if count <= 0:
        return []
    cols = math.ceil(math.sqrt(count))
    rows = math.ceil(count / cols)
    if area["w"] < area["h"] and cols > rows:  # portrait monitor: stack instead
        cols, rows = rows, cols
    cw, ch = area["w"] // cols, area["h"] // rows
    return [(area["x"] + (k % cols) * cw, area["y"] + (k // cols) * ch, cw, ch) for k in range(count)]


def icmp_ping(ip, timeout_ms=2000):
    """RTT in ms, or None if lost. Native ICMP: never opens a connection to the game server."""
    handle = iphlpapi.IcmpCreateFile()
    if not handle or handle == wintypes.HANDLE(-1).value:
        return None
    try:
        payload = b"L2AxisControl---"
        size = ctypes.sizeof(ICMP_ECHO_REPLY) + len(payload) + 8
        reply = ctypes.create_string_buffer(size)
        dest = struct.unpack("<L", socket.inet_aton(ip))[0]
        n = iphlpapi.IcmpSendEcho(handle, dest, payload, len(payload), None, reply, size, timeout_ms)
        if n == 0:
            return None
        rep = ICMP_ECHO_REPLY.from_buffer_copy(reply)
        return float(rep.RoundTripTime) if rep.Status == 0 else None
    finally:
        iphlpapi.IcmpCloseHandle(handle)


# ---------------------------------------------------------------- passwords (DPAPI)
class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


crypt32 = ctypes.windll.crypt32
CRYPTPROTECT_UI_FORBIDDEN = 0x1
DPAPI_ENTROPY = b"L2AxisControl/v1"


def _blob(data):
    buf = ctypes.create_string_buffer(data, len(data))
    return DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def dpapi_encrypt(text):
    """Encrypt with the Windows user key: only this user, on this PC, can decrypt it."""
    src, _b1 = _blob(text.encode("utf-8"))
    ent, _b2 = _blob(DPAPI_ENTROPY)
    out = DATA_BLOB()
    if not crypt32.CryptProtectData(ctypes.byref(src), "L2AxisControl", ctypes.byref(ent), None, None,
                                    CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out)):
        raise OSError("CryptProtectData falhou")
    try:
        return base64.b64encode(ctypes.string_at(out.pbData, out.cbData)).decode()
    finally:
        kernel32.LocalFree(out.pbData)


def dpapi_decrypt(b64):
    src, _b1 = _blob(base64.b64decode(b64))
    ent, _b2 = _blob(DPAPI_ENTROPY)
    out = DATA_BLOB()
    if not crypt32.CryptUnprotectData(ctypes.byref(src), None, ctypes.byref(ent), None, None,
                                      CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(out)):
        raise OSError("CryptUnprotectData falhou")
    try:
        return ctypes.string_at(out.pbData, out.cbData).decode("utf-8")
    finally:
        kernel32.LocalFree(out.pbData)


# ---------------------------------------------------------------- sending text to a window
WM_KEYDOWN, WM_KEYUP, WM_CHAR = 0x0100, 0x0101, 0x0102
VK_TAB, VK_RETURN = 0x09, 0x0D
user32.MapVirtualKeyW.restype = wintypes.UINT


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("hwndActive", wintypes.HWND),
                ("hwndFocus", wintypes.HWND), ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND), ("rcCaret", wintypes.RECT)]


def window_held(hwnd):
    """Is the player moving or resizing this window, or pressing a mouse button on it (a move begins with that)?"""
    info = _GUITHREADINFO(cbSize=ctypes.sizeof(_GUITHREADINFO))
    thread = user32.GetWindowThreadProcessId(hwnd, None)
    if thread and user32.GetGUIThreadInfo(thread, ctypes.byref(info)) and info.flags & 0x02:  # GUI_INMOVESIZE
        return True
    if not (user32.GetAsyncKeyState(0x01) | user32.GetAsyncKeyState(0x02)) & 0x8000:
        return False
    # pressed and not moved yet: the window already takes no keys, and nothing but the button tells
    pt = wintypes.POINT()
    return bool(user32.GetCursorPos(ctypes.byref(pt))) and user32.GetAncestor(user32.WindowFromPoint(pt), 2) == hwnd  # GA_ROOT


# told (True / False) when the typing of this thread stops for a window being moved, and when it goes on
_typing = threading.local()


def wait_released(hwnd, timeout=120):
    """While a window is being moved, Windows takes its keys: Tab and Enter are lost, and login and
    password end up in the same field. So nothing is sent then: wait until the window is let go
    (and a moment more), and go on from the same letter."""
    if not window_held(hwnd):
        return
    told = getattr(_typing, "paused", None)
    if told:
        told(True)
    deadline, free = time.time() + timeout, 0
    while free < 4 and time.time() < deadline and user32.IsWindow(hwnd):
        time.sleep(0.1)
        free = 0 if window_held(hwnd) else free + 1
    if told:
        told(False)


def post_key(hwnd, vk):
    scan = user32.MapVirtualKeyW(vk, 0)
    wait_released(hwnd)
    user32.PostMessageW(hwnd, WM_KEYDOWN, vk, 1 | (scan << 16))
    time.sleep(0.03)
    user32.PostMessageW(hwnd, WM_KEYUP, vk, 1 | (scan << 16) | 0xC0000000)
    time.sleep(0.05)


def post_text(hwnd, text):
    """Send characters straight to the window (WM_CHAR). It does not depend on focus,
    so the text never lands in another program if the user switches windows."""
    for ch in text:
        wait_released(hwnd)
        user32.PostMessageW(hwnd, WM_CHAR, ord(ch), 1)
        time.sleep(0.03)


# ---------------------------------------------------------------- recognising the client's screens
# Small grayscale crops (green channel, zlib + base64) of the buttons that mark each screen of
# the client: "Log In" (login screen), "Confirm" (server list), "Start" (character selection).
# The client draws them at a fixed pixel size, centred horizontally, whatever the window size.
SCREEN_ANCHORS = {
    "login": (186, 17, "eNq1ls1rE0EYxjNrKmh7iC2tYOpqk8luvrO73WyyTVMTaw42NFUrxUIPWqRpMUe9CD3Uk0hVqGJVBMUKIiiUQDzWHvoh2kLR1JVp/hhnN7vpwWxnse4PZiYz777v8yQT3iSXs4Nzk7OQDWFY7+x12RaJXNYWUlMLPkZ1zvgWplL2aGTMuIaan0+jGrqUIdBXXNKdw6ViX8YW0maMIdA8ICEHSKQPJllahrrz5VIybQuyGaMIqMuFd9Wdp/1y/vPvVWU/MIoe7WxPmebKYqmiOQ8ysFISZRKjNYTR611RcHn5EOjOP7w51Vl5kPy06Cop1L7z2hx970vA3Pl02XBenrbgHF8jRq/HUbr2wYhmFBDAc3rvTAc/uQYR3SUqoBEoIMdpcfeYaTJX3Hde5EQSdS3xxbIovn9SQOJ3fAcSKUkwYxgBPA/tOSLCSNWHl2EFNALaUCjT5OjYvOF8fiwqkKhrCemtWzfXO+MIDKt3wBOSODPyCOBZRic57sZaV62VyyugEdCGvm9GWBo0nA9KYY5EvqYoSpXjZr6tTxy9iEBdmwA0I4tO4PcF377siZfnWlZve+4qQA846kPfN8PD84ZznvdAElnte05BuFJpceONWv7fydYwGx7+dXXnYWv75c0fr3Y1p1dxP08QnQu9hvNewZJzbZ1Y2RpXN5lDOYe0A+OEPW0U5fJCtzO8WXfqxsdnaVyaPugzlwznEm/ZeexrYGajG2+EPV+cmMSyfj/j97MGzF9oxyP9oYXnzvojfjI+MWU4T4lkjUGtn48/W3TS5cfnkYO9/2sbkjRwdSvc+al87HYFrcLGBwznA3ELGl6tn9MurHC83QuCwQ5whJQTiURimCgJNwXagsSnomotXDKQaPSWXDJgVcMiukYsxvNq5+z9PwgCrxKRh4z/LXk5ZI8GfiWKUsIKSTKJBP7pwyVjct7DhMLhEOMZ6YvZo/EHU+3MWg=="),
    "confirm": (71, 16, "eNpzdKQKcKAOsKUOsEQFWXuvn1vsgybYe+l67XVLEkDmxWxe8SkFRiiCXnd0WZgUmfBqNEEB+yuYVYz1JJXsF125MNHc71bPhTNJJqfv3Drud8vE71bX+bpbfRfPZHddPJ2Mqs/ECBnY3ZGQA9GGy+dKiGxu97lTK12/T8X3FgOjxi1G3zul0mp3aqWqb9XKVB9QQdFoZIAMPO4w6IBoy9tyQnrxR8xvMUgbXOXwvsVoAMTetxhkvUAi18GiKBoNVJCB4R1BMG13m0FBxfmy+i0GFcfrjI4g6hYDlAKJgDEesC9PEUiq690SU1GJOKxCrjGJF6LVzNuTlBfNUjTd1EiCa9TVNTTUNDTUIUAtec+NczPlJY3nX7nQy218i0Hd+TqjM4i6xeByi0EDjK8zgjEK0NbWQgEy7IzM/Kpa6nxMzEKayoxaWkCMSsExMtDV1dUHAj1yAUgz2AxDQ0NgxBuTCYCJDASALBMTM3N8wAIPMDc3MzEBmgEAZEAeTA=="),
    "start": (109, 20, "eNpzd6cjcKUncKIncKAnsKcnsKUnsKInsKQnsKAnMCEa+K27en1vkd8tVMFbJiQAY2KB2fF6Ee7sNttbjMiivqhcAsCQWOBxh1taX1/xxJ1bt4xbLtw8nGDoc6vz/AUQl2gzDIgFxqcWGhgbGHjfYmBkDFFmqTis7H2nREoNxNUn1gw54sHcC1cXmdncYpCTk/cr6b/GAmQKWYO4RAMF4oE0t8aiDVa3GBQU5u+vr77OaAtkgjDxQJFYoAwmLmjcYlA0vSPKqnid0Q7IBGHigRKxwH6Jl6relDnCt1VN9G8ZKrReZ7S/xaBkCOQSbYSSMrFAd+KxGxemivC0XTurUHr5VMd1RodbDMrKIC7RZqgQDZT4WRiZ+JRUBBmZVUSYWAQYVeQYgMIg7qAEADrO2qA="),
}
_ANCHORS = {k: (w, h, zlib.decompress(base64.b64decode(d))) for k, (w, h, d) in SCREEN_ANCHORS.items()}
_ANCHOR_SLACK = 24  # pixels of horizontal play around the centre
gdi32 = ctypes.windll.gdi32


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32), ("biHeight", ctypes.c_int32),
                ("biPlanes", ctypes.c_uint16), ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32), ("biClrImportant", ctypes.c_uint32)]


def capture_band(hwnd, band_w):
    """Green channel of a vertical band in the middle of a window's client area, read from the
    window itself (works while other windows cover it; a minimized window has no image).
    Returns (bytes, x0, width, height) or None."""
    r = wintypes.RECT()
    if user32.IsIconic(hwnd) or not user32.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    w, h = r.right, r.bottom
    band_w = min(band_w, w)
    if band_w <= 0 or h <= 0:
        return None
    x0 = w // 2 - band_w // 2
    src = user32.GetDC(hwnd)
    if not src:
        return None
    mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, band_w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        gdi32.BitBlt(mem, 0, 0, band_w, h, src, x0, 0, 0x00CC0020)  # SRCCOPY
        buf = ctypes.create_string_buffer(band_w * h * 4)
        bi = _BITMAPINFOHEADER(40, band_w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        if not gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0):
            return None
        return buf.raw[1::4], x0, band_w, h
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, src)


def find_anchor(hwnd, name, max_mean=8):
    """Where a screen's button is in the window (client x, y of its centre), or None."""
    tw, th, tpl = _ANCHORS[name]
    cap = capture_band(hwnd, tw + 2 * _ANCHOR_SLACK)
    if not cap:
        return None
    band, x0, bw, bh = cap
    if bw < tw or bh < th:
        return None
    rows = [tpl[k * tw:(k + 1) * tw] for k in range(th)]
    mid = th // 2
    row_limit, total_limit = max_mean * tw, max_mean * tw * th
    sub = operator.sub
    for y in range(bh - th + 1):
        base = (y + mid) * bw
        for x in range(bw - tw + 1):
            # cheap test on the middle row first, then the whole button
            if sum(map(abs, map(sub, band[base + x:base + x + tw], rows[mid]))) > row_limit:
                continue
            total = 0
            for k in range(th):
                o = (y + k) * bw + x
                total += sum(map(abs, map(sub, band[o:o + tw], rows[k])))
                if total > total_limit:
                    break
            else:
                return x0 + x + tw // 2, y + th // 2
    return None


def wait_for_anchor(hwnd_of, name, alive, timeout, interval=0.8):
    """Wait until a screen's button shows up. `hwnd_of()` gives the current window, `alive()`
    says whether to keep waiting. Returns the button position, or None."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not alive():
            return None
        hwnd = hwnd_of()
        pos = find_anchor(hwnd, name) if hwnd else None
        if pos:
            return pos
        time.sleep(interval)
    return None


# ---------------------------------------------------------------- CP / HP / MP bars
# Measured on the status window (top left by default; its position is in system/WindowsInfo.ini).
# Offsets inside that window: bars from x 20 to 173, middle rows of CP / HP / MP, and the dark
# lines between the bars (to make sure the window is really there).
_BAR_X0, _BAR_X1 = 20, 173
_BAR_ROWS = {"cp": 29, "hp": 43, "mp": 56}
_BAR_GAPS = (34, 47, 60)
# The rows right above and below the CP and HP bars and above the MP bar: dark too, and out of reach
# of the XP bar, whose frame blinks light over the line under the MP bar when XP is at 100%.
_BAR_EDGES = (23, 34, 36, 47, 49)
_BAR_NEAR = {"cp": (23, 34), "hp": (36, 47), "mp": (49,)}
# The rows of each bar under its light top edge. The label and the numbers are drawn over them
# with a dark edge, so no single row is free of holes: a column is judged over all of them.
_BAR_BODY = {"cp": range(26, 34), "hp": range(39, 47), "mp": range(52, 60)}
_status_pos = {"mtime": None, "pos": (0, 0)}


def status_window_pos():
    path = GAME_DIR / "WindowsInfo.ini"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return 0, 0
    if mtime != _status_pos["mtime"]:
        _status_pos["mtime"] = mtime
        try:
            text = path.read_text(encoding="latin-1")
            sec = re.search(r"\[StatusWnd\]([^\[]*)", text)
            x = re.search(r"posX=(-?\d+)", sec.group(1)) if sec else None
            y = re.search(r"posY=(-?\d+)", sec.group(1)) if sec else None
            _status_pos["pos"] = (int(x.group(1)) if x else 0, int(y.group(1)) if y else 0)
        except (OSError, AttributeError, ValueError):
            _status_pos["pos"] = (0, 0)
    return _status_pos["pos"]


def capture_rect(hwnd, x, y, w, h):
    """BGRX bytes of a rectangle of a window's client area (None when minimized)."""
    if user32.IsIconic(hwnd):
        return None
    src = user32.GetDC(hwnd)
    if not src:
        return None
    mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        gdi32.BitBlt(mem, 0, 0, w, h, src, x, y, 0x00CC0020)
        buf = ctypes.create_string_buffer(w * h * 4)
        bi = _BITMAPINFOHEADER(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        return buf.raw if gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0) else None
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, src)


def capture_status(hwnd):
    """(raw BGRX bytes, width, height) of the status window's bars area, or None."""
    px, py = status_window_pos()
    w, h = _BAR_X1 + 4, max(_BAR_GAPS) + 2
    raw = capture_rect(hwnd, px, py, w, h)
    return (raw, w, h) if raw else None


def parse_bars(raw, w):
    """{"cp", "hp", "mp"} in percent read from capture_status(), or None when the picture is not
    clearly the status window (moved, interface hidden, loading screen, half drawn, covered...)."""
    def px_at(x, y):
        o = (y * w + x) * 4
        return raw[o + 2], raw[o + 1], raw[o]  # r, g, b

    def is_fill(name, r, g, bl):
        """The colour of a filled bar: CP and HP are red-yellow, MP is blue."""
        return (r > bl + 50) if name != "mp" else (bl > r + 50)

    # the bars themselves (filled or empty) are never black; a loading screen is
    for y in _BAR_ROWS.values():
        if sum(max(px_at(x, y)) for x in range(_BAR_X0, _BAR_X1, 8)) / len(range(_BAR_X0, _BAR_X1, 8)) < 0x30:
            return None
    out, fills = {}, {}
    for name, body in _BAR_BODY.items():
        cols = []  # per column: True filled, None letters or numbers, False neither
        for x in range(_BAR_X0, _BAR_X1):
            fill = text = 0
            for y in body:
                r, g, bl = px_at(x, y)
                if min(r, g, bl) > 0xB0:  # the white of the letters and numbers
                    text += 1
                elif is_fill(name, r, g, bl):
                    fill += 1
            cols.append(True if fill >= 3 else None if text else False)
        # the dark edge of a letter: a column with neither, right beside one with text
        filled = [None if c is False and None in cols[max(0, i - 1):i + 2] else c for i, c in enumerate(cols)]
        # under the label the bar only shows on its last row: enough to tell where a short bar ends
        filled = [True if c is None and is_fill(name, *px_at(_BAR_X0 + i, body[-1])) else c for i, c in enumerate(filled)]
        last = max((i for i, f in enumerate(filled) if f), default=-1)
        if last >= 0:
            # a bar fills from its own left end: its first column is filled and nothing is just before
            # it (a status window a few pixels aside would give numbers a little off)
            before = sum(1 for y in body if is_fill(name, *px_at(_BAR_X0 - 2, y)))
            if filled[0] is not True or before >= 3:
                return None
            # before its end, (almost) everything that is not text is filled
            span = [f for f in filled[:last + 1] if f is not None]
            if span and sum(span) / len(span) < 0.8:
                return None
        out[name] = round(100 * (last + 1) / (_BAR_X1 - _BAR_X0))
        fills[name] = filled
    # The window is really there: the dark lines between the bars, along the whole width...
    if any(max(px_at(x, y)) > 0x48 for y in _BAR_GAPS for x in range(_BAR_X0, _BAR_X1, 6)):
        # ...or, when the line under the MP bar is lit (the XP bar at 100% blinks) or the lines are a
        # little lighter, the dark rows around the bars, with at least one bar seen standing out
        # from its own: a filled stretch clearly brighter than the rows right above and below it.
        if any(max(px_at(x, y)) > 0x60 for y in _BAR_EDGES for x in range(_BAR_X0, _BAR_X1, 6)):
            return None

        def stands_out(name):
            cols = [x for x in range(_BAR_X0, _BAR_X1, 3) if fills[name][x - _BAR_X0]]
            if len(cols) < 6:
                return False
            ok = sum(1 for x in cols
                     if all(max(px_at(x, y)) <= 0.7 * max(max(px_at(x, yy)) for yy in _BAR_BODY[name]) for y in _BAR_NEAR[name]))
            return ok >= 0.9 * len(cols)
        if not any(stands_out(name) for name in _BAR_ROWS):
            return None
    if out["hp"] == 0:
        # an empty HP bar is an even dark track at both ends (the numbers are in the middle)
        ends = [px_at(x, _BAR_ROWS["hp"]) for x in list(range(_BAR_X0 + 3, _BAR_X0 + 31)) + list(range(_BAR_X1 - 31, _BAR_X1 - 3))]
        ends = [c for c in ends if min(c) <= 0xB0]
        lum = [0.3 * r + 0.59 * g + 0.11 * bl for r, g, bl in ends]
        if len(ends) < 30 or max(lum) - min(lum) > 40:
            return None
    return out


def read_bars(hwnd):
    cap = capture_status(hwnd)
    return parse_bars(cap[0], cap[1]) if cap else None


# names the panel gives a new slot (any language, older versions too): replaced by the login once there is one
GENERIC_SLOT = re.compile(r"^\s*(account|conta|konto|slot)\s*\d+\s*$", re.I)


def slot_name_from_login(data, i):
    """A slot still called "Conta 4" / "Account 4" takes its account's login as name. True if renamed."""
    login = ((data.get("accounts", {}).get(str(i)) or {}).get("login") or "").strip()
    if login and i < len(data["slots"]) and GENERIC_SLOT.match(data["slots"][i]):
        data["slots"][i] = login[:20]
        return True
    return False


def save_bmp(path, raw, w, h):
    """A 32-bit top-down BMP of BGRX bytes (no imaging library needed)."""
    import struct
    head = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, len(raw), 2835, 2835, 0, 0)
    path.write_bytes(b"BM" + struct.pack("<IHHI", 14 + 40 + len(raw), 0, 0, 54) + head + raw)


WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON = 0x0201, 0x0202, 0x0001


def post_click(hwnd, x, y):
    lp = (int(y) << 16) | (int(x) & 0xFFFF)
    wait_released(hwnd)
    user32.PostMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
    time.sleep(0.06)
    user32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lp)


class SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def launch_l2():
    """Start l2.exe and return its PID. l2.exe requires administrator rights: if the
    panel is not elevated, Windows shows a UAC prompt for every client."""
    if is_admin():
        return subprocess.Popen([str(L2_EXE)], cwd=str(GAME_DIR)).pid
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x40  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = str(L2_EXE)
    info.lpDirectory = str(GAME_DIR)
    info.nShow = 1
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        raise ctypes.WinError()
    pid = kernel32.GetProcessId(info.hProcess)
    kernel32.CloseHandle(info.hProcess)
    return pid


def run_hidden(args, timeout=20):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW)


# ---------------------------------------------------------------- data
def load_data():
    default = {"slots": [f"Account {i + 1}" for i in range(MAX_SLOTS)], "votes": {},
               "timers": [], "topmost": True, "pos": None, "compact": False,
               "rename_windows": True, "to_charselect": True, "opacity": 1.0, "size": None, "scale": 1.0, "accounts": {}, "login_delay": 15,
               "bosses": {}, "lang": "pt",
               "boss_view": {"sort": "respawn", "range": "", "min": "", "max": ""}}
    try:
        default.update(json.loads(DATA_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    default["slots"] = [str(s)[:20] for s in default["slots"]][:SLOT_CAP] or ["Account 1"]
    if default.get("ui") != UI_VERSION:
        # saved under the old look: its pages were 18% smaller and had no rail beside them, so the
        # same window would now be cramped; and the new normal text size is about the old 115%
        if default.get("size"):
            w, h = default["size"]
            default["size"] = [min(MAX_W, round(w * 1.18) + 60), min(MAX_H, round(h * 1.1))]
        default["scale"] = {1.15: 1.0, 1.3: 1.15}.get(default.get("scale"), 1.0)
        default["ui"] = UI_VERSION
    return default


# ---------------------------------------------------------------- boss database (client files)
BOSS_DB_FILE = APP_DIR / "bosses_db.json"
_L2_MOD = int("75b4d6de5c016544068a1acf125869f43d2e09fc55b8b1e289556daf9b8757635593446288b3653da1ce91c87bb1a5c18f16323495c55d7d72c0890a83f69bfd1fd9434eb1c02f3e4679edfa43309319070129c267c85604d87bb65bae205de3707af1d2108881abb567c3b3d069ae67c3a4c6a3aa93d26413d4c66094ae2039", 16)


def l2_decrypt413(path):
    """Decrypt a Lineage2Ver413 .dat/.ini file (the 'modified' public key used by this client)."""
    import zlib
    body = Path(path).read_bytes()[28:]
    out = bytearray()
    for i in range(0, len(body) - 127, 128):
        m = pow(int.from_bytes(body[i:i + 128], "big"), 0x1D, _L2_MOD).to_bytes(128, "big")
        size = m[3]
        pos = 128 - size - ((124 - size) % 4)
        out += m[pos:pos + size]
    return zlib.decompress(bytes(out[4:]))


# the private half of the same "modified" key: lets the panel write a .dat the client accepts
_L2_PRIV = int("30b4c2d798d47086145c75063c8e841e719776e400291d7838d3e6c4405b504c6a07f8fca27f32b86643d2649d1d5f124cdd0bf272f0909dd7352fe10a77b34d831043d9ae541f8263c6fe3d1c14c2f04e43a7253a6dda9a8c1562cbd493c1b631a1957618ad5dfe5ca28553f746e2fc6f2db816c7db223ec91e955081c1de65", 16)


def zlib_error():
    import zlib
    return zlib.error


def l2_encrypt413(data):
    """The reverse of l2_decrypt413: header, RSA blocks of up to 124 bytes, then a CRC32 footer."""
    import zlib
    payload = struct.pack("<I", len(data)) + zlib.compress(data, 9)
    out = bytearray("Lineage2Ver413".encode("utf-16-le"))
    for i in range(0, len(payload), 124):
        chunk = payload[i:i + 124]
        block = bytearray(128)
        block[3] = len(chunk)
        pos = 128 - len(chunk) - ((124 - len(chunk)) % 4)
        block[pos:pos + len(chunk)] = chunk
        out += pow(int.from_bytes(block, "big"), _L2_PRIV, _L2_MOD).to_bytes(128, "big")
    out += b"\0" * 12 + struct.pack("<I", zlib.crc32(out) & 0xFFFFFFFF) + b"\0" * 4
    return bytes(out)


# Chat colours of the game: kinds of system message, the messages of each kind (ids in
# systemmsg-e.dat), a suggested colour that tells them apart at a glance and a sample line (a
# message and its values). "alert": the messages that can also show in big letters at the top of
# the screen and play a sound (a skill that failed, shots that ran out...), with the suggested sound.
CHAT_KINDS = [
    {"key": "crit", "color": "#FF8C2E", "ids": [44, 1280, 2266, 1017, 1028, 361, 1667, 1668, 2336],
     "sample": (2266, {"c1": "Player"})},
    {"key": "dmgOut", "color": "#7EE36A", "ids": [35, 2261, 1015, 1026],
     "sample": (2261, {"c1": "Player", "s3": "2354", "c2": "Lilim Assassin"})},
    {"key": "dmgIn", "color": "#FF5A5A", "ids": [36, 37, 2262, 2263, 2281, 1016, 1027, 296, 297, 333, 686, 812, 2787],
     "sample": (2262, {"c1": "Player", "s3": "412", "c2": "Lilim Assassin"})},
    # "You use $s1": on screen it is only the skill's name, small and away from the alerts (see
    # SCREEN_PLACES). The server's "Your attack has failed" (158) carries no name, so this is how
    # the player sees which skill it was.
    {"key": "skill", "color": "#E6E6E6", "ids": [46], "sample": (46, {"s1": "Bluff"}), "alert": [46], "sound": "orig",
     "places": True},
    # A debuff with a chance that landed: L2Axis sends "$s1 has succeeded." (1595, seen in game with
    # Critical Wound; the High Five servers studied send nothing).
    {"key": "land", "color": "#4BFF4B", "ids": [1595], "sample": (1595, {"s1": "Bluff"}),
     "alert": [1595], "sound": "ItemSound3.sys_enchant_success"},
    # When a skill does not land:
    # Resisted: debuffs (Bluff, Stun, Critical Wound...) and magic fully resisted (139, with the skill's
    # name). "Your attack has failed" (158) comes without the skill's name: in L2J and L2jMobius a
    # damage magic that hit for half (Formulas.calcMagicDam), and on L2Axis also a blow that failed
    # (seen in game with a dagger). A dodged skill is 1999.
    {"key": "resist", "color": "#FF3CE6", "ids": [139, 158, 2268, 566, 567],
     "sample": (139, {"c1": "Lilim Assassin", "s2": "Bluff"}),
     "alert": [139, 158, 2268, 566, 567], "sound": "ItemSound3.sys_enchant_failed"},
    # Evaded: a skill the target dodged (alert too), an attack that went astray, was blocked or
    # countered (chat only: normal hits miss too often for the screen).
    {"key": "dodge", "color": "#FFF000", "ids": [1999, 2265, 43, 1996, 1997],
     "sample": (1999, {"c1": "Lilim Assassin"}), "alert": [1999], "sound": "ItemSound3.sys_break"},
    # the other way round: you evaded, blocked or resisted, or a resist that only cut the damage
    {"key": "miss", "color": "#8E9AAB", "ids": [2264, 42, 2000, 111, 1998, 157, 159, 2141, 2267, 2269, 2271, 2280, 156, 2151],
     "sample": (2264, {"c1": "Player", "c2": "Lilim Assassin"})},
    {"key": "shots", "color": "#B8FF3C", "ids": [1435, 338, 531],
     "sample": (1435, {"s1": "Soulshot: S-grade"}), "alert": [1435, 338, 531], "sound": "ItemSound3.sys_shortage"},
    {"key": "cancel", "color": "#FF2E2E", "ids": [749], "sample": (749, {"s1": "Haste"}),
     "alert": [749], "sound": "ItemSound3.sys_denial"},
    {"key": "adena", "color": "#FFD84A", "ids": [28, 52, 1023, 1375, 1379], "sample": (28, {"s1": "1234"})},
    # 53 and 54 ("You have earned...") come for anything the character is given: what was bought,
    # a reward, and also a sweep done alone. They are items, not a sign of a sweep.
    {"key": "item", "color": "#4FE0C0", "ids": [29, 30, 53, 54, 299, 300, 369, 371, 376, 3073], "sample": (30, {"s1": "Mold Glue"})},
    {"key": "spoil", "color": "#C792FF", "ids": [608, 609, 612, 343, 357],
     "sample": (608, {"c1": "Player", "s3": "2", "s2": "Animal Bone"}),
     "alert": [612], "sound": "orig"},
    {"key": "exp", "color": "#8FB4FF", "ids": [45, 95, 331, 1014], "sample": (95, {"s1": "54321", "s2": "3210"})},
    {"key": "buffOn", "color": "#9EE0FF", "ids": [110], "sample": (110, {"s1": "Wind Walk"})},
    {"key": "buffOff", "color": "#FF9EC7", "ids": [92], "sample": (92, {"s1": "Haste"})},
    {"key": "heal", "color": "#7FD3FF", "ids": [1066, 1067, 1068, 1069], "sample": (1066, {"s1": "1520"})},
]
# The big text at the top of the screen, in the panel's language ($s1, $s2: the skill or item).
SCREEN_TEXT = {
    46: {"pt": "$s1", "en": "$s1", "de": "$s1", "es": "$s1"},
    139: {"pt": "RESISTIU: $s2", "en": "RESISTED: $s2", "de": "ABGEWEHRT: $s2", "es": "RESISTIÓ: $s2"},
    158: {"pt": "FALHOU!", "en": "FAILED!", "de": "FEHLGESCHLAGEN!", "es": "¡FALLÓ!"},
    2268: {"pt": "FALHOU!", "en": "FAILED!", "de": "FEHLGESCHLAGEN!", "es": "¡FALLÓ!"},
    566: {"pt": "RESISTIU!", "en": "RESISTED!", "de": "ABGEWEHRT!", "es": "¡RESISTIÓ!"},
    567: {"pt": "RESISTIU!", "en": "RESISTED!", "de": "ABGEWEHRT!", "es": "¡RESISTIÓ!"},
    1999: {"pt": "ESQUIVOU!", "en": "DODGED!", "de": "AUSGEWICHEN!", "es": "¡ESQUIVÓ!"},
    1435: {"pt": "ACABOU: $s1", "en": "OUT OF: $s1", "de": "LEER: $s1", "es": "SE ACABÓ: $s1"},
    338: {"pt": "SEM SOULSHOT!", "en": "NO SOULSHOTS!", "de": "KEINE SOULSHOTS!", "es": "¡SIN SOULSHOT!"},
    531: {"pt": "SEM SPIRITSHOT!", "en": "NO SPIRITSHOTS!", "de": "KEINE SPIRITSHOTS!", "es": "¡SIN SPIRITSHOT!"},
    749: {"pt": "REMOVIDO: $s1", "en": "REMOVED: $s1", "de": "ENTFERNT: $s1", "es": "QUITADO: $s1"},
    612: {"pt": "SPOIL!", "en": "SPOIL!", "de": "SPOIL!", "es": "¡SPOIL!"},
    1595: {"pt": "ENTROU: $s1", "en": "LANDED: $s1", "de": "GETROFFEN: $s1", "es": "ENTRÓ: $s1"},
}
# Short chat lines for the common combat messages, in the panel's language (the same values, some
# left out). A language missing for a message keeps the game's line.
SHORT_TEXT = {
    46: {"pt": "Usou $s1", "en": "Used $s1", "de": "$s1 benutzt", "es": "Usaste $s1"},
    1595: {"pt": "$s1 ENTROU", "en": "$s1 LANDED", "de": "$s1 GETROFFEN", "es": "$s1 ENTRÓ"},
    35: {"pt": "$s1 de dano", "en": "$s1 dmg", "de": "$s1 Schaden", "es": "$s1 de daño"},
    2261: {"pt": "$s3 de dano em $c2", "en": "$s3 dmg to $c2", "de": "$s3 Schaden an $c2", "es": "$s3 de daño a $c2"},
    36: {"pt": "Levou $s2 de $c1", "en": "Took $s2 from $c1", "de": "$s2 von $c1 erlitten", "es": "Recibiste $s2 de $c1"},
    37: {"pt": "Levou $s2 de $c1", "en": "Took $s2 from $c1", "de": "$s2 von $c1 erlitten", "es": "Recibiste $s2 de $c1"},
    2262: {"pt": "Levou $s3 de $c2", "en": "Took $s3 from $c2", "de": "$s3 von $c2 erlitten", "es": "Recibiste $s3 de $c2"},
    44: {"pt": "CRÍTICO!", "en": "CRITICAL!", "de": "KRITISCH!", "es": "¡CRÍTICO!"},
    2266: {"pt": "$c1: CRÍTICO!", "en": "$c1: CRITICAL!", "de": "$c1: KRITISCH!", "es": "$c1: ¡CRÍTICO!"},
    1280: {"pt": "CRÍTICO MÁGICO!", "en": "MAGIC CRITICAL!", "de": "MAGISCH KRITISCH!", "es": "¡CRÍTICO MÁGICO!"},
    1667: {"pt": "LETHAL!", "en": "LETHAL!", "de": "LETHAL!", "es": "¡LETHAL!"},
    1668: {"pt": "LETHAL!", "en": "LETHAL!", "de": "LETHAL!", "es": "¡LETHAL!"},
    139: {"pt": "$s2 RESISTIDO por $c1", "en": "$s2 RESISTED by $c1", "de": "$s2 von $c1 ABGEWEHRT", "es": "$s2 RESISTIDO por $c1"},
    158: {"pt": "Ataque FALHOU", "en": "Attack FAILED", "de": "Angriff FEHLGESCHLAGEN", "es": "Ataque FALLÓ"},
    2268: {"pt": "Ataque de $c1 FALHOU", "en": "$c1's attack FAILED", "de": "Angriff von $c1 FEHLGESCHLAGEN", "es": "Ataque de $c1 FALLÓ"},
    1999: {"pt": "$c1 ESQUIVOU", "en": "$c1 DODGED", "de": "$c1 AUSGEWICHEN", "es": "$c1 ESQUIVÓ"},
    2265: {"pt": "$c1 errou", "en": "$c1 missed", "de": "$c1 verfehlt", "es": "$c1 falló"},
    1996: {"pt": "Ataque BLOQUEADO", "en": "Attack BLOCKED", "de": "Angriff GEBLOCKT", "es": "Ataque BLOQUEADO"},
    1997: {"pt": "$c1 CONTRA-ATACOU", "en": "$c1 COUNTERED", "de": "$c1 KONTERT", "es": "$c1 CONTRAATACÓ"},
    2264: {"pt": "$c1 esquivou de $c2", "en": "$c1 evaded $c2", "de": "$c1 wich $c2 aus", "es": "$c1 esquivó a $c2"},
    2000: {"pt": "Você esquivou de $c1", "en": "You evaded $c1", "de": "$c1 ausgewichen", "es": "Esquivaste a $c1"},
    42: {"pt": "Você esquivou de $c1", "en": "You evaded $c1", "de": "$c1 ausgewichen", "es": "Esquivaste a $c1"},
    111: {"pt": "Escudo bloqueou", "en": "Shield blocked", "de": "Schild geblockt", "es": "El escudo bloqueó"},
    1998: {"pt": "Você contra-atacou $c1", "en": "You countered $c1", "de": "$c1 gekontert", "es": "Contraatacaste a $c1"},
    159: {"pt": "Resistiu à magia de $c1", "en": "Resisted $c1's magic", "de": "Magie von $c1 widerstanden", "es": "Resististe la magia de $c1"},
    110: {"pt": "$s1 ativo", "en": "$s1 active", "de": "$s1 aktiv", "es": "$s1 activo"},
    92: {"pt": "$s1 acabou", "en": "$s1 ended", "de": "$s1 vorbei", "es": "$s1 terminó"},
    749: {"pt": "$s1 REMOVIDO", "en": "$s1 REMOVED", "de": "$s1 ENTFERNT", "es": "$s1 QUITADO"},
    1066: {"pt": "+$s1 HP", "en": "+$s1 HP", "de": "+$s1 HP", "es": "+$s1 HP"},
    1067: {"pt": "+$s2 HP ($c1)", "en": "+$s2 HP ($c1)", "de": "+$s2 HP ($c1)", "es": "+$s2 HP ($c1)"},
    1068: {"pt": "+$s1 MP", "en": "+$s1 MP", "de": "+$s1 MP", "es": "+$s1 MP"},
    1069: {"pt": "+$s2 MP ($c1)", "en": "+$s2 MP ($c1)", "de": "+$s2 MP ($c1)", "es": "+$s2 MP ($c1)"},
    45: {"pt": "+$s1 EXP", "en": "+$s1 EXP", "de": "+$s1 EXP", "es": "+$s1 EXP"},
    95: {"pt": "+$s1 EXP, +$s2 SP", "en": "+$s1 EXP, +$s2 SP", "de": "+$s1 EXP, +$s2 SP", "es": "+$s1 EXP, +$s2 SP"},
    28: {"pt": "+$s1 adena", "en": "+$s1 adena", "de": "+$s1 Adena", "es": "+$s1 adena"},
    52: {"pt": "+$s1 adena", "en": "+$s1 adena", "de": "+$s1 Adena", "es": "+$s1 adena"},
    29: {"pt": "+$s2 $s1", "en": "+$s2 $s1", "de": "+$s2 $s1", "es": "+$s2 $s1"},
    30: {"pt": "+$s1", "en": "+$s1", "de": "+$s1", "es": "+$s1"},
    608: {"pt": "Sweep: +$s3 $s2 ($c1)", "en": "Sweep: +$s3 $s2 ($c1)", "de": "Sweep: +$s3 $s2 ($c1)", "es": "Sweep: +$s3 $s2 ($c1)"},
    609: {"pt": "Sweep: +$s2 ($c1)", "en": "Sweep: +$s2 ($c1)", "de": "Sweep: +$s2 ($c1)", "es": "Sweep: +$s2 ($c1)"},
    612: {"pt": "SPOIL ATIVO!", "en": "SPOIL ON!", "de": "SPOIL AKTIV!", "es": "¡SPOIL ACTIVO!"},
    53: {"pt": "+$s2 $s1", "en": "+$s2 $s1", "de": "+$s2 $s1", "es": "+$s2 $s1"},
    54: {"pt": "+$s1", "en": "+$s1", "de": "+$s1", "es": "+$s1"},
    343: {"pt": "Sweep falhou: não tinha spoil", "en": "Sweep failed: not spoiled", "de": "Sweep fehlgeschlagen: kein Spoil", "es": "Sweep falló: no tenía spoil"},
    357: {"pt": "Já tem spoil", "en": "Already spoiled", "de": "Schon gespoilt", "es": "Ya tiene spoil"},
    338: {"pt": "SEM SOULSHOT", "en": "OUT OF SOULSHOTS", "de": "KEINE SOULSHOTS", "es": "SIN SOULSHOT"},
    531: {"pt": "SEM SPIRITSHOT", "en": "OUT OF SPIRITSHOTS", "de": "KEINE SPIRITSHOTS", "es": "SIN SPIRITSHOT"},
    1435: {"pt": "$s1 ACABOU (auto desligado)", "en": "$s1 RAN OUT (auto off)", "de": "$s1 LEER (Auto aus)", "es": "$s1 SE ACABÓ (auto apagado)"},
    27: {"pt": "Cast INTERROMPIDO", "en": "Cast INTERRUPTED", "de": "Wirken UNTERBROCHEN", "es": "Casteo INTERRUMPIDO"},
    48: {"pt": "$s1 em recarga", "en": "$s1 on cooldown", "de": "$s1 lädt nach", "es": "$s1 en recarga"},
    22: {"pt": "Alvo fora de alcance", "en": "Target out of range", "de": "Ziel außer Reichweite", "es": "Objetivo fuera de alcance"},
}
TEXT_LANGS = ("pt", "en", "de", "es")   # languages of the short lines and on-screen texts written into the game


def sysmsg_text_lang(data, lay):
    """The language of the panel's short lines and screen texts in the game's file (the one most of
    them match), or None when there are none."""
    best, hits = None, 0
    for lang in TEXT_LANGS:
        n = sum(1 for i, t in SHORT_TEXT.items() if i in lay and lang in t and dat_string_at(data, lay[i]["msg"]) == t[lang])
        n += sum(1 for i, t in SCREEN_TEXT.items() if i in lay and len(set(t.values())) > 1
                 and dat_string_at(data, lay[i]["text"]) == t.get(lang))
        if n > hits:
            best, hits = lang, n
    return best


# window, font, seconds, background, animation: the top of the screen, big letters, 2 s, with the
# dark band and the game's own animated effect (as its "No-Fly Zone" message).
SCREEN_LOOK = struct.pack("<5I", 2, 0, 2, 1, 1)
# A kind with "places" shows somewhere else, chosen by the player: small letters, 2 s, no band, no
# effect. The windows are the game's own (its file uses 1, 2 and 8; the others are the positions of
# the server's screen messages): 7 bottom centre, 5 middle, 8 bottom right, 3 top right, 1 top left.
SCREEN_PLACES = (7, 5, 8, 3, 1)


def screen_look(place):
    return struct.pack("<5I", place, 1, 2, 0, 0)
# Sounds of the game (Sounds\<package>.uax) a message can play: short system sounds.
GAME_SOUNDS = [
    "ItemSound3.sys_break", "ItemSound3.sys_shortage", "ItemSound3.sys_enchant_failed",
    "ItemSound3.sys_enchant_success", "ItemSound3.sys_chat_keyword", "ItemSound3.sys_denial",
    "ItemSound3.sys_failed", "ItemSound3.sys_impossible", "ItemSound3.sys_battle_count",
    "ItemSound3.sys_fishing_failed", "ItemSound3.sys_make_fail", "ItemSound3.sys_spoil_success",
    "InterfaceSound.sc_shot_01", "InterfaceSound.click_01",
]
SOUNDS_DIR = APP_DIR.parent / "Sounds"
SYSMSG = GAME_DIR / "systemmsg-e.dat"
SYSMSG_BACKUP = GAME_DIR / "systemmsg-e.dat.l2axis"   # the file as it was before the panel's first change


def sysmsg_layout(data):
    """message id -> where its fields are in the decrypted systemmsg-e.dat: the line ("msg",
    start and end), the colour (4 bytes, B G R A), the sound (start, end), the screen block
    (window, font, time, background, animation: 5 x u32) and the screen text (start, end)."""
    r = _DatReader(data)
    out = {}
    for _ in range(r.u32()):
        mid = r.u32()
        r.u32()
        a = r.p
        r.ascf()
        msg = (a, r.p)
        r.u32()           # group
        col = r.p
        r.p += 4
        a = r.p
        r.ascf()
        snd = (a, r.p)
        r.ascf()          # voice
        look = r.p
        r.p += 20
        a = r.p
        r.ascf()
        out.setdefault(mid, {"msg": msg, "color": col, "sound": snd, "look": look, "text": (a, r.p)})
        r.ascf()          # type
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected systemmsg layout")
    return out


# Monster titles and item names of the client, for the items the player marks: the monsters that
# give one by spoil show it over their head (npcname-e.dat: the title under the name, and its
# colour), and the item's name gets a mark and the colour of the game's top items.
NPCNAME = GAME_DIR / "npcname-e.dat"
ITEMNAME = GAME_DIR / "itemname-e.dat"
MARK_EPIC = 3          # itemname-e.dat name colour of Soul of Zaken, Hellblade... (1 is the usual)
MARK_TAG = "[*]"       # the mark before a marked item's name, by default
MARK_COLOR = "#FFD84A"  # the colour of the spoil title over a monster, by default


def game_backup(path):
    return path.with_name(path.name + ".l2axis")


def npcname_layout(data):
    """npc id -> its name, and where its title (start, end) and title colour (B G R A) are in the
    decrypted npcname-e.dat."""
    r = _DatReader(data)
    out = {}
    for _ in range(r.u32()):
        nid = r.u32()
        name = r.ascf()
        a = r.p
        title = r.ascf()
        out.setdefault(nid, {"name": name, "title": title, "span": (a, r.p), "color": r.p})
        r.p += 4
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected npcname layout")
    return out


def itemname_layout(data):
    """item id -> its name and additional name, and where the name (start, end: u32 byte length and
    UTF-16) and the name colour (u32) are in the decrypted itemname-e.dat (High Five layout)."""
    r = _DatReader(data)

    def ustr():
        n = r.u32()
        if n > 4000 or n % 2:
            raise ValueError("unexpected itemname string")
        v = data[r.p:r.p + n].decode("utf-16-le")
        r.p += n
        return v

    out = {}
    for _ in range(r.u32()):
        iid = r.u32()
        a = r.p
        name = ustr()
        span = (a, r.p)
        add = ustr()
        r.ascf()            # description
        r.p += 4            # popup
        r.u32()
        for _ in range(r.u32()):
            ustr()          # set items
        r.ascf()
        r.u32()
        for _ in range(r.u32()):
            ustr()          # set extra items
        r.ascf()
        r.p += 9
        r.u32()
        r.ascf()            # set enchant effect
        out.setdefault(iid, {"name": name, "add": add, "span": span, "grade": r.p})
        r.p += 4
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected itemname layout")
    return out


def dat_unicode(s):
    """A UNICODE string of the .dat files: its byte length (u32), then UTF-16."""
    raw = s.encode("utf-16-le")
    return struct.pack("<I", len(raw)) + raw


def splice(data, edits):
    """`data` with each (start, end, bytes) put in, from the end of the file so the earlier offsets
    stay right."""
    out = bytearray(data)
    for start, end, raw in sorted(edits, key=lambda e: e[0], reverse=True):
        out[start:end] = raw
    return bytes(out)


def write_game_dat(path, data):
    """Encrypt `data` into the game's file `path`: written beside it, read back, then put in place.
    None, or "locked" / "verify" / "other"."""
    try:
        blob = l2_encrypt413(data)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(blob)
        if l2_decrypt413(tmp) != data:  # never put a file the game could not read
            tmp.unlink()
            return "verify"
        os.replace(tmp, path)
        return None
    except PermissionError:
        return "locked"
    except (OSError, ValueError, zlib_error()) as exc:
        log_error("game files", repr(exc))
        return "other"


def file_sha(path):
    import hashlib
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except OSError:
        return None


def mark_title(names_chances):
    """The title over a monster for the marked items it gives by spoil: [(name, chance %)]."""
    if len(names_chances) == 1:
        name, ch = names_chances[0]
        return f"Spoil: {name} {ch:.3g}%" if ch else f"Spoil: {name}"
    names = [n for n, _ in names_chances]
    full = "Spoil: " + ", ".join(names)
    return full if len(full) <= 34 else f"Spoil: {names[0]} +{len(names) - 1}"


# Drop and spoil on monsters: two passive skills of the panel's own (in the 59000s, unused by the
# game) added to each monster's passives in npcgrp.dat, so the target window shows a Spoil and a
# Drop icon whose tooltip lists what the server's Alt+B Database says the monster gives. Only rows
# the player has opened there, so every line is the server's own; the text says how many of the
# monster's items are still unknown. One skill level per different list (monsters that share a
# list share a level).
NPCGRP = GAME_DIR / "npcgrp.dat"
SKILLGRP = GAME_DIR / "skillgrp.dat"
SKILLNAME = GAME_DIR / "skillname-e.dat"
INFO_SKILLS = {"spoil": (59011, "icon.skill0254"), "drop": (59012, "icon.etc_pouch_brown_i00")}
INFO_TEMPLATE = (4416, 1)   # a monster race passive: the skillgrp layout the new skills copy
INFO_TEXT = {
    "pt": {"spoil": "Spoil", "drop": "Drop", "each": "{c}% cada, x{a}: {items}.", "complete": "Lista completa.",
           "partial": "{n} de {t} itens conhecidos; os outros aparecem quando você abrir no Alt+B.",
           "nototal": "{n} itens conhecidos (abra o card do monstro no Alt+B para saber o total).",
           "nototal1": "1 item conhecido (abra o card do monstro no Alt+B para saber o total).",
           "source": "(Alt+B do servidor, {d})"},
    "en": {"spoil": "Spoil", "drop": "Drop", "each": "{c}% each, x{a}: {items}.", "complete": "Complete list.",
           "partial": "{n} of {t} items known; the others show once you open them in Alt+B.",
           "nototal": "{n} items known (open the monster's card in Alt+B for the total).",
           "nototal1": "1 item known (open the monster's card in Alt+B for the total).",
           "source": "(server's Alt+B, {d})"},
    "de": {"spoil": "Spoil", "drop": "Drop", "each": "je {c}%, x{a}: {items}.", "complete": "Vollständige Liste.",
           "partial": "{n} von {t} Gegenständen bekannt; die anderen erscheinen, wenn du sie in Alt+B öffnest.",
           "nototal": "{n} Gegenstände bekannt (öffne die Karte des Monsters in Alt+B für die Gesamtzahl).",
           "nototal1": "1 Gegenstand bekannt (öffne die Karte des Monsters in Alt+B für die Gesamtzahl).",
           "source": "(Alt+B des Servers, {d})"},
    "es": {"spoil": "Spoil", "drop": "Drop", "each": "{c}% cada uno, x{a}: {items}.", "complete": "Lista completa.",
           "partial": "{n} de {t} ítems conocidos; los demás aparecen cuando los abras en Alt+B.",
           "nototal": "{n} ítems conocidos (abre la ficha del monstruo en Alt+B para ver el total).",
           "nototal1": "1 ítem conocido (abre la ficha del monstruo en Alt+B para ver el total).",
           "source": "(Alt+B del servidor, {d})"},
}


def compact_index(n):
    """An Unreal compact index (sign, 6 bits, then 7 bits per byte)."""
    v = abs(n)
    out = bytearray([(0x80 if n < 0 else 0) | (v & 0x3F) | (0x40 if v > 0x3F else 0)])
    v >>= 6
    while v:
        out.append((v & 0x7F) | (0x80 if v > 0x7F else 0))
        v >>= 7
    return bytes(out)


def npcgrp_props(data):
    """npcgrp.dat (High Five): npc id -> (start, end, [uints]) of its passive skill list (id, level pairs)."""
    r = _DatReaderU(data)
    out = {}
    for _ in range(r.u32()):
        nid = r.u32()
        r.uni(), r.uni()
        for _ in range(r.u32()):
            r.uni()
        for _ in range(r.u32()):
            r.uni()
        a = r.p
        props = [r.u32() for _ in range(r.cntr())]
        out.setdefault(nid, (a, r.p, props))
        r.f32()
        for _ in range(4):
            for _ in range(r.u32()):
                r.uni()
        for _ in range(r.u32()):
            r.uni()
            r.f32()
        for _ in range(2):
            for _ in range(r.cntr()):
                r.u32()
        r.uni()
        r.u32(), r.f32(), r.f32(), r.f32(), r.u32(), r.u32()
        for _ in range(r.u32()):
            r.ascf()
        r.u32()
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected npcgrp layout")
    return out


_GRP_FIELDS = ("sid", "lvl", "icon_type", "op", "mp", "rng", "style", "hit", "magic", "anim", "vis", "icon", "panel",
               "debuff", "ench", "ench_lvl", "ench_icon", "hp", "rs", "rt", "gauge", "tag")


def skillgrp_records(data):
    """skillgrp.dat (High Five): {(id, level): fields}, and where the records end."""
    r = _DatReaderU(data)
    out = {}
    for _ in range(r.u32()):
        f = dict(zip(_GRP_FIELDS, (r.u32(), r.u32(), r.u32(), r.u32(), r.u32(), r.u32(), r.u32(), r.f32(), r.u32(),
                                   r.uni(), r.uni(), r.uni(), r.uni(), r.u32(), r.u32(), r.u32(), r.ascf(),
                                   r.u32(), r.u32(), r.u32(), r.u32(), r.ascf())))
        out.setdefault((f["sid"], f["lvl"]), f)
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected skillgrp layout")
    return out, r.p


def skillgrp_bytes(f):
    u = lambda *v: struct.pack(f"<{len(v)}I", *v)
    return (u(f["sid"], f["lvl"], f["icon_type"], f["op"], f["mp"], f["rng"], f["style"]) + struct.pack("<f", f["hit"])
            + u(f["magic"]) + dat_unicode(f["anim"]) + dat_unicode(f["vis"]) + dat_unicode(f["icon"]) + dat_unicode(f["panel"])
            + u(f["debuff"], f["ench"], f["ench_lvl"]) + dat_string(f["ench_icon"]) + u(f["hp"], f["rs"], f["rt"], f["gauge"])
            + dat_string(f["tag"]))


def skillname_records(data):
    """skillname-e.dat: {(id, level): (name, description)}, and where the records end."""
    r = _DatReaderU(data)
    out = {}
    for _ in range(r.u32()):
        sid, lvl = r.u32(), r.u32()
        name, desc = r.ascf(), r.ascf()
        r.ascf(), r.ascf()
        out.setdefault((sid, lvl), (name, desc))
    if data[r.p:r.p + 12] != b"\x0cSafePackage":
        raise ValueError("unexpected skillname layout")
    return out, r.p


def info_description(rows, total, seen, lang):
    """The tooltip of a Spoil / Drop icon: [(item name, chance %, min, max)] as the server lists them."""
    t = INFO_TEXT.get(lang, INFO_TEXT["en"])
    amt = lambda a, b: f"{min(a, b):g}" if a == b else f"{min(a, b):g}-{max(a, b):g}"
    pct = lambda c: f"{c:.4f}".rstrip("0").rstrip(".")  # as the Database shows it (8.6284)
    rows = sorted(rows, key=lambda r: (-r[1], r[0]))
    if len({round(r[1], 4) for r in rows}) == 1 and len({(r[2], r[3]) for r in rows}) == 1:
        text = t["each"].format(c=pct(rows[0][1]), a=amt(rows[0][2], rows[0][3]), items=", ".join(r[0] for r in rows))
    else:
        text = "; ".join(f"{n} {pct(c)}% x{amt(a, b)}" for n, c, a, b in rows) + "."
    if total is None:
        status = t["nototal1"] if len(rows) == 1 else t["nototal"].format(n=len(rows))
    elif len(rows) >= total:
        status = t["complete"]
    else:
        status = t["partial"].format(n=len(rows), t=total)
    day = time.strftime("%d/%m/%Y", time.localtime(seen)) if seen else "?"
    return f"{text} {status} {t['source'].format(d=day)}"


def dat_string_at(data, span):
    r = _DatReader(data)
    r.p = span[0]
    return r.ascf()


def dat_string(s):
    """A string as the .dat files keep it: its length with the closing NUL (compact index), then
    the text in Latin-1, or in UTF-16 (negative length) when Latin-1 cannot hold it."""
    if not s:
        return b"\0"
    try:
        raw, neg = (s + "\0").encode("latin1"), 0
    except UnicodeEncodeError:
        raw, neg = (s + "\0").encode("utf-16-le"), 0x80
    n = len(s) + 1
    out = bytearray([neg | (n & 0x3F) | (0x40 if n > 0x3F else 0)])
    n >>= 6
    while n:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
    return bytes(out) + raw


def fill_message(template, values):
    """A game message with its $c1 / $s2... filled, as the chat shows it."""
    return re.sub(r"\$([cs]\d)", lambda mt: values.get(mt.group(1).lower(), mt.group(0)), template, flags=re.I)


def _compact(d, p):
    b = d[p]
    p += 1
    neg, v = b & 0x80, b & 0x3F
    if b & 0x40:
        sh = 6
        while True:
            b = d[p]
            p += 1
            v |= (b & 0x7F) << sh
            sh += 7
            if not b & 0x80:
                break
    return (-v if neg else v), p


_UAX_CACHE = {}


def game_sound_wav(name):
    """WAV bytes of a sound of the game ("ItemSound3.sys_break"), read from its Sounds\\*.uax
    package (Lineage2Ver111: the Unreal package XOR 0xAC), or None."""
    pkg, _, snd = name.partition(".")
    if pkg not in _UAX_CACHE:
        found = {}
        try:
            raw = (SOUNDS_DIR / f"{pkg}.uax").read_bytes()
            if raw[:28].decode("utf-16-le", "replace") == "Lineage2Ver111":
                d = bytes(x ^ 0xAC for x in raw[28:])
                tag, _ver, _lic, _fl, ncount, noff, ecount, eoff = struct.unpack_from("<IHHIIIII", d, 0)
                if tag == 0x9E2A83C1:
                    names, p = [], noff
                    for _ in range(ncount):
                        n, p = _compact(d, p)
                        names.append(d[p:p + n - 1].decode("latin1"))
                        p += n + 4
                    p = eoff
                    for _ in range(ecount):
                        _c, p = _compact(d, p)
                        _s, p = _compact(d, p)
                        p += 4
                        nm, p = _compact(d, p)
                        p += 4
                        size, p = _compact(d, p)
                        off = 0
                        if size > 0:
                            off, p = _compact(d, p)
                        blob = d[off:off + size]
                        i = blob.find(b"RIFF")
                        if i >= 0 and blob[i + 8:i + 12] == b"WAVE":
                            found[names[nm]] = blob[i:i + 8 + struct.unpack_from("<I", blob, i + 4)[0]]
        except (OSError, struct.error, IndexError, ValueError):
            found = {}
        _UAX_CACHE[pkg] = found
    return _UAX_CACHE[pkg].get(snd)


class _DatReader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from("<f", self.d, self.p)[0]
        self.p += 4
        return v

    def ascf(self):
        b = self.d[self.p]
        self.p += 1
        neg, v = b & 0x80, b & 0x3F
        if b & 0x40:
            sh = 6
            while True:
                b = self.d[self.p]
                self.p += 1
                v |= (b & 0x7F) << sh
                sh += 7
                if not b & 0x80:
                    break
        if not neg:
            s = self.d[self.p:self.p + v].rstrip(b"\0").decode("latin1")
            self.p += v
        else:
            s = self.d[self.p:self.p + 2 * v].decode("utf-16le", "replace").rstrip("\0")
            self.p += 2 * v
        return s


class _DatReaderU(_DatReader):
    def uni(self):
        n = self.u32()
        v = self.d[self.p:self.p + n].decode("utf-16-le")
        self.p += n
        return v

    def cntr(self):
        v, self.p = _compact(self.d, self.p)
        return v


def build_boss_db():
    """Level, coordinates and lore (raiddata-e.dat) + nearest hunting zone (HuntingZone-e.dat)."""
    raid_path, zone_path = GAME_DIR / "raiddata-e.dat", GAME_DIR / "HuntingZone-e.dat"
    if not (raid_path.exists() and zone_path.exists()):
        log_error("info", "game data files not found next to the panel: boss details disabled "
                          "(is the L2AxisControl folder inside the game folder?)")
        return {}
    stamp = f"{raid_path.stat().st_mtime}:{zone_path.stat().st_mtime}"
    try:
        cached = json.loads(BOSS_DB_FILE.read_text(encoding="utf-8"))
        if cached.get("stamp") == stamp:
            return cached["bosses"]
    except (OSError, ValueError, KeyError):
        pass

    r = _DatReader(l2_decrypt413(zone_path))
    zones = []
    for _ in range(r.u32()):
        zid, _typ, lvl, _unk = r.u32(), r.u32(), r.u32(), r.u32()
        x, y, z = r.f32(), r.f32(), r.f32()
        r.ascf()
        r.u32()
        name = r.ascf()
        if x or y:
            zones.append((x, y, name, lvl))

    r = _DatReader(l2_decrypt413(raid_path))
    bosses = {}
    for _ in range(r.u32()):
        _rid, npc, lvl, _zone = r.u32(), r.u32(), r.u32(), r.u32()
        x, y, z = r.f32(), r.f32(), r.f32()
        desc = r.ascf()
        if str(npc) in bosses:
            continue
        near = min(zones, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2) if zones and (x or y) else None
        bosses[str(npc)] = {"level": lvl, "x": round(x), "y": round(y), "z": round(z), "desc": desc.strip(),
                            "zone": near[2] if near else "", "zoneLevel": near[3] if near else 0}
    BOSS_DB_FILE.write_text(json.dumps({"stamp": stamp, "bosses": bosses}, ensure_ascii=False), encoding="utf-8")
    return bosses

# ---------------------------------------------------------------- recipe database (client files)
RECIPE_DB_FILE = APP_DIR / "recipes_db.json"
# top-tier families only (the player asked for Dynasty and above)
CRAFT_FAMILIES = {"Dynasty": "S80", "Icarus": "S80", "Moirai": "S80", "Vesper": "S84"}
_JEWELRY = ("Earring", "Necklace", "Ring")


def _parse_recipes(data):
    """Recipe-c.dat: name ascf, id, recipe item, Create Item level, product, count, MP,
    success rate, material count, flag, then (item id, count) per material."""
    r = _DatReader(data)
    recipes = []
    for _ in range(r.u32()):
        r.ascf()
        rid, recipe_item, level, product, count, mp, rate, nmat, _flag = (r.u32() for _ in range(9))
        mats = [(r.u32(), r.u32()) for _ in range(nmat)]
        recipes.append({"id": rid, "recipeItem": recipe_item, "level": level, "product": product,
                        "count": count, "mp": mp, "rate": rate, "mats": mats})
    return recipes


def _clean_name(s):
    return s.replace("\xa0", " ").strip()


def _layout_names(data):
    """{id: (name, additional name)} of the whole itemname-e.dat, read once from start to end; None when
    the file does not have the known layout (the names are then searched for one by one, which is slow:
    each search goes through the whole file)."""
    try:
        return {k: (_clean_name(v["name"]), _clean_name(v["add"])) for k, v in itemname_layout(data).items()}
    except (ValueError, IndexError, struct.error, UnicodeDecodeError):
        return None


def _item_names(data, wanted):
    """{id: name} of the wanted items."""
    known = _layout_names(data)
    if known is not None:
        return {i: known[i][0] for i in wanted if i in known and known[i][0]}
    return _item_names_scan(data, wanted)


def _item_names_scan(data, wanted):
    """itemname-e.dat: id u32 + name/additional name (u32 byte length + UTF-16) + description ascf.
    The record tail has variable lists, so each wanted id is located directly and validated."""
    def ustr(p):
        ln = struct.unpack_from("<I", data, p)[0]
        if ln > 2000 or ln % 2:
            return None, p
        try:
            return data[p + 4:p + 4 + ln].decode("utf-16le"), p + 4 + ln
        except UnicodeDecodeError:
            return None, p

    def record_at(p, strict):
        name, q = ustr(p + 4)
        if not name or any(ord(c) < 32 for c in name):
            return None
        add, q = ustr(q)
        if add is None or any(ord(c) < 32 for c in add):
            return None
        if strict:
            r = _DatReader(data)
            r.p = q
            r.ascf()
            if r.p + 4 > len(data):
                return None
            popup = struct.unpack_from("<i", data, r.p)[0]
            if popup != -1 and not 0 <= popup < 1000:
                return None
        return name.replace("\xa0", " ").strip()

    names = {}
    for item_id in wanted:
        pattern = struct.pack("<I", item_id)
        for strict in (True, False):  # strict first; a few records only pass the relaxed check
            k = data.find(pattern)
            while k >= 0 and item_id not in names:
                found = record_at(k, strict)
                if found:
                    names[item_id] = found
                k = data.find(pattern, k + 1)
            if item_id in names:
                break
    return names


def build_recipe_db():
    """All recipes with item names; cached until the client files change."""
    recipe_path, names_path = GAME_DIR / "Recipe-c.dat", GAME_DIR / "itemname-e.dat"
    if not (recipe_path.exists() and names_path.exists()):
        log_error("info", "recipe/item data files not found next to the panel: Craft tab disabled")
        return None
    stamp = f"{recipe_path.stat().st_mtime}:{names_path.stat().st_mtime}"
    try:
        cached = json.loads(RECIPE_DB_FILE.read_text(encoding="utf-8"))
        if cached.get("stamp") == stamp:
            return cached
    except (OSError, ValueError):
        pass
    recipes = _parse_recipes(l2_decrypt413(recipe_path))
    wanted = {r["product"] for r in recipes} | {r["recipeItem"] for r in recipes} | \
             {m for r in recipes for m, _ in r["mats"]}
    names = _item_names(l2_decrypt413(names_path), wanted)
    db = {"stamp": stamp, "recipes": recipes, "names": {str(k): v for k, v in names.items()}}
    RECIPE_DB_FILE.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return db


# ---------------------------------------------------------------- item stats (weapongrp / armorgrp)
STATS_DB_FILE = APP_DIR / "stats_db.json"
_EQUIP_SOUND = "ItemSound.itemequip".encode("utf-16le")
# armor/jewelry slot, recognised from the item name (order matters: "Leather Breastplate" before "Breastplate")
_SLOTS = [("Earring", "earring"), ("Necklace", "necklace"), ("Ring", "ring"), ("Shield", "shield"),
          ("Sigil", "sigil"), ("Circlet", "helmet"), ("Helmet", "helmet"), ("Gloves", "gloves"),
          ("Gauntlet", "gloves"), ("Glove", "gloves"), ("Boots", "boots"), ("Shoes", "boots"),
          ("Gaiter", "legs"), ("Legging", "legs"), ("Stockings", "legs"), ("Tunic", "chest"),
          ("Breastplate", "chest"), ("Breast Plate", "chest"), ("Armor", "chest"), ("Robe", "chest")]


def _grp_records(data, tag):
    """Records start with tag u32 + id u32, then 20 bytes and the model path (ustr).
    Yields (start, end, item id); the first header for an id is the real one."""
    pattern = re.compile(re.escape(struct.pack("<I", tag)) + rb"(.{4}).{20}(.{4})((?:[ -~]\x00){4,24})", re.S)
    heads = []
    for m in pattern.finditer(data):
        item_id = struct.unpack_from("<I", m.group(1))[0]
        ln = struct.unpack_from("<I", m.group(2))[0]
        if not (0 < item_id < 1_000_000 and 8 <= ln <= 400 and ln % 2 == 0):
            continue
        if m.group(3).decode("utf-16le").startswith(("LineageEffect", "ItemSound")):
            continue  # effect/sound paths inside a record, not a record start
        heads.append((m.start(), item_id))
    seen = set()
    for (start, item_id), (nxt, _) in zip(heads, heads[1:] + [(len(data), 0)]):
        if item_id not in seen:
            seen.add(item_id)
            yield start, nxt, item_id


def _scan_grp(data, tag, nints):
    """Stats follow the equip sound string inside each record."""
    records = {}
    for start, nxt, item_id in _grp_records(data, tag):
        a = data.find(_EQUIP_SOUND, start, nxt)
        if a < 0:
            continue
        ln = struct.unpack_from("<I", data, a - 4)[0]
        if a + ln + 4 * nints <= len(data):
            records[item_id] = struct.unpack_from(f"<{nints}i", data, a + ln)
    return records


def _item_names_full(data, wanted):
    """Like _item_names, but returns (name, additional name) to tell SA/PvP variants apart."""
    known = _layout_names(data)
    if known is not None:
        return {i: known[i] for i in wanted if i in known and known[i][0]}
    names = {}
    for item_id in wanted:
        pattern = struct.pack("<I", item_id)
        k = data.find(pattern)
        while k >= 0:
            ln = struct.unpack_from("<I", data, k + 4)[0]
            if ln and ln <= 300 and ln % 2 == 0:
                try:
                    name = data[k + 8:k + 8 + ln].decode("utf-16le")
                    al = struct.unpack_from("<I", data, k + 8 + ln)[0]
                    if al <= 300 and al % 2 == 0 and not any(ord(c) < 32 for c in name):
                        add = data[k + 12 + ln:k + 12 + ln + al].decode("utf-16le")
                        names[item_id] = (name.replace("\xa0", " ").strip(), add.replace("\xa0", " ").strip())
                        break
                except (UnicodeDecodeError, struct.error):
                    pass
            k = data.find(pattern, k + 1)
    return names


def build_stats_db():
    """Base stats of S-grade-and-above weapons and armor, with names; cached until files change."""
    paths = [GAME_DIR / f for f in ("weapongrp.dat", "armorgrp.dat", "itemname-e.dat")]
    if not all(p.exists() for p in paths):
        log_error("info", "weapon/armor data files not found: item comparison disabled")
        return None
    stamp = ":".join(str(p.stat().st_mtime) for p in paths)
    try:
        cached = json.loads(STATS_DB_FILE.read_text(encoding="utf-8"))
        if cached.get("stamp") == stamp:
            return cached
    except (OSError, ValueError):
        pass
    weapons = _scan_grp(l2_decrypt413(paths[0]), 0, 16)
    armors = _scan_grp(l2_decrypt413(paths[1]), 1, 9)
    items = {}
    for item_id, v in weapons.items():
        if v[5] >= 5:   # S grade and above
            items[item_id] = {"kind": "weapon", "grade": v[5], "wtype": v[4], "patk": v[2], "matk": v[3],
                              "crit": v[6], "speed": v[11]}
    for item_id, v in armors.items():
        if v[3] >= 3 and (v[5] or v[6]):   # B grade and above (boss jewelry starts at B)
            items[item_id] = {"kind": "armor", "grade": v[3], "atype": v[2], "pdef": v[5], "mdef": v[6], "mp": v[7]}
    names = _item_names_full(l2_decrypt413(paths[2]), items)
    for item_id in list(items):
        if item_id not in names:
            del items[item_id]
            continue
        items[item_id]["name"], items[item_id]["add"] = names[item_id]
    db = {"stamp": stamp, "items": {str(k): v for k, v in items.items()}}
    STATS_DB_FILE.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return db


# real body part of each armor piece (from data/items_db.json); filled when the panel starts
_BODYPARTS = {}
_BODYPART_SLOT = {"chest": "chest", "onepiece": "fullbody", "alldress": "fullbody", "legs": "legs",
                  "head": "helmet", "gloves": "gloves", "feet": "boots", "neck": "necklace",
                  "rear;lear": "earring", "rfinger;lfinger": "ring"}


def item_slot(name, item_id=None):
    """Equipment slot: the item's real body part when known, otherwise guessed from the name."""
    part = _BODYPARTS.get(str(item_id)) if item_id is not None else None
    if part == "lhand":
        return "sigil" if "Sigil" in name else "shield"
    if part in _BODYPART_SLOT:
        return _BODYPART_SLOT[part]
    slot = next((slot for word, slot in _SLOTS if word in name), None)
    # unknown item: one-piece armors/robes usually say "Armor"/"Robe" without "Breastplate"
    if slot == "chest" and ("Armor" in name or "Robe" in name) and "Breastplate" not in name:
        return "fullbody"
    return slot


def top_tier_item(it):
    """Dynasty and above: the client files Dynasty as plain S grade like older sets, so the name decides;
    boss jewelry and hero (Infinity) weapons are end game too."""
    if it["grade"] >= 6 or "Dynasty" in it["name"]:
        return True
    if it["kind"] == "weapon":
        return it["name"].startswith("Infinity ")
    return bool(_BOSS_JEWELS.search(it["name"]))


# pet gear and duplicate "Shadow/Common Item" copies are not useful in a comparison
_COMPARE_SKIP = re.compile(r"^(Shadow Item|Common Item)|\{PvP\}|Fenrir|Wolf|Hatchling|Strider|Wyvern|for NPC|^Transparent|Not In Use")


# ---------------------------------------------------------------- item icons (the user's own client)
# Icons are NCSoft art: they are read from the player's SysTextures folder and cached in icons/
# (gitignored), never shipped with the panel.
TEXTURE_DIR = APP_DIR.parent / "SysTextures"
ICON_DIR = APP_DIR / "icons"
_ICON_REF = re.compile(rb"((?:[A-Za-z0-9_]\x00){3,40})\.\x00((?:[A-Za-z0-9_]\x00){3,80})")


def _read_ver121(path):
    """Lineage2Ver121 files: 28-byte header, then XOR with a key made from the file name."""
    data = path.read_bytes()
    if data[:28].decode("utf-16le", "replace") != "Lineage2Ver121":
        return data
    key = sum(map(ord, path.name.lower())) & 0xFF
    return data[28:].translate(bytes(b ^ key for b in range(256)))


class _UPackage:
    """Just enough of an Unreal Engine 2 package (v123) to pull textures out."""

    def __init__(self, data):
        self.d = data
        _tag, _ver, _lic, _flags, nc, no, ec, eo, _ic, _io = struct.unpack_from("<IHHIIIIIII", data, 0)
        p, self.names = no, []
        for _ in range(nc):
            ln, p = self._ci(p)
            if ln < 0:  # UTF-16 name (some icons have Korean names)
                self.names.append(data[p:p - 2 * ln - 2].decode("utf-16le", "replace"))
                p += -2 * ln + 4
            else:
                self.names.append(data[p:p + ln - 1].decode("latin1"))
                p += ln + 4
        p, self.exports = eo, {}
        for _ in range(ec):
            _cls, p = self._ci(p)
            _sup, p = self._ci(p)
            p += 4
            name, p = self._ci(p)
            p += 4
            size, p = self._ci(p)
            off = 0
            if size > 0:
                off, p = self._ci(p)
            self.exports.setdefault(self.names[name].lower(), (off, size))

    def _ci(self, p):
        """Unreal compact index."""
        b = self.d[p]
        p += 1
        v = b & 0x3F
        if b & 0x40:
            shift = 6
            while True:
                c = self.d[p]
                p += 1
                v |= (c & 0x7F) << shift
                shift += 7
                if not c & 0x80:
                    break
        return (-v if b & 0x80 else v), p

    def _props(self, p):
        """Tagged properties until 'None' -> (int/byte values, position after)."""
        props = {}
        while True:
            idx, p = self._ci(p)
            name = self.names[idx]
            if name == "None":
                return props, p
            info = self.d[p]
            p += 1
            ptype, size_code, is_array = info & 0x0F, (info >> 4) & 0x07, info & 0x80
            if ptype == 10:  # struct name
                _, p = self._ci(p)
            size = {0: 1, 1: 2, 2: 4, 3: 12, 4: 16}.get(size_code)
            if size_code == 5:
                size, p = self.d[p], p + 1
            elif size_code == 6:
                size, p = struct.unpack_from("<H", self.d, p)[0], p + 2
            elif size_code == 7:
                size, p = struct.unpack_from("<I", self.d, p)[0], p + 4
            if is_array and ptype != 3:
                b = self.d[p]
                p += 1
                if b & 0x80:
                    p += 1 if not b & 0x40 else 3
            if ptype == 3:  # bool lives in the array bit
                continue
            raw = self.d[p:p + size]
            p += size
            if ptype == 1:
                props[name] = raw[0]
            elif ptype == 2:
                props[name] = struct.unpack_from("<i", raw)[0]

    def texture(self, name):
        """(format, width, height, first mip bytes) or None.
        L2 keeps extra data between the properties and the mips, so the mip array is found by its
        self-checking layout: count, absolute end offset (int32), size == size the format needs."""
        found = self.exports.get(name.lower())
        if not found or found[1] <= 0:
            return None
        off, size = found
        props, p = self._props(off)
        w, h, fmt = props.get("USize", 0), props.get("VSize", 0), props.get("Format", 0)
        if not (w and h) or fmt not in (3, 5, 7, 8):  # DXT1, RGBA8, DXT3, DXT5
            return None
        expected = w * h * 4 if fmt == 5 else (max(4, w) * max(4, h)) // (2 if fmt == 3 else 1)
        for q in range(p, off + size - 8):
            count, q2 = self._ci(q)
            if not 1 <= count <= 16:
                continue
            nxt = struct.unpack_from("<i", self.d, q2)[0]
            length, q3 = self._ci(q2 + 4)
            if length == expected and nxt == q3 + length:
                return fmt, w, h, self.d[q3:q3 + length]
        return None


def _rgb565(c):
    return ((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31


def _decode_texture(fmt, w, h, data):
    """DXT1 / DXT3 / DXT5 / BGRA8 -> RGBA bytes."""
    if fmt == 5:
        px = bytearray(data)
        px[0::4], px[2::4] = data[2::4], data[0::4]
        return bytes(px)
    out = bytearray(w * h * 4)
    block = 8 if fmt == 3 else 16
    pos = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            alpha = None
            if fmt == 7:  # explicit 4-bit alpha
                bits = int.from_bytes(data[pos:pos + 8], "little")
                alpha = [((bits >> (4 * i)) & 15) * 17 for i in range(16)]
            elif fmt == 8:  # interpolated alpha
                a0, a1 = data[pos], data[pos + 1]
                if a0 > a1:
                    table = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
                else:
                    table = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
                bits = int.from_bytes(data[pos + 2:pos + 8], "little")
                alpha = [table[(bits >> (3 * i)) & 7] for i in range(16)]
            cpos = pos + (8 if fmt in (7, 8) else 0)
            c0, c1, bits = struct.unpack_from("<HHI", data, cpos)
            p0, p1 = _rgb565(c0), _rgb565(c1)
            if c0 > c1 or fmt != 3:
                colors = [p0 + (255,), p1 + (255,),
                          tuple((2 * a + b) // 3 for a, b in zip(p0, p1)) + (255,),
                          tuple((a + 2 * b) // 3 for a, b in zip(p0, p1)) + (255,)]
            else:
                colors = [p0 + (255,), p1 + (255,),
                          tuple((a + b) // 2 for a, b in zip(p0, p1)) + (255,), (0, 0, 0, 0)]
            for i in range(16):
                x, y = bx + (i & 3), by + (i >> 2)
                if x < w and y < h:
                    r, g, b, a = colors[(bits >> (2 * i)) & 3]
                    o = (y * w + x) * 4
                    out[o:o + 4] = bytes((r, g, b, alpha[i] if alpha else a))
            pos += block
    return bytes(out)


def _png(w, h, rgba):
    import zlib

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


class IconStore:
    """item id -> PNG, extracted on first use from the client's icon packages and cached on disk."""

    def __init__(self):
        self._lock = threading.Lock()
        self._map = None
        self._packages = {}

    def _icon_map(self):
        if self._map is not None:
            return self._map
        paths = [GAME_DIR / f for f in ("weapongrp.dat", "armorgrp.dat", "etcitemgrp.dat")]
        self._map = {}
        if not all(p.exists() for p in paths):
            return self._map
        stamp = ":".join(str(p.stat().st_mtime) for p in paths)
        cache = ICON_DIR / "map.json"
        try:
            cached = json.loads(cache.read_text(encoding="utf-8"))
            if cached.get("stamp") == stamp:
                self._map = {int(k): v for k, v in cached["icons"].items()}
                return self._map
        except (OSError, ValueError):
            pass
        for path, tag in zip(paths, (0, 1, 2)):
            data = l2_decrypt413(path)
            for start, nxt, item_id in _grp_records(data, tag):
                for m in _ICON_REF.finditer(data, start, nxt):
                    package = m.group(1).decode("utf-16le")
                    if "icon" in package.lower():
                        self._map.setdefault(item_id, f"{package}.{m.group(2).decode('utf-16le')}")
                        break
        ICON_DIR.mkdir(exist_ok=True)
        cache.write_text(json.dumps({"stamp": stamp, "icons": self._map}), encoding="utf-8")
        return self._map

    def _package(self, name):
        if name not in self._packages:
            path = TEXTURE_DIR / f"{name}.utx"
            try:
                self._packages[name] = _UPackage(_read_ver121(path)) if path.exists() else None
            except Exception:
                log_error("icons", f"{name}.utx: {traceback.format_exc()}")
                self._packages[name] = None
        return self._packages[name]

    def png(self, item_id):
        cached = ICON_DIR / f"{item_id}.png"
        if cached.exists():
            return cached.read_bytes()
        with self._lock:
            ref = self._icon_map().get(item_id)
            if not ref:
                return None
            package_name, texture_name = ref.split(".", 1)
            package = self._package(package_name)
            tex = None
            if package:  # a few grp records carry a stray character after the icon name
                tex = package.texture(texture_name) or package.texture(texture_name[:-1])
            if not tex:
                return None
            fmt, w, h, data = tex
            png = _png(w, h, _decode_texture(fmt, w, h, data))
            ICON_DIR.mkdir(exist_ok=True)
            cached.write_bytes(png)
            return png


# ---------------------------------------------------------------- High Five monsters, drops, exchanges (shipped)
# Generated once by tools/build_h5_db.py from the L2J High Five datapack (GPL-3.0, see data/NOTICE.md).
H5_DB_FILE = APP_DIR / "data" / "h5_db.json"
BOSS_TYPES = ("L2RaidBoss", "L2GrandBoss")


class DropBook:
    """Every monster and boss of High Five with all it drops and gives by spoil, and the NPC exchanges."""

    def __init__(self):
        try:
            self.db = json.loads(H5_DB_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log_error("info", "data/h5_db.json not found: drop sources disabled")
            self.db = None
        self.npcs = (self.db or {}).get("npcs", {})
        items = (self.db or {}).get("items", {})
        self.names = {k: v[0] for k, v in items.items()}
        self.kinds = {k: v[1] for k, v in items.items()}
        self.by_item = {}   # item id -> {"drop": [(npc id, chance, min, max)], "spoil": [...]}, best chance first
        self.by_name = {}   # monster name in lower case -> its ids (one per level)
        for nid, n in self.npcs.items():
            if "of" in n:
                continue
            self.by_name.setdefault(n["name"].lower(), []).append(nid)
            for kind in ("drop", "spoil"):
                for iid, chance, lo, hi in n.get(kind, ()):
                    self.by_item.setdefault(iid, {"drop": [], "spoil": []})[kind].append((nid, chance, lo, hi))
        for kinds in self.by_item.values():
            for rows in kinds.values():
                rows.sort(key=lambda r: -r[1])

    def npc(self, npc_id):
        """The monster with this id (an id that is a copy of another gives that one)."""
        n = self.npcs.get(str(npc_id))
        if n and "of" in n:
            n = self.npcs.get(str(n["of"]))
        return n

    def twin(self, npc_id, name=None, level=None):
        """What High Five knows about a monster the server shows: (entry, sure). The entry is the
        one with that id when it is the same monster, else one with the same name; `sure` is False
        when only the name matches and High Five has it at another level or in several places, so
        its place cannot be trusted. (None, False): High Five has no such monster."""
        n = self.npcs.get(str(npc_id))
        if n and (not name or same_mob(name, n["name"]) or (level == n["level"] and like_mob(name, n["name"]))):
            return self.npc(npc_id), True
        ids = self.by_name.get((name or "").strip().lower())
        if not ids:
            return None, False
        same = [i for i in ids if self.npcs[i]["level"] == level]
        if len(same) == 1:
            return self.npcs[same[0]], True
        return self.npcs[(same or ids)[0]], len({self.npcs[i].get("area") for i in same or ids}) == 1

    def sources(self, item_id, names):
        """Every monster that drops or gives the item by spoil, and the NPC exchanges that give or
        upgrade it."""
        if not self.db:
            return None
        key = str(int(item_id))

        def name(i):
            return names.get(str(i)) or self.names.get(str(i)) or str(i)

        def mobs(kind):
            out = []
            for npc_id, chance, lo, hi in self.by_item.get(int(key), {}).get(kind, ()):
                npc = self.npcs[npc_id]
                out.append({"id": npc_id, "npc": npc["name"], "level": npc["level"], "area": npc.get("area"),
                            "boss": npc["type"] in BOSS_TYPES, "aggro": bool(npc.get("aggro")),
                            "placed": "spots" in npc, "chance": chance, "min": lo, "max": hi})
            return out

        def deals(kind):
            return [{"npc": d["npc"], "productId": d["product"], "product": name(d["product"]),
                     "cost": [{"id": i, "name": name(i), "count": c} for i, c in d["cost"]]}
                    for d in self.db["shops"].get(key, {}).get(kind, [])]
        return {"name": name(key), "drop": mobs("drop"), "spoil": mobs("spoil"), "buy": deals("buy"),
                "into": deals("into")}

    def mob_base(self):
        """Every monster with a drop or a spoil list and the items in those lists, for the Drops tab.
        A monster only a script spawns (instances, quests, events) has no area and no spots."""
        mobs, items = {}, {}
        for nid, n in self.npcs.items():
            if "of" in n or not (n.get("spoil") or n.get("drop")):
                continue
            mobs[nid] = {"name": n["name"], "level": n["level"], "area": n.get("area"),
                         "spots": [list(sp) for sp in n.get("spots", ())],
                         "spoil": [list(e) for e in n.get("spoil", ())], "drop": [list(e) for e in n.get("drop", ())]}
            if n.get("aggro"):
                mobs[nid]["aggro"] = True
            if n["type"] in BOSS_TYPES:
                mobs[nid]["boss"] = True
            for kind in ("spoil", "drop"):
                for iid, *_ in n.get(kind, ()):
                    if str(iid) not in items:
                        items[str(iid)] = {"name": self.names.get(str(iid)) or f"#{iid}", "kind": self.kinds.get(str(iid), "")}
        return {"mobs": mobs, "items": items}


# ---------------------------------------------------------------- passive bonuses + masterwork (shipped)
# Generated once by tools/build_items_db.py from the L2J High Five datapack (GPL-3.0, see data/NOTICE.md).
ITEMS_DB_FILE = APP_DIR / "data" / "items_db.json"
# assumptions for the damage estimate: soulshots on, DEX bonus of a typical fighter, no buffs
_SS = 2.0
_DEX_BONUS = 1.2
_MAX_CRIT = 500


def _load_items_db():
    try:
        db = json.loads(ITEMS_DB_FILE.read_text(encoding="utf-8"))
        _BODYPARTS.update(db.get("bodyparts", {}))
        return db
    except (OSError, ValueError):
        log_error("info", "data/items_db.json not found: masterwork bonuses disabled")
        return {"bonus": {}, "masterwork": {}, "names": {}}


def weapon_final(it, effects):
    """Final weapon numbers with the item's passive skill, and an expected damage per second index.
    Normal hit ~ P.Atk x soulshot; a critical hit is 2 x crit damage x that, plus the flat critical
    damage bonus (the way the High Five damage formula adds critDmgAdd)."""
    patk, speed, crit = float(it["patk"]), float(it["speed"]), it["crit"] * 10 * _DEX_BONUS
    crit_mul, crit_add = 1.0, 0.0
    for op, stat, val in effects:
        if stat == "pAtk":
            patk = patk * val if op == "mul" else patk + val
        elif stat == "pAtkSpd":
            speed = speed * val if op == "mul" else speed + val
        elif stat == "critRate":
            crit = crit * val if op == "mul" else crit + val
        elif stat == "critDmg":
            crit_mul *= val if op == "mul" else 1 + val / 100
        elif stat == "critDmgAdd":
            crit_add += val
    chance = min(crit, _MAX_CRIT) / 1000
    hit = patk * _SS
    per_hit = (1 - chance) * hit + chance * (2 * crit_mul * hit + crit_add)
    return {"patk": round(patk), "speed": round(speed), "critStatus": round(min(crit, _MAX_CRIT)),
            "critAdd": round(crit_add), "dps": per_hit * speed}


def magic_final(it, effects):
    """A magic weapon's numbers with the item's passive skill: its M.Atk (Empower adds to it) and
    what the skill does to the casting speed (Acumen: x1.15). Mages' weapons are measured by M.Atk."""
    matk, cast = float(it["matk"]), 1.0
    for op, stat, val in effects:
        if stat == "mAtk":
            matk = matk * val if op == "mul" else matk + val
        elif stat == "mAtkSpd" and op == "mul":
            cast *= val
    return {"matk": round(matk), "cast": round(cast, 3)}


# ---------------------------------------------------------------- character classes (High Five 3rd classes)
# client weapon type codes (weapongrp): 1 sword, 2 blunt, 3 dagger, 4 pole, 5 fist, 6 bow, 8 dual swords,
# 11 rapier, 12 crossbow, 13 ancient sword, 15 dual daggers, 0 shield. Speed 325 = two-handed.
_WTYPES = {3: "dagger", 4: "pole", 5: "fist", 6: "bow", 8: "dual", 11: "rapier", 12: "crossbow",
           13: "ancient", 15: "dualdagger", 0: "shield"}
MAGIC = ("magic1h", "magic2h")
_MAGE = (MAGIC, ("robe",), "sigil")
# class: (race, role, weapon categories, armor kinds, off-hand)
CHAR_CLASSES = {
    "Duelist": ("human", "fighter", ("dual",), ("heavy",), None),
    "Dreadnought": ("human", "fighter", ("pole",), ("heavy",), None),
    "Phoenix Knight": ("human", "tank", ("sword1h", "blunt1h"), ("heavy",), "shield"),
    "Hell Knight": ("human", "tank", ("sword1h", "blunt1h"), ("heavy",), "shield"),
    "Sagittarius": ("human", "archer", ("bow",), ("light",), None),
    "Adventurer": ("human", "dagger", ("dagger", "dualdagger"), ("light",), None),
    "Archmage": ("human", "mage") + _MAGE,
    "Soultaker": ("human", "mage") + _MAGE,
    "Arcana Lord": ("human", "summoner") + _MAGE,
    "Cardinal": ("human", "healer") + _MAGE,
    "Hierophant": ("human", "buffer") + _MAGE,
    "Eva's Templar": ("elf", "tank", ("sword1h", "blunt1h"), ("heavy",), "shield"),
    "Sword Muse": ("elf", "buffer", ("sword1h",), ("heavy",), "shield"),
    "Wind Rider": ("elf", "dagger", ("dagger", "dualdagger"), ("light",), None),
    "Moonlight Sentinel": ("elf", "archer", ("bow",), ("light",), None),
    "Mystic Muse": ("elf", "mage") + _MAGE,
    "Elemental Master": ("elf", "summoner") + _MAGE,
    "Eva's Saint": ("elf", "healer") + _MAGE,
    "Shillien Templar": ("darkelf", "tank", ("sword1h", "blunt1h"), ("heavy",), "shield"),
    "Spectral Dancer": ("darkelf", "buffer", ("dual",), ("heavy",), None),
    "Ghost Hunter": ("darkelf", "dagger", ("dagger", "dualdagger"), ("light",), None),
    "Ghost Sentinel": ("darkelf", "archer", ("bow",), ("light",), None),
    "Storm Screamer": ("darkelf", "mage") + _MAGE,
    "Spectral Master": ("darkelf", "summoner") + _MAGE,
    "Shillien Saint": ("darkelf", "healer") + _MAGE,
    "Titan": ("orc", "fighter", ("sword2h", "blunt2h"), ("heavy",), None),
    "Grand Khavatari": ("orc", "fighter", ("fist",), ("light", "heavy"), None),
    "Dominator": ("orc", "buffer") + _MAGE,
    "Doomcryer": ("orc", "buffer") + _MAGE,
    "Fortune Seeker": ("dwarf", "fighter", ("blunt1h", "blunt2h", "pole"), ("heavy",), None),
    "Maestro": ("dwarf", "fighter", ("blunt1h", "blunt2h"), ("heavy",), None),
    "Doombringer": ("kamael", "fighter", ("ancient",), ("light",), None),
    "Soul Hound": ("kamael", "mage", ("rapier",), ("light",), None),
    "Trickster": ("kamael", "archer", ("crossbow",), ("light",), None),
    "Judicator": ("kamael", "buffer", ("rapier", "crossbow", "ancient"), ("light",), None),
}
PLAN_SLOTS = ("weapon", "offhand", "helmet", "chest", "legs", "gloves", "boots", "necklace", "earring", "ring")


def weapon_cat(it):
    """sword1h, blunt2h, magic1h, bow... from the client's weapon type, speed and P.Atk/M.Atk ratio."""
    if it["wtype"] in _WTYPES:
        return _WTYPES[it["wtype"]]
    if it["wtype"] in (1, 2):
        hands = "2h" if it["speed"] <= 325 else "1h"
        if it["matk"] >= 0.6 * max(1, it["patk"]):
            return "magic" + hands
        return ("sword" if it["wtype"] == 1 else "blunt") + hands
    return None


def armor_kind(name):
    """heavy / light / robe / shield / sigil / jewelry, from the item name (helmets, gloves and boots
    carry no armor type in the client: the name tells which set they belong to)."""
    if any(j in name for j in _JEWELRY):
        return "jewelry"
    if "Sigil" in name:
        return "sigil"
    if "Shield" in name:
        return "shield"
    if "Leather" in name:
        return "light"
    if any(w in name for w in ("Tunic", "Stockings", "Circlet", "Gloves", "Shoes", "Robe")):
        return "robe"
    return "heavy"


def class_fits(cls, kind, cat):
    """Can this class use an item of this kind (weapon/armor/jewelry) and category?"""
    _race, _role, weapons, armors, offhand = CHAR_CLASSES[cls]
    if kind == "weapon":
        return cat in weapons or cat == offhand
    if kind == "jewelry" or cat == "jewelry":
        return True
    return cat in armors or cat == offhand


NPC_RECIPE_BASE = 1_000_000  # ids of the NPC "recipes" (dual weapons)
MW_RECIPE_BASE = 2_000_000  # masterwork: Blacksmith of Mammon varnish (and unseal)
FOUNDATION_RECIPE_BASE = 3_000_000  # the base recipe, counted until it gives the rare Foundation
OBTAIN_BASE = 4_000_000  # top gear without a recipe: where to get it
OBTAIN_FAMILIES = ("Dynasty", "Icarus", "Moirai", "Vesper", "Vorpal", "Elegia")
_OBTAIN_SKIP = re.compile(r"Royal Guard|Guard Earring|Cloak|^Sealed |^Foundation |\(Not In Use\)|Shadow|Transparent|"
                          r"for NPC|Master Yogi|Lizardspear|Peltast")
# boss jewelry is S grade or lower but still end game
_BOSS_JEWELS = re.compile(r"Antharas|Valakas|Baium|Queen Ant|Zaken|Frintezza|Freya|Beleth|Orfen|Core|Fafurion")


class RecipeBook:
    def __init__(self, db):
        self.accessories = {}
        self.recipes = {r["id"]: r for r in db["recipes"]}
        self.names = {int(k): v for k, v in db["names"].items()}
        # best recipe for each product: highest success rate, then fewest materials
        self.by_product = {}
        for r in db["recipes"]:
            cur = self.by_product.get(r["product"])
            if cur is None or (r["rate"], -len(r["mats"])) > (cur["rate"], -len(cur["mats"])):
                self.by_product[r["product"]] = r

    def name(self, item_id):
        return self.names.get(item_id, f"#{item_id}")

    def add_masterwork_recipes(self, extra):
        """Every masterwork gets its own entry: craft the base recipe until the rare Foundation
        comes out (chance = success rate x rarity), have the Blacksmith of Mammon varnish it and,
        for armor and jewelry, remove the seal. Expanding it shows the real average cost."""
        self.mw_recipes = {}
        for key, chain in (extra or {}).get("masterwork", {}).items():
            if chain.get("dual") or int(key) != chain["final"]:
                continue
            base = self.by_product.get(chain["product"])
            if not base or base.get("npc") or base.get("mw"):
                continue
            foundation, result, final = chain["foundation"], chain["result"], chain["final"]
            if foundation not in self.by_product:
                rare = {**base, "id": FOUNDATION_RECIPE_BASE + foundation, "product": foundation, "count": 1,
                        "rate": round(base["rate"] * chain["rarity"] / 100, 4),
                        "rare": {"rarity": chain["rarity"], "baseRate": base["rate"], "of": base["product"]}}
                self.recipes[rare["id"]] = rare
                self.by_product[foundation] = rare
            varnish = [tuple(v) for v in chain["varnish"]]
            mammon = [{"npc": "Blacksmith of Mammon", "cost": chain["varnish"][0]}] if varnish else []
            if result != final:  # armor/jewelry: varnish gives the sealed masterwork, then unseal it
                sealed = {"id": MW_RECIPE_BASE + result, "recipeItem": 0, "level": 0, "product": result, "count": 1,
                          "mp": 0, "rate": 100, "mats": [(foundation, 1)] + varnish, "npc": mammon, "mwStep": True}
                self.recipes[sealed["id"]] = sealed
                self.by_product.setdefault(result, sealed)
                mats = [(result, 1)] + [tuple(v) for v in chain.get("unseal", [])]
                npc = [{"npc": "Blacksmith of Mammon", "cost": chain["unseal"][0]}] if chain.get("unseal") else []
            else:
                mats, npc = [(foundation, 1)] + varnish, mammon
            recipe = {"id": MW_RECIPE_BASE + final, "recipeItem": 0, "level": 0, "product": final, "count": 1,
                      "mp": 0, "rate": 100, "mats": mats, "npc": npc,
                      "mw": {"rarity": chain["rarity"], "base": base["id"], "baseRate": base["rate"]}}
            self.recipes[recipe["id"]] = recipe
            self.by_product.setdefault(final, recipe)
            self.mw_recipes[final] = recipe["id"]

    def add_obtain_entries(self, stats_db, extra=None):
        """Top gear that has no recipe gets an entry too, so the guide can say how to get it."""
        if not stats_db:
            return
        masterwork = (extra or {}).get("masterwork", {})
        plain = lambda name: re.sub(r"s\b", "", name.lower())
        # items reached by crafting (directly or by unsealing a crafted item) are not "no recipe" items
        crafted_names = set()
        for pid, rec in self.by_product.items():
            name = self.name(pid)
            crafted_names.add(plain(name[7:] if name.startswith("Sealed ") else name))
        seen = set()
        sealed_of = {}
        for k, it in stats_db["items"].items():
            if it["name"].startswith("Sealed ") and not it["add"]:
                sealed_of.setdefault(re.sub(r"s\b", "", it["name"][7:].lower()), int(k))
        for k, it in stats_db["items"].items():
            item_id = int(k)
            if item_id in self.by_product or k in masterwork or it["add"] or _COMPARE_SKIP.search(it["name"]) \
                    or _OBTAIN_SKIP.search(it["name"]) or " - " in it["name"]:
                continue
            jewel = it["kind"] == "armor" and armor_kind(it["name"]) == "jewelry"
            hero = it["name"].startswith("Infinity ")  # Olympiad hero weapons are S grade
            if it["grade"] < 6 and not hero and not (jewel and _BOSS_JEWELS.search(it["name"])):
                continue
            # only real gear: a known weapon type, or an armor/jewelry slot
            if it["kind"] == "weapon":
                if weapon_cat(it) is None or (weapon_cat(it) != "shield" and it["patk"] < 200):
                    continue
            elif not item_slot(it["name"], item_id) or (jewel and it["mdef"] < 40) or (not jewel and not it["pdef"]
                                                                                and armor_kind(it["name"]) != "sigil"):
                continue
            key = plain(it["name"])
            if key in crafted_names or key in seen:
                continue  # craftable, or a second client copy of the same item
            seen.add(key)
            sealed = sealed_of.get(key)
            self.recipes[OBTAIN_BASE + item_id] = {
                "id": OBTAIN_BASE + item_id, "recipeItem": 0, "level": 0, "product": item_id, "count": 1,
                "mp": 0, "rate": 100, "mats": [], "obtain": {"sealed": sealed}}
            self.names.setdefault(item_id, it["name"])
            if sealed:
                self.names.setdefault(sealed, stats_db["items"][str(sealed)]["name"])

    def add_accessory_entries(self, extra, in_client=None):
        """Shirts, belts, bracelets, talismans, cloaks and hair accessories: no recipe, but they help.
        in_client: item ids the player's client knows (items missing there do not exist on L2Axis)."""
        junk = re.compile(r"limited period|not in use|common item|event|kratei", re.I)
        self.accessories, seen = {}, set()
        for k, v in (extra or {}).get("accessories", {}).items():
            name = self.names.get(int(k), v["name"])
            if (in_client is not None and int(k) not in in_client) or junk.search(name) or name in seen:
                continue  # missing from the client, junk, or a second copy of the same item
            seen.add(name)
            self.accessories[k] = v
        for k, acc in self.accessories.items():
            item_id = int(k)
            self.recipes[OBTAIN_BASE + item_id] = {
                "id": OBTAIN_BASE + item_id, "recipeItem": 0, "level": 0, "product": item_id, "count": 1,
                "mp": 0, "rate": 100, "mats": [], "obtain": {"sealed": None, "acc": acc["slot"]}}
            self.names.setdefault(item_id, acc["name"])

    def add_npc_recipes(self, extra):
        """Dual swords and dual daggers have no recipe: an NPC combines two weapons and a Dualsword
        Craft Stamp. They become recipes too, so the guide expands the two weapons' own recipes."""
        for k, v in (extra or {}).get("names", {}).items():
            self.names.setdefault(int(k), v)
        self.names.setdefault(57, "Adena")
        for combo in (extra or {}).get("combos", {}).values():
            rid = NPC_RECIPE_BASE + combo["product"]
            recipe = {"id": rid, "recipeItem": 0, "level": 0, "product": combo["product"], "count": 1, "mp": 0,
                      "rate": 100, "mats": [tuple(m) for m in combo["mats"]],
                      "npc": [{"npc": n["npc"], "cost": n["cost"]} for n in combo["npc"]]}
            self.recipes[rid] = recipe
            self.by_product.setdefault(combo["product"], recipe)

    def compare(self, recipe_id, stats_db, extra=None, limit=16):
        """Same-slot items to compare with the recipe's product (base stats from the client)."""
        recipe = self.recipes.get(int(recipe_id))
        if not recipe or not stats_db:
            return None
        items = {int(k): v for k, v in stats_db["items"].items()}
        me = items.get(recipe["product"])
        if not me:
            return None
        craftable = set(self.by_product)
        extra = extra or {}
        jewel = False
        magic = False
        if me["kind"] == "weapon":
            my_cat = weapon_cat(me)
            magic = my_cat in MAGIC
            if my_cat:
                # the same kind of weapon: a mage's weapon with mages' weapons (sword or blunt alike),
                # a sword with swords, one-handed apart from two-handed
                same = lambda it: it["kind"] == "weapon" and weapon_cat(it) == my_cat
            else:  # a type the panel does not name: same weapon type and attack speed
                same = lambda it: it["kind"] == "weapon" and it["wtype"] == me["wtype"] and it["speed"] == me["speed"]
            key = (lambda it: (it["matk"], it["patk"])) if magic else (lambda it: (it["patk"], it["matk"]))
        else:
            slot = item_slot(me["name"], recipe["product"])
            jewel = slot in ("earring", "necklace", "ring")
            my_kind = armor_kind(me["name"])
            same = lambda it: (it["kind"] == "armor" and item_slot(it["name"], it["id"]) == slot
                               and (jewel or (it["atype"] == me["atype"] and armor_kind(it["name"]) == my_kind)))
            key = lambda it: (it["mdef"] if jewel else it["pdef"], it["mp"])
        bonus, masterwork = extra.get("bonus", {}), extra.get("masterwork", {})
        # masterwork versions of this recipe's product (sealed and unsealed for armor)
        my_mw = {int(k) for k, c in masterwork.items() if c["product"] == recipe["product"]}
        # the client is inconsistent with plurals ("Sealed Dynasty Gaiter" unseals into "Dynasty Gaiters")
        plain = lambda name: re.sub(r"s\b", "", name.lower())
        unsealed_name = plain(me["name"][len("Sealed "):]) if me["name"].startswith("Sealed ") else None
        # items made by crafting their sealed version and removing the seal
        unseal_craft = {plain(self.name(pid)[len("Sealed "):]) for pid, rec in self.by_product.items()
                        if self.name(pid).startswith("Sealed ") and not rec.get("mw") and not rec.get("mwStep")}
        rows, seen = [], set()
        for item_id, it in items.items():
            # skip Special Ability variants and {PvP} copies: same base stats as the plain item
            it = {**it, "id": item_id}
            if (it["add"] and item_id != recipe["product"]) or _COMPARE_SKIP.search(it["name"]) or not same(it) \
                    or (not top_tier_item(it) and item_id != recipe["product"]) \
                    or (it["name"].startswith("Sealed ") and item_id != recipe["product"]):
                continue
            mw = masterwork.get(str(item_id))
            label = it["name"] + (f" ({it['add']})" if it["add"] else "")
            if mw and " - " not in it["name"]:
                label += " (Masterwork)"  # armor masterworks keep the plain item's name
            if label in seen:
                continue
            seen.add(label)
            effects = [e for e in bonus.get(str(item_id), {}).get("effects", []) if not e[1].startswith("pvp")]
            row = {**it, "id": item_id, "label": label, "craft": item_id in craftable,
                   "me": item_id == recipe["product"], "mine": item_id in my_mw,
                   "mw": {"rarity": mw["rarity"], "foundation": self.name(mw["foundation"]) if
                          mw["foundation"] in self.names else extra["names"].get(str(mw["foundation"]), ""),
                          "varnish": mw["varnish"][0][1] if mw["varnish"] else 0} if mw else None,
                   "bonus": effects,
                   # the same item after the Blacksmith of Mammon removes the seal
                   "unsealed": bool(unsealed_name) and plain(it["name"]) == unsealed_name,
                   "unsealCraft": not mw and item_id not in craftable and plain(it["name"]) in unseal_craft}
            if me["kind"] == "weapon":
                row["final"] = magic_final(it, effects) if magic else weapon_final(it, effects)
            rows.append(row)
        # "Name - Special Ability" copies have the base item's stats: keep only the base item
        # (masterworks are named the same way but are real upgrades)
        bases = {r["name"] for r in rows}
        rows = [r for r in rows if r["me"] or r["mw"] or " - " not in r["name"] or r["name"].split(" - ")[0] not in bases]
        if me["kind"] == "weapon":
            power = "matk" if magic else "dps"   # what the index compares: M.Atk for a mage's weapon
            base = next((r["final"][power] for r in rows if r["me"]), 0) or 1
            for r in rows:
                r["final"]["index"] = round(r["final"][power] / base * 100)
                r["final"].pop("dps", None)
            key = (lambda r: (r["final"]["matk"], r["final"]["cast"], r["patk"])) if magic else (lambda r: (r["final"]["index"], r["matk"]))
        else:
            hp = lambda r: sum(v for op, s, v in r["bonus"] if s == "maxHp")
            key = lambda r: (r["mdef"] if jewel else r["pdef"], hp(r), r["mp"])
        rows.sort(key=key, reverse=True)
        if len(rows) > limit:  # keep the product, its unsealed and masterwork versions visible
            pinned = lambda r: r["me"] or r["unsealed"] or r["mine"]
            keep = [r for r in rows if pinned(r)]
            top = [r for r in rows if not pinned(r)][:limit - len(keep)]
            rows = sorted(top + keep, key=key, reverse=True)
        return {"kind": me["kind"], "magic": magic, "rows": rows}

    def char_plan(self, cls, stats_db, extra=None, per_slot=5):
        """Best items for a class, slot by slot, and how to get each one (craft, craft + unseal,
        masterwork, or drop/exchange)."""
        if cls not in CHAR_CLASSES or not stats_db:
            return None
        extra = extra or {}
        bonus, masterwork = extra.get("bonus", {}), extra.get("masterwork", {})
        role, weapons = CHAR_CLASSES[cls][1], CHAR_CLASSES[cls][2]
        mage = set(weapons) <= set(MAGIC)
        items = {int(k): v for k, v in stats_db["items"].items()}
        names = {}
        for k, v in items.items():
            names.setdefault(v["name"], []).append(k)
        crafted = set(self.by_product)
        by_unsealed = {}  # plain item -> the sealed item a recipe makes
        for pid in crafted:
            n = self.name(pid)
            if n.startswith("Sealed "):
                plain = re.sub(r"s\b", "", n[7:].lower())
                for name, ids in names.items():
                    if re.sub(r"s\b", "", name.lower()) == plain:
                        for item_id in ids:
                            by_unsealed.setdefault(item_id, pid)
        slots = {s: [] for s in PLAN_SLOTS}
        for item_id, it in items.items():
            if it["add"] or _COMPARE_SKIP.search(it["name"]) or it["name"].startswith("Sealed "):
                continue  # sealed items show up as their unsealed version, with the recipe
            mw = masterwork.get(str(item_id))
            if " - " in it["name"] and not mw:
                continue  # Special Ability copies
            if it["kind"] == "weapon":
                cat = weapon_cat(it)
                if cat == "shield":
                    slot = "offhand" if CHAR_CLASSES[cls][4] == "shield" else None
                elif cat in weapons:
                    slot = "weapon"
                else:
                    slot = None
                if not top_tier_item(it) and slot == "weapon":
                    slot = None  # S80 and above only
            else:
                cat = armor_kind(it["name"])
                if cat == "jewelry":
                    slot = item_slot(it["name"], item_id)
                elif cat == "sigil":
                    slot = "offhand" if CHAR_CLASSES[cls][4] == "sigil" else None
                else:
                    slot = item_slot(it["name"], item_id) if cat in CHAR_CLASSES[cls][3] and top_tier_item(it) else None
                if slot == "shield":
                    slot = None
            if slot not in slots:
                continue
            effects = [e for e in bonus.get(str(item_id), {}).get("effects", [])
                       if not e[1].startswith("pvp") and e[2] != (1 if e[0] == "mul" else 0)]
            if it["kind"] == "weapon" and cat != "shield":
                if mage:
                    m = it["matk"]
                    for op, stat, val in effects:
                        if stat == "mAtk":
                            m = m * val if op == "mul" else m + val
                    score = m
                else:
                    score = weapon_final(it, effects)["dps"]
            elif slot in ("necklace", "earring", "ring"):
                score = it["mdef"] + sum(v for op, s, v in effects if s == "maxMp") * .05
            elif slot == "offhand" and it["kind"] == "weapon":
                score = it["grade"] * 100 + it["patk"]  # shields: no defence value in the client data
            else:
                score = it["pdef"] + sum(v for op, s, v in effects if s == "maxHp") * .02
            # how to get it
            recipe = how = None
            base = mw["product"] if mw else None
            if item_id in getattr(self, "mw_recipes", {}):
                how, recipe = "mw", self.mw_recipes[item_id]
            elif item_id in crafted and not self.by_product[item_id].get("mw"):
                how, recipe = "craft", self.by_product[item_id]["id"]
            elif mw and base in crafted:
                how, recipe = "mw", self.by_product[base]["id"]
            elif item_id in by_unsealed:
                how, recipe = "unseal", self.by_product[by_unsealed[item_id]]["id"]
            else:
                how = "drop"
                if OBTAIN_BASE + item_id in self.recipes:
                    recipe = OBTAIN_BASE + item_id
            slots[slot].append({"id": item_id, "name": it["name"] + (" (Masterwork)" if mw and " - " not in it["name"] else ""),
                                "grade": it["grade"], "how": how, "recipe": recipe, "score": score,
                                "patk": it.get("patk"), "matk": it.get("matk"), "pdef": it.get("pdef"),
                                "mdef": it.get("mdef"), "bonus": effects,
                                "mw": {"rarity": mw["rarity"]} if mw else None})
        for rows in slots.values():
            by_name = {}
            for r in rows:
                by_name.setdefault(r["name"], []).append(r)
            for same in by_name.values():
                plain = [r for r in same if not r["bonus"]]
                for r in same:
                    if r["bonus"] and plain and not r["mw"]:
                        r["name"] += " (Masterwork)"
                        r["mw"] = {"rarity": 4.0}
                        if plain[0]["recipe"]:
                            r["how"], r["recipe"] = "mw", plain[0]["recipe"]
                # identical copies (same name, same bonus): keep one
                seen = set()
                for r in same:
                    key = (r["name"], str(r["bonus"]))
                    if key in seen:
                        rows.remove(r)
                    seen.add(key)
        out = []
        for slot in PLAN_SLOTS:
            rows = sorted(slots[slot], key=lambda r: -r["score"])
            if not rows:
                continue
            top = rows[0]["score"] or 1
            best_craft = next((r for r in rows if r["how"] != "drop"), None)
            shown = rows[:per_slot]
            if best_craft and best_craft not in shown:
                shown.append(best_craft)  # always show the best item the player can make
            for r in shown:
                r["rel"] = round(r["score"] / top * 100)
                del r["score"]
            out.append({"slot": slot, "rows": shown, "bestCraft": best_craft["id"] if best_craft else None})
        return {"cls": cls, "mage": mage, "role": role, "slots": out}

    def _power(self, item_id, stats_db, bonus):
        """How strong an item is for what it is meant to do, passive bonuses included:
        physical weapons = estimated damage per second, magic weapons = M.Atk, armor = P.Def (+HP),
        jewelry = M.Def. A sealed item counts as its unsealed version (that is what gets used)."""
        items = stats_db["items"]
        it = items.get(str(item_id))
        if not it:
            return None, None
        if it["name"].startswith("Sealed "):
            if not getattr(self, "_unsealed", None):
                self._unsealed = {}
                for k, v in items.items():  # plain item without a passive bonus (not the masterwork)
                    if not v["name"].startswith("Sealed ") and not v["add"] and "{PvP}" not in v["name"]:
                        key = re.sub(r"s\b", "", v["name"].lower())
                        if key not in self._unsealed or k not in bonus:
                            self._unsealed[key] = int(k)
            alt = self._unsealed.get(re.sub(r"s\b", "", it["name"][7:].lower()))
            if alt:
                item_id, it = alt, items[str(alt)]
        effects = [e for e in bonus.get(str(item_id), {}).get("effects", []) if not e[1].startswith("pvp")]
        if it["kind"] == "weapon":
            cat = weapon_cat(it)
            if cat == "shield":
                return it["grade"] * 100 + it["patk"], "offhand"
            if cat in MAGIC:
                m = float(it["matk"])
                for op, stat, val in effects:
                    if stat == "mAtk":
                        m = m * val if op == "mul" else m + val
                return m, "magic"
            return weapon_final(it, effects)["dps"] / 1000, "weapon"
        slot = item_slot(it["name"], item_id)
        if slot in ("earring", "necklace", "ring"):
            return it["mdef"] + sum(v for op, s, v in effects if s == "maxMp") * .05, slot
        if slot in ("shield", "sigil"):
            return it["pdef"] + it["mdef"], "offhand"
        pdef = float(it["pdef"])
        for op, stat, val in effects:
            if stat == "pDef" and op == "mul":
                pdef *= val
        return pdef + sum(v for op, s, v in effects if s == "maxHp") * .02, slot

    def top_tier(self, stats_db=None, extra=None):
        out = []
        for r in self.recipes.values():
            if r.get("rare") or r.get("mwStep"):
                continue  # internal steps of a masterwork
            product = self.name(r["product"])
            if r.get("obtain") and r["obtain"].get("acc"):
                acc = self.accessories[str(r["product"])]
                out.append({"id": r["id"], "productId": r["product"], "product": product, "family": "Acc",
                            "grade": {"NONE": "—"}.get(acc["grade"], acc["grade"]), "cat": acc["slot"],
                            "kind": "accessory", "rate": 100, "mp": 0, "level": 0, "npc": False, "mw": None,
                            "obtain": True})
                continue
            if r.get("obtain"):
                stats = (stats_db or {}).get("items", {}).get(str(r["product"]))
                if not stats:
                    continue
                if stats["kind"] == "weapon":
                    cat = weapon_cat(stats)
                    kind = "armor" if cat == "shield" else "weapon"
                else:
                    cat = armor_kind(product)
                    kind = "jewelry" if cat == "jewelry" else "armor"
                family = next((f for f in OBTAIN_FAMILIES if re.search(rf"\b{f}\b", product)), "Other")
                out.append({"id": r["id"], "productId": r["product"], "product": product, "family": family,
                            "grade": {7: "S84", 6: "S80"}.get(stats["grade"], "S"), "cat": cat, "kind": kind,
                            "rate": 100, "mp": 0, "level": 0, "npc": False, "mw": None, "obtain": True})
                continue
            classify = self.name(self.recipes[r["mw"]["base"]]["product"]) if r.get("mw") else product
            if r.get("mw") and " - " not in product:
                product += " (Masterwork)"  # armor masterworks keep the plain item's name
            family = next((f for f in CRAFT_FAMILIES if re.search(rf"\b{f}\b", classify)), None)
            if not family:
                continue
            kind = ("jewelry" if any(j in classify for j in _JEWELRY)
                    else "armor" if classify.startswith("Sealed ") else "weapon")
            stats = (stats_db or {}).get("items", {}).get(str(r["product"]))
            cat = weapon_cat(stats) if kind == "weapon" and stats else armor_kind(classify)
            if cat == "shield":
                kind = "armor"
            out.append({"id": r["id"], "productId": r["product"], "product": product, "family": family,
                        "grade": CRAFT_FAMILIES[family], "cat": cat,
                        "kind": kind, "rate": r["rate"], "mp": r["mp"],
                        "level": self.recipes[r["mw"]["base"]]["level"] if r.get("mw") else r["level"],
                        "npc": bool(r.get("npc")) and not r.get("mw"),
                        "mw": {"rarity": r["mw"]["rarity"], "rate": round(r["mw"]["baseRate"] * r["mw"]["rarity"] / 100, 2)}
                        if r.get("mw") else None})
        if stats_db:
            bonus = (extra or {}).get("bonus", {})
            for x in out:
                if x["kind"] != "accessory":
                    power, group = self._power(x["productId"], stats_db, bonus)
                    if power:
                        x["power"], x["pgroup"] = round(power, 2), group
        return sorted(out, key=lambda x: (x["grade"], x["family"], x["kind"], x["product"], -x["rate"]))

    def _expand(self, recipe, needed, expand_all):
        """Expand one recipe; returns (tree, base totals, craft steps, stats)."""
        totals, steps, stats = {}, {}, {"mp": 0, "crafts": 0, "maxLevel": 0}

        def walk(rec, need, depth):
            crafts = math.ceil(need / rec["count"])
            if rec.get("rare"):  # the base recipe, repeated until the Foundation comes out
                crafts = math.ceil(need / (rec["rate"] / 100))
            stats["mp"] += crafts * rec["mp"]
            stats["crafts"] += crafts
            stats["maxLevel"] = max(stats["maxLevel"], rec["level"])
            step = steps.setdefault(rec["product"], {"id": rec["product"], "name": self.name(rec["product"]),
                                                     "crafts": 0, "makes": 0, "level": rec["level"],
                                                     "rate": rec["rate"], "mp": 0, "depth": 0,
                                                     "npc": [n["npc"] for n in rec.get("npc", [])],
                                                     "rare": ({"rarity": rec["rare"]["rarity"],
                                                               "of": self.name(rec["rare"]["of"])}
                                                              if rec.get("rare") else None)})
            step["crafts"] += crafts
            step["makes"] += crafts * rec["count"]
            step["mp"] += crafts * rec["mp"]
            step["depth"] = max(step["depth"], depth)
            node = {"id": rec["product"], "name": self.name(rec["product"]), "qty": need, "crafts": crafts,
                    "rate": rec["rate"], "level": rec["level"], "mp": rec["mp"], "count": rec["count"],
                    "npc": [n["npc"] for n in rec.get("npc", [])], "children": []}
            for mat_id, mat_qty in rec["mats"]:
                if mat_id == rec["recipeItem"]:
                    continue  # the recipe itself is listed but never consumed
                mat_need = mat_qty * crafts
                sub = self.by_product.get(mat_id)
                if sub and depth < 8 and sub["id"] != rec["id"] and expand_all:
                    node["children"].append(walk(sub, mat_need, depth + 1))
                else:
                    totals[mat_id] = totals.get(mat_id, 0) + mat_need
                    node["children"].append({"id": mat_id, "name": self.name(mat_id), "qty": mat_need})
            return node

        root = walk(recipe, needed, 0)
        shopping = sorted(({"id": k, "name": self.name(k), "qty": v} for k, v in totals.items()),
                          key=lambda x: (-x["qty"], x["name"]))
        # crafting order: deepest intermediates first, the final item last
        plan = sorted(steps.values(), key=lambda s: (-s["depth"], s["level"], s["name"]))
        return root, shopping, plan, stats

    def tree(self, recipe_id, quantity, expand_all=True):
        """Material tree, shopping list and a step-by-step crafting plan.
        expand_all=False stops at the recipe's direct materials (buy the intermediates).
        For recipes below 100% it also returns the shopping list for the *average* number
        of attempts, so a player does not run out of materials halfway."""
        recipe = self.recipes.get(int(recipe_id))
        if not recipe:
            return None
        if recipe.get("obtain"):
            name = self.name(recipe["product"])
            return {"obtain": True, "product": recipe["product"], "sealed": recipe["obtain"]["sealed"],
                    "sealedName": self.name(recipe["obtain"]["sealed"]) if recipe["obtain"]["sealed"] else None,
                    "hero": name.startswith("Infinity "), "plan": [], "shopping": [], "root": None,
                    "acc": recipe["obtain"].get("acc"),
                    "bonus": self.accessories.get(str(recipe["product"]), {}).get("effects", [])
                    if recipe["obtain"].get("acc") else [],
                    "actives": self.accessories.get(str(recipe["product"]), {}).get("actives", [])
                    if recipe["obtain"].get("acc") else [],
                    "recipeItem": None, "npc": [], "mw": None, "crafts": 0, "mp": 0, "maxLevel": 0}
        quantity = max(1, min(999, int(quantity)))
        root, shopping, plan, stats = self._expand(recipe, quantity * recipe["count"], expand_all)
        out = {"root": root, "shopping": shopping, "plan": plan,
               "recipeItem": self.name(recipe["recipeItem"]) if recipe["recipeItem"] else None,
               "npc": [{"npc": n["npc"], "cost": self.name(n["cost"][0]), "count": n["cost"][1]}
                       for n in recipe.get("npc", [])],
               "mw": ({"rarity": recipe["mw"]["rarity"], "baseRate": recipe["mw"]["baseRate"],
                       "base": self.name(self.recipes[recipe["mw"]["base"]]["product"])} if recipe.get("mw") else None),
               "recipeItemId": recipe["recipeItem"],
               "quantity": quantity, "rate": recipe["rate"], **stats}
        if recipe["rate"] < 100:
            attempts = math.ceil(quantity / (recipe["rate"] / 100))
            _, avg_shopping, _, avg_stats = self._expand(recipe, attempts * recipe["count"], expand_all)
            out.update(avgAttempts=attempts, avgShopping=avg_shopping, avgMp=avg_stats["mp"])
        return out


# ---------------------------------------------------------------- bosses (Alt+B)
_ROW_START = '<td width=300 valign=top>'
_RE_NAME = re.compile(r'<font color="[0-9A-Fa-f]{6}">([^<]{2,60})</font>')
_RE_STATUS = re.compile(r'<td width=65[^>]*>\s*<font color="([0-9A-Fa-f]{6})">(?:<font[^>]*>)?([^<]+)<')
_RE_ID = re.compile(r'_bbs(epic|boss)_[^"\s]*\s+_(\d+)"')
_RE_TIME = re.compile(r'^(\d+):(\d{2}):(\d{2})$')
_RE_DETAIL_ID = re.compile(r'_bbs(?:epic|boss)_[^"\s]*\s+_(\d+)_\d+"')
_RE_HP = re.compile(r'(Max|Current) HP:\s*([\d,.]+)')


def parse_board_details(text):
    """A boss 'Info' page: {id: {'maxHp': n, 'hp': n}}."""
    m_id = _RE_DETAIL_ID.search(text)
    if not m_id:
        return {}
    hp = {k: int(v.replace(",", "").replace(".", "")) for k, v in _RE_HP.findall(text)}
    if not hp:
        return {}
    return {m_id.group(1): {"maxHp": hp.get("Max"), "hp": hp.get("Current")}}


def parse_board(text):
    """Extract the boss list rows from the Alt+B HTML.
    Returns [(id, name, type 'epic'|'raid', 'alive'|'dead'|text, seconds_to_respawn|None)]."""
    rows = []
    for chunk in text.split(_ROW_START)[1:]:
        m_id = _RE_ID.search(chunk)
        m_name = _RE_NAME.search(chunk)
        m_st = _RE_STATUS.search(chunk)
        if not (m_id and m_name and m_st):
            continue  # table header or something else
        status = m_st.group(2).strip()
        t = _RE_TIME.match(status)
        if t:
            secs = int(t.group(1)) * 3600 + int(t.group(2)) * 60 + int(t.group(3))
            rows.append((m_id.group(2), m_name.group(1).strip(), "epic" if m_id.group(1) == "epic" else "raid",
                         "dead", secs))
        else:
            rows.append((m_id.group(2), m_name.group(1).strip(), "epic" if m_id.group(1) == "epic" else "raid",
                         "alive" if status.lower() == "alive" else status, None))
    return rows


def clear_board_file():
    try:
        if BOARD_FILE.exists() and BOARD_FILE.stat().st_size > 64:
            BOARD_FILE.write_bytes(b"[B]\r\n")
    except OSError:
        pass


# ---------------------------------------------------------------- Alt+B reader (interface.u)
# The game gets every Alt+B page in BoardWnd.HandleShowBoardPacket (interface.u), as HTML, just before
# drawing it. Three lines there read Command1-3 into variables nothing uses. The reader puts in their
# place SetINIString("B", Left(page, 3), page, "bd.ini") and RefreshINI("bd.ini"), functions the
# interface already imports, so the game saves each page to system\bd.ini at once (the server sends a
# page in parts "101", "102"...; see board_join). The function keeps its size and nothing else in the
# package moves: 58 bytes of the function and the 4-byte checksum at the end of the file change.
# The edit is only made on an exact L2Axis interface.u it was checked on (SHA-256 of the whole file),
# and the result must hash to the known reader version, or nothing is written. Removing it is the same
# edit backwards. Offsets and bytes as stored on disk (Lineage2Ver111, body XOR 0xAC).
# A new L2Axis version goes in BOARD_READERS only after checking that the function, the name table and the
# import table are the same as before (the bytes below point into them). The checksum is the CRC-32 of the
# file without its last 20 bytes, kept 8 bytes before the end.
INTERFACE_U = GAME_DIR / "interface.u"
_READER_EDIT = (
    0xF9C28,
    "efc3c1c1cdc2c89dacb689adfaa2bab7a8acc6bfb3efc3c1c1cdc2c89eacb68aadfaa2bab7a8acc6bfb3efc3c1c1cdc2c89facb680aeadfaa2ba",
    "edc8c8dec9dfdfacacd5c3bab058a6b3eeac2cacd5c380afbaacd5c3b3cec882c5c2c5acbab07ea6b3cec882c5c2c5acba8c288c28a7a7a7a7a7")
BOARD_READERS = [
    {   # patch 7.5 (2026-12-24)
        "off": "8f64436678d9340d8d4f6be85ef9bb79c1b74ece5335a4e51d2ec9e827a7281c",
        "on": "86359d32ccb6a911ae6d1abe6ab204534070a066c1977ae2b508ff56ae4b5b77",
        "edits": [_READER_EDIT, (0x493CEA, "76ccdfb4", "15260edd")],
    },
    {   # before it
        "off": "3a3132fc6da57c399caf4918aff214e31c36ce297bf32de5ed7d21519e477d1f",
        "on": "5fa0189a148d80b2091e104f87c8961fd06dca633b7d25c0b11c73b819e2cf22",
        "edits": [_READER_EDIT, (0x47CF04, "4473e4d0", "1d9d555a")],
    },
]
_reader_cache = {}


def board_reader_state():
    """'on' (the game saves Alt+B pages), 'off' (the L2Axis interface.u, without the reader),
    'other' (an interface.u this edit was not made for: never touched) or 'missing'."""
    import hashlib
    try:
        st = INTERFACE_U.stat()
    except OSError:
        return "missing"
    key = (st.st_mtime_ns, st.st_size)
    if _reader_cache.get("key") != key:
        try:
            sha = hashlib.sha256(INTERFACE_U.read_bytes()).hexdigest()
        except FileNotFoundError:
            return "missing"
        except OSError:  # held by something for a moment: keep what was known, check again next time
            return _reader_cache.get("state") or "off"
        state = next((k for v in BOARD_READERS for k in ("on", "off") if v[k] == sha), "other")
        if state == "other" and _reader_cache.get("logged") != sha:  # so a player can tell us the version
            _reader_cache["logged"] = sha
            log_error("alt+b reader", f"info: interface.u is another version (sha256 {sha}, {st.st_size} bytes)")
        _reader_cache.update(key=key, state=state)
    return _reader_cache["state"]


def board_reader_set(on):
    """Install (on=True) or remove the reader. None when done, or 'locked' (the game is open),
    'version' (not the interface.u it was made for), 'verify', 'missing' or 'other'."""
    import hashlib
    want, have = ("on", "off") if on else ("off", "on")
    try:
        data = bytearray(INTERFACE_U.read_bytes())
    except FileNotFoundError:
        return "missing"
    except PermissionError:
        return "locked"
    except OSError as exc:
        log_error("alt+b reader", repr(exc))
        return "other"
    sha = hashlib.sha256(data).hexdigest()
    if any(sha == v[want] for v in BOARD_READERS):
        return None
    version = next((v for v in BOARD_READERS if v[have] == sha), None)
    if version is None:
        return "version"
    for off, old, new in version["edits"]:
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        if not on:
            old, new = new, old
        if data[off:off + len(old)] != old:
            return "verify"
        data[off:off + len(new)] = new
    if hashlib.sha256(data).hexdigest() != version[want]:
        return "verify"
    tmp = INTERFACE_U.with_name(INTERFACE_U.name + ".tmp")
    try:
        backup = game_backup(INTERFACE_U)
        # the original of this version (removing does not need it); one from before an L2Axis update is replaced
        if on and not (backup.exists() and hashlib.sha256(backup.read_bytes()).hexdigest() == sha):
            shutil.copy2(INTERFACE_U, backup)
        tmp.write_bytes(bytes(data))
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != version[want]:
            tmp.unlink()
            return "verify"
        os.replace(tmp, INTERFACE_U)  # fails while a client has the file open
    except PermissionError:
        tmp.unlink(missing_ok=True)
        return "locked"
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        log_error("alt+b reader", repr(exc))
        return "other"
    return None


# ---------------------------------------------------------------- L2Axis Database (Alt+B > Database)
# The server's own drop and spoil lists. The game writes every Alt+B page to bd.ini; when the player
# opens a Database page there, the panel keeps what the page shows. The panel never opens a page or
# sends a search by itself: the data grows only with what the player looks at while playing.
SERVER_DB_FILE = APP_DIR / "server_db.json"              # what this player has seen (local)
SERVER_DB_SHIPPED = APP_DIR / "data" / "l2axis_db.json"  # what comes with the panel (tools/publish_server_db.py)
_SRV_LABELS = {"spawned count": "spawned", "minions": "minions", "exp reward": "exp", "max hp": "hp", "max mp": "mp",
               "p atk": "pAtk", "m atk": "mAtk", "p def": "pDef", "m def": "mDef", "attack speed": "atkSpd",
               "casting speed": "castSpd", "run speed": "speed"}
# a card without labels: the last ten numbers are always these
_SRV_ORDER = ("exp", "hp", "mp", "pAtk", "mAtk", "pDef", "mDef", "atkSpd", "castSpd", "speed")


def board_join(text):
    """bd.ini keeps a page in parts (101=, 102=, ...) that can cut a word in two: the page in one piece."""
    return re.sub(r"\r?\n(\d{3})=\1\x08", "", text)


def _board_tokens(text):
    """The page as a list of ("btn", command, label), ("img", source, "") and ("txt", text, "")."""
    import html as _html
    out = []
    for m in re.finditer(r'<[^<>]*?action="bypass(?: -h)? ([^"]+)"[^<>]*>|<img src="([^"]+)"[^<>]*>|>([^<>]+)(?=<)', text):
        if m.group(1):
            label = re.search(r'value\s*=\s*"([^"]*)"', m.group(0))
            out.append(("btn", m.group(1).strip(), label.group(1).strip() if label else ""))
        elif m.group(2):
            out.append(("img", m.group(2), ""))
        else:
            w = _html.unescape(m.group(3)).strip()
            if w and w != "null":
                out.append(("txt", w, ""))
    return out


def _srv_num(s):
    try:
        v = float(str(s).replace(",", "").rstrip("%"))
    except ValueError:
        return None
    return int(v) if v == int(v) else v


def _srv_int(s):
    return int(s) if re.fullmatch(r"\d{1,9}", s or "") else None


def parse_board_database(text):
    """What a Database page of the Alt+B shows, or None for any other page:
      {"item": id, "page": n, "more": bool, "rows": [{npc, name, level, kind, min, max, chance}]}   who gives an item
      {"mobs": [{npc, name, level, aggro, drops, spoils}]}                                           a monster search
      {"items": [{id, name, icon, drops, spoils}]}                                                    an item search
      {"mob": {npc, name, level, (aggro, drops, spoils), stats}}                                      a monster's card
    Only what describes the game is kept, never anything about the player."""
    if "_bbsdrop" not in text:
        return None
    toks = _board_tokens(board_join(text))
    out, cur = {}, []
    item_rows, mob_rows, item_hits, links = [], [], [], []
    card_id = None
    for n, (kind, a, label) in enumerate(toks):
        if kind != "btn":
            cur.append((kind, a))
            continue
        txt = [x for k, x in cur if k == "txt"]
        m = re.fullmatch(r"_bbsdropMonsterDetailsByItem_(\d+)", a)
        if m and len(txt) >= 5:
            name, lv, kd, rng, ch = txt[-5:]
            r = re.fullmatch(r"\[([\d.,]+)\s*\.\.\.\s*([\d.,]+)\]", rng)
            if _srv_int(lv) is not None and kd.lower() in ("drop", "spoil") and r and re.fullmatch(r"[\d.,]+%", ch):
                item_rows.append({"npc": int(m.group(1)), "name": name, "level": int(lv), "kind": kd.lower(),
                                  "min": _srv_num(r.group(1)), "max": _srv_num(r.group(2)), "chance": _srv_num(ch)})
            cur = []
            continue
        m = re.fullmatch(r"_bbsdropMonsterDetailsByName_(\d+)", a)
        if m and len(txt) >= 5:
            name, lv, ag, dr, sp = txt[-5:]
            if _srv_int(lv) is not None and ag.lower() in ("yes", "no") and _srv_int(dr) is not None and _srv_int(sp) is not None:
                mob_rows.append({"npc": int(m.group(1)), "name": name, "level": int(lv), "aggro": ag.lower() == "yes",
                                 "drops": int(dr), "spoils": int(sp)})
            cur = []
            continue
        m = re.fullmatch(r"_bbsdropMonstersByItem_(\d+)", a)
        if m:
            imgs = [i for i, (k, _x) in enumerate(cur) if k == "img"]
            after = [x for k, x in cur[imgs[-1] + 1:]] if imgs else txt
            if len(after) in (3, 4) and _srv_int(after[-2]) is not None and _srv_int(after[-1]) is not None:
                item_hits.append({"id": int(m.group(1)), "name": after[0], "icon": cur[imgs[-1]][1] if imgs else None,
                                  "drops": int(after[-2]), "spoils": int(after[-1])})
            cur = []
            continue
        m = re.fullmatch(r"_bbsdropMonstersByItem_(\d+)_(\d+)", a)
        if m:
            links.append((len(item_rows), int(m.group(1)), int(m.group(2)), label.lower()))
            continue
        m = re.fullmatch(r"_bbsdropMonsterDetailsBy(?:Name|Item)_(\d+)_[123]", a)
        if m and card_id is None:
            card_id = int(m.group(1))
            out["mob"] = _parse_board_card(toks[:n], card_id)
    if item_rows:
        ids = {i for _r, i, _p, _l in links}
        if len(ids) == 1:
            nav = [(p, lab) for r, _i, p, lab in links if r == len(item_rows)]  # after the last row
            nxt = [p for p, lab in nav if lab.startswith("next") or lab.startswith(">")]
            prv = [p for p, lab in nav if not (lab.startswith("next") or lab.startswith(">"))]
            head = [p for r, _i, p, _l in links if r == 0]
            page = nxt[0] - 1 if nxt else prv[0] + 1 if prv else (max(set(head), key=head.count) if head else 1)
            out.update(item=ids.pop(), page=max(1, page), more=bool(nxt), rows=item_rows)
    if mob_rows:
        out["mobs"] = mob_rows
    if item_hits:
        out["items"] = item_hits
    if out.get("mob") is None:
        out.pop("mob", None)
    return out or None


def _parse_board_card(toks, npc):
    """A monster's card (the tokens before its Drop / Spoil buttons)."""
    crest = next((i for i, (k, x, _l) in enumerate(toks) if k == "img" and x.lower().startswith("crest.")), None)
    if crest is None:
        return None
    head = [x for k, x, _l in toks[:crest] if k == "txt"]
    if len(head) < 4:
        return None
    mob = {"npc": npc}
    if len(head) >= 5 and head[-3].lower() in ("yes", "no") and _srv_int(head[-4]) is not None:
        name, lv, ag, dr, sp = head[-5:]
        if _srv_int(dr) is None or _srv_int(sp) is None:
            return None
        mob.update(name=name, level=int(lv), aggro=ag.lower() == "yes", drops=int(dr), spoils=int(sp))
    elif _srv_int(head[-3]) is not None:  # opened from an item: name, level, its drop %, its spoil %
        mob.update(name=head[-4], level=int(head[-3]))
    else:
        return None
    body = [x for k, x, _l in toks[crest + 1:] if k == "txt"]
    stats = {}
    for i, w in enumerate(body[:-1]):
        key = _SRV_LABELS.get(w.rstrip(":").strip().lower())
        if key and w.endswith(":") and _srv_num(body[i + 1]) is not None:
            stats.setdefault(key, _srv_num(body[i + 1]))
    if len(stats) < len(_SRV_ORDER):
        nums = []
        for w in body:
            v = _srv_num(w)
            if v is None:
                break
            nums.append(v)
        if len(nums) >= len(_SRV_ORDER) + 1:
            stats = dict(zip(_SRV_ORDER, nums[-len(_SRV_ORDER):]))
            stats["spawned"] = nums[0]
    if stats:
        mob["stats"] = stats
    return mob


class ServerDB:
    """The L2Axis Database as the player has seen it, and what changed in it over time.
    items: {id: {name, icon, drops, spoils, seen, pages: {n: when}, last, rows: {"npc:kind": {chance, min, max, seen}}}}
    mobs:  {id: {name, level, aggro, drops, spoils, stats, seen}}
    log:   [{at, item, npc, kind, was, now}] (a value changed, a monster left or joined a complete list)"""
    LOG_MAX = 400

    def __init__(self, path=None, shipped=None):
        self.path = path or SERVER_DB_FILE
        self.lock = threading.Lock()
        self.version = 0
        self.db = self._read(self.path)
        extra = self._read(shipped or SERVER_DB_SHIPPED)
        if extra["items"] or extra["mobs"]:
            merge_server_db(self.db, extra)

    @staticmethod
    def _read(path):
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        return {"items": d.get("items") or {}, "mobs": d.get("mobs") or {}, "log": d.get("log") or []}

    def save(self):
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.db, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            log_error("server_db", traceback.format_exc())

    def add(self, page, now=None):
        """Keep what a Database page showed."""
        now = int(now or time.time())
        with self.lock:
            if "item" in page:
                self._item_page(page, now)
            for m in page.get("mobs", []):
                self._mob(m, now)
            if page.get("mob"):
                self._mob(page["mob"], now)
            for it in page.get("items", []):
                info = self.db["items"].setdefault(str(it["id"]), {})
                info.update(name=it["name"], drops=it["drops"], spoils=it["spoils"], seen=now)
                if it.get("icon"):
                    info["icon"] = it["icon"]
            self.version += 1
            self.save()

    def _item_page(self, page, now):
        iid = str(page["item"])
        it = self.db["items"].setdefault(iid, {})
        was_complete = server_db_complete(it)
        rows = it.setdefault("rows", {})
        it.setdefault("pages", {})[str(page["page"])] = now
        if page["more"]:
            if it.get("last", 0) and it["last"] <= page["page"]:
                it.pop("last")  # the list grew
        else:
            it["last"] = page["page"]
        seen_here = {}
        for r in page["rows"]:
            base = f'{r["npc"]}:{r["kind"]}'
            seen_here[base] = seen_here.get(base, 0) + 1
            key = base if seen_here[base] == 1 else f"{base}#{seen_here[base]}"
            new = {"chance": r["chance"], "min": r["min"], "max": r["max"]}
            old = rows.get(key)
            if old and any(old.get(k) != v for k, v in new.items()):
                self._log(now, iid, r["npc"], r["kind"], old, new)
            elif not old and was_complete:
                self._log(now, iid, r["npc"], r["kind"], None, new)
            rows[key] = {**new, "seen": now}
            mob = self.db["mobs"].setdefault(str(r["npc"]), {})
            mob.setdefault("name", r["name"])
            mob["level"] = r["level"]
            mob.setdefault("seen", now)
        if page["page"] == 1 and not page["more"]:
            gone = [k for k, r in rows.items() if r["seen"] < now]  # the whole list was on screen
        else:
            gone = server_db_stale(it)
        for key in gone:
            npc, kind = key.split("#")[0].split(":")
            self._log(now, iid, int(npc), kind, rows.pop(key), None)

    def _mob(self, m, now):
        mob = self.db["mobs"].setdefault(str(m["npc"]), {})
        for k in ("name", "level", "aggro", "drops", "spoils"):
            if m.get(k) is not None:
                mob[k] = m[k]
        if m.get("stats"):
            mob["stats"] = {**mob.get("stats", {}), **m["stats"]}
        mob["seen"] = now

    def _log(self, now, iid, npc, kind, was, new):
        strip = lambda r: {k: r[k] for k in ("chance", "min", "max")} if r else None
        self.db["log"].append({"at": now, "item": int(iid), "npc": int(npc), "kind": kind, "was": strip(was), "now": strip(new)})
        del self.db["log"][:-self.LOG_MAX]

    # -------------------------------------------------- views
    def item_rows(self, iid):
        """[(npc id, kind, row)] of an item, best chance first, and its list info."""
        it = self.db["items"].get(str(iid))
        if not it:
            return [], None
        rows = [(int(k.split(":")[0]), k.split("#")[0].split(":")[1], r) for k, r in it.get("rows", {}).items()]
        rows.sort(key=lambda x: -x[2]["chance"])
        info = {"seen": max([r["seen"] for _n, _k, r in rows] + [it.get("seen", 0)]) or None,
                "complete": server_db_complete(it), "pages": len(it.get("pages", {})), "last": it.get("last"),
                "completeSpoil": server_db_complete(it, "spoil"), "completeDrop": server_db_complete(it, "drop"),
                "drops": it.get("drops"), "spoils": it.get("spoils")}
        return rows, info

    def summary(self):
        items = [it for it in self.db["items"].values() if it.get("rows")]
        return {"items": len(items), "complete": sum(1 for it in items if server_db_complete(it)),
                "mobs": len(self.db["mobs"]), "rows": sum(len(it["rows"]) for it in items),
                "seen": max([r["seen"] for it in items for r in it["rows"].values()] + [0]) or None,
                "log": self.db["log"][-30:]}


def same_mob(a, b):
    """Two names for the monster with the same id: equal, or written a little differently
    ("Alpen Buffalo" on the server, "Alpine Buffalo" in High Five)."""
    import difflib
    a, b = (a or "").lower(), (b or "").lower()
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def like_mob(a, b):
    """Looser than same_mob, for two names of one id at the same level: the datapack and the client
    translate some names differently ("Menacing Palatanos" / "Palatanos of Horrific Power",
    "Kechi" / "Kietch")."""
    import difflib
    a, b = (a or "").lower(), (b or "").lower()
    words = lambda t: {w for w in re.findall(r"[a-z]+", t) if len(w) >= 5}
    return bool(words(a) & words(b)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


def server_db_cutoff(it):
    """When every page of an item's list has been seen since: the moment of the oldest of those views.
    None while the last page is unknown or a page is missing."""
    last, pages = it.get("last"), it.get("pages", {})
    if not last:
        return None
    seen = [pages.get(str(p)) for p in range(1, last + 1)]
    return None if None in seen else min(seen)


def _kind_counts(it):
    out = {"drop": 0, "spoil": 0}
    for k in it.get("rows", {}):
        out[k.split("#")[0].split(":")[1]] += 1
    return out


def server_db_complete(it, kind=None):
    """Is the whole list (or its drop / spoil part) known? With the totals of the item search
    ("Number of Drop / Spoil Lists") the rows are counted; without them every page must have been seen."""
    if it.get("drops") is not None and it.get("spoils") is not None:
        have = _kind_counts(it)
        kinds = [kind] if kind else ["drop", "spoil"]
        return all(have[k] >= it[k + "s"] for k in kinds)
    return server_db_cutoff(it) is not None


def server_db_stale(it):
    """Rows no longer on a list of several pages: only when every page was seen after them and there
    are more rows than the item search counts (a page alone can be in a different order next time)."""
    cut = server_db_cutoff(it)
    if not cut or it.get("drops") is None or it.get("spoils") is None:
        return []
    out = []
    for kind in ("drop", "spoil"):
        mine = [(r["seen"], k) for k, r in it.get("rows", {}).items() if k.split("#")[0].endswith(":" + kind)]
        fresh = sum(1 for seen, _k in mine if seen >= cut)
        if fresh == it[kind + "s"]:  # the last full look found exactly what the search counts
            out += [k for seen, k in mine if seen < cut]
    return out


def merge_server_db(dst, src, src_wins_ties=False):
    """Put what `src` knows into `dst`; for each row, monster and item the newer view wins
    (on the same time `dst` keeps its own, unless src_wins_ties)."""
    newer = (lambda a, b: a >= b) if src_wins_ties else (lambda a, b: a > b)
    for iid, s in src.get("items", {}).items():
        d = dst["items"].setdefault(iid, {})
        if newer(s.get("seen", 0), d.get("seen", 0)):
            for k in ("name", "icon", "drops", "spoils", "seen"):
                if k in s:
                    d[k] = s[k]
        sp, dp = s.get("pages", {}), d.setdefault("pages", {})
        if s.get("last") and newer(max(sp.values() or [0]), max(dp.values() or [0])):
            d["last"] = s["last"]
        for p, when in sp.items():
            dp[p] = max(when, dp.get(p, 0))
        rows = d.setdefault("rows", {})
        for k, r in s.get("rows", {}).items():
            if newer(r["seen"], rows.get(k, {}).get("seen", -1)):
                rows[k] = dict(r)
        for k in server_db_stale(d):
            rows.pop(k)
    for mid, s in src.get("mobs", {}).items():
        d = dst["mobs"].get(mid)
        if d is None or newer(s.get("seen", 0), d.get("seen", 0)):
            dst["mobs"][mid] = {**(d or {}), **s, "stats": {**(d or {}).get("stats", {}), **s.get("stats", {})}}
            if not dst["mobs"][mid]["stats"]:
                dst["mobs"][mid].pop("stats")
    seen = {(e["at"], e["item"], e["npc"], e["kind"]) for e in dst["log"]}
    dst["log"] = sorted(dst["log"] + [e for e in src.get("log", []) if (e["at"], e["item"], e["npc"], e["kind"]) not in seen],
                        key=lambda e: e["at"])[-ServerDB.LOG_MAX:]


class BoardWatcher(threading.Thread):
    """Read bd.ini whenever the game writes a new Alt+B page and hand over what it shows
    (bosses, teleports, Database pages)."""

    def __init__(self, on_rows, on_teleports=None, on_database=None):
        super().__init__(daemon=True)
        self.on_rows = on_rows
        self.on_teleports = on_teleports
        self.on_database = on_database
        self.last_read = None

    def run(self):
        while True:
            try:
                self.check()
            except Exception:
                log_error("bosses", traceback.format_exc())
            time.sleep(0.25)  # a player can click through Database pages in about a second

    def check(self):
        if not BOARD_FILE.exists():
            return
        mtime = BOARD_FILE.stat().st_mtime
        if mtime == self.last_read:
            return
        time.sleep(0.3)  # the game writes parts 101/102/103 in sequence
        mtime = BOARD_FILE.stat().st_mtime
        raw = BOARD_FILE.read_bytes()
        text = board_join(raw.decode("utf-16le" if raw[:2] == b"\xff\xfe" else "utf-8", errors="replace"))
        rows = parse_board(text)
        details = parse_board_details(text)
        if rows or details:
            self.on_rows(rows, details, mtime)
        elif "_bbsteleport" in text and self.on_teleports:
            if DEBUG_BOARD:  # local copy to check the parser (icons/ is never published)
                keep = ICON_DIR / "board_pages"
                keep.mkdir(parents=True, exist_ok=True)
                (keep / f"page_{int(time.time() * 1000)}.txt").write_text(text, encoding="utf-8")
            pts = parse_board_teleports(text)
            if pts:
                self.on_teleports(pts)
        elif "_bbsdrop" in text and self.on_database:
            try:
                page = parse_board_database(text)
                if page:
                    self.on_database(page)
            except Exception:  # a page laid out differently: keep going, the file is still cleared
                log_error("server_db", traceback.format_exc())
        # clear it so old pages do not pile up (only if the game has not written again)
        if BOARD_FILE.stat().st_mtime == mtime and len(raw) > 64:
            BOARD_FILE.write_bytes(b"[B]\r\n")
        self.last_read = BOARD_FILE.stat().st_mtime


# ---------------------------------------------------------------- monitors
class PingMonitor(threading.Thread):
    def __init__(self, ip):
        super().__init__(daemon=True)
        self.ip = ip
        self.samples = deque(maxlen=PING_HISTORY)
        self.lock = threading.Lock()

    def run(self):
        while True:
            t0 = time.monotonic()
            rtt = icmp_ping(self.ip)
            with self.lock:
                self.samples.append(rtt)
            time.sleep(max(0.2, PING_INTERVAL - (time.monotonic() - t0)))

    def stats(self):
        with self.lock:
            s = list(self.samples)
        if not s:
            return None
        ok = [x for x in s if x is not None]
        return {
            "last": s[-1],
            "avg": sum(ok) / len(ok) if ok else None,
            "loss": 100 * (len(s) - len(ok)) / len(s),
            "jitter": (sum(abs(a - b) for a, b in zip(ok, ok[1:])) / (len(ok) - 1)) if len(ok) > 1 else 0,
            "samples": s,
        }


class WarpMonitor(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.state = "checking"
        self.wake = threading.Event()

    def run(self):
        while True:
            self.state = self.read()
            self.wake.wait(15)
            self.wake.clear()

    def read(self):
        if not WARP_CLI.exists():
            return "missing"
        try:
            out = run_hidden([str(WARP_CLI), "--accept-tos", "status"]).stdout
        except Exception:
            return "error"
        if "Connected" in out:
            return "connected"
        if "Connecting" in out:
            return "connecting"
        return "off"

    def toggle(self):
        action = "disconnect" if self.state in ("connected", "connecting") else "connect"
        self.state = "waiting"

        def work():
            try:
                run_hidden([str(WARP_CLI), "--accept-tos", action])
            except Exception:
                pass
            time.sleep(3)
            self.wake.set()
        threading.Thread(target=work, daemon=True).start()


# ---------------------------------------------------------------- API exposed to the HTML
def window_size(data):
    """Saved window size (logical pixels), within limits."""
    size = data.get("size") or [WIN_W, WIN_H]
    return max(MIN_W, min(MAX_W, int(size[0]))), max(MIN_H, min(MAX_H, int(size[1])))


# how far the start is when each part begins, by the time the parts take right after a game update
PCT_STATS, PCT_DROPS, PCT_ICONS = 20, 50, 60


CLOSING_MARK = "L2AxisControlClosing"   # window property: this panel is ending


class Boot:
    """The panel while it starts: the window opens at once and shows how far the start is, instead of
    nothing at all until the lists of the game's files are ready (they are made again after every game
    update). A thread makes the Api; until then the interface can only ask for this."""
    METHODS = ("boot", "quit", "minimize_self")

    def __init__(self):
        self.data = load_data()
        self.api = self.window = None
        self.pct, self.step, self.failed = 0, "recipes", False

    def build(self):
        def progress(pct, step):
            self.pct, self.step = pct, step
        try:
            api = Api(progress)
        except Exception:
            log_error("start", traceback.format_exc())
            self.failed = True
            return
        api._window = self.window
        api._compact_rows = None   # the window comes out shorter than asked for: the first state gives the compact one its height
        self.api = api

    def boot(self):
        return {"ready": self.api is not None, "pct": self.pct, "step": self.step, "failed": self.failed,
                "lang": self.data.get("lang", "pt"), "scale": self.data.get("scale", 1.0), "compact": bool(self.data.get("compact"))}

    def quit(self):
        self.window.destroy()

    def minimize_self(self):
        self.window.minimize()

    def on_closing(self):
        """Mark the window, so a panel opened right now waits for this one to end instead of bringing
        its window back (a mark, not a new title: that would wait for the thread that is closing it)."""
        def cb(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == os.getpid() and window_title(hwnd) == "L2Axis Control":
                user32.SetPropW(wintypes.HWND(hwnd), CLOSING_MARK, wintypes.HANDLE(1))
            return True
        user32.EnumWindows(EnumWindowsProc(cb), 0)

    def on_closed(self):
        if self.api:
            self.api._on_main_closed()

    def end(self):
        """The window is gone: end the program now. A normal end takes five more seconds, and even
        os._exit two (the .NET side is taken down first), and a panel opened meanwhile waits for it."""
        if self.api:
            self.api._lock.acquire(timeout=2)   # a save under way finishes
        clear_board_file()
        kernel32.TerminateProcess(wintypes.HANDLE(-1), 0)   # -1: this process
        os._exit(0)


class Api:
    def __init__(self, progress=lambda pct, step: None):
        """`progress(percent, step)`: told before each part that takes time (see Boot)."""
        self._data = load_data()
        renamed = any([slot_name_from_login(self._data, i) for i in range(len(self._data["slots"]))])
        self._lock = threading.RLock()
        self._slot_pid = [None] * len(self._data["slots"])
        self._slot_start = [None] * len(self._data["slots"])
        self._pending = []  # (slot, launched_at, popen_pid)
        self._known = set()
        self._windows = {}
        self._vote_ready = {}
        self._timer_fired = set()
        self._alerts = []
        self._window = None
        self._watch = ClientWatch()
        self._worldmap = WorldMap()
        self._map_db = _load_map_db()
        self._zones = None
        self._spoil = self._spoil_h5 = None
        self._spoil_ver = -1
        self._srv = ServerDB()  # the server's Alt+B Database, as far as the player has looked at it
        self._client_names = {}  # item names read from the client for items only the server lists
        self._board_points = load_board_teleports(self._data.get("board_points"))
        self._side_open, self._side_shift = False, 0
        if renamed:
            self._save()
        self._bars, self._bars_at, self._bar_armed = {}, {}, {}
        self._bar_hist, self._shown_at = {}, {}  # recent good readings; when a window came back on screen
        self._world_seen = {}  # pid with no log of its own -> when its status window was last read
        self._gone_slot = {}
        self._last_watch = {}
        self._event_live = {}           # event key -> {"state", "at", "start"} from the announcements
        self._event_reminded = set()    # (event key, start) already announced ahead of time
        self._announces = deque(maxlen=30)
        self._chat = ChatReader(self._chat_hwnd, self._on_announcement)
        self._events_seen = 0.0  # last time the Events tab was on screen
        self._chat.wanted = lambda: self._data.get("event_alerts", True) or time.time() - self._events_seen < 60
        self._chat.start()
        self._flows = LoginFlows(lambda: self._data.get("lang", "pt"))
        self._flows.on_focus = self.focus   # a click on a row of the notice brings that client to the front
        self._hotkey = PanelHotkey(self._toggle_shown)
        if self._data.get("hotkey") in HOTKEYS:
            self._hotkey.choose(self._data["hotkey"])
        self._had_window = [False] * len(self._data["slots"])
        self._autologin_slots = set()  # slots opened by the panel that should log in by themselves
        self._login_lock = threading.Lock()  # one automatic login at a time
        self._ping = PingMonitor(SERVER_IP)
        self._ping.start()
        self._warp = WarpMonitor()
        self._warp.start()
        self._boss_alerted = set()
        try:
            self._boss_db = build_boss_db()
        except Exception:
            log_error("boss_db", traceback.format_exc())
            self._boss_db = {}
        progress(5, "recipes")
        try:
            db = build_recipe_db()
            self._recipes = RecipeBook(db) if db else None
        except Exception:
            log_error("recipe_db", traceback.format_exc())
            self._recipes = None
        progress(PCT_STATS, "stats")
        try:
            self._stats = build_stats_db()
        except Exception:
            log_error("stats_db", traceback.format_exc())
            self._stats = None
        progress(PCT_DROPS, "drops")
        self._icons = IconStore()
        self._drops = DropBook()
        self._items = _load_items_db()
        if self._recipes:
            self._recipes.add_npc_recipes(self._items)
            self._recipes.add_masterwork_recipes(self._items)
            self._recipes.add_obtain_entries(self._stats, self._items)
            progress(PCT_ICONS, "icons")
            try:
                in_client = set(self._icons._icon_map()) or None
            except Exception:
                in_client = None
            self._recipes.add_accessory_entries(self._items, in_client)
        progress(95, "end")
        self._board = BoardWatcher(self._on_board_rows, self._on_board_teleports, self._srv.add)
        self._board.start()
        self._adopt_running()

    # -------------------------------------------------- util
    def _save(self):
        tmp = DATA_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, DATA_FILE)

    def _check_bars(self, watch):
        """Read CP/HP/MP of the clients in game (window not minimized) and warn once per event:
        dead, HP low, MP low. The warning re-arms when the bar is back up.
        A single picture can be wrong (a window half drawn while it is restored, or covered by
        another one), so a warning needs the same reading several times in a row.
        The bars are read for the panel to show them, whether or not the warnings are on.
        The game keeps two logs: from the third client on there is none to say that the character
        entered the world. For those, a status window that can be read is what says so; with
        nothing read for a while the panel goes back to not knowing (no "inWorld" at all)."""
        alerts = self._data.get("bar_alerts", True)
        now = time.time()
        for i, pid in enumerate(self._slot_pid):
            st = watch.get(pid) if pid else None
            blind = bool(st) and "inWorld" not in st and st.get("net") == "game"
            if not st or not (st.get("inWorld") or blind):
                if pid:
                    self._bar_hist.pop(pid, None)
                    self._world_seen.pop(pid, None)
                continue

            def still_there():
                """Nothing can be read now (minimized, just restored): what was last seen stands."""
                if blind and pid in self._world_seen:
                    self._world_seen[pid] = now
                    st["inWorld"] = True

            hwnd = self._windows.get(pid)
            if not hwnd or user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
                # minimized: nothing to read. Start over when it comes back
                self._shown_at.pop(pid, None)
                self._bar_hist.pop(pid, None)
                self._bars[pid] = st["bars"] = None
                still_there()
                continue
            if now - self._shown_at.setdefault(pid, now) < 5:
                st["bars"] = None  # just restored: the first pictures can be half drawn
                still_there()
                continue
            fresh = now - self._bars_at.get(pid, 0) >= 1.5
            if fresh:
                self._bars_at[pid] = now
                cap = capture_status(hwnd)
                self._bars[pid] = parse_bars(cap[0], cap[1]) if cap else None
            bars = st["bars"] = self._bars.get(pid)
            if blind:
                if bars:
                    self._world_seen[pid] = now
                if now - self._world_seen.get(pid, 0) <= 15:
                    st["inWorld"] = True
                else:
                    self._world_seen.pop(pid, None)
            if not fresh:
                continue
            hist = self._bar_hist.setdefault(pid, deque(maxlen=4))
            if not bars:
                hist.clear()
                continue
            if not alerts:
                continue
            hist.append((now, bars))
            recent = list(hist)
            name = self._data["slots"][i]
            armed = self._bar_armed.setdefault(pid, {"dead": True, "hp": True, "mp": True})

            def seen(cond, n, span=0.0):
                """cond held in the last n readings, over at least span seconds."""
                last_n = recent[-n:]
                return len(last_n) == n and all(cond(x) for _, x in last_n) and last_n[-1][0] - last_n[0][0] >= span

            def steady(key, n):
                vals = [x[key] for _, x in recent[-n:]]
                return max(vals) - min(vals) <= 2

            dead = lambda x: x["hp"] == 0 and (x["mp"] > 0 or x["cp"] > 0)  # all three empty = not a real reading
            if seen(dead, 3, 2.9) and steady("mp", 3) and steady("cp", 3):  # a dead character does not regenerate
                if armed["dead"]:
                    armed["dead"] = False
                    self._alert("dead", si=i, slot=name)
                    self._flows.set(i, name, "f_dead", "fail")
                    self._keep_bar_picture(name, cap, recent)
            elif bars["hp"] > 5:
                armed["dead"] = True
            hp_low = self._data.get("hp_alert", 30)
            if seen(lambda x: 0 < x["hp"] < hp_low, 2) and armed["hp"]:
                armed["hp"] = False
                self._alert("hpLow", si=i, slot=name, pct=bars["hp"])
            elif bars["hp"] >= min(100, hp_low + 20):
                armed["hp"] = True
            if seen(lambda x: x["mp"] < 10 and x["hp"] > 0, 2) and armed["mp"]:
                armed["mp"] = False
                self._alert("mpLow", si=i, slot=name, pct=bars["mp"])
            elif bars["mp"] >= 30:
                armed["mp"] = True

    @staticmethod
    def _keep_bar_picture(slot, cap, recent):
        """What was read when a death was announced: diag/dead_<slot>_<time>.bmp (the last 20 are kept)."""
        try:
            folder = APP_DIR / "diag"
            folder.mkdir(exist_ok=True)
            safe = re.sub(r"[^A-Za-z0-9_-]", "_", slot)[:24] or "slot"
            save_bmp(folder / f"dead_{safe}_{time.strftime('%Y%m%d_%H%M%S')}.bmp", *cap)
            for old in sorted(folder.glob("dead_*.bmp"))[:-20]:
                old.unlink()
            log_error("bars", f"death alert {slot}: " + ", ".join(f"{x['cp']}/{x['hp']}/{x['mp']}" for _, x in recent))
        except OSError:
            pass

    def _chat_hwnd(self):
        """A client in game whose window is not minimized (any one: announcements are global)."""
        for pid in self._slot_pid:
            st = self._last_watch.get(pid) if pid else None
            hwnd = self._windows.get(pid) if pid else None
            if st and st.get("inWorld") and hwnd and not user32.IsIconic(hwnd):
                return hwnd
        return None

    def _on_announcement(self, text, at):
        with self._lock:
            self._announces.append({"t": at, "text": text})
            # "server shutdown/restart in N minutes": that is the new restart time
            m = re.search(r"(shut ?down|restart|reboot)\D{0,40}?(\d+)\s*(second|minute|min|sec)", text.lower())
            if m:
                self._data["restart_at"] = at + int(m.group(2)) * (1 if m.group(3).startswith("sec") else 60)
                self._data.pop("event_seen", None)  # the spawn cycle starts over after a restart
                self._save()
            res = parse_announcement(text, at)
            if not res:
                return
            key, state, start = res
            prev = self._event_live.get(key) or {}
            if state == "info" and prev:
                return
            self._event_live[key] = {"state": state, "at": at, "start": start or prev.get("start")}
            ev = next(e for e in SERVER_EVENTS if e["key"] == key)
            if state == "started" and "restart" in ev:  # learn when it spawns
                self._data.setdefault("event_seen", {})[key] = at
                self._save()
            if state in ("reg", "started") and prev.get("state") != state and self._event_wanted(key):
                self._alert("evReg" if state == "reg" else "evStart", name=ev["name"])

    def _event_wanted(self, key):
        """Does the player want the alerts of this event? All of them, until one bell is turned off."""
        keys = self._data.get("event_keys")
        return self._data.get("event_alerts", True) and (keys is None or key in keys)

    def event_alert(self, key, on):
        """Turn the alerts of one event on or off (its bell on the Events page)."""
        known = [e["key"] for e in SERVER_EVENTS]
        if key not in known:
            return False
        with self._lock:
            keys = set(known if self._data.get("event_keys") is None else self._data["event_keys"])
            (keys.add if on else keys.discard)(key)
            self._data["event_keys"] = [k for k in known if k in keys]
            if on:
                self._data["event_alerts"] = True  # a bell turned on means alerts are wanted
            self._save()
        return True

    def _events_state(self):
        """The server's events with their last and next start and whether the player wants their
        alerts; an event whose start is known ahead is announced before it (when its registration
        opens, or 10 minutes before)."""
        now, out = time.time(), []
        for e in SERVER_EVENTS:
            last, nxt = event_times(e, self._data.get("restart_at"), seen=self._data.get("event_seen", {}).get(e["key"]))
            wanted = self._event_wanted(e["key"])
            lead = max(10, e.get("reg", 0)) * 60
            if wanted and nxt and 0 < nxt - now <= lead and (e["key"], round(nxt / 60)) not in self._event_reminded:
                self._event_reminded.add((e["key"], round(nxt / 60)))
                self._alert("evSoon", name=e["name"], min=max(1, round((nxt - now) / 60)))
            out.append({"key": e["key"], "name": e["name"], "drops": e["drops"], "last": last, "next": nxt,
                        "kind": "chat" if e.get("chat") else "restart" if "restart" in e else "timed",
                        "dur": e.get("dur", 120 if "weekly" in e else 30), "reg": e.get("reg", 0), "alert": wanted})
        return out

    def _check_restart(self, when):
        """Every client dropped at once: a server restart, unless it is this PC's internet."""
        server = any(icmp_ping(SERVER_IP) is not None for _ in range(3))
        internet = any(icmp_ping(ip) is not None for ip in ("1.1.1.1", "8.8.8.8"))
        if not server and internet:
            with self._lock:
                self._data["restart_at"] = when
                self._data.pop("event_seen", None)
                self._save()

    def _alert(self, key, si=None, **args):
        """Alerts are sent as a code + parameters; the interface translates them. `si`: the place in
        the list of the account it is about, so the notice can bring that client to the front and
        the ticks after the sound say which one it is."""
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
        if si is not None:
            args["si"] = si
            if self._data.get("alert_ticks", True):
                threading.Thread(target=slot_ticks, args=(si + 1,), daemon=True).start()
        self._alerts.append({"k": key, **args})

    def _hwnd(self, i):
        pid = self._slot_pid[i]
        return self._windows.get(pid) if pid else None

    def _adopt_running(self):
        """Clients already open when the panel starts go back to their own slots: the slot saved for
        that process (same pid and start time), else the slot named in its window title
        ("Name - Lineage II", set by the panel), else the first free one."""
        pids = list_l2_pids()
        saved = self._data.get("running") or {}
        wins = main_windows_by_pid()

        def take(i, pid):
            self._slot_pid[i] = pid
            self._slot_start[i] = process_created(pid) or time.time()

        left = []
        for pid in pids:
            created = process_created(pid)
            slot = next((int(k) for k, v in saved.items()
                         if v and v[0] == pid and created and v[1] and abs(v[1] - created) < 2), None)
            if slot is not None and slot < len(self._slot_pid) and not self._slot_pid[slot]:
                take(slot, pid)
            else:
                left.append(pid)
        for pid in list(left):
            title = window_title(wins[pid]) if wins.get(pid) else ""
            if title.endswith(" - Lineage II"):
                name = title[:-len(" - Lineage II")]
                slot = next((i for i, n in enumerate(self._data["slots"]) if n == name and not self._slot_pid[i]), None)
                generic = GENERIC_SLOT.match(name)
                if slot is None and generic:  # titled "Conta 4" before the slot took its login as name
                    k = int(re.search(r"\d+", name).group()) - 1
                    slot = k if 0 <= k < len(self._slot_pid) and not self._slot_pid[k] else None
                if slot is not None:
                    take(slot, pid)
                    left.remove(pid)
        for pid in left:
            free = next((i for i in range(len(self._slot_pid)) if not self._slot_pid[i]), None)
            if free is not None:
                take(free, pid)
        self._known.update(pids)
        self._remember_running()

    def _remember_running(self):
        """Which client process belongs to which slot, saved so that a restart of the panel
        puts every open client back in its own slot. Written only when it changes."""
        if self._slot_pid == getattr(self, "_running_saved", None):
            return
        self._running_saved = list(self._slot_pid)
        self._data["running"] = {str(i): [p, process_created(p)] for i, p in enumerate(self._slot_pid) if p}
        self._save()

    def _refresh_clients(self):
        pids = list_l2_pids()
        alive = set(pids)
        self._windows = main_windows_by_pid()
        now = time.time()
        for i in range(len(self._slot_pid)):
            if self._slot_pid[i] and self._slot_pid[i] not in alive:
                self._gone_slot[self._slot_pid[i]] = i
                self._slot_pid[i] = self._slot_start[i] = None
        # l2.exe may relaunch itself: a new process goes to the oldest pending slot
        self._pending = [p for p in self._pending if now - p[1] < 90]
        bound = set(self._slot_pid)
        for pid in pids:
            if pid in bound:
                continue
            match = next((p for p in self._pending if p[2] == pid), None)
            if not match and pid not in self._known and self._pending:
                match = self._pending[0]
            if match:
                self._pending.remove(match)
                self._slot_pid[match[0]] = pid
                self._slot_start[match[0]] = now
                bound.add(pid)
        self._known = alive
        self._remember_running()

        mons = monitors()
        watch, dropped = self._watch.poll([p for p in self._slot_pid if p])
        for pid in self._watch.crashed:
            k = self._gone_slot.get(pid)
            if k is not None and k < len(self._data["slots"]):
                self._alert("crashed", si=k, slot=self._data["slots"][k])
                self._flows.set(k, self._data["slots"][k], "f_crash", "fail")
        self._gone_slot = {}
        self._check_bars(watch)
        self._last_watch = watch
        # every client in game lost the connection at the same time: the server went down
        in_game = [p for p in self._slot_pid if p and (self._last_watch.get(p) or {}).get("net") == "game"]
        if dropped and len(dropped) >= max(1, len(in_game)) and len(dropped) >= 2:
            threading.Thread(target=self._check_restart, args=(time.time(),), daemon=True).start()
        for pid in dropped:
            k = self._slot_pid.index(pid)
            self._alert("disconnected", si=k, slot=self._data["slots"][k])
            self._flows.set(k, self._data["slots"][k], "f_dc", "fail")
        slots = []
        for i in range(len(self._slot_pid)):
            pid = self._slot_pid[i]
            hwnd = self._windows.get(pid) if pid else None
            if hwnd and not self._had_window[i] and i in self._autologin_slots:
                self._autologin_slots.discard(i)
                self._schedule_login(i, pid, self._data["login_delay"])
            self._had_window[i] = bool(hwnd)
            if hwnd and self._data["rename_windows"]:
                want = f"{self._data['slots'][i]} - Lineage II"
                if window_title(hwnd) != want:
                    user32.SetWindowTextW(hwnd, want)
            slots.append({
                "name": self._data["slots"][i],
                "pid": pid,
                "window": bool(hwnd),
                "pending": any(p[0] == i for p in self._pending),
                "ram": process_memory_mb(pid) if pid else None,
                "uptime": now - self._slot_start[i] if pid else None,
                "account": self._account_info(i),
                "monitor": monitor_of(hwnd, mons) if hwnd and not user32.IsIconic(hwnd) else None,
                **(watch.get(pid) or {}),
            })
        external = [p for p in pids if p not in bound]
        return slots, external, len(pids)

    def _launch(self, i):
        if self._slot_pid[i] or any(p[0] == i for p in self._pending) or not L2_EXE.exists():
            return False
        try:
            pid = launch_l2()
        except OSError as exc:
            self._alert("launchFail", slot=self._data["slots"][i], err=str(exc))
            return False
        self._pending.append((i, time.time(), pid))
        acc = self._data["accounts"].get(str(i))
        if acc and acc.get("auto") and acc.get("pwd"):
            self._autologin_slots.add(i)
        return True

    # -------------------------------------------------- accounts
    def _account_info(self, i):
        acc = self._data["accounts"].get(str(i)) or {}
        return {"login": acc.get("login", ""), "hasPassword": bool(acc.get("pwd")),
                "auto": bool(acc.get("auto")), "enter": bool(acc.get("enter"))}

    def _schedule_login(self, i, pid, delay):
        """Log in as soon as each screen is really there, by looking at the client's window:
        type the login when the "Log In" button shows, press Enter when "Confirm" (server list)
        shows, and, if the account is set to enter the game, Enter again when "Start" shows.
        Works with the window in the background or covered, for several clients at once.
        If the login screen is never recognised (another interface skin, say), it falls back to
        waiting for the client to finish loading."""
        hwnd_of = lambda: self._hwnd(i)
        alive = lambda: self._slot_pid[i] == pid
        name = self._data["slots"][i] if i < len(self._data["slots"]) else f"#{i + 1}"

        def press_until_gone(anchor, pos, timeout=40):
            """Press the button (Enter, then a click on it) until its screen goes away. Checking
            the screen is cheap, so keep trying instead of giving up after one go."""
            deadline, tries = time.time() + timeout, 0
            while time.time() < deadline and alive():
                hwnd = hwnd_of()
                if not hwnd:
                    return False
                if tries % 2 == 0:
                    post_key(hwnd, VK_RETURN)
                else:
                    post_click(hwnd, *pos)
                tries += 1
                for _ in range(4):  # ~2 s to react
                    time.sleep(0.5)
                    hwnd = hwnd_of()
                    now = find_anchor(hwnd, anchor) if hwnd else None
                    if not now:
                        return True
                    pos = now
            return False

        def work():
            current = ["wait"]

            def step(key, state="run"):
                current[0] = key
                self._flows.set(i, name, key, state)
            _typing.paused = lambda on: self._flows.set(i, name, "held" if on else current[0], "run")
            step("wait")
            if wait_for_anchor(hwnd_of, "login", alive, timeout=max(60, float(delay) + 90)):
                time.sleep(0.4)
            else:
                if not alive():
                    return step("f_closed", "fail")
                step("fallback")
                if wait_until_idle(pid, timeout=60) is False:
                    return step("f_closed", "fail")
            if not alive():
                return step("f_closed", "fail")
            step("typing")
            res = self.fill_login(i)
            if res != "ok":
                return step("f_closed" if res == "noWindow" else "f_account", "fail")
            enter = bool((self._data["accounts"].get(str(i)) or {}).get("enter"))
            if not (enter or self._data.get("to_charselect", True)):
                return step("done_login", "ok")
            # server list, with the server already selected: Confirm
            step("server")
            pos = wait_for_anchor(hwnd_of, "confirm", alive, timeout=45)
            if not pos:
                return step("f_closed" if not alive() else "f_server", "fail")
            if not press_until_gone("confirm", pos):
                return step("f_closed" if not alive() else "f_server", "fail")
            # character selection, with the last character played selected: Start
            step("charsel")
            pos = wait_for_anchor(hwnd_of, "start", alive, timeout=90)
            if not pos:
                return step("f_closed" if not alive() else "f_charsel", "fail")
            if not enter:
                return step("done_sel", "ok")
            step("start")
            time.sleep(0.8)
            if press_until_gone("start", pos):
                # the client log says when the character is really in the world (first 2 clients)
                for _ in range(40):
                    st = self._last_watch.get(pid) or {}
                    if st.get("inWorld") or "inWorld" not in st:
                        break
                    time.sleep(1)
                return step("done_game", "ok")
            step("f_closed" if not alive() else "f_start", "fail")
        threading.Thread(target=work, daemon=True).start()

    # -------------------------------------------------- bosses
    def _on_board_rows(self, rows, details, captured_at):
        with self._lock:
            bosses = self._data["bosses"]
            for bid, det in details.items():
                if bid in bosses:
                    bosses[bid].update(det, hpAt=captured_at)
            for bid, name, kind, status, secs in rows:
                b = bosses.get(bid) or {"fav": kind == "epic"}
                if b.get("updated", 0) > captured_at:
                    continue
                b.update(name=name, type=kind, status=status, updated=captured_at,
                         respawn=captured_at + secs if secs is not None else None)
                bosses[bid] = b
                self._boss_alerted.discard(bid)
            self._save()

    def boss_route(self, boss_id, start=None, board_tp=None):
        """Fastest way to a boss. `start`: a town; default = where an account in game is."""
        b = self._boss_info(str(boss_id))
        if not b.get("x") and not b.get("y"):
            return None
        return self.route_to(b["x"], b["y"], b.get("z"), b.get("zone"), start, board_tp)

    def route_to(self, x, y, z=None, zone=None, start=None, board_tp=None):
        """Fastest way to any point (a boss, a spoil spot)."""
        if not start:
            regions = [(self._last_watch.get(p) or {}).get("region") for p in self._slot_pid if p]
            start = next((r for r in regions if r in self._map_db.get("towns", {})), None)
        if board_tp is not None:
            self._data["board_tp"] = bool(board_tp)
            self._save()
        x, y = float(x), float(y)
        z = None if z is None else float(z)
        dungeon = inside_at(x, y, z) or next((n for n in INSIDES if _map_key(n) == _map_key(zone)), None)
        board_tp = self._data.get("board_tp", True)
        inside_tp = dungeon and board_tp and next(
            (p for p in self._board_points if inside_at(p["x"], p["y"], p.get("z")) == dungeon), None)
        if inside_tp:
            # the server's Alt+B board drops the player inside the dungeon: nothing else to do
            towns = self._map_db.get("towns", {})
            start = start if start in towns else "Giran"
            ex, ey, _ez = INSIDES[dungeon]  # drawn at the entrance: the inside is not under it
            route = {"start": start, "startXY": towns.get(start), "walk": 0, "time": 0, "price": 0,
                     "steps": [{"kind": "board", "from": start, "to": inside_tp["name"], "price": 0, "x": ex, "y": ey},
                               {"kind": "inside", "zone": dungeon}]}
        else:
            if dungeon:  # walk to the entrance; a Gatekeeper Ziggurat there takes the player into a Seven Signs dungeon
                (x, y, z), zone = map(float, INSIDES[dungeon]), dungeon
            route = boss_route(self._map_db, start or "Giran", x, y, board_tp, self._board_points, z, zone)
            if dungeon:
                route["steps"].append({"kind": "enter" if dungeon in SS_DUNGEONS else "enterIn", "zone": dungeon})
        inner = inner_map_name(dungeon or zone)
        return {**route, "boardTp": self._data.get("board_tp", True),
                "inner": {"zone": inner, "maps": len(INNER_MAPS[inner]), "inside": bool(dungeon)} if inner else None}

    def open_inner_map(self, zone, part=0):
        """Open the map of the inside of a dungeon in the browser (only the fixed list above)."""
        name = inner_map_name(zone)
        if name:
            files = INNER_MAPS[name]
            webbrowser.open(INNER_MAP_BASE + files[max(0, min(len(files) - 1, int(part)))])

    def events_viewed(self):
        """The Events tab is on screen: keep reading the announcements."""
        self._events_seen = time.time()

    def spoil_db(self):
        """Monsters, what they drop and give by spoil and where they spawn: the official lists
        (data/h5_db.json) with what the player has seen in the server's Alt+B Database on top."""
        with self._lock:
            if self._spoil is not None and self._spoil_ver == self._srv.version:
                return self._spoil
            if self._spoil_h5 is None:
                base = self._drops.mob_base()
                for m in base["mobs"].values():
                    for sp in m["spots"]:
                        fl = tower_floor(sp[0], sp[1], sp[2])
                        if fl:
                            m["floor"] = fl
                    self._move_spots_to_entrances(m)
                self._spoil_h5 = json.dumps(base)  # kept as text: each new server page starts from a fresh copy
            self._spoil_ver = self._srv.version
            self._spoil = json.loads(self._spoil_h5)
            try:
                self._add_server_spoils(self._spoil)
            except Exception:
                log_error("server_db", traceback.format_exc())
            self._classify_spoil_items()
            return self._spoil

    def _known_item_names(self, wanted=()):
        """Item names from the panel's lists; ids still unknown are read from the client (itemname-e.dat)."""
        names = {}
        names.update(self._drops.names)
        if self._stats:
            names.update({k: v["name"] for k, v in self._stats["items"].items()})
        if self._recipes:
            names.update({str(k): v for k, v in self._recipes.names.items()})
        names.update(self._client_names)
        missing = [int(i) for i in wanted if str(i) not in names and str(i).isdigit()]
        if missing and (GAME_DIR / "itemname-e.dat").exists():
            try:
                found = _item_names(l2_decrypt413(GAME_DIR / "itemname-e.dat"), missing)
            except Exception:
                log_error("server_db", traceback.format_exc())
                found = {}
            for i in missing:  # remembered even when not found, so the file is read once per id
                self._client_names[str(i)] = found.get(i) or f"#{i}"
            names.update(self._client_names)
        return names

    def _server_mob(self, sp, npc, info):
        """Key of a monster of the server in the spoil list, added when the spoil list does not have it:
        with its official area when High Five has it (as a monster without spoils), else as a server one."""
        m = sp["mobs"].get(npc)
        name = info.get("name")
        if m is not None and (not name or same_mob(name, m["name"])
                              or (info.get("level") == m["level"] and like_mob(name, m["name"]))):
            return npc
        key = npc if m is None else "s" + npc  # an official id used by the server for another monster
        if key not in sp["mobs"]:
            # in High Five under this id, or under its name (the server gives some monsters new ids)
            h5, sure = self._drops.twin(None if m is not None else npc, name, info.get("level"))
            sp["mobs"][key] = {"name": name or (h5 or {}).get("name") or f"#{npc}",
                               "level": info.get("level") or (h5 or {}).get("level", 0),
                               "area": h5.get("area") if h5 and sure else None,
                               "spots": [list(s) for s in h5.get("spots", ())] if h5 and sure else [],
                               "spoil": [], "drop": []}
            if h5 is None:
                sp["mobs"][key]["custom"] = True
            elif sure:
                for s in sp["mobs"][key]["spots"]:
                    fl = tower_floor(s[0], s[1], s[2])
                    if fl:
                        sp["mobs"][key]["floor"] = fl
                self._move_spots_to_entrances(sp["mobs"][key])
        return key

    def _add_server_spoils(self, sp):
        """The server's drop and spoil lists on top of the official ones: a complete list replaces
        the official one, a partial list corrects the monsters it shows. Entries from the server
        have a 5th value (1)."""
        with self._srv.lock:
            srv = json.loads(json.dumps(self._srv.db))
            summary = self._srv.summary()
        names = self._known_item_names(list(srv["items"]) + [e["item"] for e in summary["log"]])
        mobs = srv["mobs"]
        holders = {}   # (kind, item id) -> the official monsters that have it
        for mid, m in sp["mobs"].items():
            for kind in ("spoil", "drop"):
                for e in m[kind]:
                    holders.setdefault((kind, str(e[0])), []).append(mid)
        for iid, it in srv["items"].items():
            seen = False
            for kind in ("spoil", "drop"):
                rows = [(k.split(":")[0], r) for k, r in it.get("rows", {}).items() if k.split("#")[0].endswith(":" + kind)]
                complete = server_db_complete(it, kind)
                if not rows and not complete:
                    continue
                seen = True
                if complete:
                    for mid in holders.get((kind, iid), ()):
                        sp["mobs"][mid][kind] = [e for e in sp["mobs"][mid][kind] if str(e[0]) != iid or len(e) > 4]
                for npc, r in rows:
                    m = sp["mobs"][self._server_mob(sp, npc, mobs.get(npc, {}))]
                    m[kind] = [e for e in m[kind] if str(e[0]) != iid or len(e) > 4]
                    m[kind].append([int(iid), r["chance"], r["min"], r["max"], 1])
            if not seen:
                continue
            if iid not in sp["items"]:
                sp["items"][iid] = {"name": it.get("name") or names.get(iid) or f"#{iid}", "kind": ""}
            sp["items"][iid]["srv"] = {
                "complete": server_db_complete(it, "spoil"), "completeDrop": server_db_complete(it, "drop"),
                "pages": len(it.get("pages", {})), "last": it.get("last"), "spoils": it.get("spoils"), "drops": it.get("drops"),
                "seen": max([r["seen"] for r in it.get("rows", {}).values()] + [it.get("seen", 0)])}
        # what the server says about the monsters themselves (from its cards and searches)
        names_in = {m["name"].lower() for m in sp["mobs"].values()}
        for npc, info in sorted(mobs.items(), key=lambda x: "stats" not in x[1]):  # the one with a card first
            if (info.get("spoils") or info.get("drops")) and info.get("name") and info["name"].lower() not in names_in \
                    and npc not in sp["mobs"]:
                self._server_mob(sp, npc, info)
                names_in.add(info["name"].lower())
        for npc, info in mobs.items():
            m = sp["mobs"].get(npc)
            if m is not None and (same_mob(info.get("name"), m["name"])
                                  or (info.get("level") == m["level"] and like_mob(info.get("name"), m["name"]))):
                if info.get("level"):
                    m["level"] = info["level"]  # the server's level (some differ from High Five)
                m["srv"] = {k: info[k] for k in ("aggro", "drops", "spoils", "seen") if k in info}
                st = info.get("stats", {})
                m["srv"].update({k: st[k] for k in ("hp", "pDef", "mDef", "exp") if k in st})
        sp["server"] = summary
        for e in sp["server"]["log"]:
            e["itemName"] = names.get(str(e["item"])) or srv["items"].get(str(e["item"]), {}).get("name") or f"#{e['item']}"
            e["npcName"] = mobs.get(str(e["npc"]), {}).get("name") or f"#{e['npc']}"

    @staticmethod
    def _move_spots_to_entrances(m):
        """Spawns inside a Seven Signs dungeon or another place of INSIDES: the area is that place
        and the spot is its entrance (the inside is far from it, often under another region or off
        the map, and only reachable from there)."""
        spots, inside = [], None
        for sp in m.get("spots", []):
            name = inside_at(sp[0], sp[1], sp[2])
            if not name:
                spots.append(sp)
                continue
            inside = inside or name
            ex, ey, ez = INSIDES[name]
            same = next((o for o in spots if o[:3] == [ex, ey, ez]), None)
            if same:
                same[3] += sp[3]
            else:
                spots.append([ex, ey, ez, sp[3]])
        if inside:
            spots.sort(key=lambda o: -o[3])
            m["spots"] = spots
            first = inside_at(*spots[0][:3]) or next((n for n, e in INSIDES.items() if list(e) == spots[0][:3]), None)
            if first:
                m["area"] = first
                m["inside"] = True

    def _classify_spoil_items(self):
        """Category and grade of each spoil item, from the recipes of the player's client:
        recipe (grade of what it makes, success rate), part (used only for one or two pieces of gear),
        intermediate (a material that is also crafted), basic material, enchant, gear, dye, other."""
        # real client recipes only (the book also holds NPC / masterwork / drop entries)
        recipes = [r for r in (self._recipes.recipes.values() if self._recipes else [])
                   if r.get("id", 0) < 1_000_000 and r.get("recipeItem") and r.get("mats")]
        gear = (self._stats or {}).get("items", {})
        by_item = {r["recipeItem"]: r for r in recipes}
        crafted = {r["product"] for r in recipes}
        used_in = {}
        for r in recipes:
            for mat, _n in r["mats"]:
                used_in.setdefault(mat, []).append(r["product"])
        level_grade = lambda lv: 0 if lv <= 3 else 1 if lv == 4 else 2 if lv <= 6 else 3 if lv == 7 else 4 if lv == 8 else 5
        for iid, it in self._spoil.get("items", {}).items():
            i, kind, name = int(iid), it.get("kind", ""), it.get("name", "")
            grade = None
            r = by_item.get(i)
            if r or kind == "recipe":
                cat = "recipe"
                if r:
                    g = gear.get(str(r["product"]), {}).get("grade")
                    # shots and other non-gear products say their grade in the name: "(S-Grade)", "(S)", "Spiritshot S"
                    gm = re.search(r"\((S|A|B|C|D)(?:-Grade)?\)|(?:shot|Shot) (S|A|B|C|D)\b", name)
                    if g is None and gm:
                        g = "-DCBAS".index(gm.group(1) or gm.group(2))
                    grade = g if g is not None else level_grade(r.get("level", 0))
                    it["rate"] = r.get("rate")
            elif kind.startswith(("scrl_enchant", "bless_scrl_enchant")) or re.match(r"^(Blessed )?Scroll:.*Enchant", name):
                cat = "enchant"
            elif kind in ("weapon", "armor") or str(i) in gear:
                cat = "gear"
                grade = gear.get(str(i), {}).get("grade")
            elif kind == "dye":
                cat = "dye"
            elif kind == "material" or (not kind and i in used_in):
                uses = used_in.get(i, [])
                if uses and len(set(uses)) <= 2 and all(str(u) in gear for u in uses):
                    cat = "part"
                    grade = max(gear[str(u)].get("grade", 0) for u in uses)
                elif i in crafted:
                    cat = "craft"
                else:
                    cat = "material"
            else:
                cat = "other"
            it["cat"] = cat
            if grade is not None:
                it["grade"] = grade

    def map_info(self):
        if not self._worldmap.ready:
            threading.Thread(target=self._worldmap.build, daemon=True).start()
        if self._zones is None:
            self._zones = load_hunting_zones()
        points = []
        for p in self._board_points:  # a teleport that lands inside such a place is drawn at its entrance too
            place = inside_at(p["x"], p["y"], p.get("z"))
            if place:
                ex, ey, ez = INSIDES[place]
                p = {**p, "x": ex, "y": ey, "z": ez}
            points.append(p)
        return {"ready": self._worldmap.ready, "x0": MAP_X0, "y0": MAP_Y0, "sx": MAP_SX, "sy": MAP_SY,
                "towns": self._map_db.get("towns", {}), "zones": self._zones, "points": points,
                "regions": [{"name": n, "x": x, "y": y} for n, x, y in MAP_REGIONS]}

    def _on_board_teleports(self, pts):
        """Teleport page opened in Alt+B: remember its destinations (they feed the routes)."""
        with self._lock:
            saved = {p["name"].lower(): p for p in self._data.get("board_points", [])}
            for p in pts:
                saved[p["name"].lower()] = p
            self._data["board_points"] = sorted(saved.values(), key=lambda p: p["name"])
            self._board_points = load_board_teleports(self._data["board_points"])
            self._save()

    def set_side(self, open_):
        """Open or close the side pane (the window grows to the right, or to the left at the screen edge)."""
        hwnd = self._own_hwnd()
        open_ = bool(open_)
        if not hwnd or open_ == self._side_open:
            return self._side_open
        try:
            scale = user32.GetDpiForWindow(hwnd) / 96.0
        except (AttributeError, OSError):
            scale = 1.0
        r = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        add = round(SIDE_W * scale) * (1 if open_ else -1)
        x = r.left
        if open_:
            mons = monitors()
            m = next((m for m in mons if m["x"] <= r.left < m["x"] + m["w"]), mons[0] if mons else None)
            if m and r.right + add > m["x"] + m["w"]:
                x = max(m["x"], r.left - add)  # no room on the right: grow to the left
            self._side_shift = r.left - x
        else:
            x = r.left + self._side_shift
            self._side_shift = 0
        user32.SetWindowPos(hwnd, None, x, r.top, r.right - r.left + add, r.bottom - r.top, 0x0004 | 0x0010)
        self._side_open = open_
        return open_

    def _boss_info(self, bid, name=None):
        """Level, place and lore of a boss: from the client's raid list; for a boss it does not list,
        from the official High Five data ("from": "h5"); for one that is not in High Five either, a
        boss of the server itself ("custom"), with the Alt+B teleport named after it as its place
        ("Ixion's Nest" for Ixion) and the level the server's Database showed."""
        db = self._boss_db.get(bid)
        if db and (db.get("level") or db.get("zone")):
            return db
        if name is None:
            name = self._data["bosses"].get(bid, {}).get("name")
        h5, sure = self._drops.twin(bid, name)
        if h5 and h5["type"] in BOSS_TYPES:
            out = {"level": h5["level"], "desc": "", "zone": h5.get("area") or "" if sure else "", "zoneLevel": 0, "from": "h5"}
            if sure and h5.get("spots"):
                out["x"], out["y"], out["z"] = h5["spots"][0][:3]
            return out
        out = {"custom": True}
        with self._srv.lock:
            level = self._srv.db["mobs"].get(bid, {}).get("level")
        if level:
            out["level"] = level
        low = (name or "").lower()
        lair = next((p for p in self._board_points if low and p["name"].lower().startswith(low + "'s ")), None)
        if lair:
            out.update({"x": lair["x"], "y": lair["y"], "z": lair["z"], "zone": lair["name"], "zoneLevel": 0, "lair": True})
        return out

    def _boss_list(self, now):
        out = []
        for bid, b in self._data["bosses"].items():
            remaining = b["respawn"] - now if b.get("respawn") else None
            if remaining is not None and remaining <= 0 and b.get("fav") and bid not in self._boss_alerted:
                self._boss_alerted.add(bid)
                if remaining > -60:
                    self._alert("bossSpawn", name=b["name"])
            db = self._boss_info(bid, b["name"])
            fl = tower_floor(db.get("x", 0), db.get("y", 0), db.get("z")) if db.get("x") or db.get("y") else None
            if fl:
                db = {**db, "zone": "Tower of Insolence", "floor": fl}
            place = inside_at(db["x"], db["y"], db.get("z")) if db.get("x") or db.get("y") else None
            if place:  # inside a place drawn elsewhere on the grid: its pin goes to the entrance
                ex, ey, ez = INSIDES[place]
                db = {**db, "x": ex, "y": ey, "z": ez, "zone": place, "inside": True}
            out.append({"id": bid, "name": b["name"], "type": b["type"], "status": b["status"],
                        "remaining": remaining, "respawnAt": b.get("respawn"), "fav": bool(b.get("fav")),
                        "age": now - b["updated"], "maxHp": b.get("maxHp"), "hp": b.get("hp"),
                        "hpAge": now - b["hpAt"] if b.get("hpAt") else None, **db})
        return out

    # -------------------------------------------------- craft
    def recipes_list(self):
        return self._recipes.top_tier(self._stats, self._items) if self._recipes else []

    def class_list(self):
        """Classes with what they can use, for the character filter."""
        return [{"name": n, "race": c[0], "role": c[1], "weapons": c[2], "armor": c[3], "offhand": c[4]}
                for n, c in CHAR_CLASSES.items()]

    def char_plan(self, cls):
        return self._recipes.char_plan(cls, self._stats, self._items) if self._recipes else None

    def recipe_tree(self, recipe_id, quantity, expand_all=True):
        return self._recipes.tree(recipe_id, quantity, bool(expand_all)) if self._recipes else None

    def item_sources(self, item_id):
        if not item_id:
            return None
        names = {}
        if self._recipes:
            names = {str(k): v for k, v in self._recipes.names.items()}
        if self._stats:
            names = {**{k: v["name"] for k, v in self._stats["items"].items()}, **names}
        out = self._drops.sources(item_id, names)
        srv = self._server_sources(item_id)
        if srv:
            out = out or {"name": names.get(str(item_id)) or f"#{item_id}", "drop": [], "spoil": [], "buy": [], "into": []}
            out["server"] = srv
        return out

    def _server_sources(self, item_id):
        """Who drops / spoils an item on the server, as its Alt+B Database showed it."""
        with self._srv.lock:
            rows, info = self._srv.item_rows(int(item_id))
            mobs = json.loads(json.dumps(self._srv.db["mobs"]))
        if not info:
            return None
        def row(npc, r):
            m = mobs.get(str(npc), {})
            h5, sure = self._drops.twin(npc, m.get("name"), m.get("level"))
            return {"id": str(npc), "npc": m.get("name") or (h5 or {}).get("name") or f"#{npc}",
                    "level": m.get("level") or (h5 or {}).get("level"),
                    "area": h5.get("area") if h5 and sure else None, "custom": h5 is None,
                    "boss": bool(h5) and h5["type"] in BOSS_TYPES,
                    "aggro": m["aggro"] if m.get("aggro") is not None else (bool(h5.get("aggro")) if h5 else None),
                    "placed": bool(h5 and sure and h5.get("spots")),
                    "chance": r["chance"], "min": r["min"], "max": r["max"]}
        return {**info, "drop": [row(n, r) for n, k, r in rows if k == "drop"],
                "spoil": [row(n, r) for n, k, r in rows if k == "spoil"]}

    def recipe_compare(self, recipe_id):
        return self._recipes.compare(recipe_id, self._stats, self._items) if self._recipes else None

    def board_reader(self, on):
        """Install or remove the Alt+B reader in interface.u (see BOARD_READERS)."""
        err = board_reader_set(bool(on))
        return {"ok": err is None, "error": err, "state": board_reader_state()}

    def wish(self, item_id, on):
        """Put an item on the wish list of the Drops page, or take it off. Returns the list."""
        with self._lock:
            wish = [int(i) for i in self._data.get("wish", [])]
            try:
                item_id = int(item_id)
            except (TypeError, ValueError):
                return wish
            if on and item_id not in wish and len(wish) < WISH_CAP:
                wish.append(item_id)
            elif not on and item_id in wish:
                wish.remove(item_id)
            self._data["wish"] = wish
            self._save()
            return wish

    def boss_fav(self, bid, fav):
        with self._lock:
            if bid in self._data["bosses"]:
                self._data["bosses"][bid]["fav"] = bool(fav)
                self._save()

    def boss_clear(self):
        with self._lock:
            self._data["bosses"] = {}
            self._save()

    # -------------------------------------------------- state (polled once per second by the interface)
    def get_state(self):
        try:
            state = self._get_state()
            if not getattr(self, "_ui_ok", False):
                self._ui_ok = True
                log_error("info", f"interface connected (admin={is_admin()})")
            return state
        except Exception:
            log_error("get_state", traceback.format_exc())
            raise

    def log_js(self, text):
        log_error("ui", str(text)[:2000])

    def _get_state(self):
        with self._lock:
            slots, external, running = self._refresh_clients()
            self._fit_compact()
            now = time.time()

            votes = []
            for key, name, url, main in VOTE_SITES:
                ts = self._data["votes"].get(key)
                rem = max(0, ts + VOTE_COOLDOWN - now) if ts else 0
                if rem == 0 and self._vote_ready.get(key) is False and main:
                    self._alert("voteReady", name=name)
                self._vote_ready[key] = rem == 0
                votes.append({"key": key, "name": name, "main": main, "remaining": rem})

            timers = []
            for t in sorted(self._data["timers"], key=lambda t: t["end"]):
                rem = t["end"] - now
                if rem <= 0 and t["id"] not in self._timer_fired:
                    self._timer_fired.add(t["id"])
                    if rem > -5:
                        self._alert("timerDone", name=t["name"])
                timers.append({"id": t["id"], "name": t["name"], "remaining": rem})

            bosses = self._boss_list(now)
            alerts, self._alerts = self._alerts, []
            mons = monitors()
            return {
                "slots": slots, "external": external, "running": running, "slotCap": SLOT_CAP,
                "monitors": [{k: m[k] for k in ("x", "y", "w", "h", "primary", "res")} for m in mons],
                # the game windows in the order the layout presets place them, and the monitor of each
                "wins": [{"slot": i, "monitor": None if user32.IsIconic(h) else monitor_of(h, mons)}
                         for i, h in self._client_windows(external)],
                "hwidLimit": HWID_LIMIT, "ping": self._ping.stats(), "pingHistory": PING_HISTORY,
                "server": SERVER_IP, "warp": self._warp.state, "votes": votes, "timers": timers,
                "alerts": alerts, "topmost": self._data["topmost"], "compact": self._data["compact"],
                "renameWindows": self._data["rename_windows"], "opacity": self._data["opacity"],
                "toCharselect": self._data.get("to_charselect", True),
                "restartAt": self._data.get("restart_at"),
                "barAlerts": self._data.get("bar_alerts", True),
                "alertTicks": self._data.get("alert_ticks", True),
                "groups": self._data.get("groups", []), "groupCap": GROUP_CAP,
                "idleOpacity": self._data.get("idle_opacity", 1.0),
                "hotkey": self._data.get("hotkey", ""), "hotkeyOk": self._hotkey.ok, "hotkeys": list(HOTKEYS),
                "wish": self._data.get("wish", []),
                "eventAlerts": self._data.get("event_alerts", True),
                "events": self._events_state(),
                "eventLive": self._event_live,
                "announces": list(self._announces)[-12:],
                "chatReading": self._chat.active,
                "scale": self._data.get("scale", 1.0), "char": self._data.get("char") or {},
                "loginDelay": self._data["login_delay"], "admin": is_admin(), "bosses": bosses, "boardReader": board_reader_state(),
                "lang": self._data["lang"], "bossView": self._data["boss_view"], "srvDb": self._srv.version,
                "gm": load_gm(), "round": getattr(self, "_round", False),
                "links": LINKS,
            }

    # -------------------------------------------------- clients
    def launch(self, i):
        with self._lock:
            return self._launch(int(i))

    def launch_many(self, slots):
        def work():
            for n, i in enumerate(slots):
                if n:
                    time.sleep(LAUNCH_SPACING)
                with self._lock:
                    self._launch(int(i))
        threading.Thread(target=work, daemon=True).start()

    def focus(self, i):
        h = self._hwnd(int(i))
        if h:
            focus_window(h)

    def minimize(self, i):
        h = self._hwnd(int(i))
        if h:
            user32.ShowWindow(h, SW_MINIMIZE)

    def close(self, i):
        pid = self._slot_pid[int(i)]
        if not pid:
            return
        h = self._hwnd(int(i))
        if h:
            user32.PostMessageW(h, WM_CLOSE, 0, 0)

        def ensure():  # if it does not close by itself within 8 s, kill the process
            time.sleep(8)
            if pid in list_l2_pids():
                terminate_pid(pid)
        threading.Thread(target=ensure, daemon=True).start()

    def close_all(self):
        for i in range(len(self._slot_pid)):
            self.close(i)
        bound = set(self._slot_pid)
        for pid in list_l2_pids():
            if pid not in bound and pid in self._windows:
                user32.PostMessageW(self._windows[pid], WM_CLOSE, 0, 0)

    def minimize_all(self):
        for pid in list_l2_pids():
            if pid in self._windows:
                user32.ShowWindow(self._windows[pid], SW_MINIMIZE)

    def _client_windows(self, external=None):
        """(slot, window) of every game window in slot order (slot 1 first), then the clients not
        opened from the panel (slot None). `external`: those clients' pids, when already known."""
        out = [(i, self._windows[p]) for i, p in enumerate(self._slot_pid) if p and p in self._windows]
        if external is None:
            bound = set(self._slot_pid)
            external = [p for p in list_l2_pids() if p not in bound]
        return out + [(None, self._windows[p]) for p in external if p in self._windows]

    def _client_hwnds(self):
        return [h for _i, h in self._client_windows()]

    def tile(self, target="all"):
        """target "all": split the clients over every monitor (slot order, primary monitor first)
        and arrange each monitor in a grid; a number: put them all on that monitor."""
        hwnds = self._client_hwnds()
        if not hwnds:
            return False
        mons = monitors()
        if target != "all":
            mons = [mons[int(target)]] if 0 <= int(target) < len(mons) else mons[:1]
        per = math.ceil(len(hwnds) / len(mons))
        groups = [hwnds[i * per:(i + 1) * per] for i in range(len(mons))]
        for area, group in zip(mons, groups):
            for hwnd, (x, y, w, h) in zip(group, grid(area, len(group))):
                user32.ShowWindow(hwnd, SW_RESTORE)
                user32.MoveWindow(hwnd, x, y, w, h, True)
        return True

    def arrange(self, plan):
        """A layout preset of the Clients tab: plan[k] is the monitor of the k-th game window (the
        order of _client_windows). Each monitor is split in an even grid (two windows side by side).
        False when the windows changed since the panel drew the preset (one opened or closed)."""
        hwnds = self._client_hwnds()
        mons = monitors()
        try:
            plan = [int(k) for k in plan]
        except (TypeError, ValueError):
            return False
        if not hwnds or len(plan) != len(hwnds) or any(not 0 <= k < len(mons) for k in plan):
            return False
        for k, area in enumerate(mons):
            group = [h for h, on in zip(hwnds, plan) if on == k]
            for hwnd, (x, y, w, h) in zip(group, grid(area, len(group))):
                user32.ShowWindow(hwnd, SW_RESTORE)
                user32.MoveWindow(hwnd, x, y, w, h, True)
        return True

    def save_layout(self):
        """Remember where each account's window is (slot by slot), on any monitor."""
        layout = {}
        for i, pid in enumerate(self._slot_pid):
            hwnd = self._windows.get(pid) if pid else None
            if hwnd and not user32.IsIconic(hwnd):
                r = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                layout[str(i)] = [r.left, r.top, r.right - r.left, r.bottom - r.top]
        with self._lock:
            self._data["layout"] = layout
            self._save()
        return len(layout)

    def restore_layout(self):
        layout = self._data.get("layout") or {}
        moved = 0
        for i, pid in enumerate(self._slot_pid):
            hwnd = self._windows.get(pid) if pid else None
            rect = layout.get(str(i))
            if hwnd and rect:
                user32.ShowWindow(hwnd, SW_RESTORE)
                user32.MoveWindow(hwnd, *rect, True)
                moved += 1
        return moved

    def move_to_monitor(self, i, target):
        """Send one account's window to a monitor: it joins the game windows already there and
        that monitor is re-arranged in a grid."""
        hwnd = self._hwnd(int(i))
        mons = monitors()
        target = int(target)
        if not hwnd or not 0 <= target < len(mons):
            return False
        others = [h for h in self._client_hwnds() if h != hwnd and not user32.IsIconic(h)
                  and monitor_of(h, mons) == target]
        group = others + [hwnd]
        for h, (x, y, w, hh) in zip(group, grid(mons[target], len(group))):
            user32.ShowWindow(h, SW_RESTORE)
            user32.MoveWindow(h, x, y, w, hh, True)
        return True

    def add_slot(self):
        with self._lock:
            if len(self._data["slots"]) >= SLOT_CAP:
                return False
            self._data["slots"].append(f"Account {len(self._data['slots']) + 1}")
            self._slot_pid.append(None)
            self._slot_start.append(None)
            self._had_window.append(False)
            self._save()
            return True

    # -------------------------------------------------- game chat colours
    def _sysmsg_original(self, data):
        """The message file as the game had it before the panel's first change (the kept copy),
        or `data` when there is none yet."""
        if SYSMSG_BACKUP.exists():
            try:
                return l2_decrypt413(SYSMSG_BACKUP)
            except (OSError, ValueError, zlib_error()):
                pass
        return data

    def chat_colors(self):
        """For each kind of message in the game's chat: its colour now, the game's own and the
        suggestion, sample lines (as the game has it and short), and for the alert kinds whether it
        shows on screen (and its sample there) and its sound ("orig": the game's own). Also whether the short lines are on, and whether
        the file from before the panel's changes is kept."""
        try:
            data = l2_decrypt413(SYSMSG)
            lay = sysmsg_layout(data)
            orig = self._sysmsg_original(data)
            olay = sysmsg_layout(orig)
        except (OSError, ValueError, zlib_error()):
            return {"ok": False}
        text = lambda d, ly, i, f: dat_string_at(d, ly[i][f]) if i in ly else ""
        # the language of the texts already in the game's file, else the one chosen for them
        lang = sysmsg_text_lang(data, lay) or self._text_lang()
        cats = []
        for k in CHAT_KINDS:
            o = next((lay[i]["color"] for i in k["ids"] if i in lay), None)
            if o is None:
                continue
            b, g, r = data[o], data[o + 1], data[o + 2]
            oo = next((olay[i]["color"] for i in k["ids"] if i in olay), None)
            ob, og, orr = (orig[oo], orig[oo + 1], orig[oo + 2]) if oo is not None else (b, g, r)
            sid, vals = k["sample"]
            original = text(orig, olay, sid, "msg")
            cat = {"key": k["key"], "color": f"#{r:02X}{g:02X}{b:02X}", "colorOrig": f"#{orr:02X}{og:02X}{ob:02X}",
                   "suggest": k["color"], "sampleOrig": fill_message(original, vals),
                   "sampleShort": {L: fill_message(SHORT_TEXT.get(sid, {}).get(L, original), vals) for L in TEXT_LANGS},
                   "screen": None, "sound": None}
            first = next((i for i in k.get("alert", []) if i in lay), None)
            if first is not None:
                cat["screen"] = struct.unpack_from("<I", data, lay[first]["look"])[0] != 0
                if k.get("places"):
                    at = struct.unpack_from("<I", data, lay[first]["look"])[0]
                    cat["places"] = list(SCREEN_PLACES)
                    cat["place"] = at if at in SCREEN_PLACES else SCREEN_PLACES[0]
                now = text(data, lay, first, "sound")
                cat["sound"] = "orig" if now == text(orig, olay, first, "sound") else now
                cat["soundSuggest"] = k["sound"]
                cat["soundOrig"] = text(orig, olay, first, "sound")
                cat["screenSample"] = {L: fill_message(SCREEN_TEXT[first].get(L, SCREEN_TEXT[first]["en"]), vals) for L in TEXT_LANGS}
            cats.append(cat)
        short_on = any(i in lay and i in olay and text(data, lay, i, "msg") != text(orig, olay, i, "msg")
                       for i in SHORT_TEXT)
        # texts written by an older panel or in another language: applying again updates them
        stale = any(i in lay and struct.unpack_from("<I", data, lay[i]["look"])[0] != 0
                    and text(data, lay, i, "text") != SCREEN_TEXT[i].get(lang, SCREEN_TEXT[i]["en"])
                    for k in CHAT_KINDS for i in k.get("alert", []))
        stale = stale or (short_on and any(i in lay and lang in t and text(data, lay, i, "msg") != t[lang]
                                           for i, t in SHORT_TEXT.items()))
        return {"ok": True, "cats": cats, "short": short_on, "stale": stale, "textLang": lang, "sounds": GAME_SOUNDS,
                "soundsFound": SOUNDS_DIR.is_dir(), "backup": SYSMSG_BACKUP.exists()}

    def play_game_sound(self, name):
        """Play one of the game's sounds (to choose the sound of an alert)."""
        if name not in GAME_SOUNDS:
            return False
        wav = game_sound_wav(name)
        if not wav:
            return False
        threading.Thread(target=lambda: winsound.PlaySound(wav, winsound.SND_MEMORY), daemon=True).start()
        return True

    def _text_lang(self):
        """The language chosen for the texts written into the game (the panel's, unless another)."""
        lang = self._data.get("chat_lang") or self._data.get("lang", "pt")
        return lang if lang in TEXT_LANGS else "en"

    def apply_chat_colors(self, colors, screen=None, sounds=None, short=None, text_lang=None, places=None):
        """Write into the game's message file: the chosen colours; for the alert kinds whether
        they also show in big letters at the top of the screen (`screen`: kind -> bool) and their
        sound (`sounds`: kind -> a name of GAME_SOUNDS, or "orig" for the game's own); and whether
        the common combat lines are short (`short`), with the short lines and the screen texts in
        `text_lang` (the panel's language when not given). `places`: kind -> where on the screen,
        for the kinds that are not shown at the top (one of SCREEN_PLACES). What is turned off
        gets the game's own text back. A copy of the file as it was before the panel's first
        change is kept, and the new file is read back before it replaces the old one. The game
        shows the changes the next time it starts."""
        wanted = {k: v for k, v in (colors or {}).items() if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v)}
        screen = {k: v for k, v in (screen or {}).items() if isinstance(v, bool)}
        sounds = {k: v for k, v in (sounds or {}).items() if v == "orig" or v in GAME_SOUNDS}
        places = {k: v for k, v in (places or {}).items() if v in SCREEN_PLACES}
        lang = text_lang if text_lang in TEXT_LANGS else self._text_lang()
        try:
            cur = l2_decrypt413(SYSMSG)
            lay = sysmsg_layout(cur)
            orig = self._sysmsg_original(cur)
            olay = sysmsg_layout(orig)
            data = bytearray(cur)
            changed, edits, expect = 0, {}, {}

            def put(i, field, value):  # a string field of message i, spliced in below
                edits[(i, field)] = (*lay[i][field], dat_string(value))
                expect[(i, field)] = value

            def original(i, field):
                return dat_string_at(orig, olay[i][field]) if i in olay else dat_string_at(cur, lay[i][field])

            for k in CHAT_KINDS:
                key = k["key"]
                if key in wanted:
                    r, g, b = (int(wanted[key][n:n + 2], 16) for n in (1, 3, 5))
                    for i in k["ids"]:
                        if i in lay:
                            o = lay[i]["color"]
                            data[o:o + 4] = bytes((b, g, r, 0xFF))
                            changed += 1
                for i in k.get("alert", []):
                    if i not in lay:
                        continue
                    if key in screen:
                        on = screen[key]
                        o = lay[i]["look"]
                        look = screen_look(places.get(key, SCREEN_PLACES[0])) if k.get("places") else SCREEN_LOOK
                        data[o:o + 20] = look if on else (orig[olay[i]["look"]:olay[i]["look"] + 20] if i in olay else bytes(20))
                        put(i, "text", SCREEN_TEXT[i].get(lang, SCREEN_TEXT[i]["en"]) if on else original(i, "text"))
                    if key in sounds:
                        put(i, "sound", original(i, "sound") if sounds[key] == "orig" else sounds[key])
            if isinstance(short, bool):
                for i, texts in SHORT_TEXT.items():
                    if i in lay:
                        put(i, "msg", texts[lang] if short and lang in texts else original(i, "msg"))
            # splice from the end of the file: the offsets before each edit stay right
            for start, end, raw in sorted(edits.values(), key=lambda e: e[0], reverse=True):
                data[start:end] = raw
            data = bytes(data)
            try:  # the new file still reads as a message file, with what was asked for
                lay2 = sysmsg_layout(data)
                for (i, field), value in expect.items():
                    if dat_string_at(data, lay2[i][field]) != value:
                        raise ValueError(i)
                for k in CHAT_KINDS:
                    for i in k.get("alert", []):
                        if k["key"] in screen and i in lay2:
                            if (struct.unpack_from("<I", data, lay2[i]["look"])[0] != 0) != (screen[k["key"]] or
                                                                                        struct.unpack_from("<I", orig, olay[i]["look"])[0] != 0):
                                raise ValueError(i)
            except (ValueError, IndexError, KeyError, struct.error):
                return {"ok": False, "error": "verify"}
            blob = l2_encrypt413(data)
            tmp = SYSMSG.with_suffix(".dat.tmp")
            tmp.write_bytes(blob)
            if l2_decrypt413(tmp) != data:  # never put a file the game could not read
                tmp.unlink()
                return {"ok": False, "error": "verify"}
            if not SYSMSG_BACKUP.exists():
                shutil.copy2(SYSMSG, SYSMSG_BACKUP)
            os.replace(tmp, SYSMSG)
        except PermissionError:
            return {"ok": False, "error": "locked"}
        except (OSError, ValueError, zlib_error()) as exc:
            log_error("chat colours", repr(exc))
            return {"ok": False, "error": "other"}
        with self._lock:
            self._data["chat_colors"] = wanted
            self._data["chat_screen"] = screen
            self._data["chat_sounds"] = sounds
            if isinstance(short, bool):
                self._data["chat_short"] = short
            if text_lang in TEXT_LANGS:
                self._data["chat_lang"] = text_lang
            self._save()
        return {"ok": True, "changed": changed}

    def restore_chat_colors(self):
        """Put back the message file as it was before the panel changed it."""
        if not SYSMSG_BACKUP.exists():
            return {"ok": False, "error": "nobackup"}
        try:
            shutil.copy2(SYSMSG_BACKUP, SYSMSG)
        except PermissionError:
            return {"ok": False, "error": "locked"}
        except OSError:
            return {"ok": False, "error": "other"}
        with self._lock:
            for k in ("chat_colors", "chat_screen", "chat_sounds", "chat_short", "chat_lang"):
                self._data.pop(k, None)
            self._save()
        return {"ok": True}

    # -------------------------------------------------- marked items (monster titles, item names)
    def _marks_sources(self):
        """For npcname-e.dat and itemname-e.dat: (current data, original data). The original is the
        kept copy; it is taken again from the game's file whenever that file is not the one the panel
        wrote last (first use, or the server's patcher replaced it), so it never brings back an old
        version."""
        written = self._data.get("marks_written", {})
        out = {}
        for key, path in (("npc", NPCNAME), ("item", ITEMNAME), ("npcgrp", NPCGRP), ("skillgrp", SKILLGRP),
                          ("skillname", SKILLNAME)):
            bk = game_backup(path)
            if not bk.exists() and file_sha(path) == written.get(key):
                raise FileNotFoundError("nobackup")  # the game's file has the panel's marks: never keep it as the original
            if not bk.exists() or file_sha(path) != written.get(key):
                shutil.copy2(path, bk)
                if key == "item":
                    self._items_cat = None
            out[key] = (l2_decrypt413(path), l2_decrypt413(bk))
        return out

    def _item_catalog(self):
        """item id -> (name, additional name) as the game has them (without the panel's marks)."""
        if getattr(self, "_items_cat", None) is None:
            src = game_backup(ITEMNAME) if game_backup(ITEMNAME).exists() else ITEMNAME
            lay = itemname_layout(l2_decrypt413(src))
            self._items_cat = {i: (v["name"], v["add"]) for i, v in lay.items()}
            applied = self._data.get("marks_applied")
            if src == ITEMNAME and applied and applied.get("tag"):  # no copy kept: take the panel's mark off
                mark = applied["tag"] + " "
                for m in applied.get("marks", []):
                    name, add = self._items_cat.get(m["id"], ("", ""))
                    if m.get("tag") and name.startswith(mark):
                        self._items_cat[m["id"]] = (name[len(mark):], add)
        return self._items_cat

    def _spoil_sources(self):
        """item id -> [(npc id, chance %, monster name)] of the monsters that give it by spoil."""
        out = {}
        for key, m in self.spoil_db()["mobs"].items():
            if not str(key).isdigit():
                continue
            for e in m.get("spoil", []):
                out.setdefault(int(e[0]), []).append((int(key), float(e[1] or 0), m.get("name", "")))
        return out

    @staticmethod
    def _spoil_sample(sources):
        """[monster name, chance] of the monster that gives the item most often, for the preview."""
        if not sources:
            return None
        _nid, ch, name = max(sources, key=lambda e: e[1])
        return [name, f"{ch:.3g}"]

    def _mob_info(self):
        """npc id -> {"spoil": [...], "drop": [...], "card": {"spoil": n, "drop": n} or None, "seen": t}: what the
        player has opened in Alt+B (the server's own rows), for the Spoil and Drop icons."""
        with self._srv.lock:
            db = json.loads(json.dumps(self._srv.db))
        try:
            cat = self._item_catalog()  # the game's names, without the panel's marks
        except (OSError, ValueError, zlib_error()):
            cat = {}
        out = {}
        for iid, it in db["items"].items():
            name = it.get("name") or cat.get(int(iid), (None,))[0] or f"#{iid}"
            for key, row in it.get("rows", {}).items():
                base = key.split("#")[0]
                npc, kind = base.split(":")[0], base.split(":")[-1]
                if not npc.isdigit() or kind not in ("spoil", "drop"):
                    continue
                e = out.setdefault(int(npc), {"spoil": [], "drop": [], "seen": 0})
                e[kind].append((name, float(row.get("chance") or 0), row.get("min") or 1, row.get("max") or 1))
                e["seen"] = max(e["seen"], row.get("seen") or 0)
        for npc, e in out.items():
            card = db["mobs"].get(str(npc), {})
            e["card"] = {"spoil": card["spoils"], "drop": card["drops"]} if "spoils" in card and "drops" in card else None
            e["name"] = card.get("name") or f"#{npc}"
        return out

    @staticmethod
    def _info_counts(mob_info):
        """npc id -> [spoil rows, drop rows] known: kept with each Apply, to say what Alt+B brought since."""
        return {str(npc): [len(e["spoil"]), len(e["drop"])] for npc, e in mob_info.items()}

    @staticmethod
    def _info_news(mob_info, before):
        """What the Alt+B pages brought since the last Apply: totals and the monsters that gained the most."""
        rows, new_mobs, grown, completed, lst = 0, 0, 0, 0, []
        for npc, e in mob_info.items():
            s_now, d_now = len(e["spoil"]), len(e["drop"])
            s_was, d_was = before.get(str(npc), [0, 0])
            ds, dd = max(0, s_now - s_was), max(0, d_now - d_was)
            if not (ds or dd):
                continue
            rows += ds + dd
            if str(npc) in before:
                grown += 1
            else:
                new_mobs += 1
            card = e["card"]
            if card and s_now >= card["spoil"] and d_now >= card["drop"] and (s_was < card["spoil"] or d_was < card["drop"]):
                completed += 1
            lst.append({"name": e["name"], "spoil": ds, "drop": dd, "s": s_now, "st": card and card["spoil"],
                        "d": d_now, "dt": card and card["drop"]})
        lst.sort(key=lambda x: (-(x["spoil"] + x["drop"]), x["name"]))
        return {"rows": rows, "mobs": new_mobs, "grown": grown, "complete": completed, "list": lst[:10],
                "more": max(0, len(lst) - 10)}

    def _mob_info_plan(self, lang):
        """The texts of the Spoil / Drop icons: {kind: {description: level}}, {npc: [(skill id, level)]}, and a
        signature of it all (to tell when Alt+B brought new rows)."""
        levels = {"spoil": {}, "drop": {}}
        per_npc = {}
        for npc, e in sorted(self._mob_info().items()):
            for kind in ("spoil", "drop"):
                if not e[kind]:
                    continue
                total = e["card"][kind] if e["card"] else None
                desc = info_description(e[kind], total, e["seen"], lang)
                lvl = levels[kind].setdefault(desc, len(levels[kind]) + 1)
                per_npc.setdefault(npc, []).append((INFO_SKILLS[kind][0], lvl))
        import hashlib
        sig = hashlib.sha1(json.dumps([lang, sorted(levels["spoil"]), sorted(levels["drop"]),
                                       sorted(per_npc.items())]).encode()).hexdigest()
        return levels, per_npc, sig

    def _info_files(self, npc_orig, grp_orig, nm_orig, lang):
        """npcgrp, skillgrp and skillname with the Spoil / Drop icons (from the game's own files)."""
        levels, per_npc, sig = self._mob_info_plan(lang)
        props = npcgrp_props(npc_orig)
        edits = []
        for nid, skills in per_npc.items():
            if nid in props:
                a, b, ps = props[nid]
                ps = ps + [v for pair in skills for v in pair]
                edits.append((a, b, compact_index(len(ps)) + struct.pack(f"<{len(ps)}I", *ps)))
        npc_new = splice(npc_orig, edits)
        recs, end = skillgrp_records(grp_orig)
        template = recs[INFO_TEMPLATE]
        grp_add = b"".join(skillgrp_bytes({**template, "sid": INFO_SKILLS[k][0], "lvl": lvl, "icon": INFO_SKILLS[k][1]})
                           for k in ("spoil", "drop") for lvl in levels[k].values())
        n_new = sum(len(v) for v in levels.values())
        grp_new = struct.pack("<I", struct.unpack_from("<I", grp_orig, 0)[0] + n_new) + grp_orig[4:end] + grp_add + grp_orig[end:]
        names, end = skillname_records(nm_orig)
        t = INFO_TEXT.get(lang, INFO_TEXT["en"])
        nm_add = b"".join(struct.pack("<II", INFO_SKILLS[k][0], lvl) + dat_string(t[k]) + dat_string(desc)
                          + dat_string("none") + dat_string("none")
                          for k in ("spoil", "drop") for desc, lvl in levels[k].items())
        nm_new = struct.pack("<I", struct.unpack_from("<I", nm_orig, 0)[0] + n_new) + nm_orig[4:end] + nm_add + nm_orig[end:]
        # read back: the same monsters, the new skills where asked
        props2 = npcgrp_props(npc_new)
        if len(props2) != len(props) or any(props2[n][2][-2 * len(sk):] != [v for p in sk for v in p]
                                            for n, sk in per_npc.items() if n in props):
            raise ValueError("verify")
        recs2, _e = skillgrp_records(grp_new)
        names2, _e = skillname_records(nm_new)
        if any((INFO_SKILLS[k][0], lvl) not in recs2 or (INFO_SKILLS[k][0], lvl) not in names2
               for k in ("spoil", "drop") for lvl in levels[k].values()):
            raise ValueError("verify")
        mobs = sum(1 for n in per_npc if n in props)
        return npc_new, grp_new, nm_new, sig, mobs

    def mark_search(self, q):
        """Items whose name holds `q`, for the list of marked items: the ones some monster gives
        by spoil first."""
        q = (q or "").strip().lower()
        if len(q) < 2:
            return []
        try:
            cat = self._item_catalog()
        except (OSError, ValueError, zlib_error()):
            return []
        src = self._spoil_sources()
        hits = []
        for iid, (name, add) in cat.items():
            low = name.lower()
            if q not in low or name.startswith("(Not In Use)") or name.startswith("Common Item - "):
                continue
            hits.append((not low.startswith(q), not src.get(iid), len(name), name, iid, add))
        hits.sort()
        return [{"id": h[4], "name": h[3], "add": h[5], "mobs": len(src.get(h[4], [])),
                 "sample": self._spoil_sample(src.get(h[4]))} for h in hits[:12]]

    def game_marks(self):
        """The marked items (with how many monsters give each by spoil), the mark and the title
        colour, and what is in the game's files now."""
        if not (NPCNAME.exists() and ITEMNAME.exists()):
            return {"ok": False}
        try:
            cat = self._item_catalog()
        except (OSError, ValueError, zlib_error()):
            return {"ok": False}
        src = self._spoil_sources()
        written = self._data.get("marks_written", {})
        in_game = bool(written) and file_sha(NPCNAME) == written.get("npc") and file_sha(ITEMNAME) == written.get("item")

        def full(ms):
            return [{"id": m["id"], "name": cat.get(m["id"], (f"#{m['id']}", ""))[0], "add": cat.get(m["id"], ("", ""))[1],
                     "mobs": len(src.get(m["id"], [])), "sample": self._spoil_sample(src.get(m["id"])),
                     "onMobs": bool(m.get("onMobs")), "tag": bool(m.get("tag"))}
                    for m in ms]
        applied = self._data.get("marks_applied") if in_game else None
        info_files = all(p.exists() for p in (NPCGRP, SKILLGRP, SKILLNAME))
        info_in_game = info_files and all(file_sha(p) == written.get(k) for k, p in
                                          (("npcgrp", NPCGRP), ("skillgrp", SKILLGRP), ("skillname", SKILLNAME)))
        mob_info = self._mob_info()
        _lv, plan, sig = self._mob_info_plan(self._text_lang())
        applied_info = self._data.get("info_applied") if info_in_game or not self._data.get("info_applied", {}).get("on") else None
        before = (applied_info or {}).get("counts")
        info = {"ok": info_files, "on": bool(self._data.get("info_on")), "sig": sig,
                "mobs": len(plan), "complete": sum(1 for e in mob_info.values() if e["card"] and
                                                   len(e["spoil"]) >= e["card"]["spoil"] and len(e["drop"]) >= e["card"]["drop"]),
                "applied": applied_info and {"on": applied_info.get("on"), "sig": applied_info.get("sig")},
                "news": self._info_news(mob_info, before) if before is not None else None}
        return {"ok": True, "info": info, "marks": full(self._data.get("marks", [])),
                "tag": self._data.get("marks_tag", MARK_TAG), "color": self._data.get("marks_color", MARK_COLOR),
                "applied": applied and {"marks": full(applied["marks"]), "tag": applied["tag"], "color": applied["color"]}}

    def apply_marks(self, marks, tag=MARK_TAG, color=MARK_COLOR, info=None):
        """Write the marked items into the game's files: the monsters that give one by spoil show it
        in their title (in `color`), and the items marked by name get `tag` before it and the top
        items' name colour. Everything else is the game's own. With `info`, each monster with rows opened in Alt+B also
        gets the Spoil and Drop icons (npcgrp, skillgrp, skillname); without, those files are the game's
        own. The game shows it the next time it starts."""
        try:
            marks = [{"id": int(m["id"]), "onMobs": bool(m.get("onMobs")), "tag": bool(m.get("tag"))}
                     for m in (marks or [])][:40]
        except (TypeError, ValueError, KeyError):
            return {"ok": False, "error": "other"}
        tag = re.sub(r"[\x00-\x1f]", "", str(tag or ""))[:8].strip()
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(color or "")):
            color = MARK_COLOR
        try:
            files = self._marks_sources()
            cat = self._item_catalog()
            src = self._spoil_sources()
            # monster titles
            npc_cur, npc_orig = files["npc"]
            lay = npcname_layout(npc_orig)
            per_mob = {}
            for m in marks:
                if m["onMobs"]:
                    for nid, ch, _name in src.get(m["id"], []):
                        per_mob.setdefault(nid, []).append((cat.get(m["id"], (f"#{m['id']}",))[0], ch))
            r, g, b = (int(color[k:k + 2], 16) for k in (1, 3, 5))
            npc_data = bytearray(npc_orig)
            edits, expect_npc = [], {}
            for nid, items in per_mob.items():
                if nid in lay:
                    title = mark_title(items)
                    o = lay[nid]["color"]
                    npc_data[o:o + 4] = bytes((b, g, r, 0xFF))
                    edits.append((*lay[nid]["span"], dat_string(title)))
                    expect_npc[nid] = title
            npc_new = splice(bytes(npc_data), edits)
            # item names
            item_cur, item_orig = files["item"]
            ilay = itemname_layout(item_orig)
            item_data = bytearray(item_orig)
            edits, expect_item = [], {}
            for m in marks:
                if m["tag"] and m["id"] in ilay:
                    v = ilay[m["id"]]
                    name = f"{tag} {v['name']}" if tag else v["name"]
                    struct.pack_into("<I", item_data, v["grade"], MARK_EPIC)
                    edits.append((*v["span"], dat_unicode(name)))
                    expect_item[m["id"]] = name
            item_new = splice(bytes(item_data), edits)
            # Spoil / Drop icons on monsters
            info = bool(self._data.get("info_on")) if info is None else bool(info)
            info_sig, info_mobs = None, 0
            grp_cur, grp_orig = files["npcgrp"]
            sg_cur, sg_orig = files["skillgrp"]
            sn_cur, sn_orig = files["skillname"]
            if info:
                grp_new, sg_new, sn_new, info_sig, info_mobs = self._info_files(grp_orig, sg_orig, sn_orig, self._text_lang())
            else:
                grp_new, sg_new, sn_new = grp_orig, sg_orig, sn_orig
            # read back: still the game's layout, with what was asked for
            try:
                lay2 = npcname_layout(npc_new)
                ilay2 = itemname_layout(item_new)
                if any(lay2[n]["title"] != t for n, t in expect_npc.items()) or \
                        any(ilay2[i]["name"] != t for i, t in expect_item.items()) or \
                        len(lay2) != len(lay) or len(ilay2) != len(ilay):
                    return {"ok": False, "error": "verify"}
            except (ValueError, KeyError, IndexError, struct.error, UnicodeDecodeError):
                return {"ok": False, "error": "verify"}
        except PermissionError:
            return {"ok": False, "error": "locked"}
        except ValueError as exc:
            if str(exc) == "verify":
                return {"ok": False, "error": "verify"}
            log_error("marks", repr(exc))
            return {"ok": False, "error": "other"}
        except FileNotFoundError as exc:
            if str(exc) == "nobackup":
                return {"ok": False, "error": "nobackup"}
            log_error("marks", repr(exc))
            return {"ok": False, "error": "other"}
        except (OSError, ValueError, zlib_error()) as exc:
            log_error("marks", repr(exc))
            return {"ok": False, "error": "other"}
        for path, new, cur in ((NPCNAME, npc_new, npc_cur), (ITEMNAME, item_new, item_cur), (NPCGRP, grp_new, grp_cur),
                               (SKILLGRP, sg_new, sg_cur), (SKILLNAME, sn_new, sn_cur)):
            if new != cur:
                err = write_game_dat(path, new)
                if err:
                    return {"ok": False, "error": err}
        with self._lock:
            self._data["marks"] = marks
            self._data["marks_tag"] = tag
            self._data["marks_color"] = color.upper()
            self._data["marks_applied"] = {"marks": marks, "tag": tag, "color": color.upper()}
            self._data["marks_written"] = {"npc": file_sha(NPCNAME), "item": file_sha(ITEMNAME), "npcgrp": file_sha(NPCGRP),
                                           "skillgrp": file_sha(SKILLGRP), "skillname": file_sha(SKILLNAME)}
            self._data["info_on"] = info
            self._data["info_applied"] = {"on": info, "sig": info_sig,
                                          "counts": self._info_counts(self._mob_info()) if info else {}}
            self._save()
        return {"ok": True, "mobs": len(expect_npc), "items": len(expect_item), "infoMobs": info_mobs}

    def save_marks_draft(self, marks, tag, color, info=None):
        """Keep the list being set up (not written to the game yet)."""
        try:
            marks = [{"id": int(m["id"]), "onMobs": bool(m.get("onMobs")), "tag": bool(m.get("tag"))} for m in (marks or [])][:40]
        except (TypeError, ValueError, KeyError):
            return False
        with self._lock:
            self._data["marks"] = marks
            self._data["marks_tag"] = re.sub(r"[\x00-\x1f]", "", str(tag or ""))[:8].strip()
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", str(color or "")):
                self._data["marks_color"] = color.upper()
            if isinstance(info, bool):
                self._data["info_on"] = info
            self._save()
        return True

    def swap_clients(self, i, j):
        """The open game of slot i really belongs to slot j (or the other way round): swap them.
        Only the running clients move; names, logins and settings stay with their slots."""
        i, j = int(i), int(j)
        with self._lock:
            n = len(self._slot_pid)
            if i == j or not (0 <= i < n and 0 <= j < n) or any(q[0] in (i, j) for q in self._pending):
                return False
            for lst in (self._slot_pid, self._slot_start, self._had_window):
                lst[i], lst[j] = lst[j], lst[i]
            self._remember_running()
            return True

    def move_slot(self, i, j):
        """Put account i where account j is in the list; the ones in between move one place. An
        account takes everything of its own along: name, saved login, saved window position and
        its open game."""
        i, j = int(i), int(j)
        with self._lock:
            n = len(self._data["slots"])
            if i == j or not (0 <= i < n and 0 <= j < n):
                return False
            order = list(range(n))          # order[new place] = old place
            order.insert(j, order.pop(i))
            new_of = {old: new for new, old in enumerate(order)}

            def remap(d):
                return {str(new_of[int(k)]) if k.isdigit() and int(k) in new_of else k: v for k, v in (d or {}).items()}

            self._data["slots"] = [self._data["slots"][o] for o in order]
            self._data["accounts"] = remap(self._data.get("accounts"))
            self._data["layout"] = remap(self._data.get("layout"))
            for g in self._data.get("groups", []):
                g["slots"] = sorted(new_of[x] for x in g["slots"] if x in new_of)
            for lst in (self._slot_pid, self._slot_start, self._had_window):
                lst[:] = [lst[o] for o in order]
            self._pending = [(new_of[s], at, pid) for s, at, pid in self._pending]
            self._autologin_slots = {new_of[s] for s in self._autologin_slots}
            self._gone_slot = {pid: new_of.get(s, s) for pid, s in self._gone_slot.items()}
            self._remember_running()
            self._save()
            return True

    def swap_windows(self, i, j):
        """The game windows of two accounts trade places on the screen (position and size)."""
        a, b = self._hwnd(int(i)), self._hwnd(int(j))
        if not a or not b or a == b:
            return False
        rects = []
        for h in (a, b):
            user32.ShowWindow(h, SW_RESTORE)
            r = wintypes.RECT()
            user32.GetWindowRect(h, ctypes.byref(r))
            rects.append(r)
        for h, r in ((a, rects[1]), (b, rects[0])):
            user32.MoveWindow(h, r.left, r.top, r.right - r.left, r.bottom - r.top, True)
        return True

    def group_save(self, index, name, slots):
        """Add a named group of accounts (index -1) or change one: the accounts opened together by
        the group's button. Returns the list of groups, or None when the name or the accounts
        are not valid."""
        name = " ".join(str(name or "").split())[:20]
        with self._lock:
            n = len(self._data["slots"])
            try:
                slots = sorted({int(x) for x in slots if 0 <= int(x) < n})
                index = int(index)
            except (TypeError, ValueError):
                return None
            groups = self._data.setdefault("groups", [])
            if not name or not slots or not -1 <= index < len(groups) or (index < 0 and len(groups) >= GROUP_CAP):
                return None
            if index < 0:
                groups.append({"name": name, "slots": slots})
            else:
                groups[index] = {"name": name, "slots": slots}
            self._save()
            return groups

    def group_delete(self, index):
        with self._lock:
            groups = self._data.get("groups", [])
            try:
                groups.pop(int(index))
            except (IndexError, TypeError, ValueError):
                return False
            self._save()
            return True

    def remove_slot(self, i):
        """Remove an account slot (its client must be closed). Later slots move up, with their
        saved login and window position."""
        i = int(i)
        with self._lock:
            n = len(self._data["slots"])
            if n <= 1 or not 0 <= i < n or self._slot_pid[i] or any(q[0] == i for q in self._pending):
                return False

            def shift(d):
                out = {}
                for k, v in (d or {}).items():
                    if k.isdigit() and int(k) != i:
                        out[str(int(k) - (int(k) > i))] = v
                    elif not k.isdigit():
                        out[k] = v
                return out

            self._data["slots"].pop(i)
            self._data["accounts"] = shift(self._data.get("accounts"))
            self._data["layout"] = shift(self._data.get("layout"))
            for g in self._data.get("groups", []):
                g["slots"] = [x - (x > i) for x in g["slots"] if x != i]
            self._data["groups"] = [g for g in self._data.get("groups", []) if g["slots"]]
            for lst in (self._slot_pid, self._slot_start, self._had_window):
                lst.pop(i)
            self._pending = [(s - (s > i), at, pid) for s, at, pid in self._pending]
            self._autologin_slots = {s - (s > i) for s in self._autologin_slots if s != i}
            self._save()
            return True

    def monitor_list(self):
        return [{"res": m["res"], "primary": m["primary"]} for m in monitors()]

    def rename(self, i, name):
        i = int(i)
        name = (name or "").strip()[:20] or f"Account {i + 1}"
        with self._lock:
            self._data["slots"][i] = name
            self._save()
        return name

    def get_account(self, i):
        return self._account_info(int(i))

    def set_account(self, i, login, password, auto, enter=False):
        """An empty password keeps the current one. The password is never sent back to the interface."""
        key = str(int(i))
        login = (login or "").strip()
        with self._lock:
            acc = self._data["accounts"].get(key, {})
            acc["login"] = login
            acc["auto"] = bool(auto)
            acc["enter"] = bool(enter)
            if password:
                acc["pwd"] = dpapi_encrypt(password)
            self._data["accounts"][key] = acc
            slot_name_from_login(self._data, int(i))
            self._save()
        return self._account_info(int(i))

    def clear_account(self, i):
        with self._lock:
            self._data["accounts"].pop(str(int(i)), None)
            self._save()

    def fill_login(self, i):
        """Fill in login and password on the login screen of this slot's client."""
        i = int(i)
        acc = self._data["accounts"].get(str(i))
        hwnd = self._hwnd(i)
        if not hwnd:
            return "noWindow"
        if not acc or not acc.get("login") or not acc.get("pwd"):
            return "noAccount"
        try:
            pwd = dpapi_decrypt(acc["pwd"])
        except OSError:
            return "badPassword"
        post_text(hwnd, acc["login"])
        post_key(hwnd, VK_TAB)
        post_text(hwnd, pwd)
        del pwd
        post_key(hwnd, VK_RETURN)
        return "ok"

    def set_login_delay(self, seconds):
        with self._lock:
            self._data["login_delay"] = max(3, min(120, int(float(seconds))))
            self._save()
        return self._data["login_delay"]

    # -------------------------------------------------- network
    def warp_toggle(self):
        self._warp.toggle()

    # -------------------------------------------------- votes
    def vote(self, key):
        site = next((s for s in VOTE_SITES if s[0] == key), None)
        if not site:
            return
        webbrowser.open(site[2])
        with self._lock:
            self._data["votes"][key] = time.time()
            self._save()

    def vote_set_ago(self, key, minutes):
        """The player voted outside the panel: start the 12 h timer from `minutes` ago."""
        if key not in {s[0] for s in VOTE_SITES}:
            return False
        minutes = max(0.0, min(VOTE_COOLDOWN / 60, float(minutes)))
        with self._lock:
            self._data["votes"][key] = time.time() - minutes * 60
            self._save()
        return True

    def vote_reset(self, key):
        with self._lock:
            self._data["votes"].pop(key, None)
            self._save()

    def vote_ready(self, main_only):
        now = time.time()
        keys = [s[0] for s in VOTE_SITES if (s[3] or not main_only)
                and now >= self._data["votes"].get(s[0], 0) + VOTE_COOLDOWN]

        def work():
            for k in keys:
                self.vote(k)
                time.sleep(0.7)
        threading.Thread(target=work, daemon=True).start()
        return len(keys)

    # -------------------------------------------------- timers
    def timer_add(self, name, minutes):
        minutes = float(minutes)
        if minutes <= 0:
            return
        with self._lock:
            self._data["timers"].append({"id": f"{time.time():.3f}", "name": (name or "Timer")[:24],
                                         "end": time.time() + minutes * 60})
            self._save()

    def timer_remove(self, tid):
        with self._lock:
            self._data["timers"] = [t for t in self._data["timers"] if t["id"] != tid]
            self._save()

    # -------------------------------------------------- links / window
    def open_link(self, url):
        gm = load_gm()
        allowed = {u for _, u in LINKS} | ({f"mailto:{gm['email']}"} if gm and gm["email"] else set())
        if url in allowed:
            webbrowser.open(url)

    def open_folder(self, key):
        if key in FOLDERS and FOLDERS[key].exists():
            os.startfile(FOLDERS[key])

    def set_option(self, key, value):
        with self._lock:
            if key == "topmost":
                self._data["topmost"] = bool(value)
                self._window.on_top = bool(value)
            elif key == "compact":
                self._data["compact"] = bool(value)
                w, h = self._size()
                self._compact_rows = sum(1 for p in self._slot_pid if p)
                self._window.resize(w, self._compact_height() if value else h)
            elif key == "eventAlerts":
                self._data["event_alerts"] = bool(value)
            elif key == "alertTicks":
                self._data["alert_ticks"] = bool(value)
            elif key == "barAlerts":
                self._data["bar_alerts"] = bool(value)
            elif key == "restartAt":
                self._data["restart_at"] = float(value) if value else None
            elif key == "renameWindows":
                self._data["rename_windows"] = bool(value)
            elif key == "toCharselect":
                self._data["to_charselect"] = bool(value)
            elif key == "bossView" and isinstance(value, dict):
                allowed = {"sort": ("respawn", "lvlAsc", "lvlDesc", "name")}
                view = {k: str(value.get(k, ""))[:8] for k in ("sort", "range", "min", "max")}
                if view["sort"] not in allowed["sort"]:
                    view["sort"] = "respawn"
                self._data["boss_view"] = view
            elif key == "lang" and value in ("pt", "en", "de", "es"):
                self._data["lang"] = value
            elif key == "opacity":
                self._data["opacity"] = max(0.5, min(1.0, float(value)))
                self._apply_opacity()
            elif key == "idleOpacity":
                self._data["idle_opacity"] = max(0.2, min(1.0, float(value)))
                self._idle_preview = time.monotonic() + 1.2   # show it while it is being chosen
                self._apply_opacity()
            elif key == "hotkey":
                self._data["hotkey"] = value if value in HOTKEYS else ""
                self._hotkey.choose(self._data["hotkey"])
            elif key == "char" and isinstance(value, dict):
                cls = value.get("cls") if value.get("cls") in CHAR_CLASSES else ""
                race = value.get("race") if value.get("race") in {c[0] for c in CHAR_CLASSES.values()} else ""
                self._data["char"] = {"race": race, "cls": cls, "only": bool(value.get("only", True))}
            elif key == "scale":
                self._data["scale"] = max(0.9, min(1.5, float(value)))
            self._save()

    def minimize_self(self):
        self._window.minimize()

    def quit(self):
        """The panel's own close button. Closing the window ends the program (_on_main_closed)."""
        self._window.destroy()

    def _on_main_closed(self):
        """The main window is gone, however it was closed (the panel's button, Alt+F4, "Close
        window" on the taskbar...): end the whole program. The alerts popup, even hidden, would
        keep it running with no window, and a panel opened later would find it and quit."""
        try:
            if self._flows._win:
                self._flows._win.destroy()
        except Exception:
            pass

        def force():  # whatever is left, end the process (clearing the Alt+B page first)
            clear_board_file()
            os._exit(0)
        timer = threading.Timer(3, force)
        timer.daemon = True  # a normal exit does not wait for it
        timer.start()

    def _own_hwnd(self):
        me = os.getpid()
        found = []

        def cb(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == me and user32.IsWindowVisible(hwnd) and window_title(hwnd) == "L2Axis Control":
                found.append(hwnd)
            return True
        user32.EnumWindows(EnumWindowsProc(cb), 0)
        return found[0] if found else None

    def _dress_window(self):
        """The last touches once the window exists: no system backdrop, round corners and the chosen opacity."""
        hwnd = self._own_hwnd()
        if not hwnd:
            return False

        def dwm(attribute, value):
            value = ctypes.c_int(value)
            try:
                return ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value), 4) == 0
            except (AttributeError, OSError):
                return False
        # pywebview asks Windows 11 for a system backdrop (#202020), which shows wherever the page has not
        # painted yet, as while the window is being resized. Without it there is nothing behind the page.
        dwm(38, 1)  # DWMWA_SYSTEMBACKDROP_TYPE: none
        # Windows 11 rounds the corners and draws the edge along them, in the panel's own color (0x00BBGGRR).
        # Windows 10 knows neither: the window stays square and the page draws the edge (html:not(.round)).
        self._round = dwm(33, 2)    # DWMWA_WINDOW_CORNER_PREFERENCE: round
        if self._round:
            dwm(34, 0x003E5C6A)     # DWMWA_BORDER_COLOR: #6a5c3e
        self._apply_opacity(hwnd)
        return True

    def _panel_hwnd(self):
        """The panel's own window, also while the show/hide key has it hidden."""
        hwnd = self._own_hwnd()
        if hwnd:
            self._main_hwnd = hwnd
            return hwnd
        hwnd = getattr(self, "_main_hwnd", None)
        return hwnd if hwnd and user32.IsWindow(hwnd) else None

    def _toggle_shown(self):
        """The show/hide key: hide the panel (it keeps running and warning), or bring it back as
        it was, without taking the keyboard from the game."""
        hwnd = self._panel_hwnd()
        if not hwnd:
            return
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 0)   # SW_HIDE
        else:
            user32.ShowWindow(hwnd, 4)   # SW_SHOWNOACTIVATE (also brings a minimized window back)

    def _alpha_target(self):
        """How opaque the window should be now (0..255): the chosen transparency, or the fainter
        one while the pointer is away from the panel (and for a moment after that one is moved,
        so it can be seen while choosing it with the pointer on the panel)."""
        opacity = max(0.5, min(1.0, float(self._data.get("opacity", 1.0))))
        idle = max(0.2, min(1.0, float(self._data.get("idle_opacity", 1.0))))
        if not getattr(self, "_hovered", True) or time.monotonic() < getattr(self, "_idle_preview", 0):
            opacity = min(opacity, idle)
        return int(round(255 * opacity))

    def _apply_opacity(self, hwnd=None, smooth=False):
        """Whole-window transparency (layered window alpha): the only kind WebView2 honours.
        `smooth`: go there in a few steps (the pointer came or went)."""
        hwnd = hwnd or self._panel_hwnd()
        if not hwnd:
            return
        ex = user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        if not ex & 0x80000:  # WS_EX_LAYERED
            user32.SetWindowLongW(hwnd, -20, ex | 0x80000)
        target = self._alpha_target()
        start = getattr(self, "_alpha", target)
        self._alpha = target
        if not smooth or start == target:
            user32.SetLayeredWindowAttributes(hwnd, 0, target, 2)  # LWA_ALPHA
            return

        def ramp():
            for k in range(1, 7):
                if self._alpha != target:   # the pointer changed its mind: the newer ramp wins
                    return
                user32.SetLayeredWindowAttributes(hwnd, 0, round(start + (target - start) * k / 6), 2)
                time.sleep(0.025)
        threading.Thread(target=ramp, daemon=True).start()

    def _pointer_over(self, hwnd, pt=None):
        """Is the pointer over the panel's window? None when Windows cannot tell (a UAC
        prompt or the lock screen has the desktop)."""
        if pt is None:
            pt = wintypes.POINT()
            if not user32.GetCursorPos(ctypes.byref(pt)):
                return None
        r = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return None
        return r.left <= pt.x < r.right and r.top <= pt.y < r.bottom

    def _watch_pointer(self):
        """Fainter while the pointer is away. Asks Windows where the pointer is a few times a
        second instead of waiting for the page's mouse events: those never came before the pointer
        had passed over the panel once, and the page also kept the panel opaque while it had the
        keyboard, so after a click on it nothing changed until another window was clicked."""
        away_since = None
        while True:
            time.sleep(0.15)
            try:
                hwnd = getattr(self, "_main_hwnd", None)
                if not hwnd or not user32.IsWindow(hwnd):
                    hwnd = self._panel_hwnd()
                if not hwnd or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                    away_since = None
                    continue
                if float(self._data.get("idle_opacity", 1.0)) >= 1.0 and getattr(self, "_alpha", None) == self._alpha_target():
                    away_since, self._hovered = None, True   # the option is off: nothing to fade
                    time.sleep(0.35)
                    continue
                over = self._pointer_over(hwnd)
                if over is False and user32.GetForegroundWindow() == hwnd and user32.GetAsyncKeyState(0x01) & 0x8000:
                    over = True   # a slider (or the window) dragged from the panel past its edge
                if over:
                    away_since, self._hovered = None, True
                elif over is False:
                    away_since = away_since or time.monotonic()
                    if time.monotonic() - away_since >= 0.6:   # leaving waits a little
                        self._hovered = False
                if self._alpha_target() != getattr(self, "_alpha", None):
                    self._apply_opacity(hwnd, smooth=True)
            except Exception:
                log_error("pointer", traceback.format_exc())
                time.sleep(5)

    def ui_ready(self):
        """Called by the interface once it is built: the last touches to the window."""
        def work():
            for _ in range(20):
                if self._dress_window():
                    return
                time.sleep(0.25)
        threading.Thread(target=work, daemon=True).start()
        if not getattr(self, "_pointer_watch", None):   # once, also when the page is reloaded
            self._pointer_watch = threading.Thread(target=self._watch_pointer, daemon=True)
            self._pointer_watch.start()

    def _size(self):
        """Saved window size (logical pixels), within limits."""
        return window_size(self._data)

    def _compact_height(self):
        """Height of the compact window: title and meters, plus a line per open client."""
        rows = sum(1 for p in self._slot_pid if p)
        return COMPACT_H + (rows * COMPACT_ROW + COMPACT_PAD if rows else 0)

    def _fit_compact(self):
        """The compact window follows the number of open clients (one line each)."""
        rows = sum(1 for p in self._slot_pid if p)
        if not self._data["compact"] or not self._window or rows == getattr(self, "_compact_rows", None):
            return
        self._compact_rows = rows
        self._window.resize(self._size()[0], self._compact_height())

    def resize_start(self, edge):
        """Resize from the right edge ("r"), bottom edge ("b") or corner ("rb") while the left
        button is held. Same approach as drag_start (works when the panel is elevated)."""
        hwnd = self._own_hwnd()
        if not hwnd or edge not in ("r", "b", "rb"):
            return False
        try:
            scale = user32.GetDpiForWindow(hwnd) / 96.0
        except (AttributeError, OSError):
            scale = 1.0
        compact = self._data["compact"]

        def work():
            pt = wintypes.POINT()
            r = wintypes.RECT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            x0, y0, w0, h0 = pt.x, pt.y, r.right - r.left, r.bottom - r.top
            # the real window is a bit smaller than the size it was created with: keep that offset so
            # the saved size reopens exactly as it was left
            want_w, want_h = self._size()
            off_w, off_h = want_w - w0 / scale, want_h - h0 / scale
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                user32.GetCursorPos(ctypes.byref(pt))
                w = w0 + (pt.x - x0 if "r" in edge else 0)
                h = h0 + (pt.y - y0 if "b" in edge and not compact else 0)
                side = round(SIDE_W * scale) if self._side_open else 0
                w = max(round(MIN_W * scale) + side, min(round(MAX_W * scale) + side, w))
                if not compact:
                    h = max(round(MIN_H * scale), min(round(MAX_H * scale), h))
                user32.SetWindowPos(hwnd, None, 0, 0, w, h, 0x0002 | 0x0004 | 0x0010)  # NOMOVE|NOZORDER|NOACTIVATE
                time.sleep(0.016)
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            with self._lock:
                old = self._size()
                self._data["size"] = [round((r.right - r.left) / scale + off_w),
                                      old[1] if compact else round((r.bottom - r.top) / scale + off_h)]
                self._save()
        threading.Thread(target=work, daemon=True).start()
        return True

    def drag_start(self):
        """Drag the window while the left button is held. Done through Windows: it does not
        depend on the pywebview JS bridge, which does not work when the panel is elevated."""
        hwnd = self._own_hwnd()
        if not hwnd:
            return False

        def work():
            pt = wintypes.POINT()
            r = wintypes.RECT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            dx, dy = pt.x - r.left, pt.y - r.top
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                user32.GetCursorPos(ctypes.byref(pt))
                user32.SetWindowPos(hwnd, None, pt.x - dx, pt.y - dy, 0, 0, 0x0001 | 0x0004 | 0x0010)
                time.sleep(0.008)
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            with self._lock:
                self._data["pos"] = [r.left, r.top]
                self._save()
        threading.Thread(target=work, daemon=True).start()
        return True


# ---------------------------------------------------------------- local server for the interface
def make_server(api, token, boot=None):
    """The interface talks to Python over local HTTP (127.0.0.1 + token) instead of the
    pywebview JS bridge, which never connects when the panel runs as administrator.
    With `boot` (see Boot) the server answers before there is an Api: then `api` is None."""
    methods = {n for n in dir(Api) if not n.startswith("_") and callable(getattr(Api, n))}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8", cache="no-store"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", cache)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in ("/", "/ui.html"):
                self._send(200, UI_FILE.read_bytes(), "text/html; charset=utf-8")
            elif path.startswith("/assets/") and path[8:] in ASSETS and (ASSETS_DIR / path[8:]).exists():
                self._send(200, (ASSETS_DIR / path[8:]).read_bytes(), "image/png")
            elif path == "/worldmap.png" and MAP_FILE.exists():
                self._send(200, MAP_FILE.read_bytes(), "image/png", "max-age=86400")
            elif re.fullmatch(r"/icon/\d{1,7}\.png", path):
                try:
                    png = (api or boot.api)._icons.png(int(path[6:-4]))
                except Exception:
                    log_error("icons", traceback.format_exc())
                    png = None
                if png:  # icons never change: let the browser keep them across re-renders
                    self._send(200, png, "image/png", "max-age=604800, immutable")
                else:
                    self._send(404, "{}")
            else:
                self._send(404, "{}")

        def do_POST(self):
            name = self.path.rsplit("/", 1)[-1]
            target = api or boot.api
            if boot and (name == "boot" or not target and name in Boot.METHODS):
                target = boot
            elif name not in methods:
                target, name = None, ""
            if self.headers.get("X-Token") != token or not self.path.startswith("/api/") or not name:
                self._send(403, "{}")
                return
            if not target:   # still starting
                self._send(503, "{}")
                return
            try:
                args = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"[]")
                result = getattr(target, name)(*args)
                self._send(200, json.dumps(result, ensure_ascii=False, default=str))
            except Exception as exc:
                if name == "quit" and isinstance(exc, ConnectionError):
                    return   # the window was gone before the answer, as it should
                log_error(f"api.{name}", traceback.format_exc())
                self._send(500, json.dumps({"error": "falhou"}))

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# The key that shows or hides the panel: choice in Options -> (modifiers, virtual key).
# Modifiers: Alt 1, Ctrl 2, Shift 4; 0x4000 = no repeat while held.
HOTKEYS = {
    "ctrl+alt+l": (0x4003, 0x4C),
    "ctrl+alt+space": (0x4003, 0x20),
    "ctrl+shift+f12": (0x4006, 0x7B),
    "pause": (0x4000, 0x13),
}


class PanelHotkey(threading.Thread):
    """One system-wide key for the panel (RegisterHotKey): Windows itself hands the key over when
    it is pressed. Nothing is watched, and nothing goes to the game."""

    def __init__(self, on_press):
        super().__init__(daemon=True)
        self._on = on_press
        self._want = ""
        self.ok = None          # None: no key asked for; True / False: Windows gave it or refused (in use)
        self._tid = None
        self._up = threading.Event()

    def choose(self, choice):
        self._want = choice if choice in HOTKEYS else ""
        if not self.is_alive():
            self.start()
            self._up.wait(2)
        else:
            user32.PostThreadMessageW(self._tid, 0x8000, 0, 0)  # WM_APP: the choice changed

    def run(self):
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)   # gives this thread its message queue
        self._tid = kernel32.GetCurrentThreadId()
        held = False

        def register():
            nonlocal held
            if held:
                user32.UnregisterHotKey(None, 1)
                held = False
            if self._want:
                mods, key = HOTKEYS[self._want]
                held = bool(user32.RegisterHotKey(None, 1, mods, key))
                self.ok = held
            else:
                self.ok = None
        register()
        self._up.set()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:      # WM_HOTKEY
                try:
                    self._on()
                except Exception:
                    log_error("hotkey", traceback.format_exc())
            elif msg.message == 0x8000:
                register()


def slot_ticks(n):
    """After the sound of an alert about a client: as many short ticks as that account's place in
    the list (1 to 5), so the ear knows which client it is."""
    time.sleep(0.45)
    for _ in range(max(1, min(5, n))):
        winsound.Beep(1245, 55)
        time.sleep(0.09)


# ---------------------------------------------------------------- login progress popup
FLOW_TEXT = {
    "pt": {"title": "L2Axis · Avisos", "wait": "Esperando a tela de login", "typing": "Digitando login",
           "held": "Esperando você soltar a janela",
           "server": "Confirmando o servidor", "charsel": "Esperando a seleção de personagem",
           "start": "Entrando no jogo", "done_sel": "Na seleção de personagem", "done_game": "No jogo",
           "done_login": "Login enviado", "f_closed": "O client foi fechado", "f_account": "Conta sem login/senha salvos",
           "f_login": "A tela de login não apareceu (janela minimizada?)",
           "f_server": "O login não passou: confira login e senha", "f_charsel": "A seleção de personagem não apareceu",
           "f_start": "Não consegui entrar no jogo", "fallback": "Tela não reconhecida, usando o modo antigo",
           "f_dc": "Caiu: perdeu a conexão com o servidor", "f_dead": "Morreu", "f_crash": "O client fechou sozinho (travou ou caiu)"},
    "en": {"title": "L2Axis · Alerts", "wait": "Waiting for the login screen", "typing": "Typing the login",
           "held": "Waiting for you to let go of the window",
           "server": "Confirming the server", "charsel": "Waiting for character selection",
           "start": "Entering the game", "done_sel": "At character selection", "done_game": "In game",
           "done_login": "Login sent", "f_closed": "The client was closed", "f_account": "No saved login/password",
           "f_login": "The login screen did not show up (window minimized?)",
           "f_server": "Login did not go through: check login and password",
           "f_charsel": "Character selection did not show up", "f_start": "Could not enter the game",
           "fallback": "Screen not recognised, using the old mode",
           "f_dc": "Dropped: lost the connection to the server", "f_dead": "Died", "f_crash": "The client closed by itself (crashed or dropped)"},
    "de": {"title": "L2Axis · Hinweise", "wait": "Warte auf den Login-Bildschirm", "typing": "Login wird eingegeben",
           "held": "Warte, bis du das Fenster loslässt",
           "server": "Server wird bestätigt", "charsel": "Warte auf die Charakterauswahl",
           "start": "Betrete das Spiel", "done_sel": "In der Charakterauswahl", "done_game": "Im Spiel",
           "done_login": "Login gesendet", "f_closed": "Der Client wurde geschlossen",
           "f_account": "Kein Login/Passwort gespeichert",
           "f_login": "Der Login-Bildschirm kam nicht (Fenster minimiert?)",
           "f_server": "Login fehlgeschlagen: Login und Passwort prüfen",
           "f_charsel": "Die Charakterauswahl kam nicht", "f_start": "Konnte das Spiel nicht betreten",
           "fallback": "Bildschirm nicht erkannt, alter Modus",
           "f_dc": "Getrennt: Verbindung zum Server verloren", "f_dead": "Gestorben", "f_crash": "Der Client hat sich selbst beendet (Absturz oder getrennt)"},
    "es": {"title": "L2Axis · Avisos", "wait": "Esperando la pantalla de login", "typing": "Escribiendo el login",
           "held": "Esperando a que sueltes la ventana",
           "server": "Confirmando el servidor", "charsel": "Esperando la selección de personaje",
           "start": "Entrando al juego", "done_sel": "En la selección de personaje", "done_game": "En el juego",
           "done_login": "Login enviado", "f_closed": "El cliente se cerró", "f_account": "Cuenta sin login/contraseña guardados",
           "f_login": "La pantalla de login no apareció (¿ventana minimizada?)",
           "f_server": "El login no pasó: revisa login y contraseña", "f_charsel": "La selección de personaje no apareció",
           "f_start": "No pude entrar al juego", "fallback": "Pantalla no reconocida, usando el modo anterior",
           "f_dc": "Desconectado: se perdió la conexión con el servidor", "f_dead": "Murió",
           "f_crash": "El cliente se cerró solo (se colgó o se cayó)"},
}

FLOW_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:#12100c;height:100%;font:13px 'Segoe UI',system-ui,sans-serif;color:#d9cfb4;overflow:hidden;user-select:none}
.box{margin:0;border:1px solid #6a5c3e;background:#12100c;padding:8px 10px;box-sizing:border-box;min-height:100vh}
.hd{display:flex;align-items:center;gap:8px;color:#f0cf7e;font:15px 'Palatino Linotype','Book Antiqua',Georgia,serif;margin-bottom:4px}
.hd span{flex:1}.x{cursor:pointer;color:#9c937c;font:12px 'Segoe UI',sans-serif;padding:2px 6px;border-radius:4px}.x:hover{color:#fff;background:#8a2e22}
.r{display:flex;align-items:center;gap:8px;padding:5px 0;border-top:1px solid #3a3226}
.r{cursor:pointer}.r:hover .n{color:#f0cf7e}.r:first-of-type{border-top:0}.n{font-weight:600;color:#f3e9cc;min-width:86px;max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.m{flex:1;color:#cbbf9f}.d{width:8px;height:8px;border-radius:50%;flex:none}
.run .d{background:#f0cf7e;animation:p 1s infinite}.ok .d{background:#7fd36b}.fail .d{background:#e45a4a}
.fail .m{color:#f08a7a}@keyframes p{50%{opacity:.3}}@media (prefers-reduced-motion:reduce){.run .d{animation:none}}
</style></head><body><div class="box"><div class="hd"><span id="t"></span><b class="x" onclick="pywebview.api.close()">&#10005;</b></div><div id="l"></div></div>
<script>function set(s){document.getElementById('t').textContent=s.title;
document.getElementById('l').innerHTML=s.rows.map(r=>'<div class="r '+r.state+'" onclick="pywebview.api.focus('+(+r.slot)+')"><i class="d"></i><span class="n"></span><span class="m"></span></div>').join('');
[...document.querySelectorAll('.r')].forEach((e,k)=>{e.querySelector('.n').textContent=s.rows[k].name;e.querySelector('.m').textContent=s.rows[k].msg;});
return Math.ceil(document.getElementById('l').getBoundingClientRect().bottom)+10;}
</script></body></html>"""


# ---------------------------------------------------------------- world map and routes
# The world map is the game's own radar map (SysTextures/L2_RadarMap.utx, 20 pieces of 1024 px in
# a 5 x 4 grid). It is NCSoft art: it is built from the player's client on first use and kept in
# icons/ (not in the repository). One full-size pixel = 128 game units and the map starts at the
# world square (11, 11); the cached image is half size (256 units per pixel).
MAP_FILE = ICON_DIR / "worldmap.png"
# Calibrated on ten town drawings (Talking Island ... Schuttgart): game units per pixel of the cached
# (half size) image, one value per axis, and the game coordinates of its top-left corner.
MAP_SX, MAP_SY = 261.26, 265.75
MAP_X0, MAP_Y0 = -318767, -261066
MAP_DB_FILE = APP_DIR / "data" / "map_db.json"
RUN_SPEED = 150                    # game units per second, a running character with a speed buff


class WorldMap:
    def __init__(self):
        self.ready = MAP_FILE.exists()
        self.building = False

    def build(self):
        """Decode the 20 pieces, keep one pixel in two, write a PNG. About 30 s, once."""
        if self.ready or self.building:
            return
        self.building = True
        try:
            from array import array
            pkg = _UPackage(_read_ver121(TEXTURE_DIR / "L2_RadarMap.utx"))
            half, cols, rows = 512, 5, 4
            W, H = half * cols, half * rows
            out = array("I", bytes(W * H * 4))
            for k in range(cols * rows):
                tex = pkg.texture(f"radarmap_{k + 1}")
                if not tex:
                    continue
                fmt, w, h, data = tex
                px = array("I", _decode_texture(fmt, w, h, data))
                ox, oy = (k % cols) * half, (k // cols) * half
                for y in range(half):
                    src = px[(2 * y) * w:(2 * y + 1) * w][::2]
                    o = (oy + y) * W + ox
                    out[o:o + half] = src
            ICON_DIR.mkdir(exist_ok=True)
            MAP_FILE.write_bytes(_png(W, H, out.tobytes()))
            self.ready = True
        except Exception:
            log_error("world map", traceback.format_exc())
        finally:
            self.building = False


def _load_map_db():
    try:
        return json.loads(MAP_DB_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"towns": {}, "teleports": []}


# ---------------------------------------------------------------- Alt+B teleports and tower floors
BOARD_TP_FILE = APP_DIR / "data" / "l2axis_teleports.json"
DEBUG_BOARD = False  # keep a local copy of the Alt+B teleport pages (to check the parser)
# big regions without one name in the client's area list (label shown when zoomed out)
MAP_REGIONS = [("Hellbound", 8000, 246000), ("Gracia · Seeds", -180000, 222000), ("Primeval Isle", 8480, -16000),
               ("Isle of Souls", -120000, 52000), ("Fantasy Isle", -60000, -50000)]
NECROPOLIS = {"pilgrims", "worship", "patriot's", "devotion", "martyrdom", "saint's", "disciple's", "sacrifice"}
CATACOMB = {"branded", "apostate", "witch", "forbidden path", "dark omens", "heretic"}
# Tower of Insolence: floor heights from the Alt+B floor teleports (1st floor = the ground entrance)
TOI = {"x": 114600, "y": 15800, "r": 7000,
       "floors": [(1, -5120), (2, -3609), (3, -2127), (4, -645), (5, 843), (6, 1947), (7, 2957), (8, 3967),
                  (9, 4977), (10, 5897), (11, 6760), (12, 7997), (13, 9100), (14, 10080)]}


def tower_floor(x, y, z):
    """Floor of the Tower of Insolence for a point inside it, else None."""
    if z is None or math.hypot(x - TOI["x"], y - TOI["y"]) > TOI["r"]:
        return None
    return min(TOI["floors"], key=lambda f: abs(f[1] - z))[0]


# Seven Signs catacombs and necropolises. The inside is not under the entrance: it is somewhere else
# and deeper (three catacombs are in a layer far south of the map). A player walks to the entrance
# and a Gatekeeper Ziggurat takes them in.
#   name (as in the client): entrance (client HuntingZone-e.dat), a point inside (datapack random_spawn_loc.sql)
SS_DUNGEONS = {
    "Necropolis of Sacrifice": ((-41184, 206752, -3357), (-41350, 209876, -5087)),
    "Necropolis of Devotion": ((-56064, 78720, -3011), (-52172, 78884, -4741)),
    "The Patriot's Necropolis": ((-25472, 77728, -3446), (-21657, 77164, -5173)),
    "The Pilgrim's Necropolis": ((45600, 126944, -3686), (45029, 123802, -5413)),
    "The Saint's Necropolis": ((79296, 209584, -3709), (83175, 208998, -5439)),
    "Necropolis of Worship": ((107514, 174329, -3704), (111337, 173804, -5439)),
    "Necropolis of Martyrdom": ((114496, 132416, -3101), (118343, 132578, -4831)),
    "The Disciple's Necropolis": ((168560, -17968, -3174), (172373, -17833, -4901)),
    "Catacomb of Dark Omens": ((-22480, 13872, -3174), (-19360, 13278, -4901)),
    "Catacomb of the Heretic": ((39232, 143568, -3651), (-53131, -250502, -7909)),
    "Catacomb of the Branded": ((43200, 170688, -3251), (46303, 170091, -4981)),
    "Catacomb of the Apostate": ((74672, 78032, -3398), (-20485, -251008, -8165)),
    "Catacomb of the Forbidden Path": ((110912, 84912, -4816), (12669, -248698, -9581)),
    "Catacomb of the Witch": ((136672, 79328, -3702), (140519, 79464, -5429)),
}
SS_REACH = 16000      # an inside spreads about this far from its reference point
SS_DEPTH = 800        # and stays this close to its height (the ground above is much higher)


# Other places built the same way: the inside is somewhere else on the grid (south of Hellbound,
# out at sea), so a monster's own coordinates point at nothing on the map. Name as the client writes
# it -> (the entrance: the client's hunting zone point, the box of the inside: x0, x1, y0, y1, z0, z1).
INTERIORS = {
    "The Pagan Temple": ((35630, -49748, -760), (-24500, -8500, -57500, -37000, -12500, -9500)),
    "Tower of Naia": ((16798, 244263, 11616), (-24000, -17000, 272000, 282000, -16000, -8000)),
    "Tully's Workshop": ((20886, 244088, 11062), (-17000, -10000, 272000, 282000, -16000, -8000)),
    "Steel Citadel": ((19714, 243420, -205), (12000, 20500, 276000, 284500, -10500, -7000)),
    "Elven Ruins": ((-112367, 234703, -3688), (41000, 48500, 242000, 250000, -7200, -6000)),
}
# name -> entrance, for every place with an inside of its own
INSIDES = {**{n: e for n, (e, _i) in SS_DUNGEONS.items()}, **{n: e for n, (e, _b) in INTERIORS.items()}}


def inside_at(x, y, z):
    """Name of the place a point is inside of (a Seven Signs dungeon or one of INTERIORS), else None."""
    if z is None:
        return None
    best = None
    for name, (_entrance, (ix, iy, iz)) in SS_DUNGEONS.items():
        d = math.hypot(x - ix, y - iy)
        if d <= SS_REACH and abs(z - iz) <= SS_DEPTH and (best is None or d < best[0]):
            best = (d, name)
    if best:
        return best[1]
    return next((name for name, (_e, (x0, x1, y0, y1, z0, z1)) in INTERIORS.items()
                 if x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1), None)


# Maps of the inside of dungeons, drawn by the L2J.RU database (https://l2j.ru/highfive/index.php?p=10).
# Only opened in the browser when the player asks; nothing is copied into the panel.
INNER_MAP_BASE = "https://l2j.ru/highfive/img/maps/"
INNER_MAPS = {
    "Necropolis of Sacrifice": ["catas/necropolis_of_sacrifice.jpg"],
    "Necropolis of Devotion": ["catas/necropolis_of_devotion.jpg"],
    "The Patriot's Necropolis": ["catas/patriots_necropolis.jpg"],
    "The Pilgrim's Necropolis": ["catas/pilgrims_necropolis.jpg"],
    "The Saint's Necropolis": ["catas/saints_necropolis.jpg"],
    "Necropolis of Worship": ["catas/necropolis_of_worship.jpg"],
    "Necropolis of Martyrdom": ["catas/necropolis_of_martyrdom.jpg"],
    "Catacomb of Dark Omens": ["catas/catacomb_of_dark_omens.jpg"],
    "Catacomb of the Heretic": ["catas/catacomb_of_the_heretic.jpg"],
    "Catacomb of the Branded": ["catas/catacomb_of_the_branded.jpg"],
    "Catacomb of the Apostate": ["catas/catacomb_of_the_apostate.jpg"],
    "Catacomb of the Forbidden Path": ["catas/catacomb_of_the_forbidden_path.jpg"],
    "Catacomb of the Witch": ["catas/catacomb_of_the_witch.jpg"],
    "Monastery of Silence": ["dungeons/dungeon_map_silence1.jpg", "dungeons/dungeon_map_silence2.jpg",
                             "dungeons/dungeon_map_silence3.jpg"],
    "Elven Ruins": ["dungeons/elven_ruins.jpg"],
    "Elven Fortress": ["dungeons/elven_fortress.jpg"],
    "School of Dark Arts": ["dungeons/school_of_dark_arts.jpg"],
    "Cave of Trials": ["dungeons/cave_of_trials.jpg"],
    "Abandoned Coal Mines": ["dungeons/abandoned_coal_mines.jpg"],
    "Nornil's Cave": ["dungeons/nornils_cave.jpg"],
    "Nornil's Garden": ["dungeons/nornils_garden.jpg"],
}
_map_key = lambda name: re.sub(r"[^a-z]", "", (name or "").lower().replace("the ", "", 1))


def inner_map_name(zone):
    """The INNER_MAPS entry for a zone name as the client or the datapack writes it, else None."""
    key = _map_key(zone)
    return next((n for n in INNER_MAPS if _map_key(n) == key), None) if key else None


def parse_board_teleports(text):
    """Destinations of an Alt+B teleport page. Each row is: the name (sometimes after "Point:",
    sometimes with " - Lvl. 76+"), then x / y / z, then its button."""
    import html as _html

    def words(fragment):
        out = []
        for w in re.sub(r"<[^>]+>", "\n", fragment).split("\n"):
            w = _html.unescape(w).strip()
            if w and not re.match(r"^\d+=\d+", w) and "\x08" not in w and w not in ("-", "null"):
                out.append(w)
        return out

    found = []
    ms = list(re.finditer(r'<button[^>]*?action="bypass[^"]*_bbsteleport;(id|page);([^"]+)"[^>]*>', text))
    prev_end = 0
    for m in ms:
        before = words(text[prev_end:m.start()])
        prev_end = m.end()
        if m.group(1) != "id":
            continue
        coords, xi = {}, None
        for i, w in enumerate(before):
            if w in ("x:", "y:", "z:") and i + 1 < len(before):
                try:
                    coords[w[0]] = int(before[i + 1])
                    xi = i if w == "x:" else xi
                except ValueError:
                    pass
        if len(coords) < 3 or xi is None or xi == 0:
            continue
        k = xi - 1
        while k > 0 and re.match(r"^(Lvl\.|Level\b|\d+\+?$)", before[k]):  # "Name - Lvl. 76+"
            k -= 1
        name = before[k]
        if name == "Point:" or "____" in name:
            continue
        name = re.sub(r"\s+-\s+Lvl\..*$", "", re.sub(r"^Point:\s*", "", name)).strip()
        if not name or name.startswith("<"):
            continue
        low = name.lower()
        if low in NECROPOLIS:
            name = f"Necropolis: {name}"
        elif low in CATACOMB:
            name = f"Catacomb: {name}"
        elif re.match(r"^\d+(st|nd|rd|th) floor$", low) and tower_floor(coords["x"], coords["y"], coords["z"]):
            name = f"Tower of Insolence {name}"
        found.append({"id": int(m.group(2)), "name": name, **coords})
    return found


def load_board_teleports(saved):
    """Shipped list + whatever the player captured since (newer wins)."""
    pts = {}
    try:
        for p in json.loads(BOARD_TP_FILE.read_text(encoding="utf-8")).get("points", []):
            pts[p["name"].lower()] = p
    except (OSError, ValueError):
        pass
    for p in saved or []:
        pts[p["name"].lower()] = p
    return sorted(pts.values(), key=lambda p: p["name"])


def load_hunting_zones():
    """Named areas of the world from the client (HuntingZone-e.dat): for the labels on the map."""
    path = GAME_DIR / "HuntingZone-e.dat"
    if not path.exists():
        return []
    try:
        r = _DatReader(l2_decrypt413(path))
        out, seen = [], set()
        for _ in range(r.u32()):
            _zid, typ, lvl, _unk = r.u32(), r.u32(), r.u32(), r.u32()
            x, y, z = r.f32(), r.f32(), r.f32()
            r.ascf()
            r.u32()
            name = r.ascf()
            if (x or y) and name and name not in seen:
                seen.add(name)
                out.append({"name": name, "x": round(x), "y": round(y), "type": typ, "lvl": lvl})
        return out
    except Exception:
        log_error("map", traceback.format_exc())
        return []


def _name_words(name):
    stop = {"the", "of", "s", "lair", "nest", "floor", "instance", "tower", "forest", "valley", "plains", "field",
            "fields", "village", "swamp", "temple", "ruins", "lake", "island", "isle", "hill", "camp", "outpost", "cave",
            "caverns", "fortress", "castle", "garden", "grounds", "land", "lands", "den", "town", "gate", "gateway",
            "tomb", "wall", "monastery", "academy", "spring", "springs", "canyon", "pass", "highlands", "base", "hall",
            "south", "north", "east", "west", "southern", "northern", "western", "eastern", "upper", "lower", "great",
            "dark", "ancient", "old", "new"}
    return {w for w in re.findall(r"[a-z]+", (name or "").lower().replace("'s", "")) if w not in stop and len(w) > 2}


def boss_route(map_db, start, bx, by, board_tp=True, points=(), bz=None, zone=None):
    """Fastest way from the town `start` to (bx, by) with the Gatekeepers: town-to-town
    teleports first, then one teleport to the nearest spot, then running.
    Returns {"steps": [...], "walk": units, "time": seconds, "price": adena}."""
    towns, tps = map_db.get("towns", {}), map_db.get("teleports", [])
    if start not in towns:
        start = "Giran"
    def dist(x, y, z=None):
        d = math.hypot(bx - x, by - y)
        if bz is not None and z is not None:
            d = math.hypot(d, (bz - z) * 1.5)  # going up or down floors is slower than walking
        return d
    # towns reachable with town-to-town teleports: fewest hops, then cheapest
    best = {start: (0, 0, [])}
    if board_tp:  # the server's Alt+B board teleports to any town: one hop, no Gatekeeper
        for name, c in towns.items():
            if name != start:
                best[name] = (1, 0, [{"from": start, "to": name, "price": 0, "x": c["x"], "y": c["y"], "board": True}])
    frontier = list(best)
    while frontier:
        nxt = []
        for town in frontier:
            hops, price, path = best[town]
            for t in tps:
                if t["from"] != town or not t.get("toTown"):
                    continue
                cand = (hops + 1, price + t["price"], path + [t])
                old = best.get(t["toTown"])
                if old is None or cand[:2] < old[:2]:
                    best[t["toTown"]] = cand
                    nxt.append(t["toTown"])
        frontier = nxt
    HOP = 12000  # a teleport costs about as much as running this far (loading, walking to the NPC)
    options = []
    for town, (hops, price, path) in best.items():
        tx, ty = towns[town]["x"], towns[town]["y"]
        options.append((dist(tx, ty) + HOP * hops, path, tx, ty, price))
        for t in tps:
            if t["from"] == town and not t.get("toTown"):
                options.append((dist(t["x"], t["y"]) + HOP * (hops + 1), path + [t], t["x"], t["y"], price + t["price"]))
    zone_words = _name_words(zone)
    if board_tp:
        for p in points:
            # a teleport named after the boss's zone is its entrance (caves, nests): prefer it
            bonus = -25000 if zone_words and zone_words & _name_words(p["name"]) else 0
            options.append((dist(p["x"], p["y"], p.get("z")) + HOP + bonus, [{"from": start, "to": p["name"], "price": 0,
                            "x": p["x"], "y": p["y"], "z": p.get("z"), "board": True}], p["x"], p["y"], 0))
    score, path, ex, ey, price = min(options, key=lambda o: o[0])
    ez = path[-1].get("z") if path else None
    walk = dist(ex, ey, ez)
    ang = math.degrees(math.atan2(-(by - ey), bx - ex)) % 360  # map up = north (game y grows south)
    compass = ["E", "NE", "N", "NW", "W", "SW", "S", "SE"][int((ang + 22.5) // 45) % 8]
    steps = [{"kind": "board" if t.get("board") else "tp", "from": t["from"], "to": t["to"], "price": t["price"],
              "x": t["x"], "y": t["y"]} for t in path]
    floor_to, floor_from = tower_floor(bx, by, bz), tower_floor(ex, ey, ez)
    steps.append({"kind": "run", "dist": round(walk), "dir": compass, "x": bx, "y": by,
                  "floor": floor_to, "floors": (floor_to - floor_from) if floor_to and floor_from else None})
    return {"start": start, "startXY": towns.get(start), "steps": steps, "walk": round(walk),
            "time": round(walk / RUN_SPEED), "price": price}


# ---------------------------------------------------------------- server announcements from the chat
# The chat box is read from the window image with the OCR that comes with Windows (through
# PowerShell, nothing to install). Only the announcement colour (cyan) is kept, so players' chat
# is ignored. Any one client in game and not minimized is enough: announcements are server-wide.
OCR_SCRIPT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait() | Out-Null; $task.Result }
$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
while ($true) {
  $path = [Console]::In.ReadLine()
  if ($path -eq $null) { break }
  try {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($path)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $stream.Dispose()
    foreach ($l in $res.Lines) {
      $x1 = 1e9; $y1 = 1e9; $x2 = 0; $y2 = 0
      foreach ($w in $l.Words) { $r = $w.BoundingRect
        $x1 = [Math]::Min($x1, $r.X); $y1 = [Math]::Min($y1, $r.Y)
        $x2 = [Math]::Max($x2, $r.X + $r.Width); $y2 = [Math]::Max($y2, $r.Y + $r.Height) }
      "{0} {1} {2} {3}`t{4}" -f [int]$x1, [int]$y1, [int]$x2, [int]$y2, $l.Text
    }
  } catch { "ERR`t$_" }
  "<<END>>"
}
"""
CHAT_W, CHAT_H, CHAT_ZOOM = 520, 420, 3   # bottom-left corner of the client; zoomed for the OCR


def _bmp_bytes(raw, w, h):
    """32-bit top-down BMP file from BGRX pixels."""
    head = struct.pack("<2sIHHI", b"BM", 54 + len(raw), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, len(raw), 2835, 2835, 0, 0)
    return head + info + raw


def capture_chat(hwnd):
    """(BGRX bytes, width, height) of the chat corner, zoomed CHAT_ZOOM times, or None."""
    r = wintypes.RECT()
    if user32.IsIconic(hwnd) or not user32.GetClientRect(hwnd, ctypes.byref(r)) or r.right < 300:
        return None
    sw, sh = min(CHAT_W, r.right), min(CHAT_H, r.bottom)
    w, h = sw * CHAT_ZOOM, sh * CHAT_ZOOM
    src = user32.GetDC(hwnd)
    if not src:
        return None
    mem = gdi32.CreateCompatibleDC(src)
    bmp = gdi32.CreateCompatibleBitmap(src, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        gdi32.SetStretchBltMode(mem, 4)  # HALFTONE: smooth zoom, better for the OCR
        gdi32.StretchBlt(mem, 0, 0, w, h, src, 0, r.bottom - sh, sw, sh, 0x00CC0020)
        buf = ctypes.create_string_buffer(w * h * 4)
        bi = _BITMAPINFOHEADER(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        if not gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0):
            return None
        return buf.raw, w, h
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, src)


def _is_announcement(raw, w, box):
    """Most coloured pixels of the line are the announcement cyan."""
    x1, y1, x2, y2 = box
    cyan = other = 0
    for y in range(max(0, y1), y2, 2):
        o = y * w
        for x in range(max(0, x1), min(w, x2), 3):
            p = (o + x) * 4
            b, g, r = raw[p], raw[p + 1], raw[p + 2]
            if max(r, g, b) < 120:
                continue  # background
            if b > 150 and g > 150 and r < 130:
                cyan += 1
            elif max(r, g, b) - min(r, g, b) > 40 or min(r, g, b) > 170:
                other += 1
    return cyan > 8 and cyan > other * 2


class ChatReader(threading.Thread):
    """Reads the server announcements from the chat every few seconds."""
    INTERVAL = 4

    def __init__(self, pick_hwnd, on_message):
        super().__init__(daemon=True)
        self._pick = pick_hwnd
        self._on = on_message
        self.wanted = None  # callable: is anyone using the announcements?
        self._ps = None
        self._seen = {}   # announcement text -> last time it was on screen
        self.active = False
        self._tmp_dir = Path(os.environ.get("TEMP", str(APP_DIR)))
        self._n = 0
        self._script = Path(os.environ.get("TEMP", str(APP_DIR))) / "l2axis_ocr.ps1"

    def _ocr(self, path):
        if self._ps is None or self._ps.poll() is not None:
            self._script.write_text(OCR_SCRIPT, encoding="utf-8")
            self._ps = subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self._script)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW, encoding="utf-8", errors="replace")
        self._ps.stdin.write(str(path) + "\n")
        self._ps.stdin.flush()
        ps = self._ps
        watchdog = threading.Timer(20, lambda: ps.kill())  # a stuck OCR: kill it, the next call starts a new one
        watchdog.start()
        lines = []
        while True:
            line = self._ps.stdout.readline()
            if not line or line.strip() == "<<END>>":
                break
            lines.append(line.rstrip("\n"))
        watchdog.cancel()
        return lines

    def read_once(self):
        hwnd = self._pick()
        self.active = bool(hwnd)
        if not hwnd:
            return []
        cap = capture_chat(hwnd)
        if not cap:
            return []
        raw, w, h = cap
        # a new file each time (Windows may still hold the previous one for a moment)
        self._n = (self._n + 1) % 4
        tmp = self._tmp_dir / f"l2axis_chat{self._n}.bmp"
        try:
            tmp.write_bytes(_bmp_bytes(raw, w, h))
        except OSError:
            return []
        lines = []
        for line in self._ocr(tmp):
            box, _, text = line.partition("\t")
            if box == "ERR" or not text.strip():
                continue
            try:
                x1, y1, x2, y2 = map(int, box.split())
            except ValueError:
                continue
            if not _is_announcement(raw, w, (x1, y1, x2, y2)):
                continue
            # drop a stray letter read from the scroll bar before the message
            stripped = re.sub(r"^.{0,3}?(?=\[|Announcements?:)", "", text.strip())
            lines.append((x1, stripped, stripped != text.strip()))
        if not lines:
            return []
        # a long announcement wraps and its next lines start a little to the right (indented)
        xs = sorted(x for x, _, junk in lines if not junk) or sorted(x for x, _, _ in lines)
        base = xs[len(xs) // 4]
        msgs = []
        # a message cut at the top edge of the capture starts with a loose letter: skip it
        while lines and re.match(r"^[A-Za-z]{1,2}\s", lines[0][1]) and not lines[0][1].startswith(("[", "A ")):
            lines.pop(0)
        for x1, text, junk in lines:
            if msgs and not junk and x1 > base + 4 * CHAT_ZOOM and not re.match(r"^(\[|Announcements?:)", text):
                msgs[-1] = msgs[-1] + " " + text
            else:
                msgs.append(text)
        return msgs

    def run(self):
        while True:
            try:
                now = time.time()
                if self.wanted and not self.wanted():
                    self.active = False
                    time.sleep(self.INTERVAL)
                    continue
                for text in self.read_once():
                    key = re.sub(r"\W+", "", text.lower())
                    last = self._seen.get(key)
                    self._seen[key] = now
                    if last is None or now - last > 20 * 60:  # still on screen = the same message
                        self._on(text, now)
                for k in [k for k, t in self._seen.items() if now - t > 3600]:
                    del self._seen[k]
            except Exception:
                log_error("chat reader", traceback.format_exc())
                time.sleep(10)
            time.sleep(self.INTERVAL)


def parse_announcement(text, at):
    """What an announcement says about an event: (event key, status, start time or None)."""
    low = text.lower()
    key = None
    for ev in SERVER_EVENTS:
        names = [ev["name"].lower()] + [a.lower() for a in ev.get("aliases", [])]
        if any(n in low for n in names):
            key = ev["key"]
            break
    if not key:
        return None
    m = re.search(r"registration is open for (\d+) seconds", low)
    if m:
        return key, "reg", at + int(m.group(1))
    m = re.search(r"\bin (\d+) ?(minutes?|mins?|seconds?|secs?)\b", low)
    if m:
        return key, "reg" if "regist" in low else "soon", at + int(m.group(1)) * (1 if m.group(2).startswith("sec") else 60)
    if re.search(r"cancel|not enough (players|participants)|no rewards", low):
        return key, "cancelled", None
    if re.search(r"was killed|has been killed|disappeared|has ended|is over|finished|winner|won ", low):
        return key, "ended", None
    if re.search(r"has started|have started|begins|began|has begun|spawned|appeared|invade|is on|started", low):
        return key, "started", at
    return key, "info", None


class LoginFlows:
    """Progress of the automatic logins, shown in a small always-on-top window that does not
    take the focus. It hides by itself a few seconds after everything went fine; a failure
    stays until closed."""
    W, ROW, HEAD = 360, 27, 44

    def __init__(self, lang_of):
        self._lang_of = lang_of
        self._flows = {}  # slot -> {"name", "state", "key", "at"}
        self._lock = threading.Lock()
        self._win = None
        self._shown = False
        self._dirty = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def set(self, slot, name, key, state="run"):
        with self._lock:
            self._flows[slot] = {"name": name, "key": key, "state": state, "at": time.time()}
        self._dirty.set()

    def close(self):
        with self._lock:
            # hide everything; a login still running shows up again at its next step
            self._flows = {}
        self._dirty.set()

    def _view(self):
        txt = FLOW_TEXT.get(self._lang_of(), FLOW_TEXT["en"])
        with self._lock:
            now = time.time()
            # finished fine for a few seconds: drop the row
            self._flows = {k: f for k, f in self._flows.items() if not (f["state"] == "ok" and now - f["at"] > 6)}
            rows = [{"slot": k, "name": f["name"], "state": f["state"], "msg": txt.get(f["key"], f["key"])}
                    for k, f in sorted(self._flows.items())]
        return {"title": txt["title"], "rows": rows}

    def _place(self, n):
        x, y, w, h = work_area()
        height = self.HEAD + self.ROW * n
        return x + w - self.W - 12, y + h - 12 - (height if n else 0), height

    POPUP_TITLE = "L2Axis Alerts"

    def _find_hwnd(self):
        found = []

        def cb(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == os.getpid() and window_title(hwnd) == self.POPUP_TITLE:
                found.append(hwnd)
            return True

        user32.EnumWindows(EnumWindowsProc(cb), 0)
        return found[0] if found else None

    def _loop(self):
        GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE, WS_EX_APPWINDOW = -20, 0x80, 0x08000000, 0x40000
        SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x0010, 0x0040
        HWND_TOPMOST = wintypes.HWND(-1)
        user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        hwnd = None
        while True:
            self._dirty.wait(1.0)
            self._dirty.clear()
            try:
                view = self._view()
                n = len(view["rows"])
                if not n:
                    if hwnd and self._shown:
                        user32.ShowWindow(hwnd, 0)  # SW_HIDE
                        self._shown = False
                    continue
                if not self._win:
                    before = user32.GetForegroundWindow()
                    x, y, height = self._place(n)
                    self._win = webview.create_window(
                        self.POPUP_TITLE, html=FLOW_HTML, js_api=_FlowApi(self), width=self.W, height=height,
                        x=x, y=y, frameless=True, easy_drag=True, resizable=False, on_top=True, focus=False,
                        background_color="#14100c")
                    self._win.events.loaded.wait(10)
                    hwnd = self._find_hwnd()
                    if hwnd:
                        # never takes the keyboard from the game, and no taskbar button
                        ex = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
                        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE,
                                                 (ex | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE) & ~WS_EX_APPWINDOW)
                    if before and user32.GetForegroundWindow() != before:
                        user32.SetForegroundWindow(before)
                # long messages wrap: size the window to its content (CSS pixels -> screen pixels)
                css_h = int(self._win.evaluate_js(f"set({json.dumps(view)})") or 0) or (self.HEAD + self.ROW * n)
                if not hwnd:
                    hwnd = self._find_hwnd()
                if hwnd:
                    scale = (user32.GetDpiForWindow(hwnd) or 96) / 96
                    w, h = round(self.W * scale), round(css_h * scale)
                    x, y, _ = self._place(0)
                    user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y - h, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
                    self._shown = True
            except Exception:  # the popup is a convenience: never break the login because of it
                log_error("login popup", traceback.format_exc())
                time.sleep(2)


class _FlowApi:
    def __init__(self, flows):
        self._flows = flows

    def close(self):
        self._flows.close()

    def focus(self, slot):
        """A row of the notice was clicked: bring that account's game window to the front."""
        cb = getattr(self._flows, "on_focus", None)
        try:
            return bool(cb and cb(int(slot)))
        except (TypeError, ValueError):
            return False


def already_running():
    """Is a panel already open on this data file? Then show that one (two panels would beep twice and
    overwrite each other's settings). Copies with their own data file are allowed.
    The other panel may have no window for a moment (still starting, or just closed and ending):
    wait a little for its window to show up or for it to end, instead of quitting with nothing."""
    import hashlib
    name = r"Local\L2AxisControl_" + hashlib.md5(str(DATA_FILE.resolve()).lower().encode()).hexdigest()[:12]
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    deadline = time.time() + 8
    while True:
        handle = kernel32.CreateMutexW(None, False, name)
        err = kernel32.GetLastError()
        if handle and err != 183:  # ERROR_ALREADY_EXISTS
            already_running.handle = handle  # held for as long as this panel runs
            return False
        if err not in (183, 5):  # 5: the open panel runs as administrator and this one does not
            return False
        if handle:
            kernel32.CloseHandle(handle)
        hwnd = user32.FindWindowW(None, "L2Axis Control")
        if hwnd and not user32.GetPropW(wintypes.HWND(hwnd), CLOSING_MARK):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
        if time.time() > deadline:
            return True
        time.sleep(0.1)


def main():
    if already_running():
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):
        pass
    boot = Boot()
    token = secrets.token_urlsafe(24)
    server = make_server(None, token, boot)
    data = boot.data
    pos = data.get("pos") or [40, 40]
    width, height = window_size(data)
    boot.window = webview.create_window(
        "L2Axis Control", url=f"http://127.0.0.1:{server.server_port}/?t={token}"
                             + (f"&view={os.environ['L2AXIS_VIEW']}" if os.environ.get("L2AXIS_VIEW") else ""),
        width=width, height=COMPACT_H if data["compact"] else height,
        x=pos[0], y=pos[1], frameless=True, easy_drag=False, resizable=False,
        on_top=data["topmost"], transparent=True, background_color="#000000",
    )
    boot.window.events.closing += boot.on_closing
    boot.window.events.closed += boot.on_closed
    clear_board_file()  # never leave an old Alt+B page (character name/IP) on disk
    # only once the window is there: made at the same time, the lists held the window back by two seconds
    boot.window.events.shown += lambda: threading.Thread(target=boot.build, daemon=True).start()
    webview.start(private_mode=True, icon=str(APP_ICON) if APP_ICON.exists() else None)
    boot.end()


if __name__ == "__main__":
    main()

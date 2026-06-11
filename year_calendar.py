"""
Year Calendar Wallpaper Overlay
Adds a year progress dot matrix to your Windows wallpaper.
Runs in system tray. Single-instance enforced via named mutex.
"""

import sys
import os
import json
import ctypes
import shutil
import threading
import datetime
import winreg
from pathlib import Path
from datetime import date
import calendar

from PIL import Image, ImageDraw

try:
    import pystray
    from pystray import MenuItem as item
    HAS_PYSTRAY = True
except ImportError:
    HAS_PYSTRAY = False

# ── Constants ────────────────────────────────────────────────────────────────
APP_NAME        = "YearCalendar"
MUTEX_NAME      = "Global\\YearCalendarSingleInstance"
CONFIG_DIR      = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / APP_NAME
CONFIG_FILE     = CONFIG_DIR / "config.json"
# *** THE ONE TRUE CLEAN BACKUP — written only from a real user wallpaper ***
CLEAN_BACKUP    = CONFIG_DIR / "clean_wallpaper.png"
# Overlay output composite (always built from CLEAN_BACKUP + overlay)
OVERLAY_WP      = CONFIG_DIR / "overlay_wallpaper.bmp"
STARTUP_KEY     = r"Software\Microsoft\Windows\CurrentVersion\Run"

SPI_SETDESKWALLPAPER = 20
SPIF_UPDATEINIFILE   = 0x01
SPIF_SENDCHANGE      = 0x02

DEFAULT_CONFIG = {
    "enabled":    True,
    "dot_color":  "#FFFFFF",
    "dot_alpha":  210,
    "bg_color":   "#000000",
    "bg_alpha":   0,
    "scale":      1.0,
    "position_x": 0.5,
    "position_y": 0.7,
    "last_update": "",
    "real_wallpaper": "",
}

_stop_event = threading.Event()
_mutex_handle = None   # keep alive for process lifetime

# ── Single-instance via Win32 mutex ─────────────────────────────────────────

def ensure_single_instance():
    """Create a named mutex; exit immediately if one already exists."""
    global _mutex_handle
    _mutex_handle = ctypes.windll.kernel32.CreateMutexW(None, True, MUTEX_NAME)
    err = ctypes.windll.kernel32.GetLastError()
    if err == 183:   # ERROR_ALREADY_EXISTS
        sys.exit(0)

# ── Config ───────────────────────────────────────────────────────────────────

def load_config():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE) as f:
                cfg = json.load(f)
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
            return cfg
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)

# ── Windows helpers ───────────────────────────────────────────────────────────

def get_current_wallpaper() -> str:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop")
        val, _ = winreg.QueryValueEx(key, "WallPaper")
        winreg.CloseKey(key)
        return val
    except Exception:
        return ""


def set_wallpaper(path: str):
    ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(path),
        SPIF_UPDATEINIFILE | SPIF_SENDCHANGE)


def get_screen_size():
    u = ctypes.windll.user32
    u.SetProcessDPIAware()
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)

# ── Backup logic ──────────────────────────────────────────────────────────────

def is_our_wallpaper(path: str) -> bool:
    """True if the path points to our own overlay file."""
    try:
        return Path(path).resolve() == OVERLAY_WP.resolve()
    except Exception:
        return False


def refresh_clean_backup(cfg=None):
    """
    If the current desktop wallpaper is NOT our overlay, copy it to
    CLEAN_BACKUP.  This is the ONLY place CLEAN_BACKUP is ever written.
    Called at startup and periodically so we always have the latest real WP.
    Returns True if the backup was updated (wallpaper actually changed).
    """
    current = get_current_wallpaper()
    if is_our_wallpaper(current) or not current:
        # On boot the registry still points to our overlay — fall back to saved path
        if cfg and cfg.get("real_wallpaper") and os.path.exists(cfg["real_wallpaper"]):
            current = cfg["real_wallpaper"]
        else:
            return False
    if not os.path.exists(current):
        return False
    try:
        # Only overwrite if the source actually differs from what we have
        if CLEAN_BACKUP.exists():
            import hashlib
            def md5(p):
                h = hashlib.md5()
                with open(p, "rb") as f:
                    for chunk in iter(lambda: f.read(65536), b""):
                        h.update(chunk)
                return h.hexdigest()
            if md5(current) == md5(str(CLEAN_BACKUP)):
                return False
        shutil.copy2(current, CLEAN_BACKUP)
        return True
    except Exception:
        return False

# ── Drawing ───────────────────────────────────────────────────────────────────

def year_progress():
    now = datetime.datetime.now()
    start = datetime.datetime(now.year, 1, 1)
    end   = datetime.datetime(now.year + 1, 1, 1)
    total   = (end - start).days
    elapsed = (now - start).days + 1
    return elapsed, total, now


def hex_to_rgba(hex_color: str, alpha: int) -> tuple:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(alpha))


def draw_overlay(cfg: dict) -> Image.Image:
    scale   = float(cfg.get("scale", 1.0))
    COLS    = 31
    ROWS    = 12
    DOT_R   = max(1.5, int(5 * scale))
    GAP     = max(1, int(4 * scale))
    CELL    = DOT_R * 2 + GAP
    PADDING = max(6, int(14 * scale))

    gw = COLS * CELL - GAP + PADDING * 2
    gh = ROWS * CELL - GAP + PADDING * 2

    img  = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg = hex_to_rgba(cfg.get("bg_color", "#000000"), int(cfg.get("bg_alpha", 80)))
    draw.rounded_rectangle([0, 0, gw - 1, gh - 1],
                            radius=max(4, int(12 * scale)), fill=bg)

    dot_on  = hex_to_rgba(cfg.get("dot_color", "#FFFFFF"), int(cfg.get("dot_alpha", 210)))
    dot_off = hex_to_rgba(cfg.get("dot_color", "#FFFFFF"),
                           max(20, int(cfg.get("dot_alpha", 210)) // 5))

    # jan1_dow = datetime.date(now.year, 1, 1).weekday()
    
    months = days_in_months_current_year()
    year = date.today().year


    # for col in range(COLS): #1-53
    for row,days in enumerate(months):
        # for row in range(ROWS): #1-7
        for col in range(days):
            input_date = date(year, row+1, col+1)
            today = date.today()

            if input_date > today:
                fill_color = dot_off # (255, 255, 255, 100)   # transparent red
            else:
                fill_color = dot_on #(255, 255, 255, 255)  # solid white
                
            # day_idx = col * 7 + row - jan1_dow
            # if not (0 <= day_idx < total):
            #     continue
            x  = PADDING + DOT_R + col * CELL
            y  = PADDING + DOT_R + row * CELL
            draw.ellipse([x - DOT_R, y - DOT_R, x + DOT_R, y + DOT_R],fill=fill_color)
            
    return img


def days_in_months_current_year():
    year = date.today().year
    return [calendar.monthrange(year, m)[1] for m in range(1, 13)]


def compose_wallpaper(cfg: dict):
    """
    Always composite overlay onto CLEAN_BACKUP.
    Never touches the active OVERLAY_WP as a source image.
    """
    # Grab latest clean wallpaper first
    refresh_clean_backup(cfg)

    # Save real wallpaper path before we overwrite the registry
    current = get_current_wallpaper()
    if current and not is_our_wallpaper(current) and os.path.exists(current):
        cfg["real_wallpaper"] = current

    if not CLEAN_BACKUP.exists():
        # Last resort: solid dark canvas
        sw, sh = get_screen_size()
        base = Image.new("RGBA", (sw, sh), (18, 18, 28, 255))
    else:
        base = Image.open(str(CLEAN_BACKUP)).convert("RGBA")

    sw, sh = get_screen_size()
    base = base.resize((sw, sh), Image.LANCZOS)

    overlay = draw_overlay(cfg)
    ow, oh = overlay.size

    px = int(cfg.get("position_x", 0.5) * sw - ow / 2)
    py = int(cfg.get("position_y", 0.62) * sh - oh / 2)
    px = max(0, min(px, sw - ow))
    py = max(0, min(py, sh - oh))

    base.paste(overlay, (px, py), overlay)
    base.convert("RGB").save(str(OVERLAY_WP), "BMP")
    set_wallpaper(str(OVERLAY_WP))

    cfg["last_update"] = datetime.datetime.now().isoformat()
    save_config(cfg)


def restore_wallpaper():
    """Restore the clean backup as the active wallpaper."""
    if CLEAN_BACKUP.exists():
        set_wallpaper(str(CLEAN_BACKUP))

# ── Background update thread ──────────────────────────────────────────────────

def update_loop(cfg_holder: list):
    last_day   = datetime.datetime.now().day
    last_wp    = ""
    while not _stop_event.is_set():
        cfg = cfg_holder[0]
        if cfg.get("enabled", True):
            now        = datetime.datetime.now()
            current_wp = get_current_wallpaper()

            # Detect real wallpaper change by the user
            wp_changed = (not is_our_wallpaper(current_wp) and
                          current_wp != last_wp and
                          os.path.exists(current_wp))
            day_changed = now.day != last_day

            if wp_changed:
                # Immediately capture new clean backup then overlay
                refresh_clean_backup(cfg_holder[0])
                last_wp = current_wp

            if day_changed or wp_changed:
                try:
                    compose_wallpaper(cfg)
                    last_day = now.day
                    last_wp  = get_current_wallpaper()
                except Exception as e:
                    print(f"Update error: {e}")

        _stop_event.wait(timeout=30)

# ── Startup registry ──────────────────────────────────────────────────────────

def add_to_startup():
    exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0,
                              winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe}"')
        winreg.CloseKey(key)
    except Exception as e:
        print(f"Startup reg error: {e}")

# ── Settings window ────────────────────────────────────────────────────────────

_settings_open = threading.Lock()   # prevent multiple settings windows

def open_settings(cfg_holder: list):
    if not _settings_open.acquire(blocking=False):
        return   # already open

    try:
        import tkinter as tk
        from tkinter import ttk, colorchooser, messagebox

        cfg = dict(cfg_holder[0])   # local working copy

        root = tk.Tk()
        root.title("Year Calendar — Settings")
        root.configure(bg="#12112a")
        root.resizable(False, False)

        # ── Styles ────────────────────────────────────────────────────────────
        style = ttk.Style(root)
        style.theme_use("clam")
        for w in ("TLabel",):
            style.configure(w, background="#12112a", foreground="#ddd6fe",
                            font=("Segoe UI", 10))
        style.configure("TCheckbutton", background="#12112a",
                        foreground="#ddd6fe", font=("Segoe UI", 10))
        style.configure("TScale",   background="#12112a")
        style.configure("TButton",  font=("Segoe UI", 9, "bold"), padding=4)
        style.configure("Apply.TButton",  background="#7c3aed", foreground="white")
        style.configure("Reset.TButton",  background="#374151", foreground="#e5e7eb")
        style.configure("Close.TButton",  background="#1e1b4b", foreground="#a5b4fc")

        PAD = {"padx": 18, "pady": 5}

        # ── Header ───────────────────────────────────────────────────────────
        tk.Label(root, text="⬤  Year Calendar",
                 bg="#12112a", fg="#a78bfa",
                 font=("Segoe UI", 14, "bold")).grid(
                     row=0, column=0, columnspan=3, pady=(20, 2), padx=18, sticky="w")

        # ── Enabled ──────────────────────────────────────────────────────────
        enabled_var = tk.BooleanVar(value=cfg.get("enabled", True))
        ttk.Checkbutton(root, text="Enabled", variable=enabled_var).grid(
            row=1, column=0, columnspan=3, sticky="w", **PAD)

        def _sep(row):
            tk.Frame(root, bg="#2d2b52", height=1).grid(
                row=row, column=0, columnspan=3, sticky="ew", padx=18, pady=4)

        _sep(2)

        # ── Dot color ────────────────────────────────────────────────────────
        dot_color_var = tk.StringVar(value=cfg.get("dot_color", "#FFFFFF"))

        def pick_dot():
            c = colorchooser.askcolor(color=dot_color_var.get(), title="Dot Color")
            if c[1]:
                dot_color_var.set(c[1].upper())
                dot_swatch.configure(bg=c[1])

        tk.Label(root, text="Dot Color:").grid(row=3, column=0, sticky="w", **PAD)
        dot_swatch = tk.Label(root, bg=dot_color_var.get(), width=3, height=1,
                              relief="solid", bd=1)
        dot_swatch.grid(row=3, column=1, sticky="w", padx=4)
        ttk.Button(root, text="Pick…", command=pick_dot).grid(
            row=3, column=2, sticky="w", padx=4)

        # ── Dot opacity ───────────────────────────────────────────────────────
        dot_alpha_var = tk.IntVar(value=cfg.get("dot_alpha", 210))
        tk.Label(root, text="Dot Opacity:").grid(row=4, column=0, sticky="w", **PAD)
        dot_alpha_lbl = tk.Label(root, text=str(dot_alpha_var.get()),
                                  bg="#12112a", fg="#7dd3fc", width=4)
        dot_alpha_lbl.grid(row=4, column=2, sticky="w")
        ttk.Scale(root, from_=20, to=255, variable=dot_alpha_var, orient="horizontal",
                  length=150,
                  command=lambda v: dot_alpha_lbl.configure(text=str(int(float(v))))).grid(
                      row=4, column=1, sticky="w", padx=4)

        _sep(5)

        # ── BG color ──────────────────────────────────────────────────────────
        bg_color_var = tk.StringVar(value=cfg.get("bg_color", "#000000"))

        def pick_bg():
            c = colorchooser.askcolor(color=bg_color_var.get(), title="Background Color")
            if c[1]:
                bg_color_var.set(c[1].upper())
                bg_swatch.configure(bg=c[1])

        tk.Label(root, text="BG Color:").grid(row=6, column=0, sticky="w", **PAD)
        bg_swatch = tk.Label(root, bg=bg_color_var.get(), width=3, height=1,
                              relief="solid", bd=1)
        bg_swatch.grid(row=6, column=1, sticky="w", padx=4)
        ttk.Button(root, text="Pick…", command=pick_bg).grid(
            row=6, column=2, sticky="w", padx=4)

        # ── BG opacity ────────────────────────────────────────────────────────
        bg_alpha_var = tk.IntVar(value=cfg.get("bg_alpha", 80))
        tk.Label(root, text="BG Opacity:").grid(row=7, column=0, sticky="w", **PAD)
        bg_alpha_lbl = tk.Label(root, text=str(bg_alpha_var.get()),
                                 bg="#12112a", fg="#7dd3fc", width=4)
        bg_alpha_lbl.grid(row=7, column=2, sticky="w")
        ttk.Scale(root, from_=0, to=220, variable=bg_alpha_var, orient="horizontal",
                  length=150,
                  command=lambda v: bg_alpha_lbl.configure(text=str(int(float(v))))).grid(
                      row=7, column=1, sticky="w", padx=4)

        _sep(8)

        # ── Scale ─────────────────────────────────────────────────────────────
        scale_var = tk.DoubleVar(value=cfg.get("scale", 1.0))
        tk.Label(root, text="Size Scale:").grid(row=9, column=0, sticky="w", **PAD)
        scale_lbl = tk.Label(root, text=f"{scale_var.get():.2f}",
                              bg="#12112a", fg="#7dd3fc", width=4)
        scale_lbl.grid(row=9, column=2, sticky="w")
        ttk.Scale(root, from_=0.4, to=3.0, variable=scale_var, orient="horizontal",
                  length=150,
                  command=lambda v: scale_lbl.configure(text=f"{float(v):.2f}")).grid(
                      row=9, column=1, sticky="w", padx=4)

        # ── Position X ────────────────────────────────────────────────────────
        pos_x_var = tk.DoubleVar(value=cfg.get("position_x", 0.5))
        tk.Label(root, text="Position X:").grid(row=10, column=0, sticky="w", **PAD)
        pos_x_lbl = tk.Label(root, text=f"{pos_x_var.get():.2f}",
                               bg="#12112a", fg="#7dd3fc", width=4)
        pos_x_lbl.grid(row=10, column=2, sticky="w")
        ttk.Scale(root, from_=0.0, to=1.0, variable=pos_x_var, orient="horizontal",
                  length=150,
                  command=lambda v: pos_x_lbl.configure(text=f"{float(v):.2f}")).grid(
                      row=10, column=1, sticky="w", padx=4)

        # ── Position Y ────────────────────────────────────────────────────────
        pos_y_var = tk.DoubleVar(value=cfg.get("position_y", 0.62))
        tk.Label(root, text="Position Y:").grid(row=11, column=0, sticky="w", **PAD)
        pos_y_lbl = tk.Label(root, text=f"{pos_y_var.get():.2f}",
                               bg="#12112a", fg="#7dd3fc", width=4)
        pos_y_lbl.grid(row=11, column=2, sticky="w")
        ttk.Scale(root, from_=0.0, to=1.0, variable=pos_y_var, orient="horizontal",
                  length=150,
                  command=lambda v: pos_y_lbl.configure(text=f"{float(v):.2f}")).grid(
                      row=11, column=1, sticky="w", padx=4)

        _sep(12)

        # ── Progress info ──────────────────────────────────────────────────────
        elapsed, total, now_dt = year_progress()
        pct  = elapsed / total * 100
        info = (f"{now_dt.strftime('%A, %d %B %Y')}  •  "
                f"Day {elapsed} / {total}  •  {pct:.1f}% of {now_dt.year}")
        tk.Label(root, text=info, bg="#12112a", fg="#67e8f9",
                 font=("Segoe UI", 9)).grid(
                     row=13, column=0, columnspan=3, padx=18, pady=(4, 6))


        import webbrowser
        github_lbl = tk.Label(root, text="GitHub: github.com/mhdalik", bg="#12112a", fg="#60a5fa",
                              font=("Segoe UI", 9, "underline"), cursor="hand2")
        github_lbl.grid(row=14, column=0, columnspan=3, pady=(0, 6))
        github_lbl.bind("<Button-1>", lambda e: webbrowser.open("https://github.com/mhdalik"))
        github_lbl.bind("<Enter>", lambda e: github_lbl.configure(fg="#a78bfa"))
        github_lbl.bind("<Leave>", lambda e: github_lbl.configure(fg="#60a5fa"))

        # ── Helper: read current UI values into cfg ────────────────────────────
        def read_ui_into(target: dict):
            target["enabled"]    = enabled_var.get()
            target["dot_color"]  = dot_color_var.get()
            target["dot_alpha"]  = dot_alpha_var.get()
            target["bg_color"]   = bg_color_var.get()
            target["bg_alpha"]   = bg_alpha_var.get()
            target["scale"]      = round(scale_var.get(), 2)
            target["position_x"] = round(pos_x_var.get(), 3)
            target["position_y"] = round(pos_y_var.get(), 3)

        # ── Apply (live preview, keep window open) ────────────────────────────
        def do_apply():
            read_ui_into(cfg)
            save_config(cfg)
            cfg_holder[0] = dict(cfg)
            if cfg.get("enabled", True):
                try:
                    compose_wallpaper(cfg)
                except Exception as e:
                    messagebox.showerror("Error", str(e), parent=root)
            else:
                restore_wallpaper()

        # ── Reset to defaults ──────────────────────────────────────────────────
        def do_reset():
            defaults = dict(DEFAULT_CONFIG)
            enabled_var.set(defaults["enabled"])
            dot_color_var.set(defaults["dot_color"])
            dot_swatch.configure(bg=defaults["dot_color"])
            dot_alpha_var.set(defaults["dot_alpha"])
            dot_alpha_lbl.configure(text=str(defaults["dot_alpha"]))
            bg_color_var.set(defaults["bg_color"])
            bg_swatch.configure(bg=defaults["bg_color"])
            bg_alpha_var.set(defaults["bg_alpha"])
            bg_alpha_lbl.configure(text=str(defaults["bg_alpha"]))
            scale_var.set(defaults["scale"])
            scale_lbl.configure(text=f"{defaults['scale']:.2f}")
            pos_x_var.set(defaults["position_x"])
            pos_x_lbl.configure(text=f"{defaults['position_x']:.2f}")
            pos_y_var.set(defaults["position_y"])
            pos_y_lbl.configure(text=f"{defaults['position_y']:.2f}")

        # ── Close (apply then close) ──────────────────────────────────────────
        def do_close():
            do_apply()
            root.destroy()

        def on_close():
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", on_close)

        # ── Buttons ───────────────────────────────────────────────────────────
        btn_frame = tk.Frame(root, bg="#12112a")
        btn_frame.grid(row=15, column=0, columnspan=3, pady=(4, 18))

        ttk.Button(btn_frame, text="▶  Apply",  command=do_apply,
                   style="Apply.TButton").pack(side="left", padx=6)
        ttk.Button(btn_frame, text="↺  Reset",  command=do_reset,
                   style="Reset.TButton").pack(side="left", padx=6)
        ttk.Button(btn_frame, text="✔  OK",     command=do_close,
                   style="Close.TButton").pack(side="left", padx=6)

        root.mainloop()

    finally:
        _settings_open.release()


# ── Tray icon image ───────────────────────────────────────────────────────────

def make_tray_icon(enabled: bool) -> Image.Image:
    size = 64
    img  = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=12,
                            fill=(28, 20, 60, 220))
    c = (167, 139, 250, 255) if enabled else (80, 80, 100, 200)
    for col in range(7):
        for row in range(5):
            x = 6 + col * 8
            y = 12 + row * 8
            draw.ellipse([x, y, x + 4, y + 4], fill=c)
    return img


# ── Tray ──────────────────────────────────────────────────────────────────────

def run_tray(cfg_holder: list):
    if not HAS_PYSTRAY:
        _stop_event.wait()
        return

    def label_toggle(item_):
        return "Disable" if cfg_holder[0].get("enabled", True) else "Enable"

    def on_toggle(icon, item_):
        cfg = cfg_holder[0]
        cfg["enabled"] = not cfg["enabled"]
        save_config(cfg)
        cfg_holder[0] = cfg
        icon.icon  = make_tray_icon(cfg["enabled"])
        icon.title = f"{APP_NAME} — {'ON' if cfg['enabled'] else 'OFF'}"
        if cfg["enabled"]:
            compose_wallpaper(cfg)
        else:
            restore_wallpaper()

    def on_settings(icon, item_):
        threading.Thread(target=open_settings,
                         args=(cfg_holder,), daemon=True).start()

    def on_quit(icon, item_):
        _stop_event.set()
        icon.stop()

    cfg  = cfg_holder[0]
    icon = pystray.Icon(
        APP_NAME,
        make_tray_icon(cfg.get("enabled", True)),
        f"{APP_NAME} — {'ON' if cfg.get('enabled', True) else 'OFF'}",
        menu=pystray.Menu(
            item(label_toggle, on_toggle),
            item("Settings…",  on_settings),
            pystray.Menu.SEPARATOR,
            item("Quit",       on_quit),
        ),
    )

    # Left-click → open settings directly
    def on_left_click(icon, button_or_event=None):
        threading.Thread(target=open_settings,
                         args=(cfg_holder,), daemon=True).start()

    # pystray supports a default= kwarg on MenuItem; left-click fires the
    # default item. We mark Settings as default so clicking the icon opens it.
    icon.menu = pystray.Menu(
        item(label_toggle, on_toggle),
        item("Settings…",  on_settings, default=True),   # ← left-click action
        pystray.Menu.SEPARATOR,
        item("Quit",       on_quit),
    )

    icon.run()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    ensure_single_instance()   # exit immediately if already running
    add_to_startup()

    cfg = load_config()

    # Capture clean wallpaper on first run (before we ever touch the desktop)
    refresh_clean_backup(cfg)

    cfg_holder = [cfg]

    def initial_compose():
        if cfg_holder[0].get("enabled", True):
            try:
                compose_wallpaper(cfg_holder[0])
            except Exception as e:
                print(f"Initial compose error: {e}")

    threading.Thread(target=initial_compose, daemon=True).start()

    t = threading.Thread(target=update_loop, args=(cfg_holder,), daemon=True)
    t.start()

    run_tray(cfg_holder)


if __name__ == "__main__":
    main()
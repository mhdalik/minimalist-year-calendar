# 📅 Minimalist Year Calendar Wallpaper Widget For Windows

A lightweight Windows app that overlays a **dot-matrix minimalist year progress calendar** directly onto your desktop wallpaper — so you always know how much of the year has passed at a glance.

Each dot represents one day. Filled dots = days gone. Empty dots = days ahead.

![preview placeholder](preview.png)

---

## ✨ Features

- **Live year calendar** on your wallpaper — 12 rows × 31 columns, one dot per day
- **Filled vs. hollow dots** clearly show past and future days
- **Runs silently in the system tray** — no window cluttering your taskbar
- **Customizable** — dot color, opacity, background, size, and position
- **Auto-starts with Windows** — set it once and forget it
- **Non-destructive** — always restores your original wallpaper cleanly
- **Single instance** — won't run multiple copies by accident

---

## 🚀 Getting Started

### ✅ Option 1 — Download the EXE (Recommended)

No Python, no setup, nothing to install.

1. Download **`YearCalendar.exe`** from the root folder of this repo
2. Double-click it — done!

The app starts immediately and adds itself to Windows startup automatically.

> **Windows Defender warning?** Since the exe isn't code-signed, Windows may show a "Windows protected your PC" prompt. Click **"More info" → "Run anyway"** to proceed. The full source code is right here in this repo so you can see exactly what it does.

---

### 🐍 Option 2 — Run from Source (Python)

**Requirements:** Windows 10/11 · Python 3.8+

```bash
git clone https://github.com/mhdalik/minimalist-year-calendar
cd minimalist-year-calendar
pip install pillow pystray
python year_calendar.py
```

---

Either way, on first run the app will:

- Save a clean backup of your current wallpaper
- Draw the calendar dot grid on top of it
- Set the combined image as your wallpaper
- Register itself to run automatically at Windows startup

---

## 🔧 Customization

Click the **system tray icon** (bottom-right corner of your taskbar) to open Settings.

| Setting            | What it does                               |
| ------------------ | ------------------------------------------ |
| **Dot Color**      | Color of the calendar dots                 |
| **Dot Opacity**    | How visible the dots are (20–255)          |
| **BG Color**       | Color of the panel behind the dots         |
| **BG Opacity**     | How transparent the panel is               |
| **Size Scale**     | Make the entire calendar bigger or smaller |
| **Position X / Y** | Move the calendar anywhere on screen       |

Hit **Apply** to preview changes live, **Reset** to go back to defaults, or **OK** to save and close.

---

## 🗂️ How It Works

```
Your original wallpaper
        ↓
  Saved as a clean backup (once)
        ↓
  Calendar overlay is drawn on top
        ↓
  Combined image set as your wallpaper
```

Every day at midnight, the overlay is automatically redrawn. If you change your wallpaper, the app detects it and captures the new one as the clean backup before drawing over it.

---

## 📁 File Locations

All app data is stored in:

```
C:\Users\<you>\AppData\Roaming\YearCalendar\
├── config.json            ← your settings
├── clean_wallpaper.png    ← backup of your real wallpaper
└── overlay_wallpaper.bmp  ← the composite image set as wallpaper
```

---

## ❓ FAQ

**Will it mess up my wallpaper permanently?**  
No. Your original wallpaper is saved as a backup the first time the app runs. You can restore it any time by disabling the overlay from the tray icon.

**How do I disable it temporarily?**  
Right-click the tray icon → **Disable**. Your original wallpaper is restored immediately.

**How do I stop it from running at startup?**  
Open Task Manager → Startup apps → disable **YearCalendar**.

**What if I change my wallpaper while the app is running?**  
The app checks every 30 seconds. If it detects a new wallpaper, it captures that as the new clean backup and redraws the overlay on top of it.

---

## 🤝 Contributing

Pull requests are welcome! If you find a bug or have a feature idea, open an issue.

---

## 👤 Author

Made by [@mhdalik](https://github.com/mhdalik)

---

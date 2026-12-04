# Attack Shark Battery Tray (Linux)

**English** | [Русский](README.ru.md)

Lightweight Linux system tray battery monitor for **Attack Shark** wireless mice (**Compx controller, USB VID `0x3554`**) built with PyQt6 (works on KDE Plasma and other desktops supporting StatusNotifierItem / System Tray).

## Features
- Displays the exact **battery percentage** and a color-coded level bar directly on the tray icon.
- Hover tooltip shows charging state, cell voltage, and last update timestamp.
- Polls every **10 minutes** by default (configurable via `POLL_NORMAL_MS` in `attack-shark-tray.py`), with 1-minute retry while the mouse is asleep.
- **Left-click** triggers an instant refresh; **right-click** shows status, manual refresh, and toggleable low-battery desktop notifications (`< 15%`).
- If `~/attack-shark-config/attack-shark-config.py` is installed alongside it, a quick-launch entry for the configurator automatically appears in the tray menu.
- CLI one-shot check mode: `./attack-shark-tray.py --once`.

## Requirements
- **OS:** Linux (with `hidraw` and `udev`)
- **Python:** `>= 3.10`
- **Library:** `PyQt6 >= 6.4.0` (no other third-party Python packages needed)

### Installing Dependencies
- **Arch / EndeavourOS / Manjaro:**
  ```bash
  sudo pacman -S python python-pyqt6
  ```
- **Debian / Ubuntu / Mint:**
  ```bash
  sudo apt install python3 python3-pyqt6
  ```
- **Fedora:**
  ```bash
  sudo dnf install python3 python3-pyqt6
  ```
- **Or via pip / venv:**
  ```bash
  pip install -r requirements.txt
  ```

## Quick Install
```bash
git clone https://github.com/Giraf1k/attack-shark-tray.git ~/attack-shark-tray
cd ~/attack-shark-tray
chmod +x install.sh
./install.sh
```
`install.sh` installs the `udev` rule to `/etc/udev/rules.d/70-attack-shark-mouse.rules` and adds a desktop autostart entry at `~/.config/autostart/attack-shark-tray.desktop`.

> **Note on udev rule numbering:** The rule filename must start with a number `< 73` (`70-...` here) so `73-seat-late.rules` applies the user ACL via `TAG+="uaccess"`.

### Tip for KDE Plasma Users
If KDE hides the new icon under the `^` arrow:
**Right-click the `^` arrow → Configure System Tray… → Entries → `attack-shark-tray` → Always shown**.

## Project Structure
- `attack-shark-tray.py` — PyQt6 system tray battery monitor.
- `70-attack-shark-mouse.rules` — `udev` rule for USB VID `3554`.
- `install.sh` — Installer for the `udev` rule and desktop autostart.
- `requirements.txt` — Python dependencies.

## Companion Project
Want to configure DPI stages, polling rate, LOD, and sensor settings? Check out [attack-shark-config](https://github.com/Giraf1k/attack-shark-config).

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_SCRIPT="${SCRIPT_DIR}/attack-shark-tray.py"
UDEV_SRC="${SCRIPT_DIR}/70-attack-shark-mouse.rules"
UDEV_DST="/etc/udev/rules.d/70-attack-shark-mouse.rules"
AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
AUTOSTART_FILE="${AUTOSTART_DIR}/attack-shark-tray.desktop"

echo "==> Проверка Python и PyQt6..."
if ! python3 -c "import PyQt6" >/dev/null 2>&1; then
    echo "ОШИБКА: PyQt6 не установлен."
    echo "Установите системный пакет (Arch: sudo pacman -S python-pyqt6, Debian/Ubuntu: sudo apt install python3-pyqt6, Fedora: sudo dnf install python3-pyqt6)"
    echo "или через pip: pip install -r \"${SCRIPT_DIR}/requirements.txt\""
    exit 1
fi

chmod +x "${APP_SCRIPT}"

echo "==> Установка udev-правила (${UDEV_DST})..."
sudo install -m 644 "${UDEV_SRC}" "${UDEV_DST}"
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw

echo "==> Настройка автозапуска (${AUTOSTART_FILE})..."
mkdir -p "${AUTOSTART_DIR}"
cat > "${AUTOSTART_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=Attack Shark Battery Tray
Comment=Отображение заряда мыши Attack Shark в системном трее
Exec=/usr/bin/python3 "${APP_SCRIPT}"
Icon=input-mouse
Terminal=false
Categories=Utility;
X-KDE-autostart-after=panel
StartupNotify=false
EOF

echo "Готово! Проверка заряда:"
python3 "${APP_SCRIPT}" --once || true
echo ""
echo "Для запуска в трее прямо сейчас:"
echo "  nohup python3 \"${APP_SCRIPT}\" >/dev/null 2>&1 &"

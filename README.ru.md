# Attack Shark Battery Tray (Linux)

[English](README.md) | **Русский**

Лёгкий индикатор заряда беспроводной мыши **Attack Shark** (контроллер **Compx, USB VID `0x3554`**) в системном трее (KDE Plasma и другие DE с поддержкой StatusNotifierItem / System Tray).

## Возможности
- Отображает точный **процент заряда** и цветную полоску уровня прямо на иконке в трее.
- Показывает статус зарядки и напряжение аккумулятора при наведении.
- Опрос заряда раз в **10 минут** (настраивается в `POLL_NORMAL_MS` внутри `attack-shark-tray.py`), повторная проверка раз в 1 минуту при сне мыши.
- **ЛКМ по иконке** — мгновенное обновление; **ПКМ** — меню со статусом, ручным обновлением и уведомлением о низком заряде (<15%).
- Если рядом установлен `~/attack-shark-config/attack-shark-config.py`, в меню автоматически появляется пункт **«Настройки мыши…»**.
- Режим проверки в терминале: `./attack-shark-tray.py --once`.

## Зависимости
- **OS:** Linux (ядро с `hidraw`, `udev`)
- **Python:** `>= 3.10`
- **Библиотека:** `PyQt6 >= 6.4.0` (других сторонних Python-пакетов не требуется)

### Установка зависимостей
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
- **Или через pip / venv:**
  ```bash
  pip install -r requirements.txt
  ```

## Быстрая установка
```bash
git clone https://github.com/Giraf1k/attack-shark-tray.git ~/attack-shark-tray
cd ~/attack-shark-tray
chmod +x install.sh
./install.sh
```
Скрипт `install.sh` установит `udev`-правило в `/etc/udev/rules.d/70-attack-shark-mouse.rules` и добавит автозапуск в `~/.config/autostart/attack-shark-tray.desktop`.

> **Важно про номер udev-правила:** файл должен начинаться с числа `< 73` (здесь `70-...`), чтобы системное правило `73-seat-late.rules` успело выдать ACL-права по `TAG+="uaccess"`.

### Если в KDE Plasma иконка скрыта под стрелкой `^`
Нажмите **ПКМ по стрелке `^` в трее → «Настроить системный лоток…» → «Значки» → `attack-shark-tray` → «Всегда показывать»**.

## Структура проекта
- `attack-shark-tray.py` — основной скрипт индикатора в трее (PyQt6).
- `70-attack-shark-mouse.rules` — udev-правило для VID `3554`.
- `install.sh` — скрипт установки udev-правила и автозапуска.
- `requirements.txt` — Python-зависимости.

## Связанный проект
Нужен GUI-конфигуратор DPI, частоты опроса, LOD и сенсора? Смотри [attack-shark-config](https://github.com/Giraf1k/attack-shark-config).

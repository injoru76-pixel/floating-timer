# Floating Timer

**English** · [Русский](#русский)

A lightweight, frameless, translucent **timer / stopwatch / clock** for Windows — a single Python file with **zero external dependencies** (standard library + Tkinter only).

## Features

- **Three tabs in one window**
  - **Timer** — countdown with quick presets, Start / Pause / Reset, sound alert when time is up.
  - **Stopwatch** — count-up with **laps**.
  - **Clock** — current time and date, with a seconds on/off toggle.
- **Adobe-style HSV color wheel** with separate tabs for **Background** and **Font** color, plus preset swatches.
- **Opacity** control and **"always on top"** toggle.
- **Proportional window resize** — drag the corner grip (◢); fonts scale together with the window.
- **9 UI languages**: English, Русский, Français, Deutsch, Español, 中文, Português, हिन्दी, العربية — switched instantly from the language button.
- **System font picker for the time digits only** — choose any font installed in Windows (with live search); the rest of the UI keeps its standard font.
- **Settings persistence** — colors, opacity, language, digit font, size, position and more are saved to `settings.json` next to the script.

## Requirements

- Windows 10 / 11
- Python 3.10 or newer **with Tkinter** (included in the official python.org installer)

## Quick start

1. Download or clone this repository.
2. Double-click **`start_timer.bat`**, or double-click **`timer.pyw`**, or run:
   ```bat
   pythonw timer.pyw
   ```

The launcher tries `pythonw`, then `pyw`, then `python` / `py` from your PATH.

To move or close the frameless window, use the controls in its top bar; drag the top bar to move it.

## License

[MIT](LICENSE)

---

# Русский

Лёгкий полупрозрачный **таймер / секундомер / часы** без рамки для Windows — один файл на Python **без внешних зависимостей** (только стандартная библиотека и Tkinter).

## Возможности

- **Три вкладки в одном окне**
  - **Таймер** — обратный отсчёт с быстрыми пресетами, Старт / Пауза / Сброс, звуковой сигнал по окончании.
  - **Секундомер** — отсчёт вперёд с **кругами**.
  - **Часы** — текущее время и дата, с переключателем показа секунд.
- **Цветовой круг в стиле Adobe** (HSV) с отдельными вкладками **Фон** и **Шрифт**, а также готовые образцы цветов.
- Настройка **прозрачности** и режим **«поверх всех окон»**.
- **Пропорциональное изменение размера** — потяните за уголок ◢; шрифты масштабируются вместе с окном.
- **9 языков интерфейса**: English, Русский, Français, Deutsch, Español, 中文, Português, हिन्दी, العربية — переключаются мгновенно кнопкой языка.
- **Выбор системного шрифта только для цифр времени** — любой установленный в Windows шрифт (с живым поиском); остальной интерфейс сохраняет стандартный шрифт.
- **Сохранение настроек** — цвета, прозрачность, язык, шрифт цифр, размер, позиция и др. сохраняются в `settings.json` рядом со скриптом.

## Требования

- Windows 10 / 11
- Python 3.10 или новее **с Tkinter** (входит в официальный установщик с python.org)

## Быстрый старт

1. Скачайте или клонируйте репозиторий.
2. Дважды щёлкните по **`start_timer.bat`** или **`timer.pyw`**, либо выполните:
   ```bat
   pythonw timer.pyw
   ```

Запускатор ищет в PATH по очереди `pythonw`, `pyw`, затем `python` / `py`.

## Лицензия

[MIT](LICENSE)

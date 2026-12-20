# -*- coding: utf-8 -*-
"""
Таймер / Секундомер / Часы — полупрозрачное окно без рамки для Windows 10.
Только стандартная библиотека Python (tkinter, colorsys, math, time, datetime, json, os, ctypes, winsound).

Вкладки:  Таймер (обратный отсчёт) · Секундомер (отсчёт вперёд) · Часы (текущее время)
Цвет фона: цветовой круг в стиле Adobe (кольцо Hue + квадрат Saturation/Value)
Размер:    уголок ◢ в правом нижнем углу — ресайз с сохранением пропорций и масштабом шрифтов
Настройки: settings.json рядом со скриптом (цвет, прозрачность, поверх окон, вкладка, масштаб, позиция)
"""
import colorsys
import ctypes
import datetime
import json
import math
import os
import time
import tkinter as tk
import tkinter.font as tkfont

try:
    import winsound
except ImportError:  # не Windows (например, тесты под Linux)
    winsound = None

# Чёткий рендер шрифтов на Windows 10 (HiDPI)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")

DEFAULT_BG = "#000000"
DEFAULT_FG = "#FFFFFF"
DEFAULT_ALPHA = 0.80
FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"

MIN_WIDTH = 260
MAX_WIDTH = 1200
MIN_ALPHA = 0.25

TABS = (("timer", "Таймер"), ("stopwatch", "Секундомер"), ("clock", "Часы"))

PRESET_COLORS = (
    ("Чёрный", "#000000"),
    ("Графит", "#181A1F"),
    ("Тёмно-синий", "#0B1628"),
    ("Бордовый", "#240B12"),
    ("Изумруд", "#0A1F18"),
    ("Фиолетовый", "#1A0E26"),
)

FONT_PRESET_COLORS = (
    ("Белый", "#FFFFFF"),
    ("Светло-серый", "#D0D0D0"),
    ("Янтарный", "#FFB020"),
    ("Зелёный", "#4ADE80"),
    ("Голубой", "#60A5FA"),
    ("Чёрный", "#000000"),
)

WEEKDAYS_RU = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")
MONTHS_RU_GEN = ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек")


# ───────────────────────────── Цвет: чистые функции ─────────────────────────────

def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def is_valid_hex(text):
    if not isinstance(text, str):
        return False
    t = text.strip()
    if t.startswith("#"):
        t = t[1:]
    return len(t) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in t)


def normalize_hex(text):
    """'#abc' / 'AABBCC' -> '#AABBCC'. Бросает ValueError для мусора."""
    if not is_valid_hex(text):
        raise ValueError(f"Некорректный HEX-цвет: {text!r}")
    t = text.strip().lstrip("#")
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    return "#" + t.upper()


def hex_to_rgb(text):
    t = normalize_hex(text)[1:]
    return tuple(int(t[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    r, g, b = (int(clamp(round(c), 0, 255)) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_to_hsv(rgb):
    r, g, b = (c / 255.0 for c in rgb)
    return colorsys.rgb_to_hsv(r, g, b)  # h, s, v в диапазоне 0..1


def hsv_to_rgb(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, clamp(s, 0.0, 1.0), clamp(v, 0.0, 1.0))
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def mix(c1, c2, t):
    """Линейная смесь двух RGB: t=0 -> c1, t=1 -> c2."""
    return tuple(a + (b - a) * t for a, b in zip(c1, c2))


def relative_luminance(rgb):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(rgb1, rgb2):
    l1, l2 = relative_luminance(rgb1), relative_luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


FG_LIGHT = (245, 245, 245)
FG_DARK = (18, 18, 18)


def derive_theme(bg_hex, fg_hex=DEFAULT_FG):
    """Цвет фона задаёт только фон и тонкие оттенки панелей/кнопок/рамки.
    Цвет шрифта задаётся отдельно (fg_hex) и НЕ зависит от цвета фона."""
    bg = hex_to_rgb(bg_hex)
    fg = hex_to_rgb(fg_hex)
    # Панели чуть светлее на тёмном фоне и чуть темнее на светлом — только оттенки фона
    light_bg = relative_luminance(bg) > 0.40
    ink = (0, 0, 0) if light_bg else (255, 255, 255)

    def toward_ink(t):
        return rgb_to_hex(mix(bg, ink, t))

    return {
        "light_bg": light_bg,
        "bg": rgb_to_hex(bg),
        "panel": toward_ink(0.07),
        "btn": toward_ink(0.12),
        "btn_hover": toward_ink(0.20),
        "border": toward_ink(0.17),
        "tab_active": toward_ink(0.16),
        "fg": rgb_to_hex(fg),
        "muted": rgb_to_hex(mix(fg, bg, 0.40)),
        "primary": "#1E7A4C",
        "primary_hover": "#26965E",
        "pause": "#9E6A14",
        "pause_hover": "#BD801A",
        "on_primary": "#FFFFFF",
        "close_hover": "#7A1E1E",
        "warn": "#FFB020",
        "alarm": "#FF4D4F",
        "alarm_dim": "#662020",
        "accent": "#4A9EFF",
    }


# ───────────────────────── Геометрия цветового круга ─────────────────────────

class WheelGeometry:
    """Кольцо Hue снаружи, квадрат Saturation/Value внутри (как в Adobe)."""

    def __init__(self, size=190):
        self.size = size
        self.cx = self.cy = size / 2.0
        self.r_out = size / 2.0 - 2.0
        self.ring_w = size * 0.12
        self.r_in = self.r_out - self.ring_w
        half = (self.r_in - size * 0.035) / math.sqrt(2.0)
        self.half = half
        self.sq_left = self.cx - half
        self.sq_top = self.cy - half
        self.sq_size = 2.0 * half

    def hue_at(self, x, y):
        """Угол точки -> Hue 0..1. 0° (красный) справа, дальше против часовой стрелки."""
        dx = x - self.cx
        dy = y - self.cy
        return (math.degrees(math.atan2(-dy, dx)) % 360.0) / 360.0

    def hue_to_xy(self, h, radius=None):
        if radius is None:
            radius = (self.r_in + self.r_out) / 2.0
        a = math.radians(h * 360.0)
        return self.cx + math.cos(a) * radius, self.cy - math.sin(a) * radius

    def hit_ring(self, x, y, tolerance=3.0):
        d = math.hypot(x - self.cx, y - self.cy)
        return (self.r_in - tolerance) <= d <= (self.r_out + tolerance)

    def hit_square(self, x, y):
        return (self.sq_left <= x <= self.sq_left + self.sq_size
                and self.sq_top <= y <= self.sq_top + self.sq_size)

    def sv_at(self, x, y):
        """Точка в квадрате -> (S, V); S слева направо, V снизу вверх. Зажимается в квадрат."""
        s = (x - self.sq_left) / self.sq_size
        v = 1.0 - (y - self.sq_top) / self.sq_size
        return clamp(s, 0.0, 1.0), clamp(v, 0.0, 1.0)

    def sv_to_xy(self, s, v):
        return self.sq_left + s * self.sq_size, self.sq_top + (1.0 - v) * self.sq_size


def _edge_coverage(d, r_in, r_out, aa=1.0):
    """Покрытие пикселя кольцом со сглаживанием краёв (0..1)."""
    outer = clamp((r_out - d) / aa + 0.5, 0.0, 1.0)
    inner = clamp((d - r_in) / aa + 0.5, 0.0, 1.0)
    return outer * inner


def render_wheel_rows(geom, hue, bg_rgb):
    """Возвращает строки пикселей '#RRGGBB ...' для PhotoImage.put (быстро, чистый Python)."""
    size = geom.size
    cx, cy = geom.cx, geom.cy
    r_in, r_out = geom.r_in, geom.r_out
    sq_l, sq_t, sq_s = geom.sq_left, geom.sq_top, geom.sq_size
    bg_hex = rgb_to_hex(bg_rgb)
    hue_cache = [rgb_to_hex(hsv_to_rgb(geom.hue_at(x + 0.5, 0), 1.0, 1.0)) for x in range(size)]  # placeholder
    rows = []
    atan2 = math.atan2
    degrees = math.degrees
    for y in range(size):
        py = y + 0.5
        dy = py - cy
        row = []
        in_sq_y = sq_t <= py <= sq_t + sq_s
        v = 1.0 - (py - sq_t) / sq_s if in_sq_y else 0.0
        for x in range(size):
            px = x + 0.5
            dx = px - cx
            d = math.hypot(dx, dy)
            if d > r_out + 1.0:
                row.append(bg_hex)
                continue
            if d >= r_in - 1.0:
                cov = _edge_coverage(d, r_in, r_out)
                h = (degrees(atan2(-dy, dx)) % 360.0) / 360.0
                col = hsv_to_rgb(h, 1.0, 1.0)
                row.append(rgb_to_hex(col if cov >= 0.999 else mix(bg_rgb, col, cov)))
                continue
            if in_sq_y and sq_l <= px <= sq_l + sq_s:
                s = (px - sq_l) / sq_s
                row.append(rgb_to_hex(hsv_to_rgb(hue, s, v)))
                continue
            row.append(bg_hex)
        rows.append("{" + " ".join(row) + "}")
    del hue_cache
    return " ".join(rows)


# ───────────────────────── Форматирование времени ─────────────────────────

def format_countdown(remaining, running):
    """Остаток -> 'MM:SS' или 'HH:MM:SS'. Во время хода секунды округляются вверх."""
    if running:
        secs = int(math.ceil(remaining - 1e-9))
    else:
        secs = int(round(remaining))
    secs = max(0, secs)
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def format_stopwatch(elapsed):
    """Прошедшее время -> 'MM:SS.d', после часа 'H:MM:SS.d' (десятые доли)."""
    tenths = int(max(0.0, elapsed) * 10.0 + 1e-6)
    d = tenths % 10
    total = tenths // 10
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:d}:{m:02d}:{s:02d}.{d}"
    return f"{m:02d}:{s:02d}.{d}"


def format_clock(now, show_seconds=True):
    return now.strftime("%H:%M:%S" if show_seconds else "%H:%M")


def format_date_ru(now):
    return f"{WEEKDAYS_RU[now.weekday()]}, {now.day} {MONTHS_RU_GEN[now.month - 1]} {now.year}"


# ───────────────────────── Модели (без GUI) ─────────────────────────

class CountdownModel:
    """Обратный отсчёт на основе time.monotonic() — не «плывёт»."""

    def __init__(self, seconds=600):
        self.initial = float(seconds)
        self.remaining = float(seconds)
        self.running = False
        self.finished = False
        self.end = 0.0

    def start(self, now):
        if self.running or self.remaining <= 0:
            return False
        self.finished = False
        self.running = True
        self.end = now + self.remaining
        return True

    def pause(self, now):
        if self.running:
            self.remaining = max(0.0, self.end - now)
            self.running = False

    def update(self, now):
        """Пересчитывает остаток. Возвращает True, если отсчёт только что завершился."""
        if not self.running:
            return False
        self.remaining = max(0.0, self.end - now)
        if self.remaining <= 0.0:
            self.running = False
            self.finished = True
            return True
        return False

    def set_seconds(self, seconds):
        self.running = False
        self.finished = False
        self.initial = float(max(0, seconds))
        self.remaining = self.initial

    def reset(self):
        self.running = False
        self.finished = False
        self.remaining = self.initial

    @property
    def paused(self):
        return (not self.running and not self.finished
                and 0 < self.remaining < self.initial)

    @property
    def idle(self):
        return not self.running and not self.finished and self.remaining == self.initial


class StopwatchModel:
    """Секундомер (отсчёт вперёд) на time.monotonic()."""

    def __init__(self):
        self.elapsed = 0.0
        self.running = False
        self.started_at = 0.0
        self.laps = []

    def start(self, now):
        if not self.running:
            self.running = True
            self.started_at = now - self.elapsed

    def pause(self, now):
        if self.running:
            self.elapsed = max(0.0, now - self.started_at)
            self.running = False

    def toggle(self, now):
        if self.running:
            self.pause(now)
        else:
            self.start(now)

    def current(self, now):
        return max(0.0, now - self.started_at) if self.running else self.elapsed

    def lap(self, now):
        if self.running:
            self.laps.append(self.current(now))
            return self.laps[-1]
        return None

    def reset(self):
        self.elapsed = 0.0
        self.running = False
        self.laps = []

    @property
    def paused(self):
        return not self.running and self.elapsed > 0


# ───────────────────────────── Языки интерфейса ─────────────────────────────

LANGUAGES = (
    ("ru", "Русский"),
    ("en", "English"),
    ("fr", "Français"),
    ("de", "Deutsch"),
    ("es", "Español"),
    ("zh", "中文"),
    ("pt", "Português"),
    ("hi", "हिन्दी"),
    ("ar", "العربية"),
)
LANG_CODES = tuple(code for code, _ in LANGUAGES)
DEFAULT_LANG = "ru"

# Каждый ключ обязан присутствовать во всех 9 языках (проверяется автотестом).
TRANSLATIONS = {
    "ru": {
        "tab_timer": "Таймер", "tab_stopwatch": "Секундомер", "tab_clock": "Часы",
        "start": "Старт", "pause": "Пауза", "resume": "Продолжить", "reset": "Сброс",
        "lap": "Круг", "ok": "Ок",
        "paused": "Пауза", "time_up": "Время вышло!", "need_time": "Укажите время больше 0",
        "running": "Идёт отсчёт", "laps_count": "Кругов: {n}", "lap_n": "Круг {n}",
        "laps_here": "Круги появятся здесь",
        "unit_h": "ч", "unit_m": "м", "unit_s": "с",
        "preset_m": "{n}м", "preset_h": "{n}ч",
        "seconds_on": "Секунды: вкл", "seconds_off": "Секунды: выкл",
        "bg": "Фон", "fg": "Шрифт",
        "tip_bg": "Цвет фона", "tip_fg": "Цвет шрифта", "tip_font": "Шрифт цифр",
        "tip_lang": "Язык", "tip_pin": "Поверх всех окон", "tip_compact": "Компактный режим",
        "tip_alpha": "Прозрачность", "tip_close": "Закрыть",
        "font_title": "ШРИФТ ЦИФР", "font_search": "Поиск шрифта…", "font_none": "Ничего не найдено",
        "c_black": "Чёрный", "c_graphite": "Графит", "c_navy": "Тёмно-синий", "c_bordo": "Бордовый",
        "c_emerald": "Изумруд", "c_violet": "Фиолетовый", "c_white": "Белый",
        "c_lightgray": "Светло-серый", "c_amber": "Янтарный", "c_green": "Зелёный", "c_blue": "Голубой",
        "weekdays": ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"),
        "months": ("янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"),
        "date_fmt": "{wd}, {d} {mon} {y}",
    },
    "en": {
        "tab_timer": "Timer", "tab_stopwatch": "Stopwatch", "tab_clock": "Clock",
        "start": "Start", "pause": "Pause", "resume": "Resume", "reset": "Reset",
        "lap": "Lap", "ok": "OK",
        "paused": "Paused", "time_up": "Time's up!", "need_time": "Set a time greater than 0",
        "running": "Running", "laps_count": "Laps: {n}", "lap_n": "Lap {n}",
        "laps_here": "Laps will appear here",
        "unit_h": "h", "unit_m": "m", "unit_s": "s",
        "preset_m": "{n}m", "preset_h": "{n}h",
        "seconds_on": "Seconds: on", "seconds_off": "Seconds: off",
        "bg": "Background", "fg": "Text",
        "tip_bg": "Background color", "tip_fg": "Font color", "tip_font": "Digits font",
        "tip_lang": "Language", "tip_pin": "Always on top", "tip_compact": "Compact mode",
        "tip_alpha": "Opacity", "tip_close": "Close",
        "font_title": "DIGITS FONT", "font_search": "Search fonts…", "font_none": "No fonts found",
        "c_black": "Black", "c_graphite": "Graphite", "c_navy": "Dark blue", "c_bordo": "Burgundy",
        "c_emerald": "Emerald", "c_violet": "Violet", "c_white": "White",
        "c_lightgray": "Light gray", "c_amber": "Amber", "c_green": "Green", "c_blue": "Sky blue",
        "weekdays": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
        "months": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
        "date_fmt": "{wd}, {d} {mon} {y}",
    },
    "fr": {
        "tab_timer": "Minuteur", "tab_stopwatch": "Chronomètre", "tab_clock": "Horloge",
        "start": "Démarrer", "pause": "Pause", "resume": "Reprendre", "reset": "Réinitialiser",
        "lap": "Tour", "ok": "OK",
        "paused": "En pause", "time_up": "Temps écoulé !", "need_time": "Indiquez une durée supérieure à 0",
        "running": "En cours", "laps_count": "Tours : {n}", "lap_n": "Tour {n}",
        "laps_here": "Les tours apparaîtront ici",
        "unit_h": "h", "unit_m": "min", "unit_s": "s",
        "preset_m": "{n} min", "preset_h": "{n} h",
        "seconds_on": "Secondes : affichées", "seconds_off": "Secondes : masquées",
        "bg": "Fond", "fg": "Texte",
        "tip_bg": "Couleur de fond", "tip_fg": "Couleur du texte", "tip_font": "Police des chiffres",
        "tip_lang": "Langue", "tip_pin": "Toujours au premier plan", "tip_compact": "Mode compact",
        "tip_alpha": "Opacité", "tip_close": "Fermer",
        "font_title": "POLICE DES CHIFFRES", "font_search": "Rechercher une police…", "font_none": "Aucune police trouvée",
        "c_black": "Noir", "c_graphite": "Graphite", "c_navy": "Bleu foncé", "c_bordo": "Bordeaux",
        "c_emerald": "Émeraude", "c_violet": "Violet", "c_white": "Blanc",
        "c_lightgray": "Gris clair", "c_amber": "Ambre", "c_green": "Vert", "c_blue": "Bleu ciel",
        "weekdays": ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."),
        "months": ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."),
        "date_fmt": "{wd} {d} {mon} {y}",
    },
    "de": {
        "tab_timer": "Timer", "tab_stopwatch": "Stoppuhr", "tab_clock": "Uhr",
        "start": "Start", "pause": "Pause", "resume": "Weiter", "reset": "Zurücksetzen",
        "lap": "Runde", "ok": "OK",
        "paused": "Pausiert", "time_up": "Zeit abgelaufen!", "need_time": "Zeit größer als 0 angeben",
        "running": "Läuft", "laps_count": "Runden: {n}", "lap_n": "Runde {n}",
        "laps_here": "Runden erscheinen hier",
        "unit_h": "Std", "unit_m": "Min", "unit_s": "Sek",
        "preset_m": "{n} Min", "preset_h": "{n} Std",
        "seconds_on": "Sekunden: an", "seconds_off": "Sekunden: aus",
        "bg": "Hintergrund", "fg": "Schrift",
        "tip_bg": "Hintergrundfarbe", "tip_fg": "Schriftfarbe", "tip_font": "Ziffernschrift",
        "tip_lang": "Sprache", "tip_pin": "Immer im Vordergrund", "tip_compact": "Kompaktmodus",
        "tip_alpha": "Deckkraft", "tip_close": "Schließen",
        "font_title": "ZIFFERNSCHRIFT", "font_search": "Schrift suchen…", "font_none": "Keine Schriften gefunden",
        "c_black": "Schwarz", "c_graphite": "Graphit", "c_navy": "Dunkelblau", "c_bordo": "Bordeaux",
        "c_emerald": "Smaragd", "c_violet": "Violett", "c_white": "Weiß",
        "c_lightgray": "Hellgrau", "c_amber": "Bernstein", "c_green": "Grün", "c_blue": "Hellblau",
        "weekdays": ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
        "months": ("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
        "date_fmt": "{wd}, {d}. {mon} {y}",
    },
    "es": {
        "tab_timer": "Temporizador", "tab_stopwatch": "Cronómetro", "tab_clock": "Reloj",
        "start": "Iniciar", "pause": "Pausa", "resume": "Continuar", "reset": "Reiniciar",
        "lap": "Vuelta", "ok": "OK",
        "paused": "En pausa", "time_up": "¡Se acabó el tiempo!", "need_time": "Indica un tiempo mayor que 0",
        "running": "En marcha", "laps_count": "Vueltas: {n}", "lap_n": "Vuelta {n}",
        "laps_here": "Las vueltas aparecerán aquí",
        "unit_h": "h", "unit_m": "min", "unit_s": "s",
        "preset_m": "{n} min", "preset_h": "{n} h",
        "seconds_on": "Segundos: sí", "seconds_off": "Segundos: no",
        "bg": "Fondo", "fg": "Texto",
        "tip_bg": "Color de fondo", "tip_fg": "Color del texto", "tip_font": "Fuente de los dígitos",
        "tip_lang": "Idioma", "tip_pin": "Siempre visible", "tip_compact": "Modo compacto",
        "tip_alpha": "Opacidad", "tip_close": "Cerrar",
        "font_title": "FUENTE DE LOS DÍGITOS", "font_search": "Buscar fuente…", "font_none": "No se encontraron fuentes",
        "c_black": "Negro", "c_graphite": "Grafito", "c_navy": "Azul oscuro", "c_bordo": "Burdeos",
        "c_emerald": "Esmeralda", "c_violet": "Violeta", "c_white": "Blanco",
        "c_lightgray": "Gris claro", "c_amber": "Ámbar", "c_green": "Verde", "c_blue": "Celeste",
        "weekdays": ("lun", "mar", "mié", "jue", "vie", "sáb", "dom"),
        "months": ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"),
        "date_fmt": "{wd}, {d} {mon} {y}",
    },
    "zh": {
        "tab_timer": "计时器", "tab_stopwatch": "秒表", "tab_clock": "时钟",
        "start": "开始", "pause": "暂停", "resume": "继续", "reset": "重置",
        "lap": "计次", "ok": "确定",
        "paused": "已暂停", "time_up": "时间到！", "need_time": "请设置大于 0 的时间",
        "running": "计时中", "laps_count": "计次：{n}", "lap_n": "计次 {n}",
        "laps_here": "计次记录将显示在这里",
        "unit_h": "时", "unit_m": "分", "unit_s": "秒",
        "preset_m": "{n}分", "preset_h": "{n}时",
        "seconds_on": "秒：显示", "seconds_off": "秒：隐藏",
        "bg": "背景", "fg": "文字",
        "tip_bg": "背景颜色", "tip_fg": "字体颜色", "tip_font": "数字字体",
        "tip_lang": "语言", "tip_pin": "窗口置顶", "tip_compact": "紧凑模式",
        "tip_alpha": "不透明度", "tip_close": "关闭",
        "font_title": "数字字体", "font_search": "搜索字体…", "font_none": "未找到字体",
        "c_black": "黑色", "c_graphite": "石墨灰", "c_navy": "深蓝色", "c_bordo": "酒红色",
        "c_emerald": "祖母绿", "c_violet": "紫色", "c_white": "白色",
        "c_lightgray": "浅灰色", "c_amber": "琥珀色", "c_green": "绿色", "c_blue": "天蓝色",
        "weekdays": ("周一", "周二", "周三", "周四", "周五", "周六", "周日"),
        "months": ("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
        "date_fmt": "{y}年{mon}{d}日 {wd}",
    },
    "pt": {
        "tab_timer": "Temporizador", "tab_stopwatch": "Cronômetro", "tab_clock": "Relógio",
        "start": "Iniciar", "pause": "Pausar", "resume": "Continuar", "reset": "Redefinir",
        "lap": "Volta", "ok": "OK",
        "paused": "Pausado", "time_up": "Tempo esgotado!", "need_time": "Defina um tempo maior que 0",
        "running": "Em andamento", "laps_count": "Voltas: {n}", "lap_n": "Volta {n}",
        "laps_here": "As voltas aparecerão aqui",
        "unit_h": "h", "unit_m": "min", "unit_s": "s",
        "preset_m": "{n} min", "preset_h": "{n} h",
        "seconds_on": "Segundos: sim", "seconds_off": "Segundos: não",
        "bg": "Fundo", "fg": "Texto",
        "tip_bg": "Cor de fundo", "tip_fg": "Cor do texto", "tip_font": "Fonte dos dígitos",
        "tip_lang": "Idioma", "tip_pin": "Sempre no topo", "tip_compact": "Modo compacto",
        "tip_alpha": "Opacidade", "tip_close": "Fechar",
        "font_title": "FONTE DOS DÍGITOS", "font_search": "Pesquisar fonte…", "font_none": "Nenhuma fonte encontrada",
        "c_black": "Preto", "c_graphite": "Grafite", "c_navy": "Azul-escuro", "c_bordo": "Bordô",
        "c_emerald": "Esmeralda", "c_violet": "Violeta", "c_white": "Branco",
        "c_lightgray": "Cinza-claro", "c_amber": "Âmbar", "c_green": "Verde", "c_blue": "Azul-claro",
        "weekdays": ("seg", "ter", "qua", "qui", "sex", "sáb", "dom"),
        "months": ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"),
        "date_fmt": "{wd}, {d} {mon} {y}",
    },
    "hi": {
        "tab_timer": "टाइमर", "tab_stopwatch": "स्टॉपवॉच", "tab_clock": "घड़ी",
        "start": "शुरू", "pause": "रोकें", "resume": "जारी रखें", "reset": "रीसेट",
        "lap": "लैप", "ok": "ठीक है",
        "paused": "रुका हुआ", "time_up": "समय समाप्त!", "need_time": "0 से अधिक समय दर्ज करें",
        "running": "चल रहा है", "laps_count": "लैप: {n}", "lap_n": "लैप {n}",
        "laps_here": "लैप यहाँ दिखेंगे",
        "unit_h": "घं", "unit_m": "मि", "unit_s": "से",
        "preset_m": "{n} मि", "preset_h": "{n} घं",
        "seconds_on": "सेकंड: चालू", "seconds_off": "सेकंड: बंद",
        "bg": "पृष्ठभूमि", "fg": "अक्षर",
        "tip_bg": "पृष्ठभूमि का रंग", "tip_fg": "अक्षरों का रंग", "tip_font": "अंकों का फ़ॉन्ट",
        "tip_lang": "भाषा", "tip_pin": "हमेशा सबसे ऊपर", "tip_compact": "संक्षिप्त मोड",
        "tip_alpha": "अपारदर्शिता", "tip_close": "बंद करें",
        "font_title": "अंकों का फ़ॉन्ट", "font_search": "फ़ॉन्ट खोजें…", "font_none": "कोई फ़ॉन्ट नहीं मिला",
        "c_black": "काला", "c_graphite": "ग्रेफ़ाइट", "c_navy": "गहरा नीला", "c_bordo": "मैरून",
        "c_emerald": "पन्ना", "c_violet": "बैंगनी", "c_white": "सफ़ेद",
        "c_lightgray": "हल्का स्लेटी", "c_amber": "अंबर", "c_green": "हरा", "c_blue": "आसमानी नीला",
        "weekdays": ("सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "रवि"),
        "months": ("जन॰", "फ़र॰", "मार्च", "अप्रैल", "मई", "जून", "जुल॰", "अग॰", "सित॰", "अक्तू॰", "नव॰", "दिस॰"),
        "date_fmt": "{wd}, {d} {mon} {y}",
    },
    "ar": {
        "tab_timer": "مؤقت", "tab_stopwatch": "ساعة إيقاف", "tab_clock": "الساعة",
        "start": "ابدأ", "pause": "إيقاف مؤقت", "resume": "متابعة", "reset": "إعادة ضبط",
        "lap": "لفة", "ok": "حسنًا",
        "paused": "متوقف مؤقتًا", "time_up": "انتهى الوقت!", "need_time": "حدد وقتًا أكبر من 0",
        "running": "قيد التشغيل", "laps_count": "اللفات: {n}", "lap_n": "لفة {n}",
        "laps_here": "ستظهر اللفات هنا",
        "unit_h": "س", "unit_m": "د", "unit_s": "ث",
        "preset_m": "{n} د", "preset_h": "{n} س",
        "seconds_on": "الثواني: ظاهرة", "seconds_off": "الثواني: مخفية",
        "bg": "الخلفية", "fg": "الخط",
        "tip_bg": "لون الخلفية", "tip_fg": "لون الخط", "tip_font": "خط الأرقام",
        "tip_lang": "اللغة", "tip_pin": "دائمًا في المقدمة", "tip_compact": "الوضع المضغوط",
        "tip_alpha": "الشفافية", "tip_close": "إغلاق",
        "font_title": "خط الأرقام", "font_search": "بحث عن خط…", "font_none": "لم يتم العثور على خطوط",
        "c_black": "أسود", "c_graphite": "رمادي غامق", "c_navy": "أزرق داكن", "c_bordo": "عنابي",
        "c_emerald": "زمردي", "c_violet": "بنفسجي", "c_white": "أبيض",
        "c_lightgray": "رمادي فاتح", "c_amber": "كهرماني", "c_green": "أخضر", "c_blue": "أزرق سماوي",
        "weekdays": ("الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"),
        "months": ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"),
        "date_fmt": "{wd}، {d} {mon} {y}",
    },
}

PRESET_COLOR_KEYS = ("c_black", "c_graphite", "c_navy", "c_bordo", "c_emerald", "c_violet")
FONT_PRESET_COLOR_KEYS = ("c_white", "c_lightgray", "c_amber", "c_green", "c_blue", "c_black")
PRESET_SECONDS = ((1, "m"), (5, "m"), (10, "m"), (15, "m"), (25, "m"), (45, "m"), (1, "h"))


def tr(lang, key, **kw):
    table = TRANSLATIONS.get(lang) or TRANSLATIONS[DEFAULT_LANG]
    text = table.get(key)
    if text is None:
        text = TRANSLATIONS[DEFAULT_LANG].get(key, key)
    return text.format(**kw) if kw else text


def format_date_localized(now, lang):
    t = TRANSLATIONS.get(lang) or TRANSLATIONS[DEFAULT_LANG]
    return t["date_fmt"].format(wd=t["weekdays"][now.weekday()], d=now.day,
                                mon=t["months"][now.month - 1], y=now.year)


# ───────────────────────────── Системные шрифты ─────────────────────────────

DEFAULT_DISPLAY_FONT = "Consolas"


def system_font_families(root):
    """Все установленные семейства шрифтов: без дублей, без вертикальных '@...', по алфавиту."""
    try:
        fams = tkfont.families(root)
    except Exception:
        fams = ()
    seen = {}
    for f in fams:
        f = str(f).strip()
        if not f or f.startswith("@"):
            continue
        seen.setdefault(f.casefold(), f)
    return sorted(seen.values(), key=lambda s: s.casefold())


def filter_fonts(fonts, query):
    q = (query or "").strip().casefold()
    if not q:
        return list(fonts)
    starts = [f for f in fonts if f.casefold().startswith(q)]
    contains = [f for f in fonts if q in f.casefold() and not f.casefold().startswith(q)]
    return starts + contains


def resolve_display_font(name, fonts):
    """Сохранённый шрифт, если он установлен (без учёта регистра), иначе Consolas."""
    if isinstance(name, str) and name.strip():
        key = name.strip().casefold()
        for f in fonts:
            if f.casefold() == key:
                return f
        if key == DEFAULT_DISPLAY_FONT.casefold():
            return DEFAULT_DISPLAY_FONT
    return DEFAULT_DISPLAY_FONT


# ───────────────────────── Настройки ─────────────────────────

DEFAULT_SETTINGS = {
    "bg_color": DEFAULT_BG,
    "fg_color": DEFAULT_FG,
    "alpha": DEFAULT_ALPHA,
    "topmost": True,
    "active_tab": "timer",
    "scale": 1.0,
    "window_x": None,
    "window_y": None,
    "compact": False,
    "clock_seconds": True,
    "language": DEFAULT_LANG,
    "display_font": DEFAULT_DISPLAY_FONT,
}


def load_settings(path=SETTINGS_PATH):
    data = dict(DEFAULT_SETTINGS)
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            data.update({k: v for k, v in raw.items() if k in DEFAULT_SETTINGS})
    except Exception:
        pass
    # Валидация
    try:
        data["bg_color"] = normalize_hex(data["bg_color"])
    except Exception:
        data["bg_color"] = DEFAULT_BG
    try:
        data["fg_color"] = normalize_hex(data["fg_color"])
    except Exception:
        data["fg_color"] = DEFAULT_FG
    try:
        data["alpha"] = clamp(float(data["alpha"]), MIN_ALPHA, 1.0)
    except Exception:
        data["alpha"] = DEFAULT_ALPHA
    try:
        data["scale"] = clamp(float(data["scale"]), 0.3, 6.0)
    except Exception:
        data["scale"] = 1.0
    data["topmost"] = bool(data["topmost"])
    data["compact"] = bool(data["compact"])
    data["clock_seconds"] = bool(data["clock_seconds"])
    if data["language"] not in LANG_CODES:
        data["language"] = DEFAULT_LANG
    if not isinstance(data["display_font"], str) or not data["display_font"].strip():
        data["display_font"] = DEFAULT_DISPLAY_FONT
    if data["active_tab"] not in [t for t, _ in TABS]:
        data["active_tab"] = "timer"
    for k in ("window_x", "window_y"):
        try:
            data[k] = None if data[k] is None else int(data[k])
        except Exception:
            data[k] = None
    return data


def save_settings(data, path=SETTINGS_PATH):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: data.get(k, DEFAULT_SETTINGS[k]) for k in DEFAULT_SETTINGS},
                      f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def clamp_window_pos(x, y, w, h, bounds):
    """Зажимает позицию окна в границы экрана (sx, sy, sw, sh), чтобы оно не открылось за экраном."""
    sx, sy, sw, sh = bounds
    max_x = sx + max(0, sw - w)
    max_y = sy + max(0, sh - h)
    return int(clamp(int(x), sx, max_x)), int(clamp(int(y), sy, max_y))


def get_screen_bounds(root):
    """Виртуальный рабочий стол (все мониторы) на Windows, иначе основной экран Tk."""
    try:
        u = ctypes.windll.user32
        x, y = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
        w, h = u.GetSystemMetrics(78), u.GetSystemMetrics(79)
        if w > 0 and h > 0:
            return x, y, w, h
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


# ───────────────────────────── Приложение ─────────────────────────────

class TimerApp:
    def __init__(self, root: tk.Tk, settings_path: str = SETTINGS_PATH) -> None:
        self.root = root
        self.settings_path = settings_path
        self.settings = load_settings(settings_path)

        self.root.title("Таймер")
        self.root.overrideredirect(True)

        self.alpha = self.settings["alpha"]
        self.topmost = self.settings["topmost"]
        self.compact = self.settings["compact"]
        self.clock_seconds = self.settings["clock_seconds"]
        self.active_tab = self.settings["active_tab"]
        self.bg_color = self.settings["bg_color"]
        self.fg_color = self.settings["fg_color"]
        self.lang = self.settings["language"]
        self.scale = 1.0
        self.theme = derive_theme(self.bg_color, self.fg_color)

        self.root.attributes("-alpha", self.alpha)
        self.root.attributes("-topmost", self.topmost)
        self.root.configure(bg=self.theme["bg"])

        # Масштаб интерфейса: размер экрана в пикселях / 96 dpi (учитывает масштаб Windows)
        try:
            self.dpi_factor = max(1.0, float(self.root.winfo_fpixels("1i")) / 96.0)
        except Exception:
            self.dpi_factor = 1.0

        # Модели
        self.timer = CountdownModel(600)
        self.stopwatch = StopwatchModel()

        # Служебные задания after()
        self._timer_job = None
        self._sw_job = None
        self._clock_job = None
        self._flash_job = None
        self._flash_state = False
        self._beep_count = 0
        self._save_job = None
        self._resize_job = None

        # Перетаскивание / ресайз
        self._drag_x = 0
        self._drag_y = 0
        self._rs = None

        # Реестры виджетов для масштабирования и перекраски
        self.fonts = {}          # name -> (tkfont.Font, base_size)
        self._font_widgets = []  # (widget, font_name)
        self._pad_widgets = []   # (widget, option, base_value)
        self._roles = []         # (widget, {option: role})
        self._hovers = []        # (widget, role_normal, role_hover)
        self.base_sizes = {}     # (tab, compact) -> (w, h)
        self.picker = None
        self.font_picker = None
        self.lang_menu = None
        self.timer_status = (" ", "muted")  # (ключ перевода или текст, роль цвета)

        # Переменные ввода таймера
        self.h_var = tk.StringVar(value="00")
        self.m_var = tk.StringVar(value="10")
        self.s_var = tk.StringVar(value="00")

        self._build_ui()
        self.system_fonts = system_font_families(self.root)
        self.display_font = resolve_display_font(self.settings["display_font"], self.system_fonts)
        self._apply_display_font()
        self._bind_events()
        self._apply_theme()
        self._apply_language()
        self._measure_base_sizes()

        # Восстановление масштаба и позиции
        self.scale = self._clamp_scale(self.settings["scale"])
        self._apply_layout(initial=True)
        self._restore_position()

        self._update_timer_display()
        self._update_sw_display()
        self._clock_tick()

    # ───────────── Шрифты / реестры ─────────────

    def _font(self, name, family, size, weight="normal"):
        f = tkfont.Font(root=self.root, family=family, size=size, weight=weight)
        self.fonts[name] = (f, size)
        return f

    def _reg(self, widget, font_name=None, roles=None, pads=None):
        if font_name:
            widget.configure(font=self.fonts[font_name][0])
            self._font_widgets.append((widget, font_name))
        if roles:
            self._roles.append((widget, roles))
        if pads:
            for opt, val in pads.items():
                self._pad_widgets.append((widget, opt, val))
        return widget

    def _hover(self, widget, normal_role, hover_role):
        self._hovers.append((widget, normal_role, hover_role))
        widget.bind("<Enter>", lambda _e: widget.configure(bg=self.theme[hover_role]), add="+")
        widget.bind("<Leave>", lambda _e: widget.configure(bg=self.theme[normal_role]), add="+")

    def _drag_bind(self, widget):
        widget.bind("<ButtonPress-1>", self._start_drag)
        widget.bind("<B1-Motion>", self._do_drag)
        widget.bind("<ButtonRelease-1>", lambda _e: self._schedule_save())

    # ───────────── Построение интерфейса ─────────────

    def _build_ui(self) -> None:
        self._font("tab", FONT_UI, 9, "bold")
        self._font("icon", FONT_UI, 9)
        self._font("small", FONT_UI, 8)
        self._font("status", FONT_UI, 9)
        self._font("digits", FONT_MONO, 44, "bold")
        self._font("digits_sw", FONT_MONO, 38, "bold")
        self._font("date", FONT_UI, 11)
        self._font("input", FONT_MONO, 13, "bold")
        self._font("btn", FONT_UI, 10, "bold")
        self._font("btn2", FONT_UI, 10)
        self._font("preset", FONT_UI, 8)
        self._font("laps", FONT_MONO, 8)
        self._font("grip", FONT_UI, 9)

        t = self.theme
        self.frame = tk.Frame(self.root, highlightthickness=1, bd=0)
        self.frame.pack(fill="both", expand=True)
        self._reg(self.frame, roles={"bg": "bg", "highlightbackground": "border"},
                  pads={"padx": 14, "pady": 10})

        # ── Верхняя панель: вкладки слева, инструменты справа ──
        self.topbar = tk.Frame(self.frame, bd=0)
        self.topbar.pack(fill="x")
        self._reg(self.topbar, roles={"bg": "bg"})

        self.tabs_box = tk.Frame(self.topbar, bd=0)
        self.tabs_box.pack(side="left")
        self._reg(self.tabs_box, roles={"bg": "bg"})
        self.tab_lbls = {}
        for key, title in TABS:
            lbl = tk.Label(self.tabs_box, text=self.t("tab_" + key), bd=0, cursor="hand2")
            lbl.pack(side="left", padx=(0, 2))
            self._reg(lbl, "tab", {"fg": "muted"}, {"padx": 7, "pady": 2})
            lbl.bind("<Button-1>", lambda _e, k=key: self.switch_tab(k))
            self.tab_lbls[key] = lbl

        self.close_btn = self._icon_btn(self.topbar, "✕", self._on_close, hover_role="close_hover")
        self._tooltip(self.close_btn, "tip_close")
        self.close_btn.pack(side="right", padx=(3, 0))

        self.compact_btn = self._icon_btn(self.topbar, "▴", self._toggle_compact)
        self._tooltip(self.compact_btn, "tip_compact")
        self.compact_btn.pack(side="right", padx=1)

        self.pin_btn = self._icon_btn(self.topbar, "📌", self._toggle_topmost)
        self._tooltip(self.pin_btn, "tip_pin")
        self.pin_btn.pack(side="right", padx=1)

        # Образец текущего цвета фона — открывает цветовой круг
        self.swatch = tk.Canvas(self.topbar, width=16, height=16, bd=0, highlightthickness=1,
                                cursor="hand2")
        self.swatch.pack(side="right", padx=(4, 4))
        self._reg(self.swatch, roles={"highlightbackground": "muted"})
        self.swatch.bind("<Button-1>", lambda _e: self._toggle_picker("bg"))
        self._tooltip(self.swatch, "tip_bg")

        # Кнопка «A» цвета шрифта — открывает тот же цветовой круг в режиме «Шрифт»
        self.font_btn = tk.Label(self.topbar, text="A", bd=0, cursor="hand2",
                                 highlightthickness=1)
        self.font_btn.pack(side="right", padx=(4, 0))
        self._reg(self.font_btn, "tab", {"bg": "bg", "highlightbackground": "muted"}, {"padx": 4})
        self.font_btn.configure(fg=self.fg_color)
        self.font_btn.bind("<Button-1>", lambda _e: self._toggle_picker("fg"))
        self._tooltip(self.font_btn, "tip_fg")

        # Кнопка «Aa» — выбор шрифта цифр отсчёта из установленных в системе
        self.family_btn = tk.Label(self.topbar, text="Aa", bd=0, cursor="hand2")
        self.family_btn.pack(side="right", padx=(3, 0))
        self._reg(self.family_btn, "tab", {"bg": "bg", "fg": "fg"}, {"padx": 3})
        self._hover(self.family_btn, "bg", "btn_hover")
        self.family_btn.bind("<Button-1>", lambda _e: self._toggle_font_picker())
        self._tooltip(self.family_btn, "tip_font")

        # Кнопка языка (RU / EN / …) — список из 9 языков
        self.lang_btn = tk.Label(self.topbar, text=self.lang.upper(), bd=0, cursor="hand2")
        self.lang_btn.pack(side="right", padx=(3, 0))
        self._reg(self.lang_btn, "small", {"bg": "bg", "fg": "muted"}, {"padx": 3, "pady": 1})
        self._hover(self.lang_btn, "bg", "btn_hover")
        self.lang_btn.bind("<Button-1>", lambda _e: self._toggle_lang_menu())
        self._tooltip(self.lang_btn, "tip_lang")

        self.alpha_plus_btn = self._icon_btn(self.topbar, "+", lambda: self._change_alpha(0.05))
        self.alpha_plus_btn.pack(side="right")
        self.alpha_lbl = tk.Label(self.topbar, text="", width=4, bd=0)
        self.alpha_lbl.pack(side="right")
        self._reg(self.alpha_lbl, "small", {"bg": "bg", "fg": "muted"})
        self.alpha_minus_btn = self._icon_btn(self.topbar, "−", lambda: self._change_alpha(-0.05))
        self.alpha_minus_btn.pack(side="right")
        for w in (self.alpha_minus_btn, self.alpha_lbl, self.alpha_plus_btn):
            self._tooltip(w, "tip_alpha")
        self._update_alpha_label()

        # ── Контейнер страниц ──
        self.pages_box = tk.Frame(self.frame, bd=0)
        self.pages_box.pack(fill="both", expand=True)
        self._reg(self.pages_box, roles={"bg": "bg"})

        self.pages = {
            "timer": self._build_timer_page(),
            "stopwatch": self._build_stopwatch_page(),
            "clock": self._build_clock_page(),
        }

        # ── Уголок изменения размера ──
        self.grip = tk.Label(self.root, text="◢", bd=0, cursor=("size_nw_se" if os.name == "nt" else "bottom_right_corner"))
        self._reg(self.grip, "grip", {"bg": "bg", "fg": "muted"})
        self.grip.place(relx=1.0, rely=1.0, anchor="se", x=-2, y=-1)
        self.grip.bind("<ButtonPress-1>", self._resize_start)
        self.grip.bind("<B1-Motion>", self._resize_motion)
        self.grip.bind("<ButtonRelease-1>", self._resize_end)
        self.grip.bind("<Double-Button-1>", lambda _e: self._set_scale(1.0))
        self.grip.bind("<Enter>", lambda _e: self.grip.configure(fg=self.theme["fg"]))
        self.grip.bind("<Leave>", lambda _e: self.grip.configure(fg=self.theme["muted"]))

        for w in (self.frame, self.topbar, self.tabs_box, self.pages_box, self.alpha_lbl):
            self._drag_bind(w)

        self._show_page(self.active_tab)

    def _icon_btn(self, parent, text, cmd, hover_role="btn_hover") -> tk.Label:
        b = tk.Label(parent, text=text, bd=0, cursor="hand2")
        b.pack_propagate(True)
        self._reg(b, "icon", {"bg": "bg", "fg": "muted"}, {"padx": 4})
        self._hover(b, "bg", hover_role)
        b.bind("<Button-1>", lambda _e: cmd())
        if hover_role == "close_hover":
            b.bind("<Enter>", lambda _e: b.configure(fg="#FFFFFF"), add="+")
            b.bind("<Leave>", lambda _e: b.configure(fg=self.theme["muted"]), add="+")
        return b

    def _button(self, parent, text, cmd, kind="neutral") -> tk.Label:
        b = tk.Label(parent, text=text, bd=0, cursor="hand2")
        if kind == "primary":
            self._reg(b, "btn", {"bg": "primary", "fg": "on_primary"}, {"padx": 16, "pady": 6})
        else:
            self._reg(b, "btn2", {"bg": "btn", "fg": "fg"}, {"padx": 12, "pady": 6})
            self._hover(b, "btn", "btn_hover")
        b.bind("<Button-1>", lambda _e: cmd())
        return b

    def _page(self):
        p = tk.Frame(self.pages_box, bd=0)
        self._reg(p, roles={"bg": "bg"})
        return p

    def _display(self, parent, text, font_name):
        lbl = tk.Label(parent, text=text, bd=0)
        lbl.pack(fill="both", expand=True)
        self._reg(lbl, font_name, {"bg": "bg", "fg": "fg"}, {"pady": 2})
        self._drag_bind(lbl)
        return lbl

    def _status(self, parent):
        lbl = tk.Label(parent, text=" ", bd=0)
        lbl.pack(fill="x")
        self._reg(lbl, "status", {"bg": "bg", "fg": "muted"})
        self._drag_bind(lbl)
        return lbl

    def _build_timer_page(self):
        p = self._page()
        self.time_lbl = self._display(p, "10:00", "digits")
        self.status_lbl = self._status(p)

        self.setup_frame = tk.Frame(p, bd=0)
        self._reg(self.setup_frame, roles={"bg": "bg"})

        inputs_row = tk.Frame(self.setup_frame, bd=0)
        inputs_row.pack(pady=(0, 0))
        self._reg(inputs_row, roles={"bg": "bg"}, pads={"pady": 0})
        self.inputs_row = inputs_row
        self.unit_lbls = []
        self.h_entry = self._make_time_input(inputs_row, self.h_var, "unit_h")
        self._make_colon(inputs_row)
        self.m_entry = self._make_time_input(inputs_row, self.m_var, "unit_m")
        self._make_colon(inputs_row)
        self.s_entry = self._make_time_input(inputs_row, self.s_var, "unit_s")

        presets_row = tk.Frame(self.setup_frame, bd=0)
        presets_row.pack()
        self._reg(presets_row, roles={"bg": "bg"})
        self.preset_btns = []
        for n, unit in PRESET_SECONDS:
            secs = n * (60 if unit == "m" else 3600)
            b = tk.Label(presets_row, text=self.t("preset_" + unit, n=n), bd=0, cursor="hand2")
            b.preset_spec = (n, unit)
            b.pack(side="left", padx=2)
            self._reg(b, "preset", {"bg": "panel", "fg": "muted"}, {"padx": 6, "pady": 2})
            self._hover(b, "panel", "btn_hover")
            b.bind("<Button-1>", lambda _e, s=secs: self._apply_preset(s))
            self.preset_btns.append(b)

        self.timer_controls = tk.Frame(p, bd=0)
        self._reg(self.timer_controls, roles={"bg": "bg"})
        self.start_btn = self._button(self.timer_controls, self.t("start"), self._toggle_start_pause, "primary")
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.reset_btn = self._button(self.timer_controls, self.t("reset"), self._reset)
        self.reset_btn.pack(side="right")
        self.timer_start_state = "idle"
        return p

    def _make_time_input(self, parent, var, unit) -> tk.Entry:
        box = tk.Frame(parent, bd=0)
        box.pack(side="left")
        self._reg(box, roles={"bg": "bg"})
        vcmd = (self.root.register(self._validate_digits), "%P")
        e = tk.Entry(box, textvariable=var, width=3, justify="center", relief="flat", bd=0,
                     highlightthickness=1, validate="key", validatecommand=vcmd)
        e.pack(side="left", ipady=3)
        self._reg(e, "input", {"bg": "panel", "fg": "fg", "insertbackground": "fg",
                               "highlightbackground": "border", "highlightcolor": "accent"})
        u = tk.Label(box, text=self.t(unit), bd=0)
        u.unit_key = unit
        self.unit_lbls.append(u)
        u.pack(side="left", padx=(2, 0))
        self._reg(u, "small", {"bg": "bg", "fg": "muted"})
        e.bind("<Return>", lambda _e: self._start_from_inputs())
        e.bind("<FocusOut>", lambda _e: self._sync_from_inputs_if_idle())
        return e

    def _make_colon(self, parent) -> None:
        c = tk.Label(parent, text=":", bd=0)
        c.pack(side="left", padx=4)
        self._reg(c, "input", {"bg": "bg", "fg": "muted"})

    @staticmethod
    def _validate_digits(new_val: str) -> bool:
        return new_val == "" or (new_val.isdigit() and len(new_val) <= 2)

    def _build_stopwatch_page(self):
        p = self._page()
        self.sw_lbl = self._display(p, "00:00.0", "digits_sw")
        self.sw_status = self._status(p)

        self.laps_frame = tk.Frame(p, bd=0)
        self._reg(self.laps_frame, roles={"bg": "bg"})
        self.laps_lbl = tk.Label(self.laps_frame, text=self.t("laps_here"), bd=0, justify="center")
        self.laps_lbl.pack(fill="x")
        self._reg(self.laps_lbl, "laps", {"bg": "bg", "fg": "muted"})
        self._drag_bind(self.laps_lbl)
        self._drag_bind(self.laps_frame)

        self.sw_controls = tk.Frame(p, bd=0)
        self._reg(self.sw_controls, roles={"bg": "bg"})
        self.sw_start_btn = self._button(self.sw_controls, self.t("start"), self._sw_toggle, "primary")
        self.sw_start_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.sw_lap_btn = self._button(self.sw_controls, self.t("lap"), self._sw_lap)
        self.sw_lap_btn.pack(side="left", padx=(0, 6))
        self.sw_reset_btn = self._button(self.sw_controls, self.t("reset"), self._sw_reset)
        self.sw_reset_btn.pack(side="right")
        return p

    def _build_clock_page(self):
        p = self._page()
        self.clock_lbl = self._display(p, "00:00:00", "digits")
        self.date_lbl = tk.Label(p, text="", bd=0)
        self.date_lbl.pack(fill="x")
        self._reg(self.date_lbl, "date", {"bg": "bg", "fg": "muted"}, {"pady": 2})
        self._drag_bind(self.date_lbl)

        self.clock_opts = tk.Frame(p, bd=0)
        self._reg(self.clock_opts, roles={"bg": "bg"})
        self.sec_toggle = tk.Label(self.clock_opts, text="", bd=0, cursor="hand2")
        self.sec_toggle.pack()
        self._reg(self.sec_toggle, "preset", {"bg": "panel", "fg": "muted"}, {"padx": 10, "pady": 3})
        self._hover(self.sec_toggle, "panel", "btn_hover")
        self.sec_toggle.bind("<Button-1>", lambda _e: self._toggle_clock_seconds())
        self._update_sec_toggle_text()
        return p

    # ───────────── Страницы / вкладки / компактный режим ─────────────

    def _show_page(self, tab):
        for key, page in self.pages.items():
            page.pack_forget()
        page = self.pages[tab]
        page.pack(fill="both", expand=True)
        # Раскладка внутри страницы: сверху вниз — дисплей, статус, [setup], [controls]
        if tab == "timer":
            self.setup_frame.pack_forget()
            self.timer_controls.pack_forget()
            self.timer_controls.pack(side="bottom", fill="x", pady=(4, 2))
            if not self.compact:
                self.setup_frame.pack(side="bottom", fill="x", pady=(6, 6))
        elif tab == "stopwatch":
            self.laps_frame.pack_forget()
            self.sw_controls.pack_forget()
            self.sw_controls.pack(side="bottom", fill="x", pady=(4, 2))
            if not self.compact:
                self.laps_frame.pack(side="bottom", fill="x", pady=(4, 4))
        else:
            self.clock_opts.pack_forget()
            if not self.compact:
                self.clock_opts.pack(side="bottom", fill="x", pady=(6, 2))
        self._refresh_tabs()

    def _refresh_tabs(self):
        for key, lbl in self.tab_lbls.items():
            if key == self.active_tab:
                lbl.configure(bg=self.theme["tab_active"], fg=self.theme["fg"])
            else:
                lbl.configure(bg=self.theme["bg"], fg=self.theme["muted"])
        # Таймер закончился, пока открыта другая вкладка — подсветим закладку
        if self.timer.finished and self.active_tab != "timer":
            self.tab_lbls["timer"].configure(fg=self.theme["alarm"])
        self.compact_btn.configure(text="▾" if self.compact else "▴")

    def switch_tab(self, tab):
        if tab not in self.pages:
            return
        self.active_tab = tab
        self._show_page(tab)
        self._apply_layout()
        if tab == "clock":
            self._clock_tick(once=True)
        self._schedule_save()

    def _toggle_compact(self) -> None:
        self.compact = not self.compact
        self._show_page(self.active_tab)
        self._apply_layout()
        self._schedule_save()

    # ───────────── Масштаб и размер окна ─────────────

    def _k(self):
        return self.scale * self.dpi_factor

    def _apply_fonts_and_pads(self):
        k = self._k()
        for _name, (f, base) in self.fonts.items():
            f.configure(size=max(6, int(round(base * k))))
        for w, opt, base in self._pad_widgets:
            try:
                w.configure(**{opt: max(0, int(round(base * k)))})
            except Exception:
                pass
        g = max(1, int(round(self.dpi_factor)))
        self.frame.configure(highlightthickness=g)
        sw = max(12, int(round(16 * k)))
        self.swatch.configure(width=sw, height=sw)
        self.font_btn.configure(highlightthickness=max(1, int(round(self.dpi_factor))))

    def _measure_base_sizes(self):
        """Естественный размер окна при масштабе 1.0 для каждой вкладки и режима."""
        saved_scale, saved_tab, saved_compact = self.scale, self.active_tab, self.compact
        self.scale = 1.0
        self._apply_fonts_and_pads()
        for tab in self.pages:
            for comp in (False, True):
                self.compact = comp
                self._show_page(tab)
                self.root.update_idletasks()
                self.base_sizes[(tab, comp)] = (self.root.winfo_reqwidth(), self.root.winfo_reqheight())
        self.compact = saved_compact
        self._show_page(saved_tab)
        self.scale = saved_scale

    def _base(self):
        return self.base_sizes.get((self.active_tab, self.compact), (360, 220))

    def _clamp_scale(self, s):
        bw, _bh = self._base()
        s_min = MIN_WIDTH * self.dpi_factor / bw
        s_max = MAX_WIDTH * self.dpi_factor / bw
        # Не выше экрана
        _sx, _sy, _sw, sh = get_screen_bounds(self.root)
        bh = self._base()[1]
        s_max = min(s_max, max(s_min, (sh * 0.95) / bh))
        return clamp(float(s), s_min, s_max)

    def _target_size(self):
        bw, bh = self._base()
        w = int(round(bw * self.scale))
        h = int(round(bh * self.scale))
        self.root.update_idletasks()
        rw, rh = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        if rw > w or rh > h:  # защита от обрезки при округлении шрифтов
            ratio = bw / bh
            w2 = max(w, rw, int(math.ceil(rh * ratio)))
            w, h = w2, int(round(w2 * bh / bw))
            if h < rh:
                h = rh
                w = int(round(h * ratio))
        return w, h

    def _apply_layout(self, initial=False):
        self.scale = self._clamp_scale(self.scale)
        self._apply_fonts_and_pads()
        w, h = self._target_size()
        if initial:
            self.root.geometry(f"{w}x{h}")
        else:
            x, y = self.root.winfo_x(), self.root.winfo_y()
            self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.update_idletasks()

    def _set_scale(self, s):
        self.scale = s
        self._apply_layout()
        self._schedule_save()

    def _resize_start(self, event):
        w, h = self.root.winfo_width(), self.root.winfo_height()
        self._rs = (event.x_root, event.y_root, self.scale, w, h)

    def _resize_motion(self, event):
        if not self._rs:
            return
        x0, y0, s0, w0, h0 = self._rs
        dx = event.x_root - x0
        dy = event.y_root - y0
        # Проекция движения мыши на диагональ окна — плавно при любом направлении
        diag2 = float(w0 * w0 + h0 * h0) or 1.0
        factor = 1.0 + (dx * w0 + dy * h0) / diag2
        new_scale = self._clamp_scale(s0 * factor)
        if abs(new_scale - self.scale) < 1e-4:
            return
        self.scale = new_scale
        if self._resize_job is None:
            self._resize_job = self.root.after(10, self._resize_apply)

    def _resize_apply(self):
        self._resize_job = None
        self._apply_layout()

    def _resize_end(self, _event):
        self._rs = None
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
            self._resize_job = None
        self._apply_layout()
        self._schedule_save()

    # ───────────── Позиция окна ─────────────

    def _restore_position(self):
        self.root.update_idletasks()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        bounds = get_screen_bounds(self.root)
        x, y = self.settings["window_x"], self.settings["window_y"]
        if x is None or y is None:
            sx, sy, sw, sh = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            x = sx + (sw - w) // 2
            y = sy + (sh - h) // 3
        x, y = clamp_window_pos(x, y, w, h, bounds)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    # ───────────── Перетаскивание окна ─────────────

    def _start_drag(self, event) -> None:
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _do_drag(self, event) -> None:
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    # ───────────── Прозрачность / поверх окон ─────────────

    def _update_alpha_label(self):
        self.alpha_lbl.configure(text=f"{int(round(self.alpha * 100))}%")

    def _change_alpha(self, delta: float) -> None:
        self.alpha = clamp(round(self.alpha + delta, 2), MIN_ALPHA, 1.0)
        self.root.attributes("-alpha", self.alpha)
        self._update_alpha_label()
        self._schedule_save()

    def _on_wheel(self, event) -> None:
        if event.state & 0x0004:  # Ctrl + колесо мыши
            self._change_alpha(0.05 if event.delta > 0 else -0.05)

    def _toggle_topmost(self) -> None:
        self.topmost = not self.topmost
        self.root.attributes("-topmost", self.topmost)
        self._refresh_pin()
        self._schedule_save()

    def _refresh_pin(self):
        self.pin_btn.configure(fg=self.theme["fg"] if self.topmost else self.theme["muted"])

    # ───────────── Тема / цвет фона ─────────────

    def set_bg_color(self, hex_color, from_picker=False):
        """Меняет только фон (и оттенки панелей/рамки). Цвет шрифта не трогаем."""
        try:
            self.bg_color = normalize_hex(hex_color)
        except ValueError:
            return
        self.theme = derive_theme(self.bg_color, self.fg_color)
        self._apply_theme()
        if self.picker is not None and not from_picker and self.picker.target == "bg":
            self.picker.set_color(self.bg_color, notify=False)
        self._schedule_save()

    def set_fg_color(self, hex_color, from_picker=False):
        try:
            self.fg_color = normalize_hex(hex_color)
        except ValueError:
            return
        self.theme = derive_theme(self.bg_color, self.fg_color)
        self._apply_theme()
        if self.picker is not None and not from_picker and self.picker.target == "fg":
            self.picker.set_color(self.fg_color, notify=False)
        self._schedule_save()

    def _apply_theme(self):
        t = self.theme
        self.root.configure(bg=t["bg"])
        for w, roles in self._roles:
            try:
                w.configure(**{opt: t[role] for opt, role in roles.items()})
            except Exception:
                pass
        self.swatch.configure(bg=t["bg"])
        self.font_btn.configure(fg=self.fg_color)
        self._refresh_tabs()
        self._refresh_pin()
        self._refresh_timer_buttons()
        self._refresh_sw_buttons()
        self._update_timer_display()
        self._update_sw_display()

    # ───────────── Язык интерфейса ─────────────

    def t(self, key, **kw):
        return tr(getattr(self, "lang", DEFAULT_LANG), key, **kw)

    def _set_timer_status(self, key, role):
        self.timer_status = (key, role)
        text = " " if key == " " else self.t(key)
        self.status_lbl.configure(text=text, fg=self.theme[role])

    def set_language(self, lang):
        if lang not in LANG_CODES:
            return
        self.lang = lang
        self._apply_language()
        self._schedule_save()

    def _apply_language(self):
        """Мгновенно обновляет все надписи интерфейса на выбранном языке."""
        for key, lbl in self.tab_lbls.items():
            lbl.configure(text=self.t("tab_" + key))
        for u in self.unit_lbls:
            u.configure(text=self.t(u.unit_key))
        for b in self.preset_btns:
            n, unit = b.preset_spec
            b.configure(text=self.t("preset_" + unit, n=n))
        self.reset_btn.configure(text=self.t("reset"))
        self.sw_lap_btn.configure(text=self.t("lap"))
        self.sw_reset_btn.configure(text=self.t("reset"))
        self.lang_btn.configure(text=self.lang.upper())
        self._refresh_timer_buttons()
        self._refresh_sw_buttons()
        self._set_timer_status(*self.timer_status)
        self._update_sw_display()
        self._update_sec_toggle_text()
        self._clock_tick(once=True)
        self.root.title(self.t("tab_timer"))
        if self.picker is not None:
            self.picker.apply_language()
        if self.font_picker is not None:
            self.font_picker.apply_language()
        if self.lang_menu is not None:
            self.lang_menu.refresh()
        # Длина надписей меняется — пересчитываем базовые размеры, сохраняя масштаб
        if self.base_sizes:
            self._measure_base_sizes()
            self._apply_layout()

    def _toggle_lang_menu(self):
        if self.lang_menu is not None:
            self.lang_menu.close()
            return
        self._close_popups()
        self.lang_menu = LanguageMenu(self)

    def _close_popups(self):
        for name in ("picker", "font_picker", "lang_menu"):
            obj = getattr(self, name, None)
            if obj is not None:
                obj.close()

    # ───────────── Шрифт цифр ─────────────

    def _apply_display_font(self):
        for name in ("digits", "digits_sw"):
            self.fonts[name][0].configure(family=self.display_font)

    def set_display_font(self, family, remeasure=True):
        """Шрифт применяется ТОЛЬКО к крупным цифрам Таймера/Секундомера/Часов."""
        self.display_font = resolve_display_font(family, self.system_fonts)
        self._apply_display_font()
        if remeasure and self.base_sizes:
            self._measure_base_sizes()
            self._apply_layout()
        if self.font_picker is not None:
            self.font_picker.refresh_current()
        self._schedule_save()

    def _toggle_font_picker(self):
        if self.font_picker is not None:
            self.font_picker.close()
            return
        self._close_popups()
        self.font_picker = FontPickerPopup(self)

    def _toggle_picker(self, target="bg"):
        if self.picker is not None:
            if self.picker.target != target:
                self.picker.set_target(target)  # уже открыт — просто переключаем Фон/Шрифт
                return
            self.picker.close()
            return
        self._close_popups()
        self.picker = ColorPickerPopup(self, target)

    def _tooltip(self, widget, text):
        state = {"tip": None, "job": None}

        def show():
            state["job"] = None
            if state["tip"] is not None:
                return
            tip = tk.Toplevel(self.root)
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            label = self.t(text) if isinstance(text, str) and text.startswith("tip_") else text
            tk.Label(tip, text=label, bg="#111111", fg="#EEEEEE", font=(FONT_UI, 8),
                     padx=6, pady=2).pack()
            tip.geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 6}")
            state["tip"] = tip

        def enter(_e):
            if state["job"] is None:
                state["job"] = self.root.after(450, show)

        def hide(_e=None):
            if state["job"] is not None:
                try:
                    self.root.after_cancel(state["job"])
                except Exception:
                    pass
                state["job"] = None
            if state["tip"] is not None:
                state["tip"].destroy()
                state["tip"] = None

        widget.bind("<Enter>", enter, add="+")
        widget.bind("<Leave>", hide, add="+")
        widget.bind("<Button-1>", hide, add="+")

    # ───────────── События клавиатуры ─────────────

    def _bind_events(self) -> None:
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<space>", self._on_space)
        self.root.bind("<MouseWheel>", self._on_wheel)

    def _on_escape(self, _e=None):
        self._close_popups()
        self._stop_alarm()

    def _on_space(self, event) -> None:
        if isinstance(event.widget, tk.Entry):
            return
        if self.active_tab == "timer":
            self._toggle_start_pause()
        elif self.active_tab == "stopwatch":
            self._sw_toggle()

    # ───────────── Таймер (обратный отсчёт) ─────────────

    def _read_inputs(self) -> int:
        h = int(self.h_var.get() or 0)
        m = int(self.m_var.get() or 0)
        s = int(self.s_var.get() or 0)
        return h * 3600 + m * 60 + s

    def _write_inputs(self, total_seconds: int) -> None:
        h, rem = divmod(total_seconds, 3600)
        m, s = divmod(rem, 60)
        self.h_var.set(f"{h:02d}")
        self.m_var.set(f"{m:02d}")
        self.s_var.set(f"{s:02d}")

    def _sync_from_inputs_if_idle(self) -> None:
        if self.timer.idle:
            self.timer.set_seconds(self._read_inputs())
            self._update_timer_display()

    def _apply_preset(self, seconds: int) -> None:
        self._stop_alarm()
        self._cancel_timer_job()
        self.timer.set_seconds(seconds)
        self._write_inputs(seconds)
        self._set_timer_status(" ", "muted")
        self._refresh_timer_buttons()
        self._refresh_tabs()
        self._update_timer_display()

    def _start_from_inputs(self) -> None:
        self.root.focus_set()
        if not self.timer.running:
            self._sync_from_inputs_if_idle()
            self._toggle_start_pause()

    def _toggle_start_pause(self) -> None:
        tm = self.timer
        if tm.finished:
            self._reset()
            return
        if tm.running:
            tm.pause(time.monotonic())
            self._cancel_timer_job()
            self._set_timer_status("paused", "muted")
        else:
            if tm.idle or tm.remaining <= 0:
                total = self._read_inputs()
                if total <= 0:
                    self._set_timer_status("need_time", "warn")
                    return
                tm.set_seconds(total)
            tm.start(time.monotonic())
            self._set_timer_status(" ", "muted")
            self._timer_tick()
        self._refresh_timer_buttons()
        self._update_timer_display()

    def _reset(self) -> None:
        self._stop_alarm()
        self._cancel_timer_job()
        self.timer.set_seconds(self._read_inputs())
        self._set_timer_status(" ", "muted")
        self._refresh_timer_buttons()
        self._refresh_tabs()
        self._update_timer_display()

    def _refresh_timer_buttons(self) -> None:
        t = self.theme
        tm = self.timer
        if tm.finished:
            self.start_btn.configure(text=self.t("ok"), bg=t["btn"], fg=t["fg"])
            self._set_start_hover("btn", "btn_hover")
        elif tm.running:
            self.start_btn.configure(text=self.t("pause"), bg=t["pause"], fg=t["on_primary"])
            self._set_start_hover("pause", "pause_hover")
        elif tm.paused:
            self.start_btn.configure(text=self.t("resume"), bg=t["primary"], fg=t["on_primary"])
            self._set_start_hover("primary", "primary_hover")
        else:
            self.start_btn.configure(text=self.t("start"), bg=t["primary"], fg=t["on_primary"])
            self._set_start_hover("primary", "primary_hover")

    def _set_start_hover(self, normal, hover):
        self.start_btn.bind("<Enter>", lambda _e: self.start_btn.configure(bg=self.theme[hover]))
        self.start_btn.bind("<Leave>", lambda _e: self.start_btn.configure(bg=self.theme[normal]))

    def _cancel_timer_job(self) -> None:
        if self._timer_job is not None:
            self.root.after_cancel(self._timer_job)
            self._timer_job = None

    def _timer_tick(self) -> None:
        self._timer_job = None
        if not self.timer.running:
            return
        done = self.timer.update(time.monotonic())
        self._update_timer_display()
        if done:
            self._on_finish()
            return
        self._timer_job = self.root.after(100, self._timer_tick)

    def _update_timer_display(self) -> None:
        tm = self.timer
        self.time_lbl.configure(text=format_countdown(tm.remaining, tm.running))
        t = self.theme
        if tm.finished:
            self.time_lbl.configure(fg=t["alarm"])
        elif tm.running and 0 < tm.remaining <= 10:
            self.time_lbl.configure(fg=t["warn"])
        else:
            self.time_lbl.configure(fg=t["fg"])

    def _on_finish(self) -> None:
        self._timer_job = None
        self._update_timer_display()
        self._set_timer_status("time_up", "alarm")
        self._refresh_timer_buttons()
        self._refresh_tabs()
        self._beep_count = 0
        self._flash_alarm()
        try:
            self.root.bell() if winsound is None else None
        except Exception:
            pass

    def _flash_alarm(self) -> None:
        self._flash_job = None
        if not self.timer.finished:
            return
        self._flash_state = not self._flash_state
        t = self.theme
        self.time_lbl.configure(fg=t["alarm"] if self._flash_state else t["alarm_dim"])
        if self.active_tab != "timer":
            self.tab_lbls["timer"].configure(fg=t["alarm"] if self._flash_state else t["muted"])
        if self._beep_count < 3 and self._flash_state:
            self._beep_count += 1
            if winsound is not None:
                try:
                    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                except Exception:
                    pass
        self._flash_job = self.root.after(500, self._flash_alarm)

    def _stop_alarm(self) -> None:
        if self._flash_job is not None:
            self.root.after_cancel(self._flash_job)
            self._flash_job = None
        if self.timer.finished:
            self.timer.finished = False
            self.timer.remaining = self.timer.initial
            self._set_timer_status(" ", "muted")
            self._refresh_timer_buttons()
        self.time_lbl.configure(fg=self.theme["fg"])
        self._refresh_tabs()

    # ───────────── Секундомер ─────────────

    def _sw_toggle(self) -> None:
        self.stopwatch.toggle(time.monotonic())
        if self.stopwatch.running:
            self._sw_tick()
        else:
            self._cancel_sw_job()
        self._refresh_sw_buttons()
        self._update_sw_display()

    def _sw_lap(self) -> None:
        self.stopwatch.lap(time.monotonic())
        self._update_sw_display()

    def _sw_reset(self) -> None:
        self._cancel_sw_job()
        self.stopwatch.reset()
        self._refresh_sw_buttons()
        self._update_sw_display()

    def _cancel_sw_job(self):
        if self._sw_job is not None:
            self.root.after_cancel(self._sw_job)
            self._sw_job = None

    def _sw_tick(self):
        self._sw_job = None
        if not self.stopwatch.running:
            return
        self._update_sw_display()
        self._sw_job = self.root.after(50, self._sw_tick)

    def _refresh_sw_buttons(self):
        t = self.theme
        sw = self.stopwatch
        if sw.running:
            self.sw_start_btn.configure(text=self.t("pause"), bg=t["pause"], fg=t["on_primary"])
            self._sw_hover("pause", "pause_hover")
        else:
            self.sw_start_btn.configure(text=self.t("resume") if sw.paused else self.t("start"),
                                        bg=t["primary"], fg=t["on_primary"])
            self._sw_hover("primary", "primary_hover")

    def _sw_hover(self, normal, hover):
        self.sw_start_btn.bind("<Enter>", lambda _e: self.sw_start_btn.configure(bg=self.theme[hover]))
        self.sw_start_btn.bind("<Leave>", lambda _e: self.sw_start_btn.configure(bg=self.theme[normal]))

    def _update_sw_display(self):
        sw = self.stopwatch
        now = time.monotonic()
        self.sw_lbl.configure(text=format_stopwatch(sw.current(now)))
        if sw.running:
            txt = self.t("running")
        elif sw.paused:
            txt = self.t("paused")
        else:
            txt = " "
        if sw.laps:
            txt = self.t("laps_count", n=len(sw.laps)) + ("" if txt == " " else f" · {txt}")
        self.sw_status.configure(text=txt)
        if sw.laps:
            lines = []
            prev = 0.0
            start_idx = max(0, len(sw.laps) - 3)
            for i in range(start_idx, len(sw.laps)):
                total = sw.laps[i]
                split = total - prev if i == 0 else total - sw.laps[i - 1]
                lines.append(f"{self.t('lap_n', n=i + 1)}:  {format_stopwatch(split)}   Σ {format_stopwatch(total)}")
            # добиваем пустыми строками, чтобы высота окна не прыгала
            while len(lines) < 3:
                lines.insert(0, " ")
            self.laps_lbl.configure(text="\n".join(lines))
        else:
            self.laps_lbl.configure(text=" \n" + self.t("laps_here") + "\n ")

    # ───────────── Часы ─────────────

    def _toggle_clock_seconds(self):
        self.clock_seconds = not self.clock_seconds
        self._update_sec_toggle_text()
        self._clock_tick(once=True)
        self._schedule_save()

    def _update_sec_toggle_text(self):
        self.sec_toggle.configure(text=self.t("seconds_on") if self.clock_seconds else self.t("seconds_off"))

    def _clock_tick(self, once=False):
        if not once:
            self._clock_job = None
        now = datetime.datetime.now()
        self.clock_lbl.configure(text=format_clock(now, self.clock_seconds))
        self.date_lbl.configure(text=format_date_localized(now, self.lang))
        if once:
            return
        # Синхронизация с началом следующей доли секунды — цифры меняются ровно
        delay = int(1000 - (now.microsecond / 1000.0)) % 1000
        if not self.clock_seconds:
            delay = 500
        self._clock_job = self.root.after(max(50, delay + 5), self._clock_tick)

    # ───────────── Сохранение настроек ─────────────

    def _schedule_save(self):
        if self._save_job is not None:
            try:
                self.root.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = self.root.after(600, self._save_now)

    def _collect_settings(self):
        try:
            x, y = self.root.winfo_x(), self.root.winfo_y()
        except Exception:
            x = y = None
        return {
            "bg_color": self.bg_color,
            "fg_color": self.fg_color,
            "alpha": round(self.alpha, 2),
            "topmost": self.topmost,
            "active_tab": self.active_tab,
            "scale": round(self.scale, 4),
            "window_x": x,
            "window_y": y,
            "compact": self.compact,
            "clock_seconds": self.clock_seconds,
            "language": self.lang,
            "display_font": self.display_font,
        }

    def _save_now(self):
        self._save_job = None
        save_settings(self._collect_settings(), self.settings_path)

    def _on_close(self) -> None:
        self._cancel_timer_job()
        self._cancel_sw_job()
        for job in (self._clock_job, self._flash_job, self._save_job):
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        self._clock_job = self._flash_job = None
        self._close_popups()
        self._save_now()
        self.root.destroy()


# ───────────────────────── Цветовой круг (popup) ─────────────────────────

PICKER_BG = "#1E1E1E"
PICKER_PANEL = "#2A2A2A"
PICKER_BORDER = "#3A3A3A"
PICKER_FG = "#F0F0F0"
PICKER_MUTED = "#9A9A9A"


class ColorPickerPopup:
    """Плавающее окно с цветовым кругом в стиле Adobe: кольцо Hue + квадрат SV."""

    SIZE = 190

    def __init__(self, app: "TimerApp", target: str = "bg") -> None:
        self.app = app
        self.root = app.root
        self.target = "fg" if target == "fg" else "bg"
        win = tk.Toplevel(self.root)
        self.win = win
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=PICKER_BORDER)

        self.geom = WheelGeometry(self.SIZE)
        self.h, self.s, self.v = rgb_to_hsv(hex_to_rgb(self._target_color()))
        self._drag_mode = None
        self._last_render_hue = None
        self._render_job = None
        self._cache = {}

        outer = tk.Frame(win, bg=PICKER_BG, padx=12, pady=10)
        outer.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(outer, bg=PICKER_BG)
        head.pack(fill="x", pady=(0, 6))
        # Закладки «Фон» / «Шрифт» — что именно красим
        self.target_tabs = {}
        for key, title in (("bg", self.app.t("bg")), ("fg", self.app.t("fg"))):
            lbl = tk.Label(head, text=title, bg=PICKER_BG, fg=PICKER_MUTED,
                           font=(FONT_UI, 9, "bold"), cursor="hand2", padx=8, pady=2)
            lbl.pack(side="left", padx=(0, 3))
            lbl.bind("<Button-1>", lambda _e, k=key: self.set_target(k))
            self.target_tabs[key] = lbl
        close = tk.Label(head, text="✕", bg=PICKER_BG, fg=PICKER_MUTED, font=(FONT_UI, 9),
                         cursor="hand2", padx=4)
        close.pack(side="right")
        close.bind("<Button-1>", lambda _e: self.close())
        close.bind("<Enter>", lambda _e: close.configure(fg="#FFFFFF", bg="#7A1E1E"))
        close.bind("<Leave>", lambda _e: close.configure(fg=PICKER_MUTED, bg=PICKER_BG))
        for w in (head, outer):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)

        self.canvas = tk.Canvas(outer, width=self.SIZE, height=self.SIZE, bg=PICKER_BG,
                                bd=0, highlightthickness=0, cursor="crosshair")
        self.canvas.pack()
        self.image = tk.PhotoImage(master=win, width=self.SIZE, height=self.SIZE)
        self.img_item = self.canvas.create_image(0, 0, anchor="nw", image=self.image)

        # Индикатор Hue на кольце и перекрестие в квадрате SV
        self.hue_ring_outer = self.canvas.create_oval(0, 0, 0, 0, outline="#000000", width=3)
        self.hue_ring = self.canvas.create_oval(0, 0, 0, 0, outline="#FFFFFF", width=2)
        self.cross_items = []
        for col, wdt in (("#000000", 3), ("#FFFFFF", 1)):
            self.cross_items.append([
                self.canvas.create_line(0, 0, 0, 0, fill=col, width=wdt),
                self.canvas.create_line(0, 0, 0, 0, fill=col, width=wdt),
                self.canvas.create_line(0, 0, 0, 0, fill=col, width=wdt),
                self.canvas.create_line(0, 0, 0, 0, fill=col, width=wdt),
                self.canvas.create_oval(0, 0, 0, 0, outline=col, width=wdt),
            ])

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        # Превью + HEX
        row = tk.Frame(outer, bg=PICKER_BG)
        row.pack(fill="x", pady=(10, 6))
        self.preview = tk.Canvas(row, width=46, height=26, bg=app.bg_color, bd=0,
                                 highlightthickness=1, highlightbackground=PICKER_BORDER)
        self.preview.pack(side="left")
        tk.Label(row, text="HEX", bg=PICKER_BG, fg=PICKER_MUTED, font=(FONT_UI, 8)).pack(side="left", padx=(10, 4))
        self.hex_var = tk.StringVar(value=app.bg_color)
        self.hex_entry = tk.Entry(row, textvariable=self.hex_var, width=9, justify="center",
                                  bg=PICKER_PANEL, fg=PICKER_FG, insertbackground=PICKER_FG,
                                  relief="flat", bd=0, highlightthickness=1,
                                  highlightbackground=PICKER_BORDER, highlightcolor="#4A9EFF",
                                  font=(FONT_MONO, 11, "bold"))
        self.hex_entry.pack(side="left", ipady=3)
        self.hex_entry.bind("<Return>", self._on_hex_commit)
        self.hex_entry.bind("<FocusOut>", self._on_hex_commit)
        reset = tk.Label(row, text=self.app.t("reset"), bg=PICKER_PANEL, fg=PICKER_FG, font=(FONT_UI, 9),
                         cursor="hand2", padx=8, pady=3)
        reset.pack(side="right")
        self.reset_lbl = reset
        reset.bind("<Button-1>", lambda _e: self.set_color(DEFAULT_FG if self.target == "fg" else DEFAULT_BG, notify=True))
        reset.bind("<Enter>", lambda _e: reset.configure(bg="#3A3A3A"))
        reset.bind("<Leave>", lambda _e: reset.configure(bg=PICKER_PANEL))

        # Быстрые пресеты (свои для фона и для шрифта)
        self.prow = tk.Frame(outer, bg=PICKER_BG)
        self.prow.pack(fill="x")
        self._build_presets()
        self._refresh_target_tabs()

        self._render(force=True)
        self._update_indicators()
        self._place_near_app()
        win.deiconify()
        win.lift()

    # — режим «Фон» / «Шрифт» —
    def _target_color(self):
        return self.app.fg_color if self.target == "fg" else self.app.bg_color

    def _build_presets(self):
        for w in self.prow.winfo_children():
            w.destroy()
        if self.target == "fg":
            presets = list(zip(FONT_PRESET_COLOR_KEYS, [c for _, c in FONT_PRESET_COLORS]))
        else:
            presets = list(zip(PRESET_COLOR_KEYS, [c for _, c in PRESET_COLORS]))
        for key, col in presets:
            name = self.app.t(key)
            c = tk.Canvas(self.prow, width=24, height=18, bg=col, bd=0, highlightthickness=1,
                          highlightbackground="#555555", cursor="hand2")
            c.pack(side="left", padx=2)
            c.bind("<Button-1>", lambda _e, cc=col: self.set_color(cc, notify=True))
            self._tooltip(c, f"{name} {col}")

    def apply_language(self):
        for key, lbl in self.target_tabs.items():
            lbl.configure(text=self.app.t(key))
        self.reset_lbl.configure(text=self.app.t("reset"))
        self._build_presets()

    def _refresh_target_tabs(self):
        for key, lbl in self.target_tabs.items():
            if key == self.target:
                lbl.configure(bg="#3A3A3A", fg="#FFFFFF")
            else:
                lbl.configure(bg=PICKER_BG, fg=PICKER_MUTED)

    def set_target(self, target):
        target = "fg" if target == "fg" else "bg"
        if target == self.target:
            return
        self.target = target
        self._build_presets()
        self._refresh_target_tabs()
        self.set_color(self._target_color(), notify=False)
        # пересобираем размер (число пресетов разное) и удерживаем окно на экране
        self.win.update_idletasks()
        self._place_near_app()

    # — всплывающая подсказка для пресетов —
    def _tooltip(self, widget, text):
        state = {"tip": None}

        def show(_e):
            if state["tip"] is not None:
                return
            tip = tk.Toplevel(self.win)
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            tk.Label(tip, text=text, bg="#111111", fg="#EEEEEE", font=(FONT_UI, 8),
                     padx=5, pady=2).pack()
            tip.geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height() + 4}")
            state["tip"] = tip

        def hide(_e):
            if state["tip"] is not None:
                state["tip"].destroy()
                state["tip"] = None

        widget.bind("<Enter>", show, add="+")
        widget.bind("<Leave>", hide, add="+")
        widget.bind("<Button-1>", hide, add="+")

    def _place_near_app(self):
        self.win.update_idletasks()
        pw, ph = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        ax, ay = self.root.winfo_rootx(), self.root.winfo_rooty()
        aw = self.root.winfo_width()
        sx, sy, sw, sh = get_screen_bounds(self.root)
        x = ax + aw + 8
        if x + pw > sx + sw:
            x = ax - pw - 8
        y = ay
        x, y = clamp_window_pos(x, y, pw, ph, (sx, sy, sw, sh))
        self.win.geometry(f"+{x}+{y}")

    # — перетаскивание самого popup —
    def _start_drag(self, e):
        self._dx = e.x_root - self.win.winfo_x()
        self._dy = e.y_root - self.win.winfo_y()

    def _do_drag(self, e):
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # — отрисовка —
    @property
    def current_hex(self):
        return rgb_to_hex(hsv_to_rgb(self.h, self.s, self.v))

    def _render(self, force=False):
        self._render_job = None
        key = round(self.h, 4)
        if not force and key == self._last_render_hue:
            return
        data = self._cache.get(key)
        if data is None:
            data = render_wheel_rows(self.geom, self.h, hex_to_rgb(PICKER_BG))
            if len(self._cache) > 72:
                self._cache.clear()
            self._cache[key] = data
        self.image.put(data, to=(0, 0))
        self._last_render_hue = key

    def _schedule_render(self):
        if self._render_job is None:
            self._render_job = self.win.after(8, self._render)

    def _update_indicators(self):
        g = self.geom
        hx, hy = g.hue_to_xy(self.h)
        r = g.ring_w * 0.42
        self.canvas.coords(self.hue_ring_outer, hx - r - 1, hy - r - 1, hx + r + 1, hy + r + 1)
        self.canvas.coords(self.hue_ring, hx - r, hy - r, hx + r, hy + r)
        sx, sy = g.sv_to_xy(self.s, self.v)
        arm, gap, rad = 9, 4, 5
        for lines in self.cross_items:
            self.canvas.coords(lines[0], sx - arm, sy, sx - gap, sy)
            self.canvas.coords(lines[1], sx, sy - arm, sx, sy - gap)
            self.canvas.coords(lines[2], sx + gap, sy, sx + arm, sy)
            self.canvas.coords(lines[3], sx, sy + gap, sx, sy + arm)
            self.canvas.coords(lines[4], sx - rad, sy - rad, sx + rad, sy + rad)
        col = self.current_hex
        self.preview.configure(bg=col)
        if self.win.focus_get() is not self.hex_entry:
            self.hex_var.set(col)

    def _ensure_cross_arms(self):
        pass

    # — взаимодействие с кругом —
    def _on_press(self, e):
        g = self.geom
        if g.hit_square(e.x, e.y):
            self._drag_mode = "sv"
            self.s, self.v = g.sv_at(e.x, e.y)
        elif g.hit_ring(e.x, e.y):
            self._drag_mode = "hue"
            self.h = g.hue_at(e.x, e.y)
            self._lift_if_black()
            self._schedule_render()
        else:
            # клик в зазор между квадратом и кольцом — выбираем ближайшую зону
            d = math.hypot(e.x - g.cx, e.y - g.cy)
            if d < g.r_in:
                self._drag_mode = "sv"
                self.s, self.v = g.sv_at(e.x, e.y)
            elif d <= g.r_out + 3.0:
                self._drag_mode = "hue"
                self.h = g.hue_at(e.x, e.y)
                self._lift_if_black()
            else:
                self._drag_mode = None
                return  # клик по пустому фону вокруг круга — ничего не меняем
        self._changed()

    def _lift_if_black(self):
        """Если фон почти чёрный (S или V ~ 0), выбор Hue иначе ничего не изменит —
        поднимаем яркость/насыщенность до тёмного оттенка выбранного тона."""
        if self.v < 0.06:
            self.v = 0.16
            if self.s < 0.05:
                self.s = 0.60
        elif self.s < 0.02:
            self.s = 0.35

    def _on_motion(self, e):
        g = self.geom
        if self._drag_mode == "hue":
            self.h = g.hue_at(e.x, e.y)
            self._schedule_render()
        elif self._drag_mode == "sv":
            self.s, self.v = g.sv_at(e.x, e.y)
        else:
            return
        self._changed()

    def _on_release(self, _e):
        self._drag_mode = None
        self._render()
        self.app._schedule_save()

    def _changed(self):
        self._update_indicators()
        self._notify_app(self.current_hex)

    def _notify_app(self, col):
        if self.target == "fg":
            self.app.set_fg_color(col, from_picker=True)
        else:
            self.app.set_bg_color(col, from_picker=True)

    def _on_hex_commit(self, _e=None):
        txt = self.hex_var.get()
        if is_valid_hex(txt):
            self.set_color(txt, notify=True)
        self.hex_var.set(self.current_hex)
        self.hex_entry.configure(highlightbackground=PICKER_BORDER)

    def set_color(self, hex_color, notify=True):
        try:
            col = normalize_hex(hex_color)
        except ValueError:
            return
        h, s, v = rgb_to_hsv(hex_to_rgb(col))
        # Для серых/чёрных оттенков сохраняем текущий Hue, чтобы кольцо не прыгало
        if s > 0.001:
            self.h = h
        if v > 0.001:
            self.s = s
        self.v = v
        self._render()
        self._update_indicators()
        self.hex_var.set(col)
        if notify:
            self._notify_app(col)

    def close(self, save=True):
        if self._render_job is not None:
            try:
                self.win.after_cancel(self._render_job)
            except Exception:
                pass
        try:
            self.win.destroy()
        except Exception:
            pass
        self.app.picker = None
        if save:
            self.app._schedule_save()


# ───────────────────────── Выбор языка (popup) ─────────────────────────

class _PopupBase:
    """Общие мелочи плавающих окон: тёмная рамка, позиция рядом с таймером."""

    def _make_window(self):
        win = tk.Toplevel(self.app.root)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=PICKER_BORDER)
        self.win = win
        return win

    def _place_near_app(self):
        self.win.update_idletasks()
        pw, ph = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        ax, ay = self.app.root.winfo_rootx(), self.app.root.winfo_rooty()
        aw = self.app.root.winfo_width()
        sx, sy, sw, sh = get_screen_bounds(self.app.root)
        x = ax + aw + 8
        if x + pw > sx + sw:
            x = ax - pw - 8
        x, y = clamp_window_pos(x, ay, pw, ph, (sx, sy, sw, sh))
        self.win.geometry(f"+{x}+{y}")

    def _start_drag(self, e):
        self._dx = e.x_root - self.win.winfo_x()
        self._dy = e.y_root - self.win.winfo_y()

    def _do_drag(self, e):
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")


class LanguageMenu(_PopupBase):
    """Список из 9 языков на их родных названиях."""

    def __init__(self, app):
        self.app = app
        win = self._make_window()
        outer = tk.Frame(win, bg=PICKER_BG, padx=6, pady=6)
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        self.rows = {}
        for code, native in LANGUAGES:
            row = tk.Frame(outer, bg=PICKER_BG, cursor="hand2")
            row.pack(fill="x")
            code_lbl = tk.Label(row, text=code.upper(), bg=PICKER_BG, fg=PICKER_MUTED,
                                font=(FONT_UI, 8, "bold"), width=3, anchor="w", cursor="hand2")
            code_lbl.pack(side="left", padx=(6, 4), pady=3)
            name_lbl = tk.Label(row, text=native, bg=PICKER_BG, fg=PICKER_FG,
                                font=(FONT_UI, 10), anchor="w", cursor="hand2")
            name_lbl.pack(side="left", fill="x", expand=True, padx=(0, 14), pady=3)
            mark = tk.Label(row, text="", bg=PICKER_BG, fg="#4ADE80", font=(FONT_UI, 9, "bold"),
                            width=2, cursor="hand2")
            mark.pack(side="right", padx=(0, 4))
            self.rows[code] = (row, code_lbl, name_lbl, mark)
            for w in (row, code_lbl, name_lbl, mark):
                w.bind("<Button-1>", lambda _e, c=code: self._choose(c))
                w.bind("<Enter>", lambda _e, c=code: self._hover(c, True))
                w.bind("<Leave>", lambda _e, c=code: self._hover(c, False))
        self.refresh()
        self._place_near_lang_button()
        win.deiconify()
        win.lift()

    def _place_near_lang_button(self):
        self.win.update_idletasks()
        pw, ph = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        b = self.app.lang_btn
        r = self.app.root
        x = r.winfo_rootx() + r.winfo_width() + 8  # рядом с окном таймера, не поверх него
        sx, _sy, sw, _sh = get_screen_bounds(r)
        if x + pw > sx + sw:
            x = r.winfo_rootx() - pw - 8
        y = b.winfo_rooty()
        x, y = clamp_window_pos(x, y, pw, ph, get_screen_bounds(self.app.root))
        self.win.geometry(f"+{x}+{y}")

    def _hover(self, code, on):
        bg = "#333333" if on else ("#2C2C2C" if code == self.app.lang else PICKER_BG)
        for w in self.rows[code]:
            w.configure(bg=bg)

    def refresh(self):
        for code, widgets in self.rows.items():
            active = code == self.app.lang
            for w in widgets:
                w.configure(bg="#2C2C2C" if active else PICKER_BG)
            widgets[3].configure(text="✓" if active else "")
            widgets[2].configure(fg="#FFFFFF" if active else PICKER_FG)

    def _choose(self, code):
        self.app.set_language(code)
        self.close()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        self.app.lang_menu = None


# ───────────────────────── Выбор шрифта цифр (popup) ─────────────────────────

class FontPickerPopup(_PopupBase):
    """Список всех установленных шрифтов с живым поиском и мгновенным предпросмотром цифр."""

    def __init__(self, app):
        self.app = app
        win = self._make_window()
        outer = tk.Frame(win, bg=PICKER_BG, padx=10, pady=8)
        outer.pack(fill="both", expand=True, padx=1, pady=1)
        self.outer = outer

        head = tk.Frame(outer, bg=PICKER_BG)
        head.pack(fill="x", pady=(0, 6))
        self.title_lbl = tk.Label(head, text=app.t("font_title"), bg=PICKER_BG, fg=PICKER_MUTED,
                                  font=(FONT_UI, 9, "bold"))
        self.title_lbl.pack(side="left")
        close = tk.Label(head, text="✕", bg=PICKER_BG, fg=PICKER_MUTED, font=(FONT_UI, 9),
                         cursor="hand2", padx=4)
        close.pack(side="right")
        close.bind("<Button-1>", lambda _e: self.close())
        close.bind("<Enter>", lambda _e: close.configure(fg="#FFFFFF", bg="#7A1E1E"))
        close.bind("<Leave>", lambda _e: close.configure(fg=PICKER_MUTED, bg=PICKER_BG))
        for w in (head, self.title_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._do_drag)

        # Поиск с подсказкой-плейсхолдером
        self.search_var = tk.StringVar()
        self.search = tk.Entry(outer, textvariable=self.search_var, bg=PICKER_PANEL, fg=PICKER_FG,
                               insertbackground=PICKER_FG, relief="flat", bd=0, highlightthickness=1,
                               highlightbackground=PICKER_BORDER, highlightcolor="#4A9EFF",
                               font=(FONT_UI, 10), width=28)
        self.search.pack(fill="x", ipady=3, pady=(0, 6))
        self.placeholder_on = False
        self.search.bind("<KeyPress>", self._clear_placeholder, add="+")
        self.search.bind("<FocusOut>", lambda _e: self._show_placeholder())
        self.search_var.trace_add("write", lambda *_a: self._on_search())
        self.search.bind("<Down>", lambda _e: self._move(1))
        self.search.bind("<Up>", lambda _e: self._move(-1))
        self.search.bind("<Return>", lambda _e: self.close())
        self.search.bind("<Escape>", lambda _e: self.close())

        box = tk.Frame(outer, bg=PICKER_BG)
        box.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(box, bg="#161616", fg=PICKER_FG, selectbackground="#2F5D8A",
                                  selectforeground="#FFFFFF", activestyle="none", relief="flat",
                                  bd=0, highlightthickness=1, highlightbackground=PICKER_BORDER,
                                  font=(FONT_UI, 10), height=14, width=30, exportselection=False)
        sb = tk.Scrollbar(box, orient="vertical", command=self.listbox.yview, width=12)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.listbox.bind("<Return>", lambda _e: self.close())
        self.listbox.bind("<Escape>", lambda _e: self.close())
        self.listbox.bind("<MouseWheel>", self._on_wheel)
        self.listbox.bind("<Button-4>", lambda _e: self.listbox.yview_scroll(-2, "units"))
        self.listbox.bind("<Button-5>", lambda _e: self.listbox.yview_scroll(2, "units"))

        foot = tk.Frame(outer, bg=PICKER_BG)
        foot.pack(fill="x", pady=(6, 0))
        self.current_lbl = tk.Label(foot, text="", bg=PICKER_BG, fg=PICKER_MUTED, font=(FONT_UI, 8),
                                    anchor="w")
        self.current_lbl.pack(side="left", fill="x", expand=True)
        self.reset_lbl = tk.Label(foot, text=app.t("reset"), bg=PICKER_PANEL, fg=PICKER_FG,
                                  font=(FONT_UI, 9), cursor="hand2", padx=8, pady=3)
        self.reset_lbl.pack(side="right")
        self.reset_lbl.bind("<Button-1>", lambda _e: self._reset())
        self.reset_lbl.bind("<Enter>", lambda _e: self.reset_lbl.configure(bg="#3A3A3A"))
        self.reset_lbl.bind("<Leave>", lambda _e: self.reset_lbl.configure(bg=PICKER_PANEL))

        self.fonts = list(app.system_fonts)
        self.visible = []
        self._show_placeholder()
        self._fill(select_current=True)
        self.refresh_current()
        self._place_near_app()
        win.deiconify()
        win.lift()
        self.search.focus_set()  # можно сразу печатать; подсказка исчезнет при первом символе

    # — плейсхолдер —
    def _show_placeholder(self):
        if not self.search_var.get():
            self.placeholder_on = True
            self.search_var.set(self.app.t("font_search"))
            self.search.configure(fg=PICKER_MUTED)

    def _clear_placeholder(self, _e=None):
        if self.placeholder_on:
            self.placeholder_on = False
            self.search_var.set("")
            self.search.configure(fg=PICKER_FG)

    def _query(self):
        return "" if self.placeholder_on else self.search_var.get()

    def _on_search(self):
        if not hasattr(self, "listbox") or self.placeholder_on:
            return
        self._fill(select_current=True)

    def _fill(self, select_current=False):
        self.visible = filter_fonts(self.fonts, self._query())
        self.listbox.delete(0, "end")
        if not self.visible:
            self.listbox.insert("end", self.app.t("font_none"))
            self.listbox.itemconfigure(0, fg=PICKER_MUTED)
            return
        for f in self.visible:
            self.listbox.insert("end", f)
        if select_current:
            self._highlight_current()

    def _highlight_current(self):
        cur = self.app.display_font.casefold()
        for i, f in enumerate(self.visible):
            if f.casefold() == cur:
                self.listbox.selection_clear(0, "end")
                self.listbox.selection_set(i)
                self.listbox.activate(i)
                self.listbox.see(i)
                return

    def refresh_current(self):
        self.current_lbl.configure(text=self.app.display_font)
        self._highlight_current()

    def _on_wheel(self, e):
        self.listbox.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"

    def _on_select(self, _e=None):
        sel = self.listbox.curselection()
        if not sel or not self.visible:
            return
        idx = sel[0]
        if idx < len(self.visible):
            fam = self.visible[idx]
            if fam != self.app.display_font:
                self.app.set_display_font(fam)

    def _move(self, step):
        if not self.visible:
            return "break"
        sel = self.listbox.curselection()
        idx = (sel[0] if sel else -1) + step if sel else 0
        idx = int(clamp(idx, 0, len(self.visible) - 1))
        self.listbox.selection_clear(0, "end")
        self.listbox.selection_set(idx)
        self.listbox.activate(idx)
        self.listbox.see(idx)
        self.app.set_display_font(self.visible[idx])
        return "break"

    def _reset(self):
        self._clear_placeholder()
        self.search_var.set("")
        self._fill()
        self.app.set_display_font(DEFAULT_DISPLAY_FONT)
        self._show_placeholder() if self.win.focus_get() is not self.search else None

    def apply_language(self):
        self.title_lbl.configure(text=self.app.t("font_title"))
        self.reset_lbl.configure(text=self.app.t("reset"))
        if self.placeholder_on:
            self.search_var.set(self.app.t("font_search"))
        if not self.visible:
            self._fill()

    def close(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        self.app.font_picker = None
        self.app._schedule_save()

def main() -> None:
    root = tk.Tk()
    app = TimerApp(root)
    root.protocol("WM_DELETE_WINDOW", app._on_close)
    root.mainloop()


if __name__ == "__main__":
    main()

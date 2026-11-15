"""Abbildungen im hellen Stil wie Entsiegelung und ÖPNV-Projekt: kleine blaue Dachzeile,
Überschrift mit der Kernaussage, Erklärzeile „So liest man das Bild“, Kennzahl-Kacheln, Schrift Inter."""

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # nur Dateien schreiben, kein Fenster öffnen
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch
from matplotlib.text import Text

from stadtentwicklung import config

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, SECONDARY, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE, TILE = "#e8e7e1", "#c3c2b7", "#ffffff", "#f6f5f2"

FONT_DIR = Path(__file__).parent / "fonts"
STYLE = {
    "font.family": ["Inter", "DejaVu Sans"],
    "text.color": INK,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.size": 9.5,
    "legend.frameon": False,
    "figure.dpi": 100,
    "savefig.dpi": 170,
    "savefig.pad_inches": 0.25,
    "savefig.bbox": "tight",
}


def de(value: float, digits: int = 0) -> str:
    """Eine Zahl in deutscher Schreibweise: 1.872 und 2,3."""
    return f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def use_style() -> None:
    for path in sorted(FONT_DIR.glob("*.ttf")):
        font_manager.fontManager.addfont(str(path))
    plt.rcParams.update(STYLE)


# Für den gedruckten Bericht (stadtentwicklung.bericht) entstehen die Abbildungen ein zweites Mal: ohne
# Kopf, Kacheln und Quellenzeile, weil die Seite sie selbst setzt, und mit größerer Schrift, weil
# eine A4-Seite schmaler ist als der Bildschirm. Ist REPORT ein dict, sammelt es je Abbildung,
# was weggelassen wurde; die Bilder gehen dann nach results/report/ (nicht im Repo).
REPORT: dict | None = None
REPORT_DIR = config.RESULTS_DIR / "report"
REPORT_FONT_SCALE = 1.35
# Dichte Abbildungen (Kärtchen, Listen) vertragen weniger Vergrößerung, sonst überlappt der Text
REPORT_SCALE = {"typen_entwicklung": 1.2, "rueckblick": 1.1, "ausblick": 1.1, "karte_entwicklung": 1.15}


def report_scale(name: str) -> float:
    """Schriftfaktor einer Abbildung im Bericht; außerhalb des Berichts 1."""
    return REPORT_SCALE.get(name, REPORT_FONT_SCALE) if REPORT is not None else 1.0
CREDIT_BELOW = 0.02  # Quellenzeilen stehen ganz unten in der Abbildung (y unter diesem Anteil)


def report_head(fig: plt.Figure) -> dict:
    if not hasattr(fig, "report_head"):
        fig.report_head = {"kacheln": []}
    return fig.report_head


def save(fig: plt.Figure, name: str) -> Path:
    if REPORT is not None:
        head = report_head(fig)
        for text in list(fig.texts):
            if text.get_position()[1] < CREDIT_BELOW and text.get_transform() == fig.transFigure:
                head["quellen"] = " ".join(text.get_text().split())
                text.remove()
        for text in fig.findobj(Text):
            text.set_fontsize(text.get_fontsize() * report_scale(name))
        REPORT[name] = head
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        path = REPORT_DIR / f"{name}.png"
        fig.savefig(path, pad_inches=0.05)
        plt.close(fig)
        return path
    config.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = config.FIGURES_DIR / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def title_block(fig: plt.Figure, kicker: str, title: str, subtitle: str, x: float = 0.03,
                top: float = 0.975, width: int = 80) -> float:
    """Kopf jeder Abbildung: Dachzeile (was ist das?), Überschrift (was kommt heraus?),
    Erklärzeile (wie liest man es?). Zurück kommt der untere Rand des Kopfes."""
    line = 1 / 72 / fig.get_size_inches()[1]  # ein Punkt Schrifthöhe als Anteil der Abbildung
    head = textwrap.fill(title, width, break_on_hyphens=False)  # "Reudnitz-Thonberg" nie trennen
    body = textwrap.fill(subtitle, int(width * 1.5), break_on_hyphens=False)
    draw = REPORT is None  # im Bericht bleibt der Platz frei und wird beim Speichern abgeschnitten
    if not draw:
        report_head(fig).update(dachzeile=kicker, titel=title, lesehilfe=subtitle)
    fig.text(x, top, kicker.upper(), fontsize=8.5, fontweight=600, color=BLUE, va="top", visible=draw)
    y = top - 19 * line
    fig.text(x, y, head, fontsize=17, fontweight="bold", va="top", linespacing=1.15, visible=draw)
    y -= (17 * 1.34 * (head.count("\n") + 1) + 6) * line
    fig.text(x, y, body, fontsize=10, color=SECONDARY, va="top", linespacing=1.45, visible=draw)
    return y - 10 * 1.45 * (body.count("\n") + 1) * line


def tiles(fig: plt.Figure, items: list[tuple[str, str]], x0: float, y: float, width: float,
          height: float = 0.07, gap: float = 0.014) -> None:
    """Eine Reihe Kacheln, jede eine große Zahl über einer kurzen Beschriftung."""
    if REPORT is not None:
        report_head(fig)["kacheln"] += [list(item) for item in items]
        return
    each = (width - gap * (len(items) - 1)) / len(items)
    for k, (value, label) in enumerate(items):
        x = x0 + k * (each + gap)
        fig.add_artist(FancyBboxPatch((x, y - height), each, height, transform=fig.transFigure,
                                      boxstyle="round,pad=0,rounding_size=0.01", fc=TILE, ec="none"))
        fig.text(x + 0.014, y - 0.36 * height, value, fontsize=15, fontweight=600, va="center")
        fig.text(x + 0.014, y - 0.75 * height, label, fontsize=8, color=SECONDARY, va="center")

"""Titelbild des Berichts: Luftaufnahme des Völkerschlachtdenkmals von Wikimedia Commons, auf das
Format des Titelblatts zugeschnitten und in warmes Abendlicht gesetzt.

Das Foto liegt nicht im Repo. Dieses Modul lädt das Original nach data/raw/titelbild/ und schreibt
die bearbeitete Fassung nach results/report/titelbild.jpg (beides nicht im Repo).

Foto: RealPixelStreet, „Völkerschlachtdenkmal mit Wasserbecken Luftaufnahme Mai 2023 von schräg
hinten“, Wikimedia Commons, Lizenz CC BY-SA 4.0. Für den Bericht bearbeitet (Ausschnitt, Farbe),
die Nennung steht im Bild und im Impressum.

    python -m stadtentwicklung.titelbild
"""

from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageOps

from stadtentwicklung import config, plots

URL = ("https://upload.wikimedia.org/wikipedia/commons/1/15/V%C3%B6lkerschlachtdenkmal_mit_Wasserbecken_"
       "Luftaufnahme_Mai_2023_von_schr%C3%A4g_hinten.jpg")
SEITE = ("commons.wikimedia.org/wiki/File:Völkerschlachtdenkmal_mit_Wasserbecken_Luftaufnahme_Mai_2023_"
         "von_schräg_hinten.jpg")
NENNUNG = "Foto: RealPixelStreet (bearbeitet), CC BY-SA 4.0, Wikimedia Commons"
ORIGINAL = config.RAW_DIR / "titelbild" / "voelkerschlachtdenkmal.jpg"
ZIEL = plots.REPORT_DIR / "titelbild.jpg"
SEITENVERHAELTNIS = 1.4  # Bildfläche auf dem Titelblatt: 210 × 150 mm
BREITE = 2400            # Pixel, reicht für den Druck in voller Seitenbreite
HORIZONT = .145          # Höhe der Horizontlinie im Ausschnitt (Anteil von oben)
STAERKE = .75            # Stärke des Abendlichts (Fyns Wahl: „leicht“)


def laden() -> Path:
    if not ORIGINAL.exists():
        ORIGINAL.parent.mkdir(parents=True, exist_ok=True)
        antwort = requests.get(URL, headers={"User-Agent": "leipzig-stadtentwicklung (Studienprojekt)"},
                               timeout=120)
        if antwort.status_code == 429:
            raise SystemExit("Wikimedia meldet zu viele Abrufe (429). In ein paar Minuten noch einmal versuchen.")
        antwort.raise_for_status()
        ORIGINAL.write_bytes(antwort.content)
    return ORIGINAL


def zuschnitt(bild: Image.Image, anteil_x: float = .9) -> Image.Image:
    """Auf das Seitenverhältnis des Titelblatts zuschneiden; das Denkmal steht rechts im Foto."""
    w, h = bild.size
    b = int(h * SEITENVERHAELTNIS)
    x0 = int((w - b) * anteil_x)
    return bild.crop((x0, 0, x0 + b, h)).resize((BREITE, int(BREITE / SEITENVERHAELTNIS)), Image.LANCZOS)


def abendlicht(bild: Image.Image, s: float = STAERKE) -> Image.Image:
    """Warmes Abendlicht: dunkler und kontrastreicher, Weißabgleich Richtung Orange (nicht Gelb:
    Rot hoch, Grün und Blau nur leicht runter), Abendhimmel, Dunst über der Ferne, goldenes Licht auf
    hellen Flächen, etwas mehr Sättigung und eine leichte Vignette."""
    a = np.asarray(bild.convert("RGB")).astype(float) / 255
    h, w, _ = a.shape
    y = np.linspace(0, 1, h)[:, None, None]
    a = a ** (1 + .14 * s)
    a = a * (1 - .35 * s) + a * a * (3 - 2 * a) * .35 * s
    a = a * (1 + s * (np.array([1.14, .97, .84]) - 1))
    oben, unten = np.array([.52, .58, .76]), np.array([1.0, .64, .42])
    t = np.clip((HORIZONT - y) / HORIZONT, 0, 1) ** .55
    himmel = unten * (1 - t) + oben * t
    maske = np.clip((HORIZONT + .012 - y) / .024, 0, 1) * min(1, .85 * s)
    a = a * (1 - maske) + (a * .25 + himmel * .75) * maske
    dunst = .5 * s * np.exp(-np.clip(y - HORIZONT, 0, None) / .11) * (y >= HORIZONT - .012)
    a = a * (1 - dunst) + np.array([1.0, .7, .5]) * dunst
    hell = (np.clip(a, 0, 1) @ [.2126, .7152, .0722])[..., None]
    a = a + .12 * s * np.clip(hell - .4, 0, 1) * (np.array([1.0, .58, .22]) - .5)
    grau = (np.clip(a, 0, 1) @ [.2126, .7152, .0722])[..., None]
    a = grau + (a - grau) * (1 + .15 * s)
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a = a * (1 - .25 * s * np.clip(r - .5, 0, 1))[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def titelbild() -> Path:
    """Bearbeitetes Titelbild; wird nur beim ersten Mal erzeugt."""
    if not ZIEL.exists():
        ZIEL.parent.mkdir(parents=True, exist_ok=True)
        abendlicht(zuschnitt(ImageOps.exif_transpose(Image.open(laden())))).save(ZIEL, quality=90)
    return ZIEL


def main() -> None:
    if ZIEL.exists():
        ZIEL.unlink()  # beim direkten Aufruf immer neu bearbeiten
    print(titelbild().relative_to(config.ROOT))


if __name__ == "__main__":
    main()

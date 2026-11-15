"""Schritt 8: Die Ergebnisse als gedruckter Bericht für Leser ohne den Code: A4-Seiten in HTML
und CSS, von Chrome auf der Windows-Seite als PDF gedruckt (wie bei Entsiegelung und ÖPNV).

Roter Faden: Welches Viertel ist das nächste? → woraus das Bild entsteht (Merkmale, Umfrage) →
wie sich die Viertel verändern (Karte, Typen) → wo es gerade passiert (Zeitmaschine, Rückblick-Test,
Lagebild, Abgleich mit der Stadt) → wie es sich selbst prüft und wie sicher es ist → Lebenslauf
aller 63 Ortsteile. Kein Vorhersage-Bericht, sondern ein Lagebild, das sich selbst prüft.

Die Abbildungen entstehen dafür ein zweites Mal ohne Kopf und mit größerer Schrift (plots.REPORT,
Ablage results/report/, nicht im Repo; --abbildungen zeichnet sie neu). Überschrift, Lesehilfe und
Kacheln setzt die Seite selbst. Alle Zahlen kommen aus den Tabellen in results/tables und den
Daten in data/processed. Nach dem Drucken meldet eine Prüfung jede Seite, deren Text in die
Fußzeile läuft.

    python -m stadtentwicklung.bericht "/mnt/c/Users/PC/Desktop/Projekte/Stadtentwicklung/Wandel-der-Ortsteile_Leipzig_2026-11.pdf"
"""

import argparse
import base64
import html
import io
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from stadtentwicklung import (ausblick, config, karte, merkmale, plots, rueckblick, titelbild, typen,
                              ueberblick, zeitmaschine)

CHROME = "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe"
CHROME_PROFILE = r"C:\Users\PC\AppData\Local\Temp\stadtentwicklung-bericht-chrome"  # getrennt vom offenen Chrome
TITEL = "Wandel der Leipziger Ortsteile 2011 bis 2025"
UNTERTITEL = "Wo die Aufwertung gerade ankommt: ein Lagebild für alle 63 Ortsteile, das sich selbst überprüft"
AUTOR, AUSGABE = "Fyn Knorn", "November 2026"
REIHE, REIHE_NR = "Leipzig in Daten", 4  # gemeinsames Titelblatt aller Berichte, je Bericht ein Foto
SIGNET = plots.REPORT_DIR / "signet.png"  # Zeichen der Reihe: Leipzig mit seinen 63 Ortsteilen
REPO = "github.com/FynKnorn/leipzig-stadtentwicklung"
KOEPFE = plots.REPORT_DIR / "koepfe.json"  # was die Abbildungen ohne Kopf weglassen
ERSTE, JE_SEITE = 6, 10  # Lebensläufe auf der ersten Anhangseite und auf jeder weiteren
FESTGEHALTEN = ("15.11.2026", "444098c")  # Lagebild vor Erscheinen der Bürgerumfrage 2025 im Repo
INDEX_SPANNE = 3.2  # Achse der kleinen Verläufe im Lebenslauf: −3,2 bis +3,2 für alle gleich

UEBERLAUF = """<script>
addEventListener("load", () => {
  for (const page of document.querySelectorAll(".page")) {
    const end = page.querySelector("footer, .by");
    const foot = end ? end.getBoundingClientRect().top : page.getBoundingClientRect().bottom;
    let bottom = 0;
    for (const el of page.children)
      if (el !== end) bottom = Math.max(bottom, el.getBoundingClientRect().bottom);
    if (bottom > foot - 4) page.dataset.overflow = Math.round((bottom - foot + 4) / 3.78);
  }
});
</script>"""

CSS = """
@font-face { font-family: Inter; font-weight: 400; src: url(data:font/ttf;base64,{400}); }
@font-face { font-family: Inter; font-weight: 500; src: url(data:font/ttf;base64,{500}); }
@font-face { font-family: Inter; font-weight: 600; src: url(data:font/ttf;base64,{600}); }
@font-face { font-family: Inter; font-weight: 700; src: url(data:font/ttf;base64,{700}); }
:root { --ink: #0b0b0b; --secondary: #52514e; --muted: #898781; --line: #e8e7e1;
        --tile: #f6f5f2; --blue: #2a78d6; --orange: #eb6834; --green: #0d7a52; --navy: #17447e; }
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; }
body { font: 400 9pt/1.5 Inter, sans-serif; color: var(--ink); background: #dcdad3;
       -webkit-print-color-adjust: exact; print-color-adjust: exact; font-feature-settings: "cv11" 1; }
@media screen { .page { margin: 6mm auto; box-shadow: 0 1mm 4mm rgba(0,0,0,.12); } }
.page { width: 210mm; height: 297mm; padding: 13mm 16mm 0; position: relative;
        overflow: hidden; background: #fff; break-after: page; }
.kicker { display: flex; gap: 2.2mm; font: 600 8.4pt Inter; letter-spacing: .1em;
          text-transform: uppercase; color: var(--navy); }
.kicker .right { margin-left: auto; font-weight: 500; opacity: .7; }
h1 { font: 700 20pt/1.12 Inter; letter-spacing: -.025em; margin: 4.5mm 0 3mm; }
h2 { font: 600 11pt/1.3 Inter; margin: 0 0 2mm; }
h3 { font: 600 8pt/1.3 Inter; letter-spacing: .06em; text-transform: uppercase;
     color: var(--secondary); margin: 0 0 1.8mm; }
p { margin: 0 0 2.6mm; }
p, li, td, .tile span { text-wrap: pretty; }
h1, h2, .lead { text-wrap: balance; }
.lead { font-size: 10pt; line-height: 1.55; color: var(--secondary); margin: 0 0 4mm; }
.tiles { display: grid; gap: 3mm; margin: 4mm 0; }
.tile { background: var(--tile); border-radius: 2.5mm; padding: 2.6mm 3.6mm 2.4mm; }
.tile b { display: block; font: 600 14pt/1.15 Inter; letter-spacing: -.01em; }
.tile span { display: block; font-size: 7.4pt; line-height: 1.35; color: var(--secondary); margin-top: 1mm; }
figure { margin: 3mm 0 0; }
figure img { display: block; max-width: 100%; max-height: var(--fig, 150mm); margin: 0 auto; }
figcaption { font-size: 6pt; line-height: 1.4; color: var(--muted); margin-top: 1.5mm; }
h1.fig { margin-bottom: 2.5mm; }
.unter { font-size: 12pt; line-height: 1.38; color: var(--secondary); margin: -1mm 0 3mm; text-wrap: balance; }
.how { font-size: 8.4pt; line-height: 1.5; color: var(--secondary); margin: 0; }
.cols { column-count: 2; column-gap: 8mm; margin-top: 4mm; font-size: 8.5pt; line-height: 1.55; }
.cols > * { break-inside: avoid; }
.cols h3 { break-after: avoid; margin-top: 3.5mm; }
.cols > h3:first-child { margin-top: 0; }
.text { font-size: 8.6pt; line-height: 1.55; }
.text h3 { margin-top: 5mm; }
ul { margin: 0 0 2.6mm; padding-left: 4mm; }
li { margin-bottom: 1.8mm; }
table { width: 100%; border-collapse: collapse; margin: 2mm 0 4mm; font-size: 8pt; }
th { font: 600 6.5pt/1.3 Inter; letter-spacing: .05em; text-transform: uppercase;
     color: var(--muted); text-align: left; padding: 0 1.5mm 1.5mm; vertical-align: bottom; }
td { padding: 1.7mm 1.5mm 1.6mm; border-top: .25mm solid var(--line); vertical-align: top; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
th.num { white-space: normal; }
td b { font-weight: 600; }
td.thema { color: var(--muted); font-size: 7pt; }
td.eng { white-space: nowrap; }
a { color: var(--blue); text-decoration: none; }
.note { background: var(--tile); border-radius: 2.5mm; padding: 3mm 4mm; font-size: 8.3pt;
        line-height: 1.55; margin: 3mm 0; }
.note b { font-weight: 600; }
.halves { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0 7mm; }
.small { font-size: 7.3pt; line-height: 1.5; color: var(--muted); }
.pill { display: inline-block; font: 600 6.8pt/1 Inter; padding: 1.1mm 2mm 1mm; border-radius: 5mm;
        white-space: nowrap; background: var(--tile); color: var(--secondary); }
.pill.halb { background: #fdf0d5; color: #8a5a00; }
.pill.gut { background: #e2f4ec; color: var(--green); }
.pill.offen { background: #e3eefb; color: #1d5fae; }
footer { position: absolute; left: 16mm; right: 16mm; bottom: 8mm; display: flex;
         justify-content: space-between; font-size: 6.8pt; color: var(--muted);
         border-top: .25mm solid var(--line); padding-top: 2mm; }
code { font: 500 7.6pt "Cascadia Mono", Consolas, monospace; background: var(--tile);
       padding: 0 1mm; border-radius: 1mm; }
.cover { padding: 0; }
.cover .bild { height: 150mm; background: center / cover no-repeat; position: relative; }
.cover .nennung { position: absolute; right: 4mm; bottom: 2.5mm; font-size: 6pt; color: rgba(255,255,255,.9);
                  text-shadow: 0 0 2px rgba(0,0,0,.7); }
.cover .balken { height: 2.2mm; background: var(--navy); }
.cover .text { padding: 11mm 18mm 0; }
.cover .reihe { display: flex; align-items: center; gap: 3mm; font: 600 8.4pt Inter; letter-spacing: .1em;
                text-transform: uppercase; color: var(--navy); margin-bottom: 9mm; }
.cover .reihe img { height: 9mm; }
.cover .reihe small { font: 500 8.4pt Inter; letter-spacing: .1em; opacity: .7; }
.cover h1 { font: 700 29pt/1.1 Inter; letter-spacing: -.025em; margin: 0 0 4.5mm; }
.cover .subtitle { font-size: 12pt; line-height: 1.45; color: var(--secondary); max-width: 160mm; margin: 0; }
.cover .autor { margin-top: 6mm; font-size: 10pt; color: var(--secondary); }
.cover .autor b { color: var(--ink); font-weight: 600; }
.meta { position: absolute; left: 18mm; right: 18mm; bottom: 14mm; display: grid;
        grid-template-columns: 1.3fr 1fr 1fr; gap: 6mm; font-size: 7.6pt; line-height: 1.5;
        color: var(--secondary); border-top: .3mm solid var(--ink); padding-top: 3mm; }
.meta b, .impressum b { display: block; font: 600 6.6pt Inter; letter-spacing: .06em; text-transform: uppercase;
          color: var(--muted); margin-bottom: .6mm; }
.impressum { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm 8mm; margin-top: 9mm;
             border-top: .3mm solid var(--ink); padding-top: 4mm; font-size: 7.8pt; line-height: 1.55;
             color: var(--secondary); }
.impressum p { margin: 0; }
pre.befehle { font: 500 7.6pt/1.65 "Cascadia Mono", Consolas, monospace; background: var(--tile);
              border-radius: 2.5mm; padding: 3mm 4mm; margin: 2mm 0 4mm; white-space: pre; }
pre.befehle i { font-style: normal; color: var(--muted); }
figcaption b { font-weight: 600; color: var(--secondary); }
.toc { margin-top: 6mm; }
.toc > h2 { padding-bottom: 2.5mm; border-bottom: .5mm solid var(--ink); margin: 0; }
.toc .flow { column-count: 2; column-gap: 10mm; }
.toc h3 { break-after: avoid; margin: 0 0 1.2mm; padding-top: 3mm; }
.toc .entry { break-inside: avoid; display: grid; grid-template-columns: 11mm 1fr; padding: .7mm 0 .6mm;
              border-top: .25mm solid var(--line); line-height: 1.35; }
.toc .p { font: 600 9pt/1.35 Inter; color: var(--muted); font-variant-numeric: tabular-nums; }
.toc .name { font-size: 9.2pt; font-weight: 500; }
.toc .what { display: block; color: var(--secondary); font-size: 7.7pt; font-weight: 400; margin-top: .4mm; }
.by { position: absolute; left: 16mm; right: 16mm; bottom: 12mm; font-size: 8pt; line-height: 1.6;
      color: var(--secondary); border-top: .25mm solid var(--line); padding-top: 3mm; }
.by b { color: var(--ink); }
.finding { display: grid; grid-template-columns: 40mm 1fr; gap: 6mm; padding: 3.4mm 0 3.2mm;
           border-top: .25mm solid var(--line); break-inside: avoid; }
.finding .big { font: 600 16pt/1.1 Inter; letter-spacing: -.01em; }
.finding .big span { display: block; font: 400 7.2pt/1.35 Inter; color: var(--secondary); margin-top: 1.2mm; }
.finding h2 { font-size: 10.5pt; margin: 0 0 1mm; }
.finding p { margin: 0; font-size: 8.5pt; line-height: 1.55; color: var(--secondary); }
.side { display: grid; grid-template-columns: 96mm 1fr; gap: 7mm; align-items: start; }
.stufen { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4mm; margin: 4mm 0; }
.stufe { background: var(--tile); border-radius: 2.5mm; padding: 3.4mm 4mm 3.6mm; font-size: 8.1pt;
         line-height: 1.5; }
.stufe .wann { font: 600 6.8pt Inter; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
.stufe h2 { font-size: 10.5pt; margin: 1.4mm 0 2mm; min-height: 2.6em; }
.stufe b.zahl { display: block; font: 600 15pt/1.1 Inter; margin: 2.4mm 0 .6mm; }
.stufe p { margin: 0 0 1.8mm; }
.zeitachse { display: block; margin: 2mm 0 1mm; }
.zeitachse text { font-family: Inter; }
.cards { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0 7mm; }
.card { border-top: .25mm solid var(--line); padding: 2.4mm 0 0; height: 48.5mm; overflow: hidden; }
.card .head { display: flex; align-items: baseline; gap: 2mm; }
.card .name { font: 600 10.5pt/1.2 Inter; letter-spacing: -.005em; }
.card .typ { margin-left: auto; font: 600 6.5pt/1 Inter; padding: 1mm 1.8mm .9mm; border-radius: 5mm;
             white-space: nowrap; color: var(--ink); }
.card .typ i { display: inline-block; width: 1.8mm; height: 1.8mm; border-radius: 50%; margin-right: 1.1mm;
               vertical-align: -.1mm; }
.card .sub { font-size: 7pt; color: var(--secondary); margin: .6mm 0 1.4mm; }
.card .body { display: grid; grid-template-columns: 35mm 1fr; gap: 5mm; align-items: start; }
.card table { margin: 0; font-size: 7.3pt; }
.card th { font-size: 5.8pt; padding: 0 0 .8mm; }
.card td { padding: .6mm 0 .5mm; border-top: none; }
.card td.num { font-weight: 600; }
.card .foot { font-size: 6.9pt; line-height: 1.5; color: var(--secondary); margin-top: 1.2mm;
              white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.card .foot b { font-weight: 600; color: var(--ink); }
.card svg text { font-family: Inter; }
"""

# Schlüssel, Teil, Titel im Inhalt, worum es geht, Seiten
KAPITEL = [
    ("kurz", "Überblick", "Ergebnisse im Überblick", "sechs Befunde und was noch offen ist", 1),
    ("frage", "Überblick", "Mieten in den Leipziger Ortsteilen 2011 bis 2023", "die Frage, die Mieten und der Weg durch den Bericht", 1),
    ("merkmale", "Woraus das Bild entsteht", "Merkmale je Ortsteil", "was je Ortsteil und Jahr gezählt wird", 1),
    ("umfrage", "Woraus das Bild entsteht", "Glättung der Bürgerumfrage", "warum die Werte geglättet werden", 1),
    ("karte", "Wie sich die Viertel verändern", "Aufwertungs-Index 2011 bis 2023",
     "der Aufwertungs-Index für alle 63 Ortsteile", 1),
    ("typen", "Wie sich die Viertel verändern", "Entwicklungstypen der Ortsteile", "Ortsteile mit ähnlichem Weg", 1),
    ("zeitmaschine", "Wo es gerade passiert", "Ortsteile im Zeitvergleich", "wer heute dasteht wie ein anderer damals", 1),
    ("rueckblick", "Wo es gerade passiert", "Rückblick-Test 2015 und 2019", "hätte die Methode es 2015 und 2019 gewusst?", 1),
    ("lagebild", "Wo es gerade passiert", "Lagebild 2023 bis 2027",
     "das Lagebild mit erster Prüfung bis 2025", 1),
    ("abgleich", "Wo es gerade passiert", "Abgleich mit den Erhaltungsgebieten", "soziale Erhaltungsgebiete und der Leipziger Osten", 1),
    ("pruefung", "Einordnung", "Prüfung des Lagebilds", "drei Prüfungen, eine steht noch aus", 1),
    ("grenzen", "Einordnung", "Grenzen der Auswertung", "Umfrage, Ortsteile, was die Daten nicht zeigen", 1),
    ("technik", "Einordnung", "Technik und Daten", "Rechenweg, Quellen, Lizenzen", 1),
    ("lebenslauf", "Anhang", "Lebenslauf aller 63 Ortsteile", "je Ortsteil Verlauf, Kennzahlen, Zwilling, Lagebild",
     1 + math.ceil((63 - ERSTE) / JE_SEITE)),
]


TEIL_NR = {teil: str(i + 1) for i, teil in enumerate(dict.fromkeys(t for _, t, *_ in KAPITEL))
           if teil != "Anhang"}


def de(x: float, n: int = 0) -> str:
    return plots.de(x, n).replace("-", "−")


def vz(x: float, n: int = 1) -> str:
    """Mit Vorzeichen; was auf 0 rundet, bekommt ±."""
    x = round(float(x), n)
    return "±" + de(0, n) if x == 0 else ("+" if x > 0 else "") + de(x, n)


def _schrift_css() -> str:
    css = CSS
    for gewicht in (400, 500, 600, 700):
        daten = base64.b64encode((plots.FONT_DIR / f"Inter-{gewicht}.ttf").read_bytes()).decode()
        css = css.replace("{%d}" % gewicht, daten)
    return css


# ---------------------------------------------------------------- Abbildungen ohne Kopf

def _typen() -> None:
    t = pd.read_csv(typen.TYPEN_DATEI, index_col=0)
    t["typ"] = pd.Categorical(t.typ, categories=list(typen.TYPEN), ordered=True)
    typen.abbildung(t, pd.read_csv(typen.STECKBRIEFE))


def _lagebild() -> None:
    e = pd.read_csv(ausblick.ERGEBNIS, index_col=0)
    e["erhaltungsgebiet"] = e.erhaltungsgebiet.fillna("")
    ausblick.abbildung(e, ausblick.halbzeit(e)[1])


ABBILDUNGEN = {
    "mieten": ueberblick.mietanstieg,
    "umfrage": lambda: merkmale.abbildung(*merkmale.aufbereiten()),
    "karte": lambda: karte.abbildung(karte.wege(pd.read_parquet(karte.KARTE_DATEI))),
    "typen": _typen,
    "zeitmaschine": lambda: zeitmaschine.abbildung(pd.read_csv(zeitmaschine.ERGEBNIS, index_col=0)),
    "rueckblick": lambda: rueckblick.abbildung(pd.read_csv(rueckblick.ERGEBNIS),
                                               pd.read_csv(rueckblick.ORTSTEILE, index_col=0)),
    "lagebild": _lagebild,
}


def abbildungen_zeichnen(gruppen: list[str] | None = None) -> None:
    """Abbildungen ohne Kopf nach results/report/ zeichnen; was sie weglassen, kommt nach koepfe.json."""
    koepfe = json.loads(KOEPFE.read_text(encoding="utf-8")) if KOEPFE.exists() else {}
    plots.REPORT = {}
    try:
        for name in gruppen or ABBILDUNGEN:
            ABBILDUNGEN[name]()
        koepfe.update(plots.REPORT)
        KOEPFE.write_text(json.dumps(koepfe, ensure_ascii=False, indent=1), encoding="utf-8")
    finally:
        plots.REPORT = None


# ---------------------------------------------------------------- Bausteine

def _kacheln(eintraege: list) -> str:
    zellen = "".join(f"<div class=tile><b>{wert}</b><span>{text}</span></div>" for wert, text in eintraege)
    return f'<div class="tiles" style="grid-template-columns: repeat({len(eintraege)}, 1fr)">{zellen}</div>'


def _tabelle(kopf: list, zeilen: list, zahlen: tuple = (), klassen: dict | None = None) -> str:
    """Eine Tabelle; die Spalten in `zahlen` stehen rechtsbündig, `klassen` setzt weitere je Spalte."""
    klassen = klassen or {}

    def zellen(tag, zeile):
        def klasse(i):
            k = " ".join(c for c in ["num" if i in zahlen else "", klassen.get(i, "") if tag == "td" else ""] if c)
            return f' class="{k}"' if k else ""
        return "".join(f"<{tag}{klasse(i)}>{z}</{tag}>" for i, z in enumerate(zeile))
    koerper = "".join(f"<tr>{zellen('td', z)}</tr>" for z in zeilen)
    return f"<table><tr>{zellen('th', kopf)}</tr>{koerper}</table>"


def _kopf(f: "Fakten", name: str, kacheln: bool = True) -> str:
    k = f.koepfe[name]
    zellen = _kacheln([(w, t) for w, t in k["kacheln"]]) if kacheln and k["kacheln"] else ""
    return (f'<p class="unter">{html.escape(k["titel"])}</p>'
            f'<p class="how">{html.escape(k["lesehilfe"])}</p>{zellen}')


def _bild(f: "Fakten", name: str, hoehe: int = 150) -> str:
    from PIL import Image
    puffer = io.BytesIO()
    Image.open(plots.REPORT_DIR / f"{name}.png").convert("RGB").save(puffer, "JPEG", quality=90, subsampling=0)
    daten = base64.b64encode(puffer.getvalue()).decode()
    f.abb += 1
    return (f'<figure style="--fig: {hoehe}mm"><img src="data:image/jpeg;base64,{daten}">'
            f'<figcaption><b>Abb. {f.abb}</b> · {html.escape(f.koepfe[name].get("quellen", ""))}</figcaption></figure>')


def _liste(namen) -> str:
    namen = list(namen)
    return namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " und " + namen[-1]


class Fakten:
    """Die Tabellen und die Zahlen, die der Text daraus braucht."""

    def __init__(self) -> None:
        self.koepfe = json.loads(KOEPFE.read_text(encoding="utf-8"))
        self.abb = 0  # laufende Nummer der Abbildungen
        self.steckbrief = pd.read_csv(merkmale.STECKBRIEF)
        self.lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
        self.werte = karte.breit(self.lang)
        self.punkte = pd.read_parquet(karte.KARTE_DATEI)
        self.anteil = karte.karte(self.lang)[2]
        self.wege = pd.read_csv(karte.WEGE, index_col=0)
        self.typen = pd.read_csv(typen.TYPEN_DATEI, index_col=0)
        self.typ_brief = pd.read_csv(typen.STECKBRIEFE).set_index("typ")
        self.zm = pd.read_csv(zeitmaschine.ERGEBNIS, index_col=0)
        self.klar = self.zm[(self.zm.aehnlichkeit_1 >= zeitmaschine.AEHNLICH_MIN)
                            & (self.zm.sicherheit >= zeitmaschine.SICHER_MIN)]
        self.rb = pd.read_csv(rueckblick.ERGEBNIS).set_index(["stichjahr", "verfahren"])
        self.lage = pd.read_csv(ausblick.ERGEBNIS, index_col=0)
        self.lage["erhaltungsgebiet"] = self.lage.erhaltungsgebiet.fillna("")
        self.lage["platz"] = self.lage.hinweis.rank(ascending=False, method="first").astype(int)
        self.halbzeit = ausblick.halbzeit(self.lage)[1]
        self.treffer, self.erwartet, self.p = ausblick.abgleich(self.lage)
        self.schon_vorne = ausblick.schon_vorne()
        self.bezirk = self.lang.groupby("gebiet").stadtbezirk.first()
        self.leipzig = self.typ_brief.loc["Leipzig"]

    def fenster(self, jahre) -> pd.DataFrame:
        return zeitmaschine.fenster(self.werte, jahre)

    def rb_wert(self, jahr: int, verfahren: str, spalte: str) -> float:
        return self.rb.loc[(jahr, verfahren), spalte]


def _rahmen(klasse: str, links: str, rechts: str, inhalt: str, nr: int, bei: dict) -> str:
    return (f'<section class="page {klasse}"><div class="kicker"><span>{links}</span>'
            f'<span class="right">{rechts}</span></div>{inhalt}'
            f"<footer><span>{TITEL} · {AUTOR}</span><span>{nr} / {bei['gesamt']}</span></footer></section>")


def _seite(key: str, inhalt: str, bei: dict, titel: str | None = None, nr: int | None = None) -> str:
    teil, name = next((teil, name) for k, teil, name, *_ in KAPITEL if k == key)
    rechts = f"{TEIL_NR[teil]} · {teil}" if teil in TEIL_NR else teil
    if titel:  # Folgeseiten des Lebenslaufs bringen ihre eigene Dachzeile mit
        return _rahmen(key, titel, rechts, inhalt, nr or bei[key], bei)
    return _rahmen(key, rechts, "", f"<h1>{name}</h1>{inhalt}", nr or bei[key], bei)


# ---------------------------------------------------------------- Seiten

def _signet() -> str:
    """Zeichen der Reihe: Umriss Leipzigs mit seinen 63 Ortsteilen, dunkelblau mit weißen Grenzen."""
    if not SIGNET.exists():
        import matplotlib.pyplot as plt

        from stadtentwicklung import daten
        fig, ax = plt.subplots(figsize=(3, 3))
        daten.ortsteile().plot(ax=ax, color="#17447e", edgecolor="white", linewidth=0.35)
        ax.set_axis_off()
        SIGNET.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(SIGNET, dpi=200, transparent=True, bbox_inches="tight", pad_inches=0)
        plt.close(fig)
    return base64.b64encode(SIGNET.read_bytes()).decode()


def deckblatt(f: Fakten, bei: dict) -> str:
    bild = base64.b64encode(titelbild.titelbild().read_bytes()).decode()
    return f"""<section class="page cover">
  <div class="bild" style="background-image: url(data:image/jpeg;base64,{bild})">
    <div class="nennung">{titelbild.NENNUNG}</div></div>
  <div class="balken"></div>
  <div class="text">
    <div class="reihe"><img src="data:image/png;base64,{_signet()}"><span>{REIHE} <small>· Nr. {REIHE_NR}</small></span></div>
    <h1>{TITEL.replace("Leipziger ", "Leipziger<br>")}</h1>
    <p class="subtitle">{UNTERTITEL}</p>
    <div class="autor"><b>{AUTOR}</b> · Master Data Science, Universität Leipzig</div>
  </div>
  <div class="meta"><div><b>Ausgabe</b>{AUSGABE}</div>
    <div><b>Daten</b>Amt für Statistik und Wahlen der Stadt Leipzig</div>
    <div><b>Projekt</b>unabhängiges Studienprojekt</div></div>
</section>"""


def inhalt_seite(f: Fakten, bei: dict) -> str:
    teile = list(dict.fromkeys(teil for _, teil, *_ in KAPITEL))

    def seiten(key, n):
        return f"{bei[key]}–{bei[key] + n - 1}" if n > 1 else str(bei[key])
    spalte = teile[len(teile) // 2]  # ab hier rechte Spalte
    fluss = "".join(f"<h3{' style=\"break-before: column\"' if teil == spalte else ''}>"
                    f"{TEIL_NR.get(teil, '')} {teil}</h3>" + "".join(
        f'<div class="entry"><span class="p">{seiten(key, n)}</span><span class="name">{name}'
        f'<span class="what">{was}</span></span></div>' for key, t, name, was, n in KAPITEL if t == teil)
        for teil in teile)
    return _rahmen("inhalt", "Stadtentwicklung in Leipzig", "Bericht", f"""
  <h1>Inhalt</h1>
  <div class="toc" style="margin-top: 0; border-top: .5mm solid var(--ink)"><div class="flow">{fluss}</div></div>
  <div class="impressum" style="position: absolute; left: 16mm; right: 16mm; bottom: 20mm">
    <p><b>Über diesen Bericht</b>Ein unabhängiges Studienprojekt im Master Data Science an der Universität
    Leipzig, nicht im Auftrag der Stadt Leipzig. Bewertungen und mögliche Fehler liegen beim Autor.</p>
    <p><b>Daten</b>Stadt Leipzig, Amt für Statistik und Wahlen: kleinräumige Daten und Ortsteil-Grenzen,
    Datenlizenz Deutschland – Namensnennung – Version 2.0. Für diesen Bericht verändert: geglättet, geeicht
    und verdichtet.</p>
    <p><b>Stand</b>Bürgerumfrage bis 2023, Statistik bis 2025, abgerufen im November 2026. Das Lagebild ist
    am {FESTGEHALTEN[0]} festgehalten (Commit {FESTGEHALTEN[1]}).</p>
    <p><b>Code und Tabellen</b>{REPO}. Jede Zahl lässt sich mit den Befehlen auf Seite {bei["technik"]}
    nachrechnen.</p>
    <p style="grid-column: 1 / -1"><b>Titelbild</b>Völkerschlachtdenkmal mit Wasserbecken, Luftaufnahme Mai
    2023. Foto: RealPixelStreet, Wikimedia Commons ({titelbild.SEITE}), Lizenz CC BY-SA 4.0. Für diesen
    Bericht zugeschnitten und farblich bearbeitet.</p>
    <p style="grid-column: 1 / -1"><b>Zitiervorschlag</b>Knorn, F. (2026): {TITEL}. {UNTERTITEL}.
    Bericht, Leipzig.</p>
  </div>""", 2, bei)


def kurz_seite(f: Fakten, bei: dict) -> str:
    miete = f.koepfe["mieten_2011_2023"]["kacheln"]
    aussen = f.koepfe["karte_entwicklung"]["kacheln"][0][0]
    oben = f.wege.sort_values("schritt_2", ascending=False).head(4).index
    tb = f.typ_brief
    schnell, auf = tb.loc["Schnelle Aufwertung"], tb.loc["Aufholende Mitte"]
    zm = f.zm.loc["Volkmarsdorf"]
    connewitz = f.zm[f.zm.zwilling_1 == "Connewitz"].index
    r19 = f.rb_wert(2019, "Zeitmaschine", "rangfolge")
    regel19 = max(f.rb_wert(2019, v, "rangfolge") for v in ("Trend", "Nachbarn"))
    robust = f.lage[f.lage.top_anteil >= 0.5].sort_values("top_anteil", ascending=False).index
    h = f.halbzeit

    def befund(gross, unter, titel, text):
        return (f'<div class="finding"><div class="big">{gross}<span>{unter}</span></div>'
                f"<div><h2>{titel}</h2><p>{text}</p></div></div>")
    return _seite("kurz", f"""
  <p class="unter">Die Aufwertung ist im Westen angekommen und wandert jetzt durch den Leipziger Osten</p>
  <p class="lead">Sechs Befunde aus 63 Ortsteilen und 13 Jahren Daten. Die Daten zeigen, wer in einem
  Viertel wohnt und wie sich das verändert; ob Menschen verdrängt werden, zeigen sie nicht.</p>
  {befund(miete[0][0], "Grundmiete in Leipzig 2011/13 bis 2021/23",
          "Leipzig ist teurer geworden, und nicht überall gleich",
          f"Die Kaltmiete laufender Verträge stieg in der Stadt um {miete[0][0][1:]}, in Lindenau um "
          f"{miete[1][0][1:]}. Gemessen am Aufwertungs-Index (Miete, Hochschulabschluss, Einkommen, "
          f"SGB-II-Quote) zieht das innere Leipzig nach oben, der Stadtrand fällt zurück: {aussen} "
          f"Ortsteilen mehr als 5 km vom Zentrum. Am stärksten nach oben: {_liste(oben)}.")}
  {befund(f"{int(schnell.ortsteile)} + {int(auf.ortsteile)}", "Ortsteile werten schnell auf + holen auf",
          "Sechs Typen von Entwicklung",
          f"{int(schnell.ortsteile)} Ortsteile mit {de(round(schnell.einwohner, -3))} Einwohnern werten schnell auf "
          f"({schnell.beispiele}). {int(auf.ortsteile)} weitere mit {de(round(auf.einwohner, -3))} Einwohnern "
          f"holen auf. Die anderen sind schon oben, im Bauboom der Innenstadt, im Umbruch der "
          f"Plattenbaugebiete oder ruhige Wohnlagen am Rand (Seite {bei['typen']}).")}
  {befund("Volkmarsdorf", f"heute wie {zm.zwilling_1} vor zehn Jahren", "Die Zeitmaschine",
          f"Für jeden Ortsteil ist gesucht, welcher andere vor zehn Jahren am ähnlichsten dastand. "
          f"Volkmarsdorf steht heute da, wo {zm.zwilling_1} 2011/13 stand, und dort halbierte sich danach "
          f"die SGB-II-Quote. Umgekehrt stehen {_liste(connewitz)} heute da, wo Connewitz damals stand, "
          f"und Connewitz hat sich seitdem kaum verändert: Dort ist die Aufwertung wohl angekommen.")}
  {befund(de(r19, 2), f"Trefferwert im Rückblick-Test 2019 → 2023 (einfache Regeln: höchstens {de(regel19, 2)})",
          "Halb bestanden",
          f"Mit Daten nur bis 2019 hätte die Zeitmaschine die Aufwertung bis 2023 deutlich besser erkannt "
          f"als einfache Regeln. Mit Daten bis 2015 gelang das nicht. Ihre Hinweise sind deshalb ein "
          f"Lagebild, keine Vorhersage (Seite {bei['rueckblick']}).")}
  {befund(f"{h['top_schneller']} von 10", f"Ortsteilen mit den stärksten Hinweisen: SGB-II-Quote 2023 → {h['ende']} schneller gesunken als in Leipzig",
          "Wo es seit 2023 vermutlich aufwertet",
          f"Vorne liegen {_liste(robust)}. Die erste Prüfung mit der SGB-II-Quote bis {h['ende']} spricht "
          f"dafür. {f.treffer} der zehn stärksten Hinweise liegen in einem sozialen Erhaltungsgebiet der Stadt "
          f"(zufällig wären es {de(f.erwartet)}).")}
  {befund("offen", "Nachprüfung mit der Bürgerumfrage 2025",
          "Das Lagebild prüft sich selbst",
          f"Die Hinweise sind am {FESTGEHALTEN[0]} im Code festgehalten, bevor die Ortsteilwerte der "
          f"Bürgerumfrage 2025 erscheinen. Mit demselben Befehl lässt sich dann nachrechnen, ob die "
          f"Aufwertung dort ankam (Seite {bei['pruefung']}).")}
  """, bei)


def frage_seite(f: Fakten, bei: dict) -> str:
    return _seite("frage", f"""
  {_kopf(f, "mieten_2011_2023")}
  {_bild(f, "mieten_2011_2023", 112)}
  <div class="cols">
    <h3>Was „Aufwertung“ hier heißt</h3>
    <p>Ein Viertel wertet auf, wenn dort mehr Menschen mit Hochschulabschluss und höherem Einkommen
    wohnen, die Mieten stärker steigen als anderswo und weniger Menschen Grundsicherung (SGB II)
    beziehen. Der Bericht benutzt neutrale Wörter wie die Stadt selbst: Aufwertung, Wandel,
    Verdrängungsdruck. „Gentrifizierung“ meint meist mehr, nämlich dass Alteingesessene gehen müssen;
    das zeigen diese Daten nicht.</p>
    <h3>Warum Ortsteile</h3>
    <p>Die Stadt veröffentlicht ihre kleinräumigen Daten für 63 Ortsteile, Jahr für Jahr. Ein Ortsteil
    ist groß, im Mittel rund {de(round(f.punkte[f.punkte.jahr == 2023].einwohner.mean(), -3))} Einwohner, und
    in einem Ortsteil können sehr verschiedene Straßen liegen. Für ein Lagebild der ganzen Stadt reicht
    das; für einzelne Häuser nicht.</p>
    <h3>Der Weg durch den Bericht</h3>
    <p>Erst wird beschrieben, woraus das Bild entsteht (Seite {bei["merkmale"]}), dann, wie sich die
    Viertel seit 2011 verändert haben (Seite {bei["karte"]}). Danach die eigentliche Frage: Wo passiert
    es gerade? Die Zeitmaschine sucht Ortsteile, die heute dastehen wie andere vor zehn Jahren
    (Seite {bei["zeitmaschine"]}), ein Rückblick-Test prüft, ob das früher geklappt hätte, und daraus
    entsteht das Lagebild (Seite {bei["lagebild"]}).</p>
    <h3>Ein Lagebild, keine Prophezeiung</h3>
    <p>Die Umfragewerte reichen bis 2023. Was seitdem passiert, lässt sich nur schätzen. Das Lagebild
    sagt deshalb, wo es vermutlich gerade passiert, und prüft sich selbst: im Rückblick, mit den
    ersten Zahlen bis 2025 und bald mit der Bürgerumfrage 2025 (Seite {bei["pruefung"]}).</p>
  </div>""", bei)


def merkmale_seite(f: Fakten, bei: dict) -> str:
    s = f.steckbrief
    benutzt = s[s.status == "verwendet"]

    def spanne(r):
        e = "" if pd.isna(r.einheit) else (" %" if r.einheit == "%" else " J." if r.einheit == "Jahre" else "")
        n = 1 if r.merkmal in ("neubau",) else 0
        return (f"{de(r.median_2011, n)} → {de(r.median_2023, n)}{e}",
                f"{de(r.min_2023, n)} bis {de(r.max_2023, n)}{e}")
    zeilen, thema_vorher = [], None
    for _, r in benutzt.iterrows():
        median, sp = spanne(r)
        quelle = "Bürgerumfrage" if r.quelle == "Bürgerumfrage" else "Statistik"
        zeilen.append([r.thema if r.thema != thema_vorher else "", html.escape(r["name"]), quelle, median, sp])
        thema_vorher = r.thema
    verworfen = s[s.status.str.startswith("verworfen")]
    gruende = "".join(f"<li><b>{html.escape(r['name'])}</b>: {html.escape(r.status.removeprefix('verworfen: '))}</li>"
                      for _, r in verworfen.iterrows())
    return _seite("merkmale", f"""
  <p class="unter">Dreizehn Zahlen beschreiben jeden Ortsteil in jedem Umfragejahr</p>
  <p class="lead">Wer wohnt dort, wer kommt und geht, wie geht es den Menschen, was kostet das Wohnen?
  Für jede dieser Fragen gibt es offene Zahlen der Stadt, je Ortsteil, für die Jahre der Bürgerumfrage
  2011, 2013 … 2023. Das sind 63 Ortsteile mal 7 Jahre mal 13 Merkmale.</p>
  {_tabelle(["Thema", "Merkmal", "Quelle", "Median der Ortsteile 2011 → 2023", "Spanne 2023"], zeilen,
            (3, 4), {0: "thema"})}
  <div class="halves">
    <div class="text">
      <h3 style="margin-top: 0">Wie sie zusammenkommen</h3>
      <p>Jedes Merkmal zählt im Vergleich zu Leipzig im selben Jahr: Ein Ortsteil, in dem die
      SGB-II-Quote mit der Stadt sinkt, verändert sich nicht. Alle Merkmale werden auf dieselbe Skala
      gebracht, und jedes Thema zählt gleich viel, egal wie viele Merkmale es hat.</p>
      <p>„Statistik“ heißt Vollerhebung (Melderegister, Arbeitsagentur, Bauamt), „Bürgerumfrage“ eine
      Stichprobe, die schwankt (Seite {bei["umfrage"]}).</p>
    </div>
    <div class="text">
      <h3 style="margin-top: 0">Was geprüft und weggelassen wurde</h3>
      <ul class="small">{gruende}</ul>
    </div>
  </div>""", bei)


def umfrage_seite(f: Fakten, bei: dict) -> str:
    s = f.steckbrief.set_index("merkmal")
    return _seite("umfrage", f"""
  {_kopf(f, "umfrage_glaettung")}
  {_bild(f, "umfrage_glaettung", 100)}
  <div class="cols">
    <h3>Warum die Werte schwanken</h3>
    <p>Miete, Einkommen, Hochschulabschluss und Umzugsabsicht kommen aus der Bürgerumfrage. Je Ortsteil
    antworten nur einige Dutzend Menschen. Wie stark die Werte deshalb zufällig schwanken, lässt sich
    aus den Daten selbst schätzen: Echte Unterschiede bleiben von Umfrage zu Umfrage bestehen, Zufall
    nicht.</p>
    <h3>Was das Glätten macht</h3>
    <p>Jeder Ortsteil bekommt einen geglätteten Verlauf: nah an den Umfragen, wo sie übereinstimmen,
    näher am Stadtbezirk, wo sie springen. Dazu eine Spanne, wie unsicher der Wert ist. Diese Spanne
    läuft durch alle weiteren Schritte mit: Jede Aussage im Bericht ist auch mit verwackelten Werten
    nachgerechnet.</p>
    <h3>Die Probe</h3>
    <p>Lässt man eine Umfrage weg und glättet nur die anderen, liegt der weggelassene Wert in rund 95 %
    der Fälle in der Spanne. So soll es sein.</p>
    <h3>Eine Korrektur</h3>
    <p>Ab 2015 liegen die Ortsteilwerte für Hochschulabschluss und Einkommen im Mittel über dem Wert der
    ganzen Stadt (Hochschule {de(s.loc["hochschule", "median_2023"])} % im Median der Ortsteile 2023).
    Vermutlich sind sie nicht gewichtet. Jedes Jahr wird deshalb auf den Stadtwert geeicht; verglichen
    wird ohnehin immer mit Leipzig.</p>
  </div>""", bei)


def karte_seite(f: Fakten, bei: dict) -> str:
    a1, a2 = (100 * f.anteil[:2]).round()
    return _seite("karte", f"""
  {_kopf(f, "karte_entwicklung")}
  {_bild(f, "karte_entwicklung", 95)}
  <div class="cols">
    <h3>Woher der Index kommt</h3>
    <p>Die 13 Merkmale hängen zusammen: Wo die Miete hoch ist, haben meist mehr Menschen einen
    Hochschulabschluss und weniger beziehen SGB II. Eine Hauptkomponentenanalyse findet solche
    gemeinsamen Richtungen. Die zweitwichtigste ({de(a2)} % der Unterschiede) ist der
    Aufwertungs-Index: Miete, Hochschulabschluss und Einkommen auf der einen Seite, SGB-II-Quote und
    Alter auf der anderen.</p>
    <h3>Die andere Richtung</h3>
    <p>Die wichtigste Richtung ({de(a1)} %) trennt Viertel, in denen viel Kommen und Gehen ist (junge
    Menschen, viele Zuzüge, Einpersonenhaushalte), von sesshaften Wohnlagen. Die Viertel, die am
    stärksten aufwerten, wurden dabei auch sesshafter: Wer kommt, bleibt eher.</p>
    <h3>Was das Bild zeigt</h3>
    <p>Aufwertung ist hier immer relativ: Wenn fast alle Ortsteile teurer werden, fällt zurück, wer
    weniger teurer wird. Der Stadtrand ist nicht ärmer geworden, aber die inneren Viertel haben ihn
    überholt. Die Werte aller Ortsteile stehen im Anhang (ab Seite {bei["lebenslauf"]}).</p>
  </div>""", bei)


def typen_seite(f: Fakten, bei: dict) -> str:
    unsicher = f.typen[f.typen.sicherheit < typen.UNSICHER].sort_values("sicherheit")
    liste = _liste(f"{o} ({de(100 * r.sicherheit)} %)" for o, r in unsicher.iterrows())
    return _seite("typen", f"""
  {_kopf(f, "typen_entwicklung")}
  {_bild(f, "typen_entwicklung", 152)}
  <div class="cols">
    <h3>Wie die Typen entstehen</h3>
    <p>Jeder Ortsteil ist durch sechs Zahlen beschrieben: wo er 2011/13 auf den drei wichtigsten
    Richtungen stand und wie weit er sich bis 2021/23 bewegt hat. Ortsteile mit ähnlichen Zahlen kommen
    in eine Gruppe. Die Namen stammen von typischen Vertretern.</p>
    <h3>Wie fest die Grenzen sind</h3>
    <p>Die Typen sind keine scharfen Schubladen. Mit verwackelten Umfragewerten neu gerechnet, landen
    im Mittel {de(100 * f.typen.sicherheit.mean())} % der Ortsteile im selben Typ. Unsicher: {liste}.</p>
  </div>""", bei)


def zeitmaschine_seite(f: Fakten, bei: dict) -> str:
    connewitz = f.zm[f.zm.zwilling_1 == "Connewitz"].index
    return _seite("zeitmaschine", f"""
  {_kopf(f, "zeitmaschine")}
  {_bild(f, "zeitmaschine", 146)}
  <div class="cols">
    <h3>Warum das interessant ist</h3>
    <p>Viertel verändern sich selten über Nacht. Wenn ein Ortsteil heute so dasteht wie ein anderer vor
    zehn Jahren, und der andere hat seitdem stark aufgewertet, ist das ein Hinweis, worauf man achten
    sollte. Bleibt der Zwilling dagegen stehen, wie Connewitz für {_liste(connewitz)}, ist die
    Aufwertung dort wohl schon angekommen.</p>
    <h3>Was „klar“ heißt</h3>
    <p>Ein Zwilling zählt als klar, wenn er näher liegt als {de(100 * zeitmaschine.AEHNLICH_MIN)} % aller
    Paare von Ortsteilen und in mindestens {de(100 * zeitmaschine.SICHER_MIN)} % der verwackelten Läufe
    derselbe bleibt. Das gilt für {len(f.klar)} von 63 Ortsteilen; alle Zwillinge stehen im Anhang.</p>
  </div>""", bei)


def rueckblick_seite(f: Fakten, bei: dict) -> str:
    v = [w for w in rueckblick.VERFAHREN if w != "Keine Veränderung"]
    zeilen = []
    for jahr in rueckblick.STICHJAHRE:
        for w in v:
            r = f.rb.loc[(jahr, w)]
            name = f"<b>{w}</b>" if w == "Zeitmaschine" else w
            zeilen.append([f"{jahr} → {jahr + rueckblick.HORIZONT}" if w == v[0] else "", name,
                           f"{de(r.rangfolge, 2)}", f"{de(r.rangfolge_unten, 2)} bis {de(r.rangfolge_oben, 2)}",
                           f"{de(r.treffer_top)} von 10"])
    besser = f.rb_wert(2019, "Zeitmaschine", "zm_besser_als_beste_grundlinie")
    rauschen = [f.rb_wert(j, "Zeitmaschine", "verlaesslichkeit_wirklichkeit") for j in rueckblick.STICHJAHRE]
    return _seite("rueckblick", f"""
  {_kopf(f, "rueckblick")}
  {_bild(f, "rueckblick", 114)}
  <div class="halves" style="margin-top: 3mm">
    <div class="text">
      <h3 style="margin-top: 0">Die Gegner</h3>
      <p><b>Trend</b>: Wer zuletzt aufgewertet hat, macht weiter. <b>Nachbarn</b>: Es geht dort weiter,
      wo die Nachbar-Ortsteile zuletzt aufgewertet haben. <b>Keine Veränderung</b>: Alles bleibt, wie es
      ist. Alle Verfahren und alle Einstellungen standen fest, bevor das Ergebnis bekannt war.</p>
      <h3>Warum nur halb</h3>
      <p>Mit Daten bis 2015 hatte die Zeitmaschine nur Zwillinge aus 2011 und traf nichts. Mit Daten bis
      2019 war sie in {de(100 * besser)} % der Stichproben besser als die beste einfache Regel. Etwa die
      Hälfte jeder echten Veränderung in vier Jahren ist Messrauschen der Umfrage (Verlässlichkeit
      {de(rauschen[0], 2)} und {de(rauschen[1], 2)}); mehr als etwa 0,7 kann kein Verfahren erreichen.</p>
    </div>
    <div class="text">
      <h3 style="margin-top: 0">Alle Ergebnisse</h3>
      {_tabelle(["Test", "Verfahren", "Reihenfolge", "90-%-Spanne", "Top 10"], zeilen, (2, 3, 4), {0: "eng"})}
      <p class="small">Reihenfolge: Rangkorrelation zwischen vorhergesagter und echter Aufwertung aller
      Ortsteile (0 = wie gewürfelt, 1 = perfekt). Top 10: Treffer unter den zehn stärksten, gewürfelt
      im Mittel {de(f.rb_wert(2019, "Keine Veränderung", "treffer_top"), 1)}.</p>
    </div>
  </div>""", bei)


def lagebild_seite(f: Fakten, bei: dict) -> str:
    h = f.halbzeit
    vorne = f.lage.sort_values("hinweis", ascending=False).head(rueckblick.TOP)
    sterne = _liste(f.schon_vorne)
    ze, ni, tr = (h["rangfolge"][k] for k in ("Zeitmaschine", "Niveau", "Trend"))
    vd = f.lage.loc["Volkmarsdorf"]
    return _seite("lagebild", f"""
  {_kopf(f, "ausblick")}
  {_bild(f, "ausblick", 100)}
  <div class="cols">
    <h3>Was ein Hinweis ist</h3>
    <p>Für jeden Ortsteil sucht die Zeitmaschine die drei ähnlichsten früheren Zustände anderer Ortsteile
    (2011 bis 2019) und schaut, wie stark diese in den vier Jahren danach aufgewertet haben. Das ist
    der Hinweis für 2023 bis 2027. Der Balken zeigt, wie oft ein Ortsteil in 300 verwackelten Läufen
    unter den zehn stärksten bleibt.</p>
    <h3>Die Halbzeit-Prüfung</h3>
    <p>Die SGB-II-Quote gibt es schon bis {h["ende"]}. In {h["top_schneller"]} der zehn Ortsteile mit den
    stärksten Hinweisen sank sie schneller als in Leipzig, bei den übrigen nur in
    {de(100 * h["rest_schneller_anteil"])} %. In Volkmarsdorf fiel sie von {de(vd.sgb2_2023)} auf
    {de(vd[f"sgb2_{h['ende']}"])} %. Die Reihenfolge traf das Lagebild mit {de(ze[0], 2)}, einfache Regeln
    mit höchstens {de(max(ni[0], tr[0]), 2)}.</p>
    <h3>Der Vorbehalt</h3>
    <p>{sterne} sah die Zeitmaschine schon 2015 und 2019 vorne, und beide Male werteten sie nicht zu
    den stärksten auf. Entweder kommt die Welle dort langsamer an, oder die Methode irrt sich hier. Die
    Bürgerumfrage 2025 wird es zeigen.</p>
    <h3>Druck heißt nicht Verdrängung</h3>
    <p>Wo die SGB-II-Quote sinkt, kann das heißen, dass Menschen Arbeit gefunden haben, dass andere
    zugezogen sind oder dass Menschen weggezogen sind. Die Daten unterscheiden das nicht.</p>
  </div>""", bei)


def abgleich_seite(f: Fakten, bei: dict) -> str:
    zeilen = []
    for gebiet, ots in ausblick.ERHALTUNGSGEBIETE.items():
        name, jahr = gebiet.rsplit(" (", 1)
        teile = sorted(ots, key=lambda o: f.lage.loc[o, "platz"])
        plaetze = ", ".join(f"{o} <b>{f.lage.loc[o, 'platz']}</b>" for o in teile)
        typ = _liste(dict.fromkeys(f.typen.loc[o, "typ"] for o in teile))
        zeilen.append([f"<b>{name}</b>", jahr.rstrip(")"), plaetze, typ])
    draussen = f.lage[(f.lage.erhaltungsgebiet == "") & (f.lage.top_anteil >= 0.5)]
    kandidat = draussen.index[0] if len(draussen) else None
    drinnen = f.lage[f.lage.erhaltungsgebiet != ""].top_anteil.mean()
    sonst = f.lage[f.lage.erhaltungsgebiet == ""].top_anteil.mean()
    hinschauen = (f"<p><b>{kandidat}</b> liegt in keinem Gebiet, ist aber in {de(100 * draussen.top_anteil.iloc[0])} % "
                  f"der Läufe unter den zehn stärksten Hinweisen, bei einem Index von "
                  f"{de(draussen.index_heute.iloc[0], 2)} (Leipzig = 0). Ein Ortsteil, auf den man achten "
                  f"könnte.</p>") if kandidat else ""
    return _seite("abgleich", f"""
  <p class="unter">{f.treffer} der zehn stärksten Hinweise liegen dort, wo die Stadt schon Milieuschutz hat</p>
  <p class="lead">Leipzig hat neun soziale Erhaltungsgebiete. Dort braucht es für Modernisierungen und die
  Umwandlung in Eigentumswohnungen eine Genehmigung, damit die Bewohnerschaft nicht verdrängt wird. Zufällig
  gezogen, lägen von zehn Ortsteilen im Mittel {de(f.erwartet, 1)} in einem solchen Gebiet; dass es
  {f.treffer} sind, passiert durch Zufall nur mit einer Wahrscheinlichkeit von {de(100 * f.p, 1)} %.</p>
  {_tabelle(["Erhaltungsgebiet", "seit", "Ortsteile, ganz oder teilweise, mit Platz im Lagebild (von 63)", "Typ"],
            zeilen)}
  <div class="cols" style="margin-top: 1mm">
    <h3>Was das heißt</h3>
    <p>Im Mittel sind Ortsteile in einem Erhaltungsgebiet in {de(100 * drinnen)} % der Läufe unter den zehn
    stärksten Hinweisen, die übrigen in {de(100 * sonst)} %. Das Lagebild sieht also ähnliche Orte wie
    die Stadt. Ein unabhängiger Beleg ist das nicht: Die Stadt nutzt für ihre Prüfungen teils dieselben
    Statistiken.</p>
    <h3>Der Westen ist angekommen</h3>
    <p>Lindenau, Plagwitz, Connewitz und Reudnitz-Thonberg haben schwache Hinweise, obwohl dort
    Erhaltungsgebiete liegen. Sie sind schon oben; ihre Zwillinge haben sich nach 2011/13 kaum noch
    bewegt. Die Südvorstadt hat die Stadt im Februar 2025 aus dem Milieuschutz entlassen.</p>
    <h3>Der Leipziger Osten</h3>
    <p>Neustadt-Neuschönefeld, Volkmarsdorf und Sellerhausen sind Kerngebiet der Förderung Leipziger
    Osten (EFRE 2021 bis 2027, unter anderem der Parkbogen Ost). Der Stadtforscher Dieter Rink (UFZ)
    sah 2022 dort erst allmählich Druck, das Quartiersmanagement eher keine Verdrängung, aber rasant
    steigende Angebotsmieten. Das passt zu einem langsamen Volkmarsdorf.</p>
    <h3>Zum Hinschauen</h3>
    {hinschauen}
    <p class="small">Quellen: leipzig.de, soziale Erhaltungssatzungen (Stand 11/2026); Leipziger
    Internet Zeitung, Januar 2022. Die Gebiete sind nur auf Ortsteil-Ebene verglichen; ihre genauen
    Grenzen gibt es nicht als offene Geodaten.</p>
  </div>""", bei)


def _zeitachse(f: Fakten) -> str:
    """Zeitstrahl 2011–2027 mit den drei Prüfungen, als SVG in mm."""
    b, x0, x1 = 178, 6, 172

    def x(jahr):
        return x0 + (jahr - 2011) / (2027 - 2011) * (x1 - x0)
    teile = [f'<svg class="zeitachse" width="{b}mm" height="40mm" viewBox="0 0 {b} 40">',
             f'<rect x="{x(2011)}" y="16" width="{x(2023) - x(2011)}" height="3" rx="1.5" fill="#d9e6f7"/>',
             f'<text x="{x(2011)}" y="31" font-size="2.5" fill="#52514e">Bürgerumfrage je Ortsteil: 2011 bis 2023</text>',
             f'<text x="{x(2011)}" y="34.4" font-size="2.2" fill="#898781">Test 1 und 2: Methode sieht nur Daten '
             f'bis 2015 bzw. 2019 und sagt die vier Jahre danach</text>',
             f'<line x1="{x(2023)}" y1="17.5" x2="{x(2027)}" y2="17.5" stroke="#eb6834" stroke-width="1" '
             f'stroke-dasharray="1.6 1.2"/>',
             f'<text x="{x(2023) + 1}" y="14" font-size="2.6" fill="#eb6834">Lagebild 2023 → 2027</text>']
    for j in range(2011, 2028, 2):
        teile.append(f'<line x1="{x(j)}" y1="21" x2="{x(j)}" y2="22.5" stroke="#c3c2b7" stroke-width=".25"/>'
                     f'<text x="{x(j)}" y="26" font-size="2.5" fill="#898781" text-anchor="middle">{j}</text>')
    for (a, z), farbe, text in [((2015, 2019), "#898781", "Test 1"), ((2019, 2023), "#2a78d6", "Test 2")]:
        teile.append(f'<path d="M{x(a)} 15 Q{(x(a) + x(z)) / 2} 4 {x(z)} 15" fill="none" stroke="{farbe}" '
                     f'stroke-width=".5"/><circle cx="{x(z)}" cy="15" r=".8" fill="{farbe}"/>'
                     f'<text x="{(x(a) + x(z)) / 2}" y="7.5" font-size="2.4" fill="{farbe}" '
                     f'text-anchor="middle">{text}</text>')
    for jahr, text, farbe, y in [(2025, "Halbzeit: SGB II 2025", "#0d7a52", 31),
                                 (2026.9, "Nachprüfung: Bürgerumfrage 2025", "#1d5fae", 35)]:
        teile.append(f'<circle cx="{x(jahr)}" cy="17.5" r="1.4" fill="white" stroke="{farbe}" stroke-width=".6"/>'
                     f'<text x="{x(jahr)}" y="{y}" font-size="2.5" fill="{farbe}" text-anchor="end" '
                     f'font-weight="600">{text}</text>')
    teile.append("</svg>")
    return "".join(teile)


def pruefung_seite(f: Fakten, bei: dict) -> str:
    h = f.halbzeit
    r15, r19 = (f.rb.loc[(j, "Zeitmaschine")] for j in rueckblick.STICHJAHRE)
    ze, ni, tr = (h["rangfolge"][k] for k in ("Zeitmaschine", "Niveau", "Trend"))
    stufen = f"""
  <div class="stufen">
    <div class="stufe"><span class="wann">Stufe 1 · Rückblick</span><h2>Hätte es früher geklappt?</h2>
      <span class="pill halb">halb bestanden</span>
      <b class="zahl">{de(r19.rangfolge, 2)}</b>
      <p>Reihenfolge 2019 → 2023 (Spanne {de(r19.rangfolge_unten, 2)} bis {de(r19.rangfolge_oben, 2)}),
      einfache Regeln höchstens {de(max(f.rb_wert(2019, v, "rangfolge") for v in ("Trend", "Nachbarn")), 2)}.
      Mit Daten bis 2015: {de(r15.rangfolge, 2)}, also keine Aussage.</p>
      <p class="small">Seite {bei["rueckblick"]}</p></div>
    <div class="stufe"><span class="wann">Stufe 2 · Halbzeit {h["ende"]}</span><h2>Sinkt die SGB-II-Quote dort?</h2>
      <span class="pill gut">spricht dafür</span>
      <b class="zahl">{h["top_schneller"]} von 10</b>
      <p>Ortsteilen mit den stärksten Hinweisen: SGB-II-Quote 2023 → {h["ende"]} schneller gesunken als in
      Leipzig (übrige {de(100 * h["rest_schneller_anteil"])} %). Reihenfolge {de(ze[0], 2)}, einfache
      Regeln {de(ni[0], 2)} und {de(tr[0], 2)}.</p>
      <p class="small">Seite {bei["lagebild"]}</p></div>
    <div class="stufe"><span class="wann">Stufe 3 · Nachprüfung</span><h2>Kommt die Aufwertung an?</h2>
      <span class="pill offen">offen</span>
      <b class="zahl">2025</b>
      <p>Sobald die Bürgerumfrage 2025 je Ortsteil im Datenportal steht, zeigen Miete, Hochschulabschluss
      und Einkommen, ob die Ortsteile mit den stärksten Hinweisen wirklich aufgewertet haben.</p>
      <p class="small">festgehalten am {FESTGEHALTEN[0]}</p></div>
  </div>"""
    return _seite("pruefung", f"""
  <p class="unter">Das Lagebild prüft sich in drei Stufen selbst; die dritte steht noch aus</p>
  <p class="lead">Wer sagt, wo es als Nächstes passiert, sollte auch sagen, woran man merkt, dass er
  falsch lag. Deshalb ist die Methode im Rückblick getestet, mit den ersten neuen Zahlen geprüft und so
  festgehalten, dass sie sich später nicht mehr anpassen lässt.</p>
  {_zeitachse(f)}
  {stufen}
  <div class="cols">
    <h3>Warum vorab festhalten</h3>
    <p>Die Hinweise stehen seit dem {FESTGEHALTEN[0]} unverändert im Code (Commit {FESTGEHALTEN[1]} auf
    GitHub, mit Datum). Wenn die Bürgerumfrage 2025 erscheint, rechnet derselbe Befehl
    <code>python -m stadtentwicklung.ausblick</code> nach, ohne dass sich an der Methode etwas ändern
    darf. So kann niemand die Methode nachträglich so lange drehen, bis sie passt.</p>
    <h3>Woran man merkt, dass es danebenliegt</h3>
    <p>Wenn die Ortsteile vorne im Lagebild in der Umfrage 2025 nicht stärker aufwerten als die übrigen,
    taugt die Zeitmaschine nicht als Frühwarnung. Wenn wieder nur Volkmarsdorf und Anger-Crottendorf
    stehen bleiben, ist es eher eine Frage der Zeit.</p>
    <h3>Was die Halbzeit nicht beweist</h3>
    <p>Die SGB-II-Quote ist nur eine der Zahlen im Aufwertungs-Index, und sie sinkt auch, wenn Menschen
    Arbeit finden, ohne dass jemand zuzieht. Stufe 2 ist deshalb ein Indiz, kein Beleg.</p>
    <h3>Wozu das gut ist</h3>
    <p>Ein Lagebild, das sich jedes Mal selbst prüft, wenn neue Daten kommen, kann die Stadt jedes Jahr
    neu rechnen: als Frühwarnung, wo sich ein genauerer Blick lohnt, etwa für die nächste Prüfung
    eines Erhaltungsgebiets.</p>
  </div>""", bei)


def grenzen_seite(f: Fakten, bei: dict) -> str:
    unsicher = f.typen[f.typen.sicherheit < typen.UNSICHER].sort_values("sicherheit")
    mn = f.lang[(f.lang.gebiet == "Mockau-Nord") & (f.lang.jahr == 2023)].set_index("merkmal").wert
    return _seite("grenzen", f"""
  <p class="unter">Gut genug für ein Lagebild der Stadt, nicht für Aussagen über einzelne Häuser oder Menschen</p>
  <p class="lead">Der Bericht soll zeigen, wo sich ein genauerer Blick lohnt. Für Entscheidungen braucht es
  mehr: Daten zu Angebotsmieten, Eigentümerwechseln und Umzugsgründen, und Gespräche vor Ort.</p>
  <div class="cols" style="font-size: 9pt; line-height: 1.65">
    <h3>Die Umfrage</h3>
    <ul>
      <li>Miete, Einkommen, Hochschulabschluss und Umzugsabsicht beruhen je Ortsteil auf einigen Dutzend
      Antworten. Geglättet bleibt eine Unsicherheit, die jede Aussage mitträgt.</li>
      <li>Etwa die Hälfte jeder echten Veränderung über vier Jahre ist Messrauschen. Kein Verfahren kann
      die Aufwertung deshalb genau vorhersagen.</li>
      <li>Die Miete ist die Kaltmiete laufender Verträge, nicht der Preis neuer Angebote. Neue Mieten
      steigen schneller.</li>
    </ul>
    <h3>Wandel ist nicht Verdrängung</h3>
    <ul>
      <li>Die Daten zeigen, wer in einem Ortsteil wohnt, nicht, wer gehen musste. Ob die SGB-II-Quote
      sinkt, weil Menschen Arbeit finden oder weil sie wegziehen, lässt sich nicht unterscheiden.</li>
      <li>Deshalb spricht der Bericht von Aufwertung und Wandel. „Verdrängungsdruck“ steht nur dort, wo
      die Stadt selbst davon spricht.</li>
    </ul>
    <h3>Wenige Fälle</h3>
    <ul>
      <li>63 Ortsteile und 7 Umfragejahre sind wenig. Deshalb einfache, nachvollziehbare Statistik statt
      maschinellem Lernen.</li>
      <li>Die Typen sind nicht scharf: Unsicher sind {_liste(unsicher.index)}.</li>
      <li>Ortsteile sind groß. Ein Ortsteil kann aufwerten, während einzelne Straßen darin es nicht tun.</li>
    </ul>
    <h3>Sonderfälle</h3>
    <ul>
      <li>Mockau-Nord hatte 2023 {de(mn["zuzug"])} Zuzüge je 100 Einwohner und
      {de(mn["migration"])} % Menschen mit Migrationshintergrund, vermutlich wegen einer großen Unterkunft
      für Geflüchtete. Das ist kein Wandel des Viertels.</li>
      <li>Im Zentrum verändern Neubauten die Zahlen stark. Es hat einen eigenen Typ.</li>
    </ul>
  </div>
  <div class="note" style="margin-top: 5mm"><b>Offene Fragen an das Amt für Statistik und Wahlen.</b> Sind die
  Ortsteilwerte der Bürgerumfrage seit 2015 ungewichtet, und wie viele Antworten gibt es je Ortsteil? Was
  änderte sich 2019 an der Frage nach der Wohndauer? Die Antworten würden die Unsicherheit in diesem Bericht
  genauer machen.</div>
  <h3 style="margin-top: 5mm">Was es bräuchte, um mehr zu sagen</h3>
  <div class="tiles" style="grid-template-columns: repeat(2, 1fr); margin-top: 1mm">
    <div class="tile"><b>Angebotsmieten</b><span>Neue Mieten je Ortsteil, etwa aus Inseraten. Sie zeigen
    Druck früher als die Mieten laufender Verträge.</span></div>
    <div class="tile"><b>Umzugsgründe</b><span>Warum Menschen wegziehen: ob wegen der Miete, der Familie oder
    der Arbeit. Erst das trennt Wandel von Verdrängung.</span></div>
    <div class="tile"><b>Umwandlungen</b><span>Wie viele Mietwohnungen zu Eigentum werden. Das ist genau
    das, was ein Erhaltungsgebiet bremsen soll.</span></div>
    <div class="tile"><b>Kleinere Gebiete</b><span>Werte für Blöcke oder Straßenzüge statt Ortsteile, damit
    Unterschiede innerhalb eines Viertels sichtbar werden.</span></div>
  </div>""", bei)


def technik_seite(f: Fakten, bei: dict) -> str:
    schritte = [
        ("Daten holen", "<code>stadtentwicklung.daten</code>", "48 kleinräumige Reihen über die Schnittstelle der Stadt, Ortsteil-Grenzen"),
        ("Merkmale", "<code>.merkmale</code>", "13 Merkmale, Glättung der Umfrage (Gauß-Prozess), Eichung auf den Stadtwert"),
        ("Karte", "<code>.karte</code>", "Hauptkomponenten über alle Ortsteile und Jahre, Aufwertungs-Index"),
        ("Typen", "<code>.typen</code>", "Ward-Gruppierung, Gegenprobe mit 300 verwackelten Läufen"),
        ("Zeitmaschine", "<code>.zeitmaschine</code>", "nächste frühere Zustände anderer Ortsteile im Merkmalsraum"),
        ("Rückblick-Test", "<code>.rueckblick</code>", "Stichjahre 2015 und 2019, drei einfache Regeln, Bootstrap"),
        ("Lagebild", "<code>.ausblick</code>", "Hinweise ab 2023, Halbzeit-Prüfung, Erhaltungsgebiete"),
        ("Bericht", "<code>.bericht</code>", "diese Seiten, gedruckt mit Chrome"),
    ]
    quellen = [
        ("Bevölkerung, Wanderungen, Bautätigkeit, SGB II, Beschäftigte, Bürgerumfrage",
         "Stadt Leipzig, Amt für Statistik und Wahlen (opendata.leipzig.de)", "dl-de/by-2-0"),
        ("Ortsteil-Grenzen", "Stadt Leipzig, Amt für Statistik und Wahlen", "dl-de/by-2-0"),
        ("Soziale Erhaltungsgebiete", "Stadt Leipzig, leipzig.de (Stand 11/2026)", "Text"),
        ("Leipziger Osten", "Leipziger Internet Zeitung (01/2022), Stadt Leipzig", "Text"),
    ]
    return _seite("technik", f"""
  <p class="unter">Alles aus offenen Daten, jeder Schritt mit einem Befehl nachzurechnen</p>
  <p class="lead">Der Code ist ein Python-Paket, jeder Schritt ein Modul. Wer die Daten lädt, kann jede Zahl
  in diesem Bericht nachrechnen; alles läuft in wenigen Minuten auf einem Laptop.</p>
  <h3>Rechenweg</h3>
  {_tabelle(["Schritt", "Modul", "was passiert"], [list(s) for s in schritte])}
  <h3>Nachrechnen</h3>
  <pre class="befehle">conda env create -f environment.yml    <i># Python-Umgebung anlegen</i>
conda activate leipzig-stadtentwicklung
python -m stadtentwicklung.daten         <i># Daten der Stadt laden</i>
python -m stadtentwicklung.merkmale      <i># 13 Merkmale, Umfrage glätten</i>
python -m stadtentwicklung.karte         <i># Aufwertungs-Index</i>
python -m stadtentwicklung.typen
python -m stadtentwicklung.zeitmaschine
python -m stadtentwicklung.rueckblick
python -m stadtentwicklung.ausblick      <i># Lagebild und Halbzeit-Prüfung</i>
python -m stadtentwicklung.bericht Bericht.pdf</pre>
  <h3>Daten und Quellen</h3>
  {_tabelle(["Was", "Von wem", "Lizenz"], [list(q) for q in quellen], klassen={2: "eng"})}
  <div class="note"><b>Fachbegriffe kurz.</b> <b>Hauptkomponenten</b>: fasst viele Merkmale, die
  zusammenhängen, zu wenigen Richtungen zusammen. <b>Ward-Gruppierung</b>: fügt schrittweise die
  ähnlichsten Ortsteile zu Gruppen zusammen. <b>Bootstrap</b>: zieht die Ortsteile viele Male neu mit
  Zurücklegen, um zu sehen, wie stark ein Ergebnis schwankt. <b>Rangkorrelation</b>: wie gut eine
  Reihenfolge eine andere trifft, von 0 (Zufall) bis 1.</div>
  <p class="small">Code und Tabellen: {REPO}. Stand der Daten: Bürgerumfrage bis 2023, Statistik bis 2025,
  abgerufen im November 2026.</p>""", bei)


# ---------------------------------------------------------------- Lebenslauf

def _verlauf(werte: pd.Series, se: pd.Series, farbe: str) -> str:
    """Kleiner Verlauf des Aufwertungs-Index 2011–2023 mit 95-%-Band, als SVG in mm."""
    b, h, links, rechts, oben, unten = 35, 25, 1, 26, 1.5, 20.5
    jahre = list(werte.index)

    def x(j):
        return links + (j - jahre[0]) / (jahre[-1] - jahre[0]) * (rechts - links)

    def y(v):
        v = max(-INDEX_SPANNE, min(INDEX_SPANNE, v))
        return oben + (INDEX_SPANNE - v) / (2 * INDEX_SPANNE) * (unten - oben)
    band = " ".join(f"{x(j):.2f},{y(werte[j] + 1.96 * se[j]):.2f}" for j in jahre)
    band += " " + " ".join(f"{x(j):.2f},{y(werte[j] - 1.96 * se[j]):.2f}" for j in reversed(jahre))
    linie = " ".join(f"{x(j):.2f},{y(werte[j]):.2f}" for j in jahre)
    letzter = werte.iloc[-1]
    return (f'<svg width="{b}mm" height="{h}mm" viewBox="0 0 {b} {h}">'
            f'<rect x="{links}" y="{oben}" width="{rechts - links}" height="{unten - oben}" fill="#f6f5f2" rx=".6"/>'
            f'<line x1="{links}" y1="{y(0):.2f}" x2="{rechts}" y2="{y(0):.2f}" stroke="#898781" stroke-width=".2" '
            f'stroke-dasharray=".8 .6"/>'
            f'<polygon points="{band}" fill="{farbe}" fill-opacity=".2"/>'
            f'<polyline points="{linie}" fill="none" stroke="{farbe}" stroke-width=".55" stroke-linejoin="round"/>'
            f'<circle cx="{x(jahre[-1]):.2f}" cy="{y(letzter):.2f}" r=".75" fill="{farbe}"/>'
            f'<text x="{rechts + 1}" y="{y(letzter) + .9:.2f}" font-size="2.5" font-weight="600">{vz(letzter)}</text>'
            f'<text x="{rechts + 1}" y="{y(0) + .9:.2f}" font-size="2.1" fill="#898781">{"" if abs(letzter) < .5 else "Leipzig"}</text>'
            f'<text x="{links}" y="{h - 1.4}" font-size="2.2" fill="#898781">{jahre[0]}</text>'
            f'<text x="{rechts}" y="{h - 1.4}" font-size="2.2" fill="#898781" text-anchor="end">{jahre[-1]}</text>'
            "</svg>")


def _lebenslauf(f: Fakten, gebiet: str) -> str:
    t = f.typen.loc[gebiet]
    farbe = typen.TYPEN[t.typ][1]
    p = f.punkte[f.punkte.gebiet == gebiet].set_index("jahr")
    ew = p.einwohner.iloc[-1]
    vorher, nachher = f.fenster([2011, 2013]).loc[gebiet], f.fenster([2021, 2023]).loc[gebiet]
    reihen = [("Grundmiete", "miete", "", "Leipzig = 100"), ("SGB-II-Quote", "sgb2", " %", ""),
              ("Hochschulabschluss", "hochschule", " %", ""), ("Durchschnittsalter", "alter", " J.", "")]
    zeilen = "".join(f'<tr><td>{name}</td><td class="num">{de(vorher[m])} → {de(nachher[m])}{e}</td></tr>'
                     for name, m, e, _ in reihen)
    tabelle = f'<table><tr><th></th><th class="num">2011/13 → 2021/23</th></tr>{zeilen}</table>'

    schritt = f.wege.loc[gebiet, "schritt_2"]
    richtung = "zieht nach oben" if schritt >= 0.2 else "fällt zurück" if schritt <= -0.2 else "etwa gleich"
    z = f.zm.loc[gebiet]
    zwilling = (f"Zwilling: heute wie <b>{z.zwilling_1}</b> 2011/13" if gebiet in f.klar.index
                else "Zwilling: kein klarer")
    lg = f.lage.loc[gebiet]
    erhaltung = lg.erhaltungsgebiet.split(",")[0]
    lage = f"Lagebild: Platz <b>{lg.platz}</b> von 63" + (f" · Erhaltungsgebiet {erhaltung}" if erhaltung else "")
    unsicher = " (unsicher)" if t.sicherheit < typen.UNSICHER else ""
    return f"""<div class="card">
  <div class="head"><span class="name">{html.escape(gebiet)}</span>
    <span class="typ" style="background: {farbe}22"><i style="background: {farbe}"></i>{t.typ}{unsicher}</span></div>
  <div class="sub">{f.bezirk[gebiet]} · {de(round(ew, -2))} Einwohner · Index seit 2011/13
    <b>{vz(schritt)}</b>, {richtung}</div>
  <div class="body">{_verlauf(p.achse_2, p.se_2, farbe)}{tabelle}</div>
  <div class="foot">{zwilling}<br>{lage}</div>
</div>"""


def lebenslauf_seiten(f: Fakten, bei: dict) -> list[str]:
    namen = sorted(f.typen.index, key=lambda n: n.translate(str.maketrans("ÄÖÜäöüß", "AOUaous")))
    gruppen = [namen[:ERSTE]] + [namen[i:i + JE_SEITE] for i in range(ERSTE, len(namen), JE_SEITE)]
    legende = "".join(f'<span class="typ" style="background: {farbe}22; margin-left: 0"><i style="background: '
                      f'{farbe}"></i>{name}</span> ' for name, (_, farbe, _) in typen.TYPEN.items())
    l = f.leipzig
    leipzig = ", ".join(f"{name} {de(l[f'{m}_vorher'])} → {de(l[f'{m}_nachher'])}{e}" for name, m, e in
                        [("Grundmiete", "miete", " (Leipzig = 100)"), ("SGB-II-Quote", "sgb2", " %"),
                         ("Hochschulabschluss", "hochschule", " %"), ("Durchschnittsalter", "alter", " Jahre")])
    erste = f"""
  <p class="unter">Verlauf, Kennzahlen, Zwilling und Lagebild je Ortsteil</p>
  <p class="how">Je Ortsteil, alphabetisch: Stadtbezirk und Typ, der Verlauf des Aufwertungs-Index von 2011 bis
  2023, vier Kennzahlen vorher und nachher, der Zwilling aus der Zeitmaschine und der Platz im Lagebild 2023
  bis 2027. Leipzig zum Vergleich: {leipzig}.</p>
  <div class="note"><b>So liest man einen Lebenslauf.</b> Die Linie ist der Aufwertungs-Index (Seite
  {bei["karte"]}), gestrichelt Leipzig (0), das Band die Unsicherheit aus der Umfrage. Alle Verläufe haben
  dieselbe Achse von {de(-INDEX_SPANNE, 1)} bis +{de(INDEX_SPANNE, 1)}: weit oben heißt teuer und akademisch, weit
  unten heißt günstig, mehr SGB II, älter. „Zieht nach oben“ oder „fällt zurück“ steht dort, wo sich der
  Index um mehr als 0,2 verändert hat, sonst „etwa gleich“. Platz 1 im Lagebild ist der stärkste Hinweis auf
  Aufwertung.<div class="card" style="height: auto; border: 0; padding: 2mm 0 0">{legende}</div></div>"""
    seiten = []
    for i, gruppe in enumerate(gruppen):
        karten = "".join(_lebenslauf(f, n) for n in gruppe)
        kopf = erste if i == 0 else ""
        titel = f"Lebenslauf · {gruppe[0]} bis {gruppe[-1]}"
        seiten.append(_seite("lebenslauf", f'{kopf}<div class="cards">{karten}</div>', bei,
                             titel=titel if i else None, nr=bei["lebenslauf"] + i))
    return seiten


SEITEN = {"kurz": kurz_seite, "frage": frage_seite, "merkmale": merkmale_seite, "umfrage": umfrage_seite,
          "karte": karte_seite, "typen": typen_seite, "zeitmaschine": zeitmaschine_seite,
          "rueckblick": rueckblick_seite, "lagebild": lagebild_seite, "abgleich": abgleich_seite,
          "pruefung": pruefung_seite, "grenzen": grenzen_seite, "technik": technik_seite}


def _bindestriche(seite: str) -> str:
    """In Titeln und Untertiteln Wörter mit Bindestrich nicht trennen („Stadt-Median“, „SGB-II-Quote“)."""
    def h1(m: re.Match) -> str:
        return re.sub(r">([^<>]*)<", lambda t: ">" + re.sub(
            r"(\S*\w-\w\S*)", r'<span style="white-space: nowrap">\1</span>', t[1]) + "<", m[0])
    return re.sub(r"<h1[^>]*>.*?</h1>|<p class=\"unter\">.*?</p>", h1, seite, flags=re.S)


def _kleben(seite: str) -> str:
    """Geschützte Leerzeichen, damit keine Zeile mit „%“ oder „J.“ beginnt (nur im Text)."""
    def text(m: re.Match) -> str:
        t = m.group()
        t = re.sub(r"(\d) (%|J\.|Jahre|Jahren|Ortsteile|Ortsteilen|Einwohner|km|von 10|von 63)", "\\1\u00a0\\2", t)
        t = re.sub(r"(?<=\d\.) (?=\w)|(?<=\d) (?=bis\b)", "\u00a0", t)  # „jeder 4. Weg“, „10 bis 20“
        return re.sub(r"\b(Seite|Platz|von|bis|ab|seit) (\d)", "\\1\u00a0\\2", t)
    return re.sub(r">[^<>]+<", text, seite)


def dokument(f: Fakten) -> str:
    bei, nr = {}, 3
    for key, *_, n in KAPITEL:
        bei[key], nr = nr, nr + n
    bei["gesamt"] = nr - 1
    seiten = [deckblatt(f, bei), inhalt_seite(f, bei)]
    for key, *_ in KAPITEL:
        seiten += lebenslauf_seiten(f, bei) if key == "lebenslauf" else [SEITEN[key](f, bei)]
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>{TITEL}</title>'
            f"<style>{_schrift_css()}</style>{UEBERLAUF}</head><body>{''.join(_bindestriche(_kleben(s)) for s in seiten)}</body></html>")


def _windows(pfad: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(pfad)], capture_output=True, text=True, check=True).stdout.strip()


def drucken(seite: str, ziel: Path, bildschirm: Path | None = None) -> None:
    """Druckt das HTML mit Chrome (headless). Das HTML liegt neben dem Ziel, wo die Windows-Seite es
    lesen kann; das Ziel sollte deshalb unter /mnt/c liegen. Mit `bildschirm` zusätzlich ein PNG aller Seiten."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ziel.parent, prefix=".bericht-") as ordner:
        quelle = Path(ordner) / "bericht.html"
        quelle.write_text(seite, encoding="utf-8")
        entwurf = Path(ordner) / "bericht.pdf"
        chrome = [CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={CHROME_PROFILE}"]
        subprocess.run([*chrome, "--no-pdf-header-footer", f"--print-to-pdf={_windows(entwurf)}", _windows(quelle)],
                       check=True, capture_output=True, timeout=180)
        if not entwurf.exists():
            raise SystemExit("Chrome hat kein PDF geschrieben.")
        shutil.move(entwurf, ziel)
        dom = subprocess.run([*chrome, "--dump-dom", "--virtual-time-budget=5000", _windows(quelle)],
                             capture_output=True, timeout=180).stdout
        teile = dom.decode("utf-8", "replace").split('<section class="page')[1:]
        for nummer, teil in enumerate(teile, start=1):
            ueber = re.match(r'[^>]*data-overflow="(\d+)"', teil)
            if ueber:
                print(f"Seite {nummer} läuft {ueber.group(1)} mm in die Fußzeile.")
        if bildschirm is not None:
            bild = Path(ordner) / "seiten.png"
            subprocess.run([*chrome, "--force-device-scale-factor=1", f"--window-size=840,{len(teile) * 1168 + 30}",
                            f"--screenshot={_windows(bild)}", _windows(quelle)], check=True, capture_output=True,
                           timeout=180)
            shutil.move(bild, bildschirm)
    print(f"{ziel} ({len(teile)} Seiten, {ziel.stat().st_size // 1024} KB)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Die Ergebnisse als PDF-Bericht drucken")
    parser.add_argument("ziel", type=Path, help="PDF-Datei, am besten unter /mnt/c")
    parser.add_argument("--bildschirm", type=Path, help="zusätzlich ein PNG aller Seiten")
    parser.add_argument("--abbildungen", nargs="*", choices=list(ABBILDUNGEN), metavar="GRUPPE",
                        help=f"Abbildungen neu zeichnen, ohne Angabe alle ({', '.join(ABBILDUNGEN)})")
    args = parser.parse_args(argv)
    if args.abbildungen is not None or not KOEPFE.exists():
        abbildungen_zeichnen(args.abbildungen)
    drucken(dokument(Fakten()), args.ziel, args.bildschirm)


if __name__ == "__main__":
    main()

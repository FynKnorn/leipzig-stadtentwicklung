"""Erstes Bild aus Schritt 1: Wie stark die Mieten je Ortsteil gestiegen sind.

    python -m stadtentwicklung.ueberblick
"""

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colorbar import ColorbarBase
from matplotlib.colors import LinearSegmentedColormap, Normalize

from stadtentwicklung import config, daten, plots

FARBEN = LinearSegmentedColormap.from_list("miete", ["#fbe6da", plots.ORANGE, "#6e2408"])
KEINE_DATEN = "#ecebe6"


def reihe(tabelle: pd.DataFrame, datei: str, merkmal: str, ebene: str = "Ortsteil") -> pd.DataFrame:
    """Ein Merkmal als Tabelle: eine Zeile je Gebiet, eine Spalte je Jahr."""
    teil = tabelle[(tabelle.datei == datei) & (tabelle.merkmal == merkmal) & (tabelle.ebene == ebene)]
    return teil.pivot_table(index="gebiet", columns="jahr", values="wert", observed=True)


def beschriften(ax, karte, werte: pd.Series) -> None:
    """Namen neben die Stadt setzen (links oder rechts, je nach Lage) und mit einer feinen Linie
    zum Ortsteil verbinden; in der Innenstadt wäre direkt auf der Karte kein Platz."""
    minx, miny, maxx, maxy = karte.total_bounds
    mitte, abstand = (minx + maxx) / 2, 0.05 * (maxy - miny)
    seiten = {True: [], False: []}  # True: links
    for name, wert in werte.items():
        punkt = karte.loc[karte.name == name, "geometry"].iloc[0].representative_point()
        seiten[punkt.x < mitte].append((punkt, name, wert))
    for links, eintraege in seiten.items():
        x_text = minx - 0.04 * (maxx - minx) if links else maxx + 0.04 * (maxx - minx)
        y_text = None
        for punkt, name, wert in sorted(eintraege, key=lambda e: -e[0].y):
            # untereinander, mindestens ein Zeilenabstand, sonst auf Höhe des Ortsteils
            y_text = punkt.y if y_text is None else min(punkt.y, y_text - abstand)
            ax.annotate(f"{name}  +{plots.de(wert)} %", (punkt.x, punkt.y),
                        xytext=(x_text, y_text), ha="right" if links else "left", va="center",
                        fontsize=8.5, fontweight=600, color=plots.INK,
                        arrowprops={"arrowstyle": "-", "color": plots.SECONDARY, "lw": 0.6,
                                    "shrinkA": 3, "shrinkB": 0})
            ax.plot(punkt.x, punkt.y, "o", ms=2.6, color=plots.INK,
                    path_effects=[pe.withStroke(linewidth=1.6, foreground="white")])


def mietanstieg() -> None:
    tabelle = pd.read_parquet(daten.TABELLE)
    # Mieten kommen aus der Bürgerumfrage (alle zwei Jahre, Stichprobe). Damit einzelne Umfragen
    # nicht zu viel Gewicht haben, zählt je Ende das Mittel aus zwei Umfragen.
    miete = reihe(tabelle, "k06_r06", "Grundmiete")
    vorher = miete[[2011, 2013]].mean(axis=1)
    nachher = miete[[2021, 2023]].mean(axis=1)
    anstieg = ((nachher / vorher - 1) * 100).dropna()
    stadt = reihe(tabelle, "k06_r06", "Grundmiete", "Stadt").iloc[0]
    einwohner = reihe(tabelle, "k02_r01", "Einwohner insgesamt", "Stadt").iloc[0]

    karte = daten.ortsteile()
    karte["anstieg"] = karte.name.map(anstieg)
    oben = anstieg.sort_values(ascending=False).head(5)

    plots.use_style()
    fig = plt.figure(figsize=(8, 9.4))
    unten = plots.title_block(
        fig, "Grundmiete je Ortsteil, Umfragen 2011/13 und 2021/23",
        f"Am stärksten gestiegen sind die Mieten in {oben.index[0]}, {oben.index[1]} "
        f"und {oben.index[2]}",
        "Je dunkler, desto stärker ist die Grundmiete (kalt, je m²) gestiegen. Verglichen wird "
        "das Mittel der Bürgerumfragen 2011 und 2013 mit 2021 und 2023, also Mieten laufender "
        "Verträge, nicht Angebote. Grau: zu wenige Antworten im Ortsteil.", width=62)
    plots.tiles(fig, [
        (f"+{plots.de((stadt[2023] / stadt[2011] - 1) * 100)} %",
         f"Grundmiete Leipzig: {plots.de(stadt[2011], 2)} → {plots.de(stadt[2023], 2)} €/m²"),
        (f"+{plots.de(oben.iloc[0])} %", f"stärkster Anstieg: {oben.index[0]}"),
        (f"+{plots.de((einwohner[2025] / einwohner[2011] - 1) * 100)} %",
         f"Einwohner 2011–2025: {plots.de(einwohner[2011] / 1000)}.000 → "
         f"{plots.de(einwohner[2025] / 1000)}.000"),
    ], 0.03, unten - 0.025, 0.94)

    ax = fig.add_axes([0.03, 0.09, 0.94, unten - 0.1 - 0.09])
    norm = Normalize(10, 55)
    karte[karte.anstieg.isna()].plot(ax=ax, color=KEINE_DATEN, edgecolor="white", linewidth=0.7)
    mit = karte[karte.anstieg.notna()]
    mit.plot(ax=ax, color=[FARBEN(norm(v)) for v in mit.anstieg], edgecolor="white", linewidth=0.7)
    beschriften(ax, karte, oben)
    ax.set_axis_off()
    ax.set_aspect("equal", adjustable="datalim")

    leiste = fig.add_axes([0.3, 0.065, 0.4, 0.012])
    ColorbarBase(leiste, cmap=FARBEN, norm=norm, orientation="horizontal")
    leiste.set_xticks([10, 20, 30, 40, 50])
    leiste.set_xticklabels([f"+{v} %" for v in [10, 20, 30, 40, 50]], fontsize=8,
                           color=plots.SECONDARY)
    leiste.tick_params(length=0)
    leiste.set_frame_on(False)
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bürgerumfrage, Bevölkerungsstatistik)",
             fontsize=7.5, color=plots.MUTED)
    pfad = plots.save(fig, "mieten_2011_2023")
    print(pfad.relative_to(config.ROOT))
    print(anstieg.describe().round(1).to_dict(), f"{len(anstieg)} von 63 Ortsteilen")


if __name__ == "__main__":
    mietanstieg()

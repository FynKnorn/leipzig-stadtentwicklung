"""Schritt 3: Karte der Entwicklung. Alle Ortsteile und Jahre in einem gemeinsamen Raum.

Die 13 Merkmale aus Schritt 2 werden zu wenigen Achsen verdichtet (Hauptkomponenten). Jeder
Ortsteil ist in jedem Umfragejahr ein Punkt; von 2011 bis 2023 zieht er so einen Weg über die Karte.

- Jedes Jahr wird auf Leipzig im Schnitt zentriert (Mittel der Ortsteile, gewichtet nach
  Einwohnern): 0 heißt „wie Leipzig im selben Jahr“. Der allgemeine Trend der Stadt fällt raus,
  sichtbar bleibt, wie sich Ortsteile gegeneinander verschieben.
- Geteilt wird durch eine gemeinsame Streuung je Merkmal über alle Jahre. Driften die Ortsteile
  auseinander, sieht man das auf der Karte.
- Zuzüge und Neubau sind schief verteilt (eine große Unterkunft oder ein neues Quartier gibt
  einen Sprung) und werden logarithmisch gerechnet; Werte jenseits von 3 Standardabweichungen
  werden gekappt, damit kein Einzelereignis die Karte allein bestimmt.
- Jedes der fünf Themen zählt gleich viel, egal wie viele Merkmale es hat.
- Die Fehlerspanne der Umfragewerte wird auf die Achsen übertragen (se_1, se_2, …).

    python -m stadtentwicklung.karte
"""

import numpy as np
import pandas as pd

from stadtentwicklung import config, daten, merkmale

ACHSEN = 3  # so viele Hauptkomponenten werden gespeichert
LOGARITHMISCH = ["zuzug", "neubau"]
KAPPEN = 3.0
# Richtung jeder Achse (das Vorzeichen einer Hauptkomponente ist beliebig): Achse 1 zeigt zu mehr
# Zuzug, Achse 2 zu höheren Mieten, Achse 3 zu mehr Neubau
RICHTUNG = ["zuzug", "miete", "neubau"]
KARTE_DATEI = config.DATA_DIR / "processed" / "karte.parquet"
LADUNGEN = config.TABLES_DIR / "karte_ladungen.csv"
WEGE = config.TABLES_DIR / "karte_wege.csv"


def breit(lang: pd.DataFrame, spalte: str = "wert") -> pd.DataFrame:
    """Lange Merkmalstabelle → eine Zeile je Ortsteil und Jahr, eine Spalte je Merkmal."""
    tabelle = lang.pivot_table(index=["gebiet", "jahr"], columns="merkmal", values=spalte)
    return tabelle[[k for k in merkmale.VERWENDET if k in tabelle.columns]]


def einwohner(index: pd.MultiIndex) -> pd.Series:
    tabelle = pd.read_parquet(daten.TABELLE)
    ew = daten.reihe(tabelle, "k02_r01", "Einwohner insgesamt").stack()
    return ew.reindex(index)


def gewichte(spalten) -> pd.Series:
    """Jedes Thema bekommt dieselbe Gesamtvarianz: Gewicht 1/√(Merkmale im Thema)."""
    themen = pd.Series({k: merkmale.NACH_KURZ[k].thema for k in spalten})
    return 1 / np.sqrt(themen.map(themen.value_counts()))


def standardisieren(werte: pd.DataFrame, ew: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    """Je Jahr minus Leipzig im Schnitt, dann geteilt durch die gemeinsame Streuung je Merkmal."""
    werte = werte.copy()
    werte[LOGARITHMISCH] = np.log1p(werte[LOGARITHMISCH])
    def mittel(gruppe):
        g = ew.loc[gruppe.index]
        return (gruppe.mul(g, axis=0)).sum() / g.sum()

    leipzig = werte.groupby(level="jahr").apply(mittel)
    zentriert = werte - leipzig.reindex(werte.index.get_level_values("jahr")).to_numpy()
    streuung = zentriert.std()
    return (zentriert / streuung).clip(-KAPPEN, KAPPEN), streuung


def hauptkomponenten(z: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Hauptkomponenten über alle Ortsteile und Jahre gemeinsam (jeder Ortsteil-Jahr-Punkt zählt
    gleich). Zurück: Ladungen (Merkmale × Achsen) und Anteil erklärter Varianz je Achse."""
    _, s, vt = np.linalg.svd(z.to_numpy() - z.to_numpy().mean(axis=0), full_matrices=False)
    return vt.T, s ** 2 / np.sum(s ** 2)


def karte(lang: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Lange Merkmalstabelle (aus merkmale.aufbereiten, auch mit bis=…) → Koordinaten je
    Ortsteil und Jahr mit Fehlerspanne, Ladungen und erklärte Varianz."""
    werte, se = breit(lang), breit(lang, "se")
    ew = einwohner(werte.index)
    z, streuung = standardisieren(werte, ew)
    w = gewichte(z.columns)
    zw = z * w
    ladung, anteil = hauptkomponenten(zw)
    for i, merkmal in enumerate(RICHTUNG):
        if ladung[list(zw.columns).index(merkmal), i] < 0:
            ladung[:, i] *= -1
    ladung = ladung[:, :ACHSEN]
    punkte = zw.to_numpy() @ ladung
    # Fehlerspanne: Umfragewerte sind unabhängig geschätzt, also addieren sich die Varianzen
    se_achse = np.sqrt(((se / streuung * w).fillna(0).to_numpy() ** 2) @ ladung ** 2)
    ergebnis = pd.DataFrame(index=werte.index)
    for i in range(ACHSEN):
        ergebnis[f"achse_{i + 1}"] = punkte[:, i]
        ergebnis[f"se_{i + 1}"] = se_achse[:, i]
    ergebnis["einwohner"] = ew
    ladungen = pd.DataFrame(ladung, index=zw.columns,
                            columns=[f"achse_{i + 1}" for i in range(ACHSEN)])
    return ergebnis.reset_index(), ladungen, anteil


def wege(punkte: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil: Start und Ende auf den ersten beiden Achsen und wie weit er gezogen ist.
    Start und Ende sind jeweils das Mittel aus zwei Umfragejahren (2011/13 und 2021/23), damit
    ein einzelnes Ausreißerjahr den Weg nicht bestimmt."""
    jahre = sorted(punkte.jahr.unique())
    a = punkte[punkte.jahr.isin(jahre[:2])].groupby("gebiet").mean(numeric_only=True)
    b = punkte[punkte.jahr.isin(jahre[-2:])].groupby("gebiet").mean(numeric_only=True)
    weg = pd.DataFrame({
        "achse_1_start": a.achse_1, "achse_2_start": a.achse_2,
        "achse_1_ende": b.achse_1, "achse_2_ende": b.achse_2,
    })
    weg["schritt_1"] = weg.achse_1_ende - weg.achse_1_start
    weg["schritt_2"] = weg.achse_2_ende - weg.achse_2_start
    weg["strecke"] = np.hypot(weg.schritt_1, weg.schritt_2)
    # Unsicherheit der Strecke aus den Umfragen (Mittel aus zwei Jahren, grob als unabhängig)
    weg["se_strecke"] = np.sqrt((a.se_1 ** 2 + b.se_1 ** 2 + a.se_2 ** 2 + b.se_2 ** 2) / 4)
    return weg.sort_values("strecke", ascending=False)


def beschriften(ax, eintraege: list[tuple[str, float, float]], hindernisse: np.ndarray) -> None:
    """Setzt jeden Namen neben seinen Endpunkt, und zwar dorthin, wo er am wenigsten Linien und
    schon gesetzte Namen überdeckt (rechts, links, schräg darüber oder darunter)."""
    renderer = ax.figure.canvas.get_renderer()
    pixel = ax.transData.transform(hindernisse)
    belegt = []
    for name, x, y in eintraege:
        besten = None
        for dx, dy, ha in [(7, 0, "left"), (-7, 0, "right"), (5, 9, "left"), (-5, 9, "right"),
                           (5, -9, "left"), (-5, -9, "right"), (5, -15, "left"),
                           (-5, -15, "right"), (5, 15, "left"), (-5, 15, "right")]:
            text = ax.annotate(name, (x, y), xytext=(dx, dy), textcoords="offset points",
                               ha=ha, va="center", fontsize=8.5, fontweight=600, zorder=5)
            box = text.get_window_extent(renderer).expanded(1.05, 1.15)
            treffer = box.count_contains(pixel) + 50 * sum(box.overlaps(b) for b in belegt)
            if besten is None or treffer < besten[0]:
                if besten is not None:
                    besten[1].remove()
                besten = (treffer, text, box)
            else:
                text.remove()
        belegt.append(besten[2])


def abbildung(punkte: pd.DataFrame, weg: pd.DataFrame, anteil: np.ndarray, hoch: int = 4,
              runter: int = 5):
    """Die Karte: jeder Ortsteil als Weg von 2011 bis 2023, die stärksten Bewegungen nach oben
    (teurer, akademischer) und nach unten (fallen gegenüber der Stadt zurück) hervorgehoben."""
    import matplotlib.pyplot as plt

    from stadtentwicklung import plots

    oben = weg.sort_values("schritt_2", ascending=False).head(hoch).index
    unten = weg.sort_values("schritt_2").head(runter).index
    erstes, letztes = punkte.jahr.min(), punkte.jahr.max()
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    miete = lang[lang.merkmal == "miete"].pivot_table(index="gebiet", columns="jahr", values="wert")
    beispiel = (miete[letztes] - miete[erstes]).loc[oben].idxmax()

    plots.use_style()
    fig = plt.figure(figsize=(9, 10))
    kopf = plots.title_block(
        fig, f"Karte der Entwicklung, 63 Ortsteile {erstes}–{letztes}",
        "Lindenau und der Leipziger Osten ziehen nach oben, Rand- und Plattenbaulagen fallen zurück",
        f"Jede Linie ist ein Ortsteil auf seinem Weg von {erstes} (Kreis) bis {letztes} (Punkt), "
        "grau nur Start und Ende (je Mittel aus zwei Umfragen). Die Lage ergibt sich aus 13 Merkmalen, verdichtet auf zwei "
        "Achsen. Die Mitte ist Leipzig im Schnitt desselben Jahres: Wer sich bewegt, verändert "
        "sich anders als die Stadt.", width=72)
    plots.tiles(fig, [
        (f"{plots.de(100 * anteil[:2].sum())} %", "der Unterschiede zeigen die zwei Achsen"),
        (f"{hoch} Ortsteile", "ziehen am stärksten nach oben (blau)"),
        (f"{plots.de(miete.loc[beispiel, erstes])} → {plots.de(miete.loc[beispiel, letztes])}",
         f"Grundmiete {beispiel}, Leipzig = 100"),
    ], 0.03, kopf - 0.015, 0.94)

    ax = fig.add_axes([0.06, 0.07, 0.9, kopf - 0.13 - 0.07])
    ax.axhline(0, color=plots.GRID, lw=0.8, zorder=0)
    ax.axvline(0, color=plots.GRID, lw=0.8, zorder=0)
    for gebiet, w in weg.iterrows():
        if gebiet in oben or gebiet in unten:
            continue
        ax.plot([w.achse_1_start, w.achse_1_ende], [w.achse_2_start, w.achse_2_ende],
                color=plots.AXIS, lw=0.9, zorder=1)
        ax.plot(w.achse_1_ende, w.achse_2_ende, "o", ms=3.2, color=plots.AXIS, zorder=1)
    hindernisse, eintraege = [], []
    for gruppe, farbe in [(oben, plots.BLUE), (unten, plots.ORANGE)]:
        for gebiet in gruppe:
            g = punkte[punkte.gebiet == gebiet].sort_values("jahr")
            ax.plot(g.achse_1, g.achse_2, color=farbe, lw=2, zorder=3, solid_capstyle="round")
            ax.plot(g.achse_1.iloc[0], g.achse_2.iloc[0], "o", ms=4.5, color="white", mec=farbe,
                    mew=1.5, zorder=4)
            ax.plot(g.achse_1.iloc[-1], g.achse_2.iloc[-1], "o", ms=7, color=farbe, mec="white",
                    mew=1.3, zorder=4)
            # Linie fein abtasten, damit die Namen ihr ausweichen können
            for (x0, y0), (x1, y1) in zip(g[["achse_1", "achse_2"]].to_numpy()[:-1],
                                          g[["achse_1", "achse_2"]].to_numpy()[1:]):
                hindernisse += [(x0 + t * (x1 - x0), y0 + t * (y1 - y0))
                                for t in np.linspace(0, 1, 12)]
            eintraege.append((gebiet, g.achse_1.iloc[-1], g.achse_2.iloc[-1]))
    ax.plot(0, 0, "+", ms=10, mew=1.5, color=plots.INK, zorder=2)
    ax.annotate("Leipzig im Schnitt", (0, 0), xytext=(6, -10), textcoords="offset points",
                fontsize=8, color=plots.SECONDARY)
    ax.set_xticks([])
    ax.set_yticks([])
    for seite in ax.spines.values():
        seite.set_visible(False)
    ax.set_aspect("equal", adjustable="datalim")
    ax.autoscale_view()
    fig.canvas.draw()  # Achsengrenzen festlegen, bevor Namen ihren Platz suchen
    hindernisse += [(0, 0)] + [tuple(xy) for xy in weg[["achse_1_ende", "achse_2_ende"]].to_numpy()]
    beschriften(ax, eintraege, np.array(hindernisse))
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    stil = {"fontsize": 8.5, "color": plots.SECONDARY, "fontweight": 600}
    ax.text(x1, y0, "viel Kommen und Gehen →", ha="right", va="bottom", **stil)
    ax.text(x0, y0, "← sesshaft, erwerbstätig", ha="left", va="bottom", **stil)
    ax.text(x0, y1, "↑ teurer, akademischer", ha="left", va="top", **stil)
    ax.text(x0, y0 + 0.05 * (y1 - y0), "↓ einfacher, mehr SGB II", ha="left", va="bottom", **stil)
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit); Hauptkomponenten: eigene Berechnung",
             fontsize=7.5, color=plots.MUTED)
    return plots.save(fig, "karte_entwicklung")


def main() -> None:
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    punkte, ladungen, anteil = karte(lang)
    KARTE_DATEI.parent.mkdir(parents=True, exist_ok=True)
    punkte.to_parquet(KARTE_DATEI, index=False)
    ladungen.round(3).to_csv(LADUNGEN)
    weg = wege(punkte)
    weg.round(3).to_csv(WEGE)
    print("erklärte Varianz:", " ".join(f"{a:.0%}" for a in anteil[:6]))
    print(ladungen.round(2).sort_values("achse_1").to_string())
    print(weg.round(2).head(12).to_string())
    print(KARTE_DATEI.relative_to(config.ROOT))
    print(abbildung(punkte, weg, anteil).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

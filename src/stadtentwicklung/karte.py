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


def standardisieren(werte: pd.DataFrame, ew: pd.Series,
                    streuung: pd.Series | None = None) -> tuple[pd.DataFrame, pd.Series]:
    """Je Jahr minus Leipzig im Schnitt, dann geteilt durch die gemeinsame Streuung je Merkmal.
    streuung: fester Maßstab von außen (Rückblick-Test), sonst aus den Daten selbst."""
    werte = werte.copy()
    werte[LOGARITHMISCH] = np.log1p(werte[LOGARITHMISCH])
    def mittel(gruppe):
        g = ew.loc[gruppe.index]
        return (gruppe.mul(g, axis=0)).sum() / g.sum()

    leipzig = werte.groupby(level="jahr").apply(mittel)
    zentriert = werte - leipzig.reindex(werte.index.get_level_values("jahr")).to_numpy()
    if streuung is None:
        streuung = zentriert.std()
    return (zentriert / streuung).clip(-KAPPEN, KAPPEN), streuung


def hauptkomponenten(z: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Hauptkomponenten über alle Ortsteile und Jahre gemeinsam (jeder Ortsteil-Jahr-Punkt zählt
    gleich). Zurück: Ladungen (Merkmale × Achsen) und Anteil erklärter Varianz je Achse."""
    _, s, vt = np.linalg.svd(z.to_numpy() - z.to_numpy().mean(axis=0), full_matrices=False)
    return vt.T, s ** 2 / np.sum(s ** 2)


def raum(lang: pd.DataFrame, streuung: pd.Series | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Die Merkmale standardisiert und nach Thema gewichtet (eine Zeile je Ortsteil und Jahr) und
    ihre Fehlerspanne auf derselben Skala. Abstände in diesem Raum sind die Ähnlichkeit, die Karte
    (Schritt 3), Typen (4) und Zeitmaschine (5) gemeinsam nutzen."""
    werte, se = breit(lang), breit(lang, "se")
    z, streuung = standardisieren(werte, einwohner(werte.index), streuung)
    w = gewichte(z.columns)
    return z * w, (se / streuung * w).fillna(0)


def karte(lang: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Lange Merkmalstabelle (aus merkmale.aufbereiten, auch mit bis=…) → Koordinaten je
    Ortsteil und Jahr mit Fehlerspanne, Ladungen und erklärte Varianz."""
    zw, se_zw = raum(lang)
    ew = einwohner(zw.index)
    ladung, anteil = hauptkomponenten(zw)
    for i, merkmal in enumerate(RICHTUNG):
        if ladung[list(zw.columns).index(merkmal), i] < 0:
            ladung[:, i] *= -1
    ladung = ladung[:, :ACHSEN]
    punkte = zw.to_numpy() @ ladung
    # Fehlerspanne: Umfragewerte sind unabhängig geschätzt, also addieren sich die Varianzen
    se_achse = np.sqrt((se_zw.to_numpy() ** 2) @ ladung ** 2)
    ergebnis = pd.DataFrame(index=zw.index)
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


def vorzeichen(wert: float, stellen: int = 1) -> str:
    from stadtentwicklung import plots
    return ("+" if wert >= 0 else "−") + plots.de(abs(wert), stellen)


def abbildung(weg: pd.DataFrame, je_seite: int = 5, rand_km: float = 5.0):
    """Links: Leipzig-Karte, jeder Ortsteil eingefärbt nach seiner Veränderung auf dem
    Aufwertungs-Index (Achse 2) von 2011/13 bis 2021/23. Rechts: die je fünf stärksten
    Veränderungen nach oben und unten als Vorher-nachher."""
    import matplotlib.pyplot as plt
    from matplotlib.colorbar import ColorbarBase
    from matplotlib.colors import LinearSegmentedColormap, Normalize

    from stadtentwicklung import plots, ueberblick

    oben = weg.sort_values("schritt_2", ascending=False).head(je_seite)
    unten = weg.sort_values("schritt_2").head(je_seite)
    karte = daten.ortsteile()
    karte["veraenderung"] = karte.name.map(weg.schritt_2)
    zentrum = karte.loc[karte.name == "Zentrum", "geometry"].iloc[0].centroid
    rand = karte.geometry.centroid.distance(zentrum) / 1000 > rand_km
    zurueck = int((karte.veraenderung[rand] < 0).sum())
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    miete = lang[lang.merkmal == "miete"].pivot_table(index="gebiet", columns="jahr", values="wert")
    erstes, letztes = miete.columns.min(), miete.columns.max()
    beispiel = (miete[letztes] - miete[erstes]).loc[oben.index].idxmax()

    plots.use_style()
    fig = plt.figure(figsize=(12.5, 9))
    kopf = plots.title_block(
        fig, "Aufwertung je Ortsteil, 2011/13 bis 2021/23",
        "Das innere Leipzig zieht nach oben, der Stadtrand fällt zurück",
        "Der Aufwertungs-Index fasst zusammen, wie teuer und akademisch ein Ortsteil ist: hoch bei "
        "Grundmiete, Hochschulabschluss und Einkommen, niedrig bei der SGB-II-Quote. Er misst immer "
        "im Vergleich zu Leipzig im selben Jahr (0). Links die Veränderung je Ortsteil, rechts die "
        "je fünf stärksten Veränderungen.", width=95)
    plots.tiles(fig, [
        (f"{zurueck} von {int(rand.sum())}",
         f"Ortsteilen mehr als {plots.de(rand_km)} km vom Zentrum fallen zurück"),
        (f"{plots.de(miete.loc[beispiel, erstes])} → {plots.de(miete.loc[beispiel, letztes])}",
         f"Grundmiete {beispiel} (Leipzig = 100)"),
        (f"± {plots.de(1.96 * weg.se_strecke.median(), 1)}",
         "Unsicherheit einer Veränderung (95 %)"),
    ], 0.03, kopf - 0.015, 0.94)
    unten_rand, hoehe = 0.13, kopf - 0.13 - 0.13

    # --- links: Stadtkarte ---
    farben = LinearSegmentedColormap.from_list("veraenderung", [plots.ORANGE, "#efede7", plots.BLUE])
    grenze = 1.0
    norm = Normalize(-grenze, grenze)
    ax = fig.add_axes([0.03, unten_rand + 0.02, 0.56, hoehe - 0.02])
    karte.plot(ax=ax, color=[farben(norm(np.clip(v, -grenze, grenze))) for v in karte.veraenderung],
               edgecolor="white", linewidth=0.6)
    markiert = pd.concat([oben.schritt_2, unten.schritt_2])
    ueberblick.beschriften(ax, karte, markiert, text=lambda name, wert: f"{name}  {vorzeichen(wert)}")
    ax.set_axis_off()
    ax.set_aspect("equal", adjustable="datalim")
    leiste = fig.add_axes([0.19, unten_rand - 0.005, 0.24, 0.011])
    ColorbarBase(leiste, cmap=farben, norm=norm, orientation="horizontal")
    leiste.set_xticks([])
    leiste.set_frame_on(False)
    leiste.text(0, -1.4, "← fällt zurück", transform=leiste.transAxes, ha="left", va="top",
                fontsize=8, color=plots.SECONDARY)
    leiste.text(1, -1.4, "zieht nach oben →", transform=leiste.transAxes, ha="right", va="top",
                fontsize=8, color=plots.SECONDARY)

    # --- rechts: vorher-nachher ---
    bx = fig.add_axes([0.76, unten_rand, 0.21, hoehe])
    zeilen, y = [], 0.0
    for titel, gruppe, farbe in [("ZIEHEN NACH OBEN", oben, plots.BLUE),
                                 ("FALLEN ZURÜCK", unten, plots.ORANGE)]:
        bx.text(-0.04, y, titel, transform=bx.get_yaxis_transform(), ha="right", va="center",
                fontsize=8, fontweight=600, color=farbe)
        y += 1
        for name, w in gruppe.iterrows():
            start, ende = w.achse_2_start, w.achse_2_ende
            bx.plot([start, ende], [y, y], color=farbe, alpha=0.28, lw=6, solid_capstyle="round",
                    zorder=2)
            bx.plot(start, y, "o", ms=8, color=farbe, alpha=0.4, mew=0, zorder=3)
            bx.plot(ende, y, "o", ms=9.5, color=farbe, mec="white", mew=1.4, zorder=4)
            bx.annotate(vorzeichen(ende - start), (max(start, ende), y), xytext=(9, 0),
                        textcoords="offset points", ha="left", va="center", fontsize=8,
                        color=plots.SECONDARY, zorder=5,
                        bbox={"fc": "white", "ec": "none", "pad": 1})
            zeilen.append((y, name))
            y += 1
        y += 0.6
    bx.set_yticks([z for z, _ in zeilen], [n for _, n in zeilen])
    bx.set_ylim(y - 0.6, -0.8)
    alle = pd.concat([oben, unten])
    links = min(alle.achse_2_start.min(), alle.achse_2_ende.min()) - 0.45
    rechts = max(alle.achse_2_start.max(), alle.achse_2_ende.max()) + 0.45
    bx.set_xlim(links, rechts)
    bx.axvline(0, color=plots.AXIS, lw=0.9, ls=(0, (3, 3)), zorder=1)
    bx.text(0, -0.8, "Leipzig", ha="center", va="bottom", fontsize=7.5, color=plots.MUTED)
    bx.set_xticks([])
    for seite in bx.spines.values():
        seite.set_visible(False)
    bx.tick_params(length=0, colors=plots.INK, labelsize=9)
    bx.text(0, -0.035, "← einfacher", transform=bx.transAxes, ha="left", va="top", fontsize=8,
            color=plots.SECONDARY)
    bx.text(1, -0.035, "teurer →", transform=bx.transAxes, ha="right", va="top", fontsize=8,
            color=plots.SECONDARY)
    bx.text(1, -0.075, "heller Punkt 2011/13, kräftiger Punkt 2021/23",
            transform=bx.transAxes, ha="right", va="top", fontsize=7.5, color=plots.MUTED)

    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit), Ortsteil-Grenzen; Index: eigene Berechnung "
             "(Hauptkomponenten)", fontsize=7.5, color=plots.MUTED)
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
    print(abbildung(weg).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

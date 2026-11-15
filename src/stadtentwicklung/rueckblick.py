"""Schritt 6: Rückblick-Test. Hätte die Zeitmaschine vorhergesehen, welche Ortsteile aufwerten?

Jedes Verfahren bekommt nur die Daten bis zu einem Stichjahr (2015 oder 2019), aufbereitet wie in
Schritt 2, aber ohne ein einziges späteres Jahr (merkmale.aufbereiten(bis=…)). Daraus sagt es für
jeden Ortsteil vorher, wie sich alle 13 Merkmale in den vier Jahren danach verändern. Verglichen
wird mit dem, was wirklich passiert ist (nach heutigem Wissen, alle Daten). Die Verfahren:

- Keine Veränderung: Jeder Ortsteil bleibt, wo er im Vergleich zu Leipzig steht.
- Trend: Die Veränderung der letzten vier Jahre geht genauso weiter.
- Nachbarn: Der Ortsteil macht, was seine Nachbar-Ortsteile in den letzten vier Jahren gemacht
  haben (Aufwertung breitet sich aus).
- Zeitmaschine: die drei ähnlichsten früheren Zustände anderer Ortsteile, deren vier Jahre danach
  vor dem Stichjahr liegen (für 2015 also nur Stand 2011, für 2019 Stand 2011, 2013 oder 2015).
  Vorhergesagt wird ihre Veränderung in diesen vier Jahren, gewichtet nach Nähe. Drei Zwillinge
  wie in Schritt 5, vor dem Test festgelegt.

Gemessen wird vor allem auf dem Aufwertungs-Index (Achse 2 der Karte): Wie gut trifft die
Rangfolge, und wie viele der zehn Ortsteile, die das Verfahren vorne sieht, waren wirklich unter
den zehn stärksten? Dazu der Fehler im ganzen Merkmalsraum. Der Maßstab (Streuung je Merkmal,
Richtung des Index) kommt aus der endgültigen Karte. Er legt nur fest, worin gemessen wird, nicht,
welcher Ortsteil sich bewegt.

    python -m stadtentwicklung.rueckblick
"""

import numpy as np
import pandas as pd

from stadtentwicklung import config, daten, karte, merkmale, zeitmaschine

HORIZONT = 4  # Jahre
STICHJAHRE = [2015, 2019]
ZWILLINGE = zeitmaschine.ZWILLINGE
TOP = 10
ZIEHUNGEN = 2000  # Bootstrap über die Ortsteile
VERFAHREN = ["Keine Veränderung", "Trend", "Nachbarn", "Zeitmaschine"]
ERGEBNIS = config.TABLES_DIR / "rueckblick.csv"
ORTSTEILE = config.TABLES_DIR / "rueckblick_ortsteile.csv"


def nachbarschaft() -> dict[str, list[str]]:
    """Je Ortsteil die Ortsteile, die an ihn grenzen (10 m Spielraum für ungenaue Grenzlinien)."""
    g = daten.ortsteile().set_index("name").geometry
    puffer = g.buffer(10)
    return {n: [m for m in g.index if m != n and puffer[n].intersects(g[m])] for n in g.index}


def massstab(lang_voll: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Streuung je Merkmal und Richtung des Aufwertungs-Index aus der endgültigen Karte."""
    werte = karte.breit(lang_voll)
    _, streuung = karte.standardisieren(werte, karte.einwohner(werte.index))
    _, ladungen, _ = karte.karte(lang_voll)
    return streuung, ladungen["achse_2"]


def frueher_zwillinge(jetzt: pd.DataFrame, z: pd.DataFrame, stichjahr: int,
                      anzahl: int = ZWILLINGE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Die ähnlichsten früheren Zustände (anderer Ortsteil, Startjahr), deren vier Jahre danach
    spätestens im Stichjahr enden. Zurück: Zwillinge mit Abstand und vorhergesagte Veränderung."""
    jahre = sorted(z.index.get_level_values("jahr").unique())
    starts = [s for s in jahre if s + HORIZONT <= stichjahr and s + HORIZONT in jahre]
    kandidaten = pd.concat({s: z.xs(s, level="jahr") for s in starts}, names=["start", "gebiet"])
    danach = pd.concat({s: z.xs(s + HORIZONT, level="jahr") - z.xs(s, level="jahr")
                        for s in starts}, names=["start", "gebiet"])
    a, b = jetzt.to_numpy(), kandidaten.loc[:, jetzt.columns].to_numpy()
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2))
    selbst = jetzt.index.to_numpy()[:, None] == kandidaten.index.get_level_values("gebiet").to_numpy()
    d[selbst] = np.inf  # ein Ortsteil ist nie sein eigener Zwilling
    anzahl = min(anzahl, int(np.isfinite(d).sum(axis=1).min()))
    naechste = np.argsort(d, axis=1)[:, :anzahl]
    abstand = np.take_along_axis(d, naechste, axis=1)
    gewicht = 1 / np.maximum(abstand, 1e-9)
    gewicht /= gewicht.sum(axis=1, keepdims=True)
    schritt = (danach.loc[:, jetzt.columns].to_numpy()[naechste] * gewicht[:, :, None]).sum(axis=1)
    zw = pd.DataFrame(index=jetzt.index)
    for k in range(anzahl):
        start, gebiet = zip(*kandidaten.index[naechste[:, k]])
        zw[f"zwilling_{k + 1}"] = [f"{g} {s}" for g, s in zip(gebiet, start)]
        zw[f"abstand_{k + 1}"] = abstand[:, k]
    return zw, pd.DataFrame(schritt, index=jetzt.index, columns=jetzt.columns)


def vorhersagen(z: pd.DataFrame, stichjahr: int, nachbarn: dict[str, list[str]]
                ) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Vorhergesagte Veränderung aller Merkmale je Ortsteil in den vier Jahren nach dem Stichjahr,
    je Verfahren. z darf nur Jahre bis zum Stichjahr enthalten."""
    assert z.index.get_level_values("jahr").max() <= stichjahr, "Daten aus der Zukunft"
    jetzt = z.xs(stichjahr, level="jahr")
    trend = jetzt - z.xs(stichjahr - HORIZONT, level="jahr")
    nachbar = pd.DataFrame({n: trend.loc[nachbarn[n]].mean() for n in jetzt.index}).T
    zw, zeitreise = frueher_zwillinge(jetzt, z, stichjahr)
    return {"Keine Veränderung": jetzt * 0, "Trend": trend, "Nachbarn": nachbar.loc[jetzt.index],
            "Zeitmaschine": zeitreise}, zw


def rang(x: np.ndarray) -> np.ndarray:
    return np.argsort(np.argsort(x, axis=-1), axis=-1).astype(float)


def kennzahlen(vorhersage: np.ndarray, wahr: np.ndarray, raum_fehler: np.ndarray) -> dict:
    """vorhersage, wahr: Veränderung auf dem Aufwertungs-Index je Ortsteil; raum_fehler: Abstand
    zwischen vorhergesagtem und echtem Zustand im ganzen Merkmalsraum. Alles auch gestapelt
    (Ziehungen × Ortsteile)."""
    fehler = np.abs(vorhersage - wahr).mean(axis=-1)
    flach = np.ptp(vorhersage, axis=-1) == 0
    rv, rw = rang(vorhersage), rang(wahr)
    rv, rw = rv - rv.mean(axis=-1, keepdims=True), rw - rw.mean(axis=-1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        rangfolge = (rv * rw).sum(axis=-1) / np.sqrt((rv ** 2).sum(axis=-1) * (rw ** 2).sum(axis=-1))
    rangfolge = np.where(flach, np.nan, rangfolge)
    return {"fehler": fehler, "rangfolge": rangfolge, "raum_fehler": raum_fehler.mean(axis=-1)}


def treffer(vorhersage: pd.Series, wahr: pd.Series, top: int = TOP) -> float:
    """Wie viele der top Ortsteile mit der stärksten vorhergesagten Aufwertung wirklich unter den
    top stärksten waren. Ohne Rangfolge (keine Veränderung): Erwartung bei zufälliger Wahl."""
    if np.ptp(vorhersage.to_numpy()) == 0:
        return top * top / len(wahr)
    return len(set(vorhersage.nlargest(top).index) & set(wahr.nlargest(top).index))


def test(stichjahr: int, z_voll: pd.DataFrame, se_voll: pd.DataFrame, streuung: pd.Series,
         achse: pd.Series, nachbarn: dict[str, list[str]], seed: int = 0
         ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ein Rückblick-Test: Kennzahlen je Verfahren (mit 90-%-Spanne aus dem Bootstrap über die
    Ortsteile) und eine Zeile je Ortsteil mit Vorhersagen und Wirklichkeit."""
    lang_bis, _ = merkmale.aufbereiten(bis=stichjahr)
    z_bis, _ = karte.raum(lang_bis, streuung)
    schritte, zw = vorhersagen(z_bis, stichjahr, nachbarn)
    ziel = stichjahr + HORIZONT
    wahr = z_voll.xs(ziel, level="jahr") - z_voll.xs(stichjahr, level="jahr")
    wahr = wahr.loc[zw.index]
    wahr_index = wahr @ achse
    # Messrauschen der Wirklichkeit selbst (Umfragen, grob als unabhängig über die Jahre)
    se_wahr = np.sqrt(((se_voll.xs(ziel, level="jahr") ** 2 + se_voll.xs(stichjahr, level="jahr")
                        ** 2) @ achse ** 2).loc[zw.index])
    verlaesslich = 1 - (se_wahr ** 2).mean() / wahr_index.var()

    zufall = np.random.default_rng(seed)
    ziehung = zufall.integers(0, len(wahr), (ZIEHUNGEN, len(wahr)))
    zeilen, je_ot = [], zw.copy()
    je_ot["wirklich"] = wahr_index
    for name in VERFAHREN:
        p = schritte[name].loc[wahr.index]
        p_index = p @ achse
        raum_fehler = np.sqrt(((p - wahr) ** 2).sum(axis=1)).to_numpy()
        punkt = kennzahlen(p_index.to_numpy(), wahr_index.to_numpy(), raum_fehler)
        boot = kennzahlen(p_index.to_numpy()[ziehung], wahr_index.to_numpy()[ziehung],
                          raum_fehler[ziehung])
        zeile = {"stichjahr": stichjahr, "ziel": ziel, "verfahren": name,
                 "treffer_top": treffer(p_index, wahr_index)}
        for k, wert in punkt.items():
            zeile[k] = float(wert)
            zeile[f"{k}_unten"], zeile[f"{k}_oben"] = np.nanquantile(boot[k], [0.05, 0.95]) \
                if np.isfinite(wert) else (np.nan, np.nan)
        zeile["verlaesslichkeit_wirklichkeit"] = verlaesslich
        zeilen.append(zeile)
        je_ot[name] = p_index
        if name == "Zeitmaschine":
            boot_zm = boot
    # Wie oft schlägt die Zeitmaschine die beste Grundlinie in der Rangfolge (Bootstrap)?
    tabelle = pd.DataFrame(zeilen)
    grund = tabelle[~tabelle.verfahren.isin(["Zeitmaschine", "Keine Veränderung"])]
    beste = grund.sort_values("rangfolge", ascending=False).verfahren.iloc[0]
    p_beste = (schritte[beste].loc[wahr.index] @ achse).to_numpy()
    boot_beste = kennzahlen(p_beste[ziehung], wahr_index.to_numpy()[ziehung],
                            np.zeros(ziehung.shape))
    tabelle["zm_besser_als_beste_grundlinie"] = np.nan
    tabelle.loc[tabelle.verfahren == "Zeitmaschine", "zm_besser_als_beste_grundlinie"] = \
        np.mean(boot_zm["rangfolge"] > boot_beste["rangfolge"])
    tabelle["beste_grundlinie"] = beste
    je_ot.insert(0, "stichjahr", stichjahr)
    return tabelle, je_ot


def abbildung(tabelle: pd.DataFrame, je_ot: pd.DataFrame):
    """Je Stichjahr eine Reihe: links die zehn Ortsteile, die die Zeitmaschine vorne sah, daneben
    die zehn, die wirklich am stärksten aufgewertet haben (kräftig: Treffer), rechts eine
    Anzeigetafel, wie gut jedes Verfahren die Reihenfolge aller 63 Ortsteile traf."""
    import textwrap

    import matplotlib.pyplot as plt

    from stadtentwicklung import plots

    karte_ot = daten.ortsteile()
    hell, kraeftig, grau = "#9ec5f4", plots.BLUE, plots.MUTED
    zm = tabelle[tabelle.verfahren == "Zeitmaschine"].set_index("stichjahr")
    obergrenze = np.sqrt(tabelle.groupby("stichjahr").verlaesslichkeit_wirklichkeit.first())
    letztes = max(STICHJAHRE)

    plots.use_style()
    hoehe_zoll = 12.6
    fig = plt.figure(figsize=(12, hoehe_zoll))
    kopf = plots.title_block(
        fig, "Rückblick-Test: Vorhersage nur mit Daten bis 2015 und bis 2019",
        "Die Zeitmaschine besteht den Rückblick-Test nur zur Hälfte",
        "Jedes Verfahren kannte nur die Daten bis zum Stichjahr und sollte sagen, welche Ortsteile "
        "in den vier Jahren danach am stärksten aufwerten. Links die zehn Ortsteile, die die "
        "Zeitmaschine vorne sah, daneben die zehn, die es wirklich waren; kräftig: Treffer, in "
        "beiden Karten. Rechts, wie gut jedes Verfahren die Reihenfolge aller 63 Ortsteile traf "
        "(0 = wie gewürfelt, 1 = perfekt).", width=95)
    kachel = 0.07 * 12.4 / hoehe_zoll
    treffer_zm = sorted({int(t) for t in zm.treffer_top})
    plots.tiles(fig, [
        (plots.de(zm.loc[letztes, "rangfolge"], 2),
         f"Reihenfolge {letztes} → {letztes + HORIZONT}, besser als jede einfache Regel"),
        (" und ".join(map(str, treffer_zm)) + " von 10",
         f"Treffer unter den Top 10 je Test (gewürfelt: {plots.de(TOP * TOP / 63, 1)})"),
        (f"{plots.de(100 * (1 - tabelle.verlaesslichkeit_wirklichkeit.mean()))} %",
         "der echten Veränderung ist Messrauschen der Umfragen"),
    ], 0.03, kopf - 0.015, 0.94, height=kachel)

    zoll = 1 / hoehe_zoll
    karte_h, ueber, unter, luecke = 2.75, 0.75, 0.95, 0.15
    oben = kopf - 0.015 - kachel - 0.25 * zoll
    for reihe, stichjahr in enumerate(STICHJAHRE):
        o = je_ot[je_ot.stichjahr == stichjahr]
        tipp = list(o.Zeitmaschine.nlargest(TOP).index)
        echt = list(o.wirklich.nlargest(TOP).index)
        getroffen = [n for n in tipp if n in echt]
        y_karte = oben - reihe * (ueber + karte_h + unter + luecke) * zoll - (ueber + karte_h) * zoll
        fig.text(0.03, y_karte + (karte_h + ueber - 0.05) * zoll,
                 f"{stichjahr} → {stichjahr + HORIZONT}", fontsize=13, fontweight=700, va="top")
        fig.text(0.155, y_karte + (karte_h + ueber - 0.1) * zoll,
                 f"Daten bis {stichjahr}, vorhergesagt: die vier Jahre danach", fontsize=9,
                 color=plots.SECONDARY, va="top")

        for spalte, (titel, liste, rest_text, rest) in enumerate([
            ("Tipp der Zeitmaschine", tipp, "daneben",
             [n for n in tipp if n not in echt]),
            ("Wirklich am stärksten aufgewertet", echt, "übersehen",
             [n for n in echt if n not in tipp]),
        ]):
            ax = fig.add_axes([0.03 + spalte * 0.29, y_karte, 0.26, karte_h * zoll])
            karte_ot.plot(ax=ax, color="#ecebe6", edgecolor="white", linewidth=0.4)
            karte_ot[karte_ot.name.isin(liste)].plot(ax=ax, color=hell, edgecolor="white",
                                                     linewidth=0.4)
            if getroffen:
                karte_ot[karte_ot.name.isin(getroffen)].plot(ax=ax, color=kraeftig,
                                                             edgecolor="white", linewidth=0.4)
            ax.set_axis_off()
            ax.margins(0.01)
            ax.set_aspect("equal", adjustable="datalim")

            def zeile(text, punkte, **stil):
                ax.annotate(text, (0, 0 if punkte < 0 else 1), xycoords="axes fraction",
                            xytext=(0, punkte), textcoords="offset points",
                            va="top" if punkte < 0 else "bottom", linespacing=1.35, **stil)

            zeile(titel, 6, fontsize=10, fontweight=600, color=plots.INK)
            if spalte == 0:
                treffer_text = textwrap.fill("Treffer: " + (", ".join(getroffen) or "keiner"), 46,
                                             break_on_hyphens=False)
                zeile(treffer_text, -4, fontsize=8.5, fontweight=600, color=kraeftig)
            versatz = -4 - 16 * (treffer_text.count("\n") + 1) if spalte == 0 else -4
            zeile(textwrap.fill(f"{rest_text}: " + ", ".join(rest), 50, break_on_hyphens=False),
                  versatz, fontsize=8, color=plots.SECONDARY)

        # --- Anzeigetafel ---
        t = tabelle[tabelle.stichjahr == stichjahr].set_index("verfahren")
        bx = fig.add_axes([0.73, y_karte + 0.15 * karte_h * zoll, 0.17, 0.7 * karte_h * zoll])
        reihenfolge = ["Zeitmaschine", "Nachbarn", "Trend", "Keine Veränderung"]
        links, rechts = -0.35, 0.85
        for y, name in enumerate(reihenfolge):
            r = t.loc[name]
            farbe = kraeftig if name == "Zeitmaschine" else grau
            if np.isfinite(r.rangfolge):
                bx.plot([r.rangfolge_unten, r.rangfolge_oben], [y, y], color=farbe, alpha=0.3,
                        lw=6, solid_capstyle="round", zorder=2)
                bx.plot(r.rangfolge, y, "o", ms=9, color=farbe, mec="white", mew=1.4, zorder=4)
                wert = round(r.rangfolge, 2) or 0.0  # kein „−0,00“
                bx.annotate(plots.de(wert, 2).replace("-", "−"), (r.rangfolge, y),
                            xytext=(0, 8), textcoords="offset points", ha="center", va="bottom",
                            fontsize=8, color=plots.INK if name == "Zeitmaschine" else
                            plots.SECONDARY, fontweight=700 if name == "Zeitmaschine" else 400)
                bx.text(1.07, y, f"{int(r.treffer_top)} von 10", transform=bx.get_yaxis_transform(),
                        ha="left", va="center", fontsize=9, color=plots.INK,
                        fontweight=700 if name == "Zeitmaschine" else 400)
            else:
                bx.text(0.02, y, "sagt keine Reihenfolge", ha="left", va="center", fontsize=8,
                        color=grau, style="italic", zorder=5,
                        bbox={"fc": "white", "ec": "none", "pad": 1})
        bx.set_yticks(range(len(reihenfolge)), reihenfolge)
        for lab in bx.get_yticklabels():
            if lab.get_text() == "Zeitmaschine":
                lab.set_fontweight(700)
                lab.set_color(kraeftig)
        bx.set_ylim(len(reihenfolge) - 0.4, -0.7)
        bx.set_xlim(links, rechts)
        bx.axvline(0, color=plots.AXIS, lw=0.9, zorder=1)
        bx.axvline(obergrenze[stichjahr], color=plots.AXIS, lw=0.9, ls=(0, (3, 3)), zorder=1)
        unten = bx.get_xaxis_transform()  # Beschriftung der Linien unter der Tafel
        bx.text(0, -0.03, "gewürfelt", transform=unten, ha="center", va="top", fontsize=7.5,
                color=grau)
        bx.text(obergrenze[stichjahr], -0.03, "Obergrenze*", transform=unten, ha="center",
                va="top", fontsize=7.5, color=grau)
        bx.set_xticks([])
        for seite in bx.spines.values():
            seite.set_visible(False)
        bx.tick_params(length=0, colors=plots.INK, labelsize=9)
        bx.text(0.5, 1.0, "Reihenfolge aller 63 getroffen", transform=bx.transAxes, ha="center",
                va="bottom", fontsize=8.5, fontweight=600, color=plots.INK,
                bbox={"fc": "none", "ec": "none", "pad": 14})
        bx.text(1.07, 1.0, "Top-10-\nTreffer", transform=bx.transAxes, ha="left", va="bottom",
                fontsize=8.5, fontweight=600, color=plots.INK, linespacing=1.2,
                bbox={"fc": "none", "ec": "none", "pad": 14})
    fig.text(0.03, 0.035, "* Mehr geht nicht: Etwa die Hälfte der echten Veränderung in vier Jahren "
             "ist Messrauschen der Bürgerumfrage. Balken: 90-%-Spanne (Ziehen mit Zurücklegen "
             "über die Ortsteile). Gemessen auf dem Aufwertungs-Index.", fontsize=7.5,
             color=plots.SECONDARY)
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit), Ortsteil-Grenzen; Rückblick-Test: eigene Berechnung",
             fontsize=7.5, color=plots.MUTED)
    return plots.save(fig, "rueckblick")


def main() -> None:
    lang_voll = pd.read_parquet(merkmale.MERKMALE_DATEI)
    streuung, achse = massstab(lang_voll)
    z_voll, se_voll = karte.raum(lang_voll, streuung)
    nachbarn = nachbarschaft()
    teile = [test(j, z_voll, se_voll, streuung, achse, nachbarn) for j in STICHJAHRE]
    tabelle = pd.concat([t for t, _ in teile], ignore_index=True)
    je_ot = pd.concat([o for _, o in teile])
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    tabelle.round(3).to_csv(ERGEBNIS, index=False)
    je_ot.round(3).to_csv(ORTSTEILE)

    spalten = ["stichjahr", "verfahren", "treffer_top", "rangfolge", "rangfolge_unten",
               "rangfolge_oben", "fehler", "raum_fehler", "verlaesslichkeit_wirklichkeit",
               "zm_besser_als_beste_grundlinie"]
    with pd.option_context("display.width", 220):
        print(tabelle[spalten].round(2).to_string(index=False))
        for j in STICHJAHRE:
            o = je_ot[je_ot.stichjahr == j].sort_values("Zeitmaschine", ascending=False)
            print(f"\nStichjahr {j}: vorne laut Zeitmaschine")
            print(o[["zwilling_1", "zwilling_2", "Zeitmaschine", "Trend", "wirklich"]]
                  .round(2).head(TOP).to_string())
            print("wirklich vorne:", ", ".join(o.wirklich.nlargest(TOP).index))
    print(abbildung(tabelle, je_ot).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

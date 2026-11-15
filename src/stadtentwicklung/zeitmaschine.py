"""Schritt 5: Zeitmaschine. Welcher Ortsteil stand früher so da wie ein anderer heute?

Für jeden Ortsteil wird sein Zustand heute (Mittel 2021/23) mit dem Zustand aller anderen
Ortsteile vor zehn Jahren (Mittel 2011/13) verglichen, und zwar in demselben Raum wie Karte und
Typen (13 Merkmale, je Jahr relativ zu Leipzig, Themen gleich gewichtet). Der ähnlichste
frühere Zustand ist sein „Zwilling“: „Stötteritz heute ist wie Lindenau 2011/13“. Was danach im
Zwilling passiert ist, ist ein Hinweis (keine Vorhersage), wohin der Ortsteil laufen könnte. Ob
solche Hinweise etwas taugen, prüft der Rückblick-Test in Schritt 6.

- Ähnlichkeit: Wie viel näher ist der Zwilling als ein typisches Paar von Ortsteilen? Angegeben
  als Anteil aller Paare, die weiter auseinanderliegen.
- Sicherheit: Die Lage wird 300-mal im Rahmen der Unsicherheit der Umfragewerte verwackelt; Anteil
  der Läufe, in denen derselbe Zwilling gefunden wird.
- Hinweis: Veränderung der drei nächsten Zwillinge in den zehn Jahren danach, gewichtet nach Nähe.

    python -m stadtentwicklung.zeitmaschine
"""

import numpy as np
import pandas as pd

from stadtentwicklung import config, karte, merkmale

ZWILLINGE = 3
KARTEN = 6  # so viele Paare zeigt die Abbildung
AEHNLICH_MIN, SICHER_MIN = 0.8, 0.7  # nur Paare, die ähnlich und sicher genug sind
ERGEBNIS = config.TABLES_DIR / "zeitmaschine.csv"
DANACH = ["miete", "sgb2", "hochschule", "alter"]  # was im Zwilling danach passiert ist


def fenster(werte: pd.DataFrame, jahre) -> pd.DataFrame:
    """Mittel je Ortsteil über die angegebenen Jahre (Index: gebiet, jahr)."""
    return werte[werte.index.get_level_values("jahr").isin(jahre)].groupby(level="gebiet").mean()


def abstaende(heute: pd.DataFrame, frueher: pd.DataFrame) -> pd.DataFrame:
    """Abstand jedes Ortsteils heute (Zeilen) zu jedem Ortsteil früher (Spalten); ein Ortsteil
    ist nie sein eigener Zwilling."""
    a, b = heute.to_numpy(), frueher.loc[:, heute.columns].to_numpy()
    d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2))
    d = pd.DataFrame(d, index=heute.index, columns=frueher.index)
    for gebiet in d.index.intersection(d.columns):
        d.loc[gebiet, gebiet] = np.inf
    return d


def zwillinge(d: pd.DataFrame, anzahl: int = ZWILLINGE) -> pd.DataFrame:
    """Je Ortsteil die nächsten früheren Zustände anderer Ortsteile mit Abstand."""
    zeilen = []
    for gebiet, reihe in d.iterrows():
        naechste = reihe.nsmallest(anzahl)
        zeile = {"gebiet": gebiet}
        for k, (zwilling, abstand) in enumerate(naechste.items(), start=1):
            zeile[f"zwilling_{k}"], zeile[f"abstand_{k}"] = zwilling, abstand
        zeilen.append(zeile)
    return pd.DataFrame(zeilen).set_index("gebiet")


def sicherheit(zw: pd.DataFrame, se: pd.DataFrame, jahre_heute, jahre_frueher, erster: pd.Series,
               laeufe: int = 300, seed: int = 0) -> pd.Series:
    """Anteil verwackelter Läufe, in denen derselbe nächste Zwilling herauskommt."""
    zufall = np.random.default_rng(seed)
    gleich = pd.Series(0.0, index=erster.index)
    for _ in range(laeufe):
        wackel = zw + zufall.normal(0, 1, zw.shape) * se.to_numpy()
        d = abstaende(fenster(wackel, jahre_heute), fenster(wackel, jahre_frueher))
        gleich += d.idxmin(axis=1).reindex(erster.index) == erster
    return gleich / laeufe


KURZ = {"miete": "Grundmiete", "sgb2": "SGB-II-Quote", "hochschule": "Hochschulabschluss",
        "alter": "Durchschnittsalter"}


def deutung(gebiet: str, zwilling: str, danach: float) -> str:
    """Ein Satz je Paar: Was im Zwilling danach passiert ist und was das für den Ortsteil heißt.
    `danach` ist die Veränderung des Zwillings auf dem Aufwertungs-Index (2011/13 → 2021/23)."""
    if danach >= 0.6:
        return f"Danach wertete {zwilling} stark auf. Hinweis: {gebiet} könnte folgen."
    if danach >= 0.15:
        return f"Danach wertete {zwilling} nur etwas auf. Hinweis: eher langsamer Wandel."
    return f"Danach blieb {zwilling}, wo es war. Hinweis: {gebiet} ist wohl schon angekommen."


def abbildung(ergebnis: pd.DataFrame):
    """Sechs Paar-Kärtchen: Ortsteil heute und sein Zwilling 2011/13 auf einer kleinen Karte,
    darunter in Zeitreihenfolge die Werte heute, beim Zwilling damals und zehn Jahre später, und
    ein Satz, was das heißt."""
    import textwrap

    import matplotlib.pyplot as plt

    from stadtentwicklung import daten, plots
    from stadtentwicklung.typen import KENNZAHL

    klar = ergebnis[(ergebnis.aehnlichkeit_1 >= AEHNLICH_MIN) & (ergebnis.sicherheit >= SICHER_MIN)]
    paare = klar.sort_values("hinweis_aufwertung", ascending=False).head(KARTEN)
    karte_ot = daten.ortsteile().set_index("name")
    hell, kraeftig = "#9ec5f4", plots.BLUE
    test = config.TABLES_DIR / "rueckblick.csv"  # entsteht erst in Schritt 6
    test = pd.read_csv(test) if test.exists() else None
    leipzig = pd.read_csv(config.TABLES_DIR / "typen_steckbriefe.csv").set_index("typ").loc["Leipzig"]

    plots.use_style()
    s = plots.report_scale("zeitmaschine")  # Abstände wachsen mit der Schrift
    karte_h, ueber, unter, luecke = 2.45, 0.95 * s, 1.85 * s, 0.15
    hoehe_zoll = 14.6 + 2 * (ueber + unter - 2.8)
    fig = plt.figure(figsize=(12, hoehe_zoll))
    kopf = plots.title_block(
        fig, "Zeitmaschine: Ortsteile heute im Vergleich mit anderen vor zehn Jahren",
        "Die Aufwertung wandert durch den Leipziger Osten",
        "Die Idee: Viertel gehen oft ähnliche Wege, nur zu verschiedenen Zeiten. Für jeden Ortsteil "
        "ist der Ortsteil gesucht, der vor zehn Jahren (2011/13) am ähnlichsten dastand, über alle "
        "13 Merkmale: sein Zwilling. Was dort in den zehn Jahren danach geschah, ist ein Hinweis, was "
        "dem Ortsteil bevorstehen könnte. Je Paar von links nach rechts: der Ortsteil heute, sein "
        "Zwilling damals, derselbe Zwilling zehn Jahre später. Kräftig: Ortsteil heute, hell: sein "
        "Zwilling.", width=95)
    kachel = 0.07 * 12.4 / hoehe_zoll
    if test is not None:
        z = test[(test.stichjahr == test.stichjahr.max()) & (test.verfahren == "Zeitmaschine")].iloc[0]
        zufall = test[(test.stichjahr == z.stichjahr) & (test.verfahren == "Keine Veränderung")].iloc[0]
        mitte = (f"{plots.de(z.treffer_top)} von 10",
                 f"Treffer im Rückblick-Test {z.stichjahr} → {z.ziel} (gewürfelt: "
                 f"{plots.de(zufall.treffer_top, 1)})")
    else:
        mitte = (f"{len(paare)} Paare", "mit dem stärksten Hinweis auf Aufwertung")
    plots.tiles(fig, [
        (f"{len(klar)} von {len(ergebnis)}", "Ortsteilen haben einen klaren Zwilling"),
        mitte,
        (f"{plots.de(100 * ergebnis.sicherheit.mean())} %",
         "der Zwillinge bleiben in der Gegenprobe dieselben"),
    ], 0.03, kopf - 0.015, 0.94, height=kachel)

    zoll = 1 / hoehe_zoll
    oben = kopf - 0.015 - kachel - 0.2 * zoll
    spalten = {"heute": 0.6, "damals": 0.8, "danach": 1.0}  # rechte Kante je Wertespalte
    for i, (gebiet, r) in enumerate(paare.iterrows()):
        x0 = 0.035 + (i % 3) * 0.325
        y_karte = oben - (i // 3) * (ueber + karte_h + unter + luecke) * zoll - (ueber + karte_h) * zoll
        ax = fig.add_axes([x0, y_karte, 0.29, karte_h * zoll])
        karte_ot.plot(ax=ax, color="#ecebe6", edgecolor="white", linewidth=0.4)
        karte_ot.loc[[r.zwilling_1]].plot(ax=ax, color=hell, edgecolor="white", linewidth=0.4)
        karte_ot.loc[[gebiet]].plot(ax=ax, color=kraeftig, edgecolor="white", linewidth=0.4)
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="datalim")

        def zeile(text, punkte, x=0.0, **stil):
            ax.annotate(text, (x, 0 if punkte < 0 else 1), xycoords="axes fraction",
                        xytext=(0, punkte * s), textcoords="offset points",
                        va="top" if punkte < 0 else "bottom", **stil)

        zeile(f"steht heute so da wie {r.zwilling_1}\nvor zehn Jahren", 8, fontsize=9,
              color=plots.INK, linespacing=1.3)
        zeile(gebiet, 44, fontsize=11.5, fontweight=700, color=plots.INK)

        kopf_stil = dict(ha="right", fontsize=7, color=plots.MUTED, linespacing=1.25)
        zeile("Ortsteil\nheute", -6, x=spalten["heute"], fontweight=600,
              **{**kopf_stil, "color": kraeftig})
        zeile("Zwilling\ndamals", -6, x=spalten["damals"], **kopf_stil)
        zeile("10 Jahre\nspäter", -6, x=spalten["danach"], **kopf_stil)
        for k, m in enumerate(DANACH):
            _, einheit, stellen = KENNZAHL[m]
            y = -30 - 16 * k
            zeile(KURZ[m], y, fontsize=8.5, color=plots.INK)
            zeile(f"{plots.de(r[f'{m}_heute'], stellen)}{einheit}", y, x=spalten["heute"],
                  ha="right", fontsize=9, color=kraeftig, fontweight=700)
            zeile(f"{plots.de(r[f'{m}_zwilling_damals'], stellen)}{einheit}", y,
                  x=spalten["damals"], ha="right", fontsize=9, color=plots.INK)
            zeile("→", y, x=0.83, ha="center", fontsize=9, color=plots.MUTED)
            zeile(f"{plots.de(r[f'{m}_zwilling_danach'], stellen)}{einheit}", y,
                  x=spalten["danach"], ha="right", fontsize=9, color=plots.INK, fontweight=700)
        satz = deutung(gebiet, r.zwilling_1, ergebnis.aufwertung_bisher.get(r.zwilling_1, 0.0))
        satz = "\n".join(textwrap.fill(t, 48, break_on_hyphens=False)
                         for t in satz.replace(". ", ".|", 1).split("|"))
        zeile(satz, -30 - 16 * len(DANACH) - 4,
              fontsize=8.5, color=plots.INK, linespacing=1.35)

    def wert(m):
        einheit = {"sgb2": " %", "hochschule": " %", "alter": " Jahre"}[m]
        return (f"{KURZ[m]} {plots.de(leipzig[f'{m}_vorher'])} → "
                f"{plots.de(leipzig[f'{m}_nachher'])}{einheit}")
    vergleich = ", ".join(wert(m) for m in DANACH if m != "miete")
    fig.text(0.03, y_karte - (unter + 0.3) * zoll, "Grundmiete: Leipzig = 100. Zum Vergleich ganz "
             f"Leipzig in denselben zehn Jahren: {vergleich}.", fontsize=8, color=plots.SECONDARY,
             va="top")
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit), Ortsteil-Grenzen; Zeitmaschine: eigene Berechnung",
             fontsize=7.5, color=plots.MUTED)
    return plots.save(fig, "zeitmaschine")


def main() -> None:
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    zw, se = karte.raum(lang)
    jahre = sorted(zw.index.get_level_values("jahr").unique())
    jahre_frueher, jahre_heute = jahre[:2], jahre[-2:]
    heute, frueher = fenster(zw, jahre_heute), fenster(zw, jahre_frueher)
    d = abstaende(heute, frueher)
    ergebnis = zwillinge(d)

    # Ähnlichkeit: Anteil aller Ortsteil-Paare (früher untereinander), die weiter auseinanderliegen
    paare = abstaende(frueher, frueher).to_numpy()
    paare = np.sort(paare[np.isfinite(paare)])
    for k in range(1, ZWILLINGE + 1):
        ergebnis[f"aehnlichkeit_{k}"] = 1 - np.searchsorted(paare, ergebnis[f"abstand_{k}"]) / len(paare)
    ergebnis["sicherheit"] = sicherheit(zw, se, jahre_heute, jahre_frueher, ergebnis.zwilling_1)

    # Hinweis: was in den Zwillingen in den zehn Jahren danach passiert ist
    punkte = pd.read_parquet(karte.KARTE_DATEI).set_index(["gebiet", "jahr"])
    aufwertung = (fenster(punkte[["achse_2"]], jahre_heute)
                  - fenster(punkte[["achse_2"]], jahre_frueher)).achse_2
    werte = karte.breit(lang)
    vorher, nachher = fenster(werte, jahre_frueher), fenster(werte, jahre_heute)
    gewicht = 1 / ergebnis[[f"abstand_{k}" for k in range(1, ZWILLINGE + 1)]].to_numpy()
    gewicht = gewicht / gewicht.sum(axis=1, keepdims=True)
    namen = ergebnis[[f"zwilling_{k}" for k in range(1, ZWILLINGE + 1)]].to_numpy()
    ergebnis["hinweis_aufwertung"] = (aufwertung.reindex(namen.ravel()).to_numpy()
                                      .reshape(namen.shape) * gewicht).sum(axis=1)
    ergebnis["aufwertung_bisher"] = aufwertung.reindex(ergebnis.index)
    for m in DANACH:
        ergebnis[f"{m}_zwilling_damals"] = vorher[m].reindex(ergebnis.zwilling_1).to_numpy()
        ergebnis[f"{m}_zwilling_danach"] = nachher[m].reindex(ergebnis.zwilling_1).to_numpy()
        ergebnis[f"{m}_heute"] = nachher[m].reindex(ergebnis.index)
    typen = pd.read_csv(config.TABLES_DIR / "typen_ortsteile.csv", index_col=0).typ
    ergebnis.insert(0, "typ", typen.reindex(ergebnis.index))
    ergebnis = ergebnis.sort_values("hinweis_aufwertung", ascending=False)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    ergebnis.round(3).to_csv(ERGEBNIS)

    spalten = ["typ", "zwilling_1", "aehnlichkeit_1", "sicherheit", "zwilling_2", "zwilling_3",
               "hinweis_aufwertung", "aufwertung_bisher"]
    with pd.option_context("display.width", 200, "display.max_rows", 70):
        print(ergebnis[spalten].round(2).head(12).to_string())
    print(abbildung(ergebnis).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

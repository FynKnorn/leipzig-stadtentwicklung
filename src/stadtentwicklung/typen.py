"""Schritt 4: Typen der Entwicklung. Ortsteile mit ähnlichem Verlauf zu Gruppen zusammenfassen.

Jeder Ortsteil wird beschrieben durch seine Lage 2011/13 und seine Veränderung bis 2021/23 auf den
drei Achsen aus Schritt 3 (Kommen und Gehen, Aufwertung, Neubau). Diese sechs Zahlen werden
standardisiert und nach Ward gruppiert (hierarchisch, deterministisch). Sechs Typen: Ab fünf sind
sich Ward und k-Means weitgehend einig, und bei sechs trennt sich die Innenstadt mit Bauboom ab.

Wie sicher ist eine Zuordnung? Die Lage auf den Achsen wird 300-mal im Rahmen der Unsicherheit der
Umfragewerte verwackelt und neu gruppiert. Sicherheit = Anteil der Läufe, in denen ein Ortsteil
in seinem Typ bleibt.

    python -m stadtentwicklung.typen
"""

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import linear_sum_assignment

from stadtentwicklung import config, karte, merkmale

ANZAHL = 6
ACHSEN = ["achse_1", "achse_2", "achse_3"]
# Die Typen: Name → (Ankerort, Farbe, Kennzahlen für den Steckbrief). Die Nummern der Gruppen sind
# beliebig, die Ankerorte nicht: Jeder Typ wird über einen Ortsteil benannt, der typisch dafür ist.
# Farben aus der geprüften Kategorien-Palette, fest je Typ.
TYPEN = {
    "Schnelle Aufwertung": ("Lindenau", "#2a78d6", ["sgb2", "miete", "hochschule"]),
    "Aufholende Mitte": ("Stötteritz", "#1baf7a", ["sgb2", "hochschule", "neubau"]),
    "Schon oben": ("Südvorstadt", "#e87ba4", ["miete", "hochschule", "einkommen"]),
    "Innenstadt im Bauboom": ("Zentrum", "#008300", ["neubau", "migration", "einkommen"]),
    "Plattenbau im Umbruch": ("Grünau-Mitte", "#eda100", ["migration", "sgb2", "miete"]),
    "Ruhige Wohnlagen": ("Liebertwolkwitz", "#eb6834", ["miete", "migration", "hochschule"]),
}
IMMER = ["alter"]  # Kennzahlen, die bei jedem Typ stehen (auf Fyns Wunsch)
KENNZAHL = {  # Merkmal → (Beschriftung, Einheit, Nachkommastellen)
    "miete": ("Grundmiete, Leipzig = 100", "", 0),
    "hochschule": ("Hochschulabschluss", " %", 0),
    "einkommen": ("Einkommen, Leipzig = 100", "", 0),
    "sgb2": ("SGB-II-Quote", " %", 0),
    "migration": ("Migrationshintergrund", " %", 0),
    "neubau": ("Neubau je 100 Wohnungen", "", 1),
    "alter": ("Durchschnittsalter", " J.", 0),
}
UNSICHER = 0.7
STECKBRIEF_MERKMALE = ["miete", "hochschule", "einkommen", "sgb2", "migration", "neubau", "alter"]
TYPEN_DATEI = config.TABLES_DIR / "typen_ortsteile.csv"
STECKBRIEFE = config.TABLES_DIR / "typen_steckbriefe.csv"


def lage(punkte: pd.DataFrame) -> pd.DataFrame:
    """Je Ortsteil Lage am Anfang (Mittel der ersten zwei Umfragen) und Veränderung bis zum Ende
    (Mittel der letzten zwei) auf den drei Achsen."""
    jahre = sorted(punkte.jahr.unique())
    start = punkte[punkte.jahr.isin(jahre[:2])].groupby("gebiet")[ACHSEN].mean()
    ende = punkte[punkte.jahr.isin(jahre[-2:])].groupby("gebiet")[ACHSEN].mean()
    return pd.concat([start.add_prefix("start_"), (ende - start).add_prefix("schritt_")], axis=1)


def gruppieren(x: pd.DataFrame, mittel: pd.Series, streuung: pd.Series,
               anzahl: int = ANZAHL) -> np.ndarray:
    """Ward-Gruppen auf den standardisierten Zahlen (Mittel und Streuung fest vorgegeben, damit
    verwackelte Läufe auf derselben Skala gruppiert werden)."""
    z = (x - mittel) / streuung
    return fcluster(linkage(z.to_numpy(), "ward"), anzahl, "maxclust")


def angleichen(neu: np.ndarray, alt: np.ndarray) -> np.ndarray:
    """Gruppennummern eines neuen Laufs so umbenennen, dass sie möglichst mit den alten übereinstimmen."""
    werte_neu, werte_alt = np.unique(neu), np.unique(alt)
    treffer = np.array([[np.sum((neu == a) & (alt == b)) for b in werte_alt] for a in werte_neu])
    zeilen, spalten = linear_sum_assignment(-treffer)
    zuordnung = dict(zip(werte_neu[zeilen], werte_alt[spalten]))
    return np.array([zuordnung.get(g, -1) for g in neu])


def sicherheit(punkte: pd.DataFrame, gruppen: np.ndarray, mittel, streuung, laeufe: int = 300,
               seed: int = 0) -> np.ndarray:
    """Anteil verwackelter Läufe, in denen jeder Ortsteil in seiner Gruppe bleibt."""
    zufall = np.random.default_rng(seed)
    gleich = np.zeros(len(gruppen))
    for _ in range(laeufe):
        wackel = punkte.copy()
        for i, achse in enumerate(ACHSEN, start=1):
            wackel[achse] = wackel[achse] + zufall.normal(0, 1, len(wackel)) * wackel[f"se_{i}"]
        neu = angleichen(gruppieren(lage(wackel), mittel, streuung), gruppen)
        gleich += neu == gruppen
    return gleich / laeufe


def benennen(gruppen: pd.Series) -> pd.Series:
    """Gruppennummer → Name über die Ankerorte."""
    namen = {}
    for name, (anker, _, _) in TYPEN.items():
        nummer = gruppen[anker]
        if nummer in namen:
            raise ValueError(f"{anker} liegt im selben Typ wie ein anderer Ankerort ({namen[nummer]})")
        namen[nummer] = name
    if len(namen) != gruppen.nunique():
        raise ValueError("Nicht jeder Typ hat einen Ankerort")
    return gruppen.map(namen)


def steckbriefe(typ: pd.Series) -> pd.DataFrame:
    """Je Typ: Anzahl Ortsteile, Einwohner und Median ausgewählter Merkmale vorher und nachher."""
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    jahre = sorted(lang.jahr.unique())
    w = lang.pivot_table(index=["gebiet", "jahr"], columns="merkmal", values="wert")
    vorher = w[w.index.get_level_values("jahr").isin(jahre[:2])].groupby(level="gebiet").mean()
    nachher = w[w.index.get_level_values("jahr").isin(jahre[-2:])].groupby(level="gebiet").mean()
    ew = karte.einwohner(pd.MultiIndex.from_product([typ.index, [jahre[-1]]])).droplevel(1)
    ew_alle = karte.einwohner(w.index)
    leipzig = {}
    for zeit, auswahl in [("vorher", jahre[:2]), ("nachher", jahre[-2:])]:
        teil = w[w.index.get_level_values("jahr").isin(auswahl)]
        g = ew_alle.loc[teil.index]
        leipzig[zeit] = teil.mul(g, axis=0).sum() / g.sum()
    zeilen = [{"typ": "Leipzig", "ortsteile": len(typ), "einwohner": int(ew.sum()),
               **{f"{m}_{zeit}": leipzig[zeit][m] for m in STECKBRIEF_MERKMALE
                  for zeit in ["vorher", "nachher"]}}]
    for name in TYPEN:
        orte = typ[typ == name].index
        zeile = {"typ": name, "ortsteile": len(orte), "einwohner": int(ew[orte].sum())}
        for m in STECKBRIEF_MERKMALE:
            zeile[f"{m}_vorher"] = vorher.loc[orte, m].median()
            zeile[f"{m}_nachher"] = nachher.loc[orte, m].median()
        zeile["beispiele"] = ", ".join(orte)
        zeilen.append(zeile)
    return pd.DataFrame(zeilen).round(1)


def abbildung(tabelle: pd.DataFrame, brief: pd.DataFrame):
    """Sechs kleine Leipzig-Karten, jede zeigt einen Typ, darunter drei Kennzahlen vorher → nachher."""
    import matplotlib.pyplot as plt

    from stadtentwicklung import daten, plots

    karte_ot = daten.ortsteile()
    karte_ot["typ"] = karte_ot.name.map(tabelle.typ.astype(str))
    karte_ot["unsicher"] = karte_ot.name.map(tabelle.sicherheit) < UNSICHER
    brief = brief.set_index("typ")
    leipzig = brief.loc["Leipzig"]

    plots.use_style()
    hoehe_zoll = 13.7
    fig = plt.figure(figsize=(12, hoehe_zoll))
    kopf = plots.title_block(
        fig, "Typen der Entwicklung, 63 Ortsteile 2011/13 bis 2021/23",
        f"Fünf Viertel werten schnell auf, {brief.loc['Aufholende Mitte', 'ortsteile']} weitere "
        "holen auf",
        "Ortsteile mit ähnlicher Lage und ähnlicher Veränderung sind zu sechs Typen "
        "zusammengefasst. Jede Karte zeigt einen Typ, darunter der Median seiner Ortsteile vorher "
        "(2011/13) und nachher (2021/23), rechts Leipzig zum Vergleich. Gestreift: Zuordnung "
        "unsicher.", width=95)
    kachel = 0.07 * 12.4 / hoehe_zoll
    plots.tiles(fig, [
        ("6 Typen", "aus 63 Ortsteilen, nach Lage und Veränderung"),
        (f"{plots.de(100 * tabelle.sicherheit.mean())} %",
         "der Zuordnungen halten der Gegenprobe stand"),
        (f"{plots.de(brief.loc['Aufholende Mitte', 'einwohner'] / 1000)}.000",
         "Menschen leben in Ortsteilen, die aufholen"),
    ], 0.03, kopf - 0.015, 0.94, height=kachel)

    # Feste Maße in Zoll: Kopf über der Karte, Karte, Text darunter, Abstand zur nächsten Reihe
    zoll = 1 / hoehe_zoll
    karte_h, ueber, unter, luecke = 2.75, 0.75, 1.5, 0.25
    oben = kopf - 0.015 - kachel - 0.25 * zoll
    for i, (name, (_, farbe, kennzahlen)) in enumerate(TYPEN.items()):
        x0 = 0.035 + (i % 3) * 0.325
        y_karte = oben - (i // 3) * (ueber + karte_h + unter + luecke) * zoll - (ueber + karte_h) * zoll
        ax = fig.add_axes([x0, y_karte, 0.29, karte_h * zoll])
        teil = karte_ot[karte_ot.typ == name]
        karte_ot.plot(ax=ax, color="#ecebe6", edgecolor="white", linewidth=0.4)
        teil.plot(ax=ax, color=farbe, edgecolor="white", linewidth=0.4)
        if teil.unsicher.any():
            teil[teil.unsicher].plot(ax=ax, facecolor="none", edgecolor="white", hatch="////",
                                     linewidth=0)
        ax.set_axis_off()
        ax.set_aspect("equal", adjustable="datalim")
        b = brief.loc[name]

        def zeile(text, punkte, x=0.0, **stil):
            ax.annotate(text, (x, 0 if punkte < 0 else 1), xycoords="axes fraction",
                        xytext=(0, punkte), textcoords="offset points",
                        va="top" if punkte < 0 else "bottom", **stil)

        zeile(name, 34, fontsize=11.5, fontweight=700, color=plots.INK)
        zeile(f"{b.ortsteile} Ortsteile · {plots.de(b.einwohner / 1000)}.000 Einwohner", 16,
              fontsize=8.5, color=plots.SECONDARY)
        sicher = tabelle[tabelle.typ == name].sort_values("sicherheit", ascending=False).index
        zeile("z. B. " + ", ".join(sicher[:3]), -4, fontsize=8, color=plots.SECONDARY)
        zeile("Typ", -24, x=0.83, ha="right", fontsize=7, color=plots.MUTED)
        zeile("Leipzig", -24, x=1.0, ha="right", fontsize=7, color=plots.MUTED)
        for k, m in enumerate(kennzahlen + [m for m in IMMER if m not in kennzahlen]):
            text, einheit, stellen = KENNZAHL[m]
            y = -36 - 16 * k
            zeile(text, y, fontsize=8.5, color=plots.INK)
            zeile(f"{plots.de(b[f'{m}_vorher'], stellen)} → {plots.de(b[f'{m}_nachher'], stellen)}"
                  f"{einheit}", y, x=0.83, ha="right", fontsize=9, fontweight=700, color=plots.INK)
            zeile(f"{plots.de(leipzig[f'{m}_vorher'], stellen)} → "
                  f"{plots.de(leipzig[f'{m}_nachher'], stellen)}", y, x=1.0, ha="right",
                  fontsize=8, color=plots.MUTED)
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit), Ortsteil-Grenzen; Typen: eigene Berechnung "
             "(Hauptkomponenten, Ward-Gruppierung)", fontsize=7.5, color=plots.MUTED)
    return plots.save(fig, "typen_entwicklung")


def main() -> None:
    punkte = pd.read_parquet(karte.KARTE_DATEI)
    x = lage(punkte)
    mittel, streuung = x.mean(), x.std()
    gruppen = gruppieren(x, mittel, streuung)
    typ = benennen(pd.Series(gruppen, index=x.index))
    tabelle = pd.DataFrame({"typ": typ, "sicherheit": sicherheit(punkte, gruppen, mittel, streuung)})
    tabelle = pd.concat([tabelle, x.round(3)], axis=1)
    tabelle["typ"] = pd.Categorical(tabelle.typ, categories=list(TYPEN), ordered=True)
    tabelle = tabelle.sort_values(["typ", "sicherheit"], ascending=[True, False])
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    tabelle.to_csv(TYPEN_DATEI)
    brief = steckbriefe(typ)
    brief.to_csv(STECKBRIEFE, index=False)
    for name, teil in tabelle.groupby("typ", observed=True):
        print(f"{name} ({len(teil)}): " + ", ".join(
            f"{o} {s:.0%}" for o, s in teil.sicherheit.items()))
    print(f"\nim Mittel {tabelle.sicherheit.mean():.0%} sicher, unter 70 %: "
          f"{(tabelle.sicherheit < UNSICHER).sum()} Ortsteile")
    print(abbildung(tabelle, brief).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

"""Schritt 2: Merkmale wählen und aufbereiten.

Aus den 48 Reihen werden 13 Merkmale je Ortsteil und Umfragejahr (2011, 2013, …, 2023), denn nur
in diesen Jahren gibt es Mieten, Einkommen und Bildung (aus der Bürgerumfrage). Regeln:

- Anteile und Raten statt Zählungen, damit große und kleine Ortsteile vergleichbar sind.
- Geld relativ zur Stadt im selben Jahr (Leipzig = 100): Inflation und allgemeiner Anstieg fallen raus.
- Zahlen des Amts (Melderegister, Arbeitsagentur, Bauamt) sind Vollerhebungen und bleiben, wie sie sind.
- Umfragewerte sind Stichproben (rund 70 Antworten je Ortsteil) und verrauscht. Wie stark, zeigt
  der Vergleich von Umfrage zu Umfrage: Echtes wiederholt sich, Rauschen nicht. Jeder Wert wird
  danach geglättet, aus den anderen Jahren und dem Stadtbezirk gestützt, umso stärker, je
  verrauschter er ist (Small Area Estimation), und bekommt eine Fehlerspanne (se) mit.
- Ab 2015 liegen Ortsteilwerte zu Bildung und Einkommen im Mittel über dem Stadtwert; sie werden
  je Jahr auf den Stadtwert geeicht (siehe eichen).

    python -m stadtentwicklung.merkmale              # Merkmale aufbereiten, Tabelle und Abbildung
    python -m stadtentwicklung.merkmale --bis 2015   # nur Daten bis 2015 (für den Rückblick-Test)
"""

import argparse
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from stadtentwicklung import config, daten

JAHRE = list(range(2011, 2024, 2))  # Jahre der Bürgerumfrage
MERKMALE_DATEI = config.DATA_DIR / "processed" / "merkmale.parquet"
STECKBRIEF = config.TABLES_DIR / "merkmale.csv"


@dataclass(frozen=True)
class Merkmal:
    kurz: str
    name: str
    thema: str
    einheit: str
    umfrage: bool  # True: Bürgerumfrage (Stichprobe), False: Vollerhebung des Amts
    verworfen: str = ""  # Grund, falls das Merkmal geprüft, aber nicht verwendet wird


MERKMALE = [
    Merkmal("wachstum", "Einwohnerwachstum in vier Jahren", "Bevölkerung", "%", False),
    Merkmal("alter", "Durchschnittsalter", "Bevölkerung", "Jahre", False),
    Merkmal("kinder", "Jugendquote (unter 15 je 100 im Erwerbsalter)", "Bevölkerung", "", False),
    Merkmal("allein", "Haushalte mit einer Person", "Bevölkerung", "%", False),
    Merkmal("migration", "Anteil mit Migrationshintergrund", "Bevölkerung", "%", False),
    Merkmal("zuzug", "Zuzüge je 100 Einwohner", "Bewegung", "", False),
    Merkmal("neubau", "Neue Wohnungen in vier Jahren je 100 Wohnungen", "Bewegung", "", False),
    Merkmal("sgb2", "SGB-II-Quote", "Soziale Lage", "%", False),
    Merkmal("arbeitslos", "Arbeitslose (Anteil im Erwerbsalter)", "Soziale Lage", "%", False,
            "fast dasselbe wie die SGB-II-Quote (r = 0,96)"),
    Merkmal("beschaeftigt", "Beschäftigte (Anteil im Erwerbsalter)", "Soziale Lage", "%", False),
    Merkmal("pkw", "Private Pkw je 1.000 Einwohner", "Soziale Lage", "", False,
            "fast dasselbe wie Haushalte mit einer Person (r = −0,92)"),
    Merkmal("miete", "Grundmiete (Leipzig = 100)", "Wohnen", "", True),
    Merkmal("belastung", "Mietbelastung (Anteil am Einkommen)", "Wohnen", "%", True,
            "Unterschiede zwischen Nachbar-Ortsteilen sind fast nur Rauschen"),
    Merkmal("umzug", "Umzugsabsicht", "Wohnen", "%", True),
    Merkmal("einkommen", "Persönliches Nettoeinkommen (Leipzig = 100)", "Bildung und Einkommen",
            "", True),
    Merkmal("hochschule", "Hochschulabschluss", "Bildung und Einkommen", "%", True),
]
NACH_KURZ = {m.kurz: m for m in MERKMALE}
VERWENDET = [m.kurz for m in MERKMALE if not m.verworfen]

# Woher die Umfrage-Merkmale kommen: (Reihe, Merkmal, relativ zur Stadt = 100?)
UMFRAGE = {
    "miete": ("k06_r06", "Grundmiete", True),
    "belastung": ("k06_r06", "Mietbelastung", False),
    "umzug": ("k06_r07", "Umzugsabsicht", False),
    "einkommen": ("k09_r01", "Persönliches Einkommen", True),
    "hochschule": ("k05_r03", "Hochschulabschluss", False),
}

# Geprüft, aber gar nicht erst aufbereitet: (Reihe, Quelle, Grund)
NICHT_AUFBEREITET = [
    ("Wohndauer", "Bürgerumfrage", "Bruch in der Reihe: der Stadtwert fällt 2019 von 29 auf 11"),
    ("Wohneigentum", "Bürgerumfrage", "in vielen Ortsteilen zu wenige Eigentümer (12 % Lücken)"),
    ("Zufriedenheit", "Bürgerumfrage", "erst ab 2015, für den Rückblick-Test zu kurz"),
    ("Bruttomonatsentgelt", "Arbeitsagentur", "erst ab 2017, für den Rückblick-Test zu kurz"),
    ("Straftaten", "Polizei", "zählt Tatorte (Innenstadt, Einkaufszentren), nicht die Bewohner"),
    ("Wahlen", "Amt", "bewusst nur am Rand, damit nichts politisch wirkt"),
]


def stadtbezirk(ot: str) -> str:
    """Die erste Ziffer der Ortsteil-Nummer ist der Stadtbezirk (0 Mitte … 9 Nord)."""
    return daten.STADTBEZIRKE[int(ot[0])]


def berechnen(tabelle: pd.DataFrame, ebene: str = "Ortsteil") -> dict[str, pd.DataFrame]:
    """Alle Merkmale als Rohwerte: je Merkmal eine Tabelle Gebiet × Jahr (alle verfügbaren Jahre)."""
    def r(datei, merkmal):
        return daten.reihe(tabelle, datei, merkmal, ebene)

    ew = r("k02_r01", "Einwohner insgesamt")
    # Zuzüge: ab 2015 die bereinigte Reihe, davor die unbereinigte (in den Überschneidungsjahren
    # weichen beide nur um wenige Prozent ab). Zuzüge = von außerhalb Leipzigs + aus anderen Ortsteilen
    zuzug = pd.concat([
        r("k03_r03", "Zuzüge über die Stadtgrenze") + r("k03_r03", "Innerstädtische Zuzüge"),
        r("k03_r04", "Zuzüge über die Stadtgrenze") + r("k03_r04", "Innerstädtische Zuzüge"),
    ])
    zuzug = zuzug.groupby(level=0).first() if len(zuzug) else zuzug  # bereinigt hat Vorrang
    # Neubau: fertiggestellte Wohnungen in den vier Jahren bis einschließlich t, bezogen auf den
    # Bestand davor. Fehlende Werte ("." = geheim gehalten, also sehr wenige) zählen als 0.
    neu = r("k06_r03", "Neubau von Wohnungen").fillna(0)
    bestand = r("k06_r05", "Wohnungen")
    werte = {
        "wachstum": (ew / ew.shift(4, axis=1) - 1) * 100,
        "alter": r("k02_r03", "Durchschnittsalter"),
        "kinder": r("k02_r03", "Jugendquote"),
        "allein": r("k02_r10", "Durchschnittliche Haushaltsgröße › Haushalte mit 1 Person "
                                "(Anteil in %)"),
        "migration": r("k02_r05", "Migrantenanteil"),
        "zuzug": zuzug / ew * 100,
        "neubau": neu.T.rolling(4).sum().T / bestand.shift(4, axis=1) * 100,
        "sgb2": r("k04_r04", "SGB-II-Quote"),
        "arbeitslos": r("k07_r03", "Anteil an den Erwerbsfähigen"),
        "beschaeftigt": r("k07_r01", "Anteil an den Erwerbsfähigen"),
        "pkw": r("k10_r01", "Privat-PKW je 1 000 Einwohner"),
    }
    for kurz, (datei, merkmal, relativ) in UMFRAGE.items():
        werte[kurz] = r(datei, merkmal)
        if relativ:
            werte[kurz] = werte[kurz] / daten.reihe(tabelle, datei, merkmal, "Stadt").iloc[0] * 100
    return {kurz: werte[kurz] for kurz in NACH_KURZ}


# --- Rauschen der Umfragewerte -------------------------------------------------------------------
#
# Die Bürgerumfrage fragt in jedem Ortsteil ungefähr gleich viele Menschen: Das Zickzack von
# Umfrage zu Umfrage ist in kleinen und großen Ortsteilen gleich groß. Das Rauschen ist deshalb
# je Merkmal eine feste Zahl. Geschätzt wird es über die Zeit (Test-Retest): Echte Unterschiede
# zum Stadtbezirk wiederholen sich in den nächsten Umfragen, Rauschen nicht.

def kovarianz(u: pd.DataFrame, abstand: int) -> tuple[float, int]:
    """Mittleres Produkt zweier Werte desselben Ortsteils, abstand Umfragen auseinander,
    und wie viele Paare dahinterstehen."""
    a = u.to_numpy(float)
    x, y = a[:, :a.shape[1] - abstand], a[:, abstand:]
    beide = ~np.isnan(x) & ~np.isnan(y)
    return float(np.mean(x[beide] * y[beide])), int(beide.sum())


@dataclass
class Rauschen:
    """Modell eines Umfrage-Merkmals. Die echte Abweichung eines Ortsteils von seinem Stadtbezirk
    hat die Varianz streuung; zwei Umfragen k Schritte auseinander sind sich darin noch zu
    exp(-k² / (2 laenge²)) ähnlich. Jede einzelne Umfrage hat zusätzlich Rauschen (Varianz)."""
    rauschen: float
    streuung: float
    laenge: float
    eichung: dict = field(default_factory=dict)  # Jahr → Faktor, siehe eichen()
    treffer: float = float("nan")  # Anteil weggelassener Umfragen in der 95-%-Spanne, siehe pruefen()

    @property
    def verlaesslichkeit(self) -> float:
        """Anteil der Unterschiede zum Stadtbezirk, der echt ist und nicht Rauschen."""
        return self.streuung / (self.streuung + self.rauschen)

    def aehnlichkeit(self, n: int) -> np.ndarray:
        """Kovarianz der echten Abweichungen zwischen n aufeinanderfolgenden Umfragen."""
        k = np.arange(n)
        return self.streuung * np.exp(-np.subtract.outer(k, k) ** 2 / (2 * self.laenge ** 2))


def rauschen_schaetzen(u: pd.DataFrame) -> Rauschen:
    """u: Abweichung je Ortsteil (Zeilen) und Umfrage (Spalten) vom Stadtbezirk.
    Die Kovarianz zwischen verschiedenen Umfragen enthält nur Echtes, die Varianz (Abstand 0)
    Echtes plus Rauschen. Die Kurve streuung · exp(-k²/(2 laenge²)) wird an die Abstände 1 bis 4
    angepasst (gewichtet nach Anzahl Paaren); was bei Abstand 0 darüber liegt, ist Rauschen."""
    c0, _ = kovarianz(u, 0)
    abstaende = range(1, min(4, u.shape[1] - 1) + 1)
    c, n = np.array([kovarianz(u, k) for k in abstaende]).T
    k = np.array(abstaende)
    besten = (np.inf, None, None)
    for laenge in np.geomspace(0.5, 30, 60):
        form = np.exp(-k ** 2 / (2 * laenge ** 2))
        streuung = np.clip(np.sum(n * form * c) / np.sum(n * form ** 2), 0.05 * c0, 0.95 * c0)
        fehler = np.sum(n * (c - streuung * form) ** 2)
        if fehler < besten[0]:
            besten = (fehler, streuung, laenge)
    _, streuung, laenge = besten
    return Rauschen(rauschen=c0 - streuung, streuung=float(streuung), laenge=float(laenge))


def glaetten(y: np.ndarray, r: Rauschen) -> tuple[np.ndarray, np.ndarray]:
    """Schätzt die echten Abweichungen eines Ortsteils vom Stadtbezirk in allen Jahren aus seinen
    Umfragewerten y (fehlende Werte als NaN) und gibt die Fehlerspanne (se) mit.

    Jeder Wert wird aus allen Umfragen des Ortsteils geschätzt, gewichtet danach, wie ähnlich
    echte Abweichungen über diesen Abstand sind und wie verrauscht eine Umfrage ist (Gauß-Prozess,
    in der amtlichen Statistik „Small Area Estimation“ über die Zeit). Ohne Umfragewerte bleibt
    der Stadtbezirk (Abweichung 0) mit voller Unsicherheit."""
    k = r.aehnlichkeit(len(y))
    da = ~np.isnan(y)
    if not da.any():
        return np.zeros(len(y)), np.sqrt(np.diag(k))
    k_da = k[:, da]
    gewichte = np.linalg.solve(k[np.ix_(da, da)] + r.rauschen * np.eye(da.sum()), k_da.T)
    kov = k - k_da @ gewichte
    return gewichte.T @ y[da], np.sqrt(np.clip(np.diag(kov), 0, None))


def pruefen(u: pd.DataFrame, r: Rauschen) -> float:
    """Ehrlichkeitstest: Jeder Umfragewert wird einmal weggelassen und aus den übrigen geschätzt.
    Stimmen Modell und Fehlerspanne, liegen rund 95 % in der 95-%-Spanne (Schätzung ± 1,96 ·
    Unsicherheit aus Schätzung und Rauschen der weggelassenen Umfrage)."""
    drin = []
    for zeile in u.to_numpy(float):
        for t in np.flatnonzero(~np.isnan(zeile)):
            ohne = zeile.copy()
            ohne[t] = np.nan
            wert, se = glaetten(ohne, r)
            drin.append(abs(wert[t] - zeile[t]) <= 1.96 * np.sqrt(se[t] ** 2 + r.rauschen))
    return float(np.mean(drin))


# --- Aufbereitung ---------------------------------------------------------------------------------

def stadtwert(tabelle: pd.DataFrame, kurz: str) -> pd.Series:
    """Der amtliche Stadtwert eines Umfrage-Merkmals je Jahr (bei relativen Merkmalen 100)."""
    datei, merkmal, relativ = UMFRAGE[kurz]
    wert = daten.reihe(tabelle, datei, merkmal, "Stadt").iloc[0]
    return wert * 0 + 100 if relativ else wert


def eichen(y: pd.DataFrame, ew: pd.DataFrame, stadt: pd.Series) -> tuple[pd.DataFrame, dict]:
    """Skaliert die Ortsteilwerte jedes Jahres so, dass ihr Mittel (gewichtet nach Einwohnern)
    den amtlichen Stadtwert trifft.

    Warum: 2011 und 2013 passt das Mittel der Ortsteile zum Stadtwert. Ab 2015 liegen Bildung und
    Einkommen in den Ortsteilen im Mittel deutlich darüber (Hochschulabschluss 2015: 40 statt 24 %),
    wahrscheinlich weil nur der Stadtwert hochgerechnet ist und Akademiker öfter antworten. Ohne
    Eichung sähe es aus, als hätte ganz Leipzig 2015 einen Bildungssprung gemacht."""
    mittel = (y * ew).sum() / ew.where(y.notna()).sum()
    faktor = stadt / mittel
    return y * faktor, {int(j): round(float(f), 3) for j, f in faktor.items()}


def nachbarn(y: pd.DataFrame, ew: pd.DataFrame, bezirke: list[str]) -> pd.DataFrame:
    """Vergleichswert je Ortsteil und Jahr: Mittel der anderen Ortsteile im selben Stadtbezirk,
    gewichtet nach Einwohnern (so viele Antworten stecken etwa dahinter). Die Stadt veröffentlicht
    Umfragewerte nicht je Stadtbezirk. Der Ortsteil selbst zählt nicht mit, sonst zöge er sich
    beim Glätten selbst an."""
    gewicht = ew.where(y.notna())
    produkt = (y * gewicht).fillna(0)
    gewicht = gewicht.fillna(0)
    summe_p = produkt.groupby(bezirke).transform("sum")
    summe_g = gewicht.groupby(bezirke).transform("sum")
    b = ((summe_p - produkt) / (summe_g - gewicht)).T.interpolate(limit_direction="both").T
    # Auch der Vergleichswert ist eine Stichprobe (aus rund fünf Ortsteilen). Eine flache Kurve
    # (Parabel, bei wenigen Jahren Gerade) über die Jahre nimmt ihm das Rauschen.
    x = np.arange(b.shape[1])
    grad = min(2, b.shape[1] - 2) if b.shape[1] > 2 else 0
    glatt = [np.polyval(np.polyfit(x, zeile, grad), x) for zeile in b.to_numpy(float)]
    return pd.DataFrame(glatt, index=b.index, columns=b.columns)


def aufbereiten(bis: int | None = None) -> tuple[pd.DataFrame, dict[str, Rauschen]]:
    """Alle Merkmale je Ortsteil und Umfragejahr als lange Tabelle (roh, wert, se, gefuellt).

    bis: nur Jahre bis einschließlich bis verwenden, auch beim Schätzen des Rauschens und beim
    Glätten. Für den Rückblick-Test (Schritt 6) darf nichts aus der Zukunft durchsickern."""
    tabelle = pd.read_parquet(daten.TABELLE)
    jahre = [j for j in JAHRE if bis is None or j <= bis]
    karte = daten.ortsteile()
    ot = dict(zip(karte.name, karte.ot))
    namen = list(karte.name)
    roh = berechnen(tabelle)
    ew =daten.reihe(tabelle, "k02_r01", "Einwohner insgesamt").reindex(index=namen, columns=jahre)

    teile, modelle = [], {}
    for m in MERKMALE:
        y = roh[m.kurz].reindex(index=namen, columns=jahre)
        if not m.umfrage:
            # Vollerhebung: Lücken linear zwischen den Jahren füllen, sonst nichts ändern
            wert = y.T.interpolate(limit_direction="both").T
            se = pd.DataFrame(0.0, index=namen, columns=jahre)
        else:
            y, faktoren = eichen(y, ew, stadtwert(tabelle, m.kurz).reindex(jahre))
            b = nachbarn(y, ew, [stadtbezirk(ot[n]) for n in namen])
            r = rauschen_schaetzen(y - b)
            r.treffer = pruefen(y - b, r)
            r.eichung = faktoren
            modelle[m.kurz] = r
            wert = pd.DataFrame(index=namen, columns=jahre, dtype=float)
            se = wert.copy()
            for n in namen:
                u, s = glaetten((y - b).loc[n].to_numpy(float), r)
                wert.loc[n], se.loc[n] = b.loc[n].to_numpy() + u, s
        lang = pd.DataFrame({"roh": y.stack(future_stack=True), "wert": wert.stack(),
                             "se": se.stack()}).reset_index(names=["gebiet", "jahr"])
        lang["merkmal"] = m.kurz
        teile.append(lang)
    ergebnis = pd.concat(teile, ignore_index=True)
    ergebnis["ot"] = ergebnis.gebiet.map(ot)
    ergebnis["stadtbezirk"] = ergebnis.ot.map(stadtbezirk)
    ergebnis["gefuellt"] = ergebnis.roh.isna()
    spalten = ["ot", "gebiet", "stadtbezirk", "jahr", "merkmal", "roh", "wert", "se", "gefuellt"]
    return ergebnis[spalten], modelle


def steckbrief(ergebnis: pd.DataFrame, modelle: dict[str, Rauschen]) -> pd.DataFrame:
    """Eine Zeile je geprüftem Merkmal: Quelle, typische Werte, Lücken, Rauschen, Entscheidung."""
    zeilen = []
    for m in MERKMALE:
        d = ergebnis[ergebnis.merkmal == m.kurz]
        r = modelle.get(m.kurz)
        w23 = d[d.jahr == 2023].wert
        zeilen.append({
            "merkmal": m.kurz, "name": m.name, "thema": m.thema,
            "quelle": "Bürgerumfrage" if m.umfrage else "Amt",
            "einheit": m.einheit,
            "median_2011": d[d.jahr == 2011].wert.median(), "median_2023": w23.median(),
            "min_2023": w23.min(), "max_2023": w23.max(),
            "luecken_prozent": 100 * d.roh.isna().mean(),
            "rauschen_se": np.sqrt(r.rauschen) if r else 0.0,
            "verlaesslichkeit_prozent": 100 * r.verlaesslichkeit if r else 100.0,
            "treffer_95_prozent": 100 * r.treffer if r else None,
            "eichung_2011": r.eichung.get(2011) if r else None,
            "eichung_2023": r.eichung.get(2023) if r else None,
            "status": f"verworfen: {m.verworfen}" if m.verworfen else "verwendet"})
    for name, quelle, grund in NICHT_AUFBEREITET:
        zeilen.append({"merkmal": "", "name": name, "quelle": quelle,
                       "status": f"verworfen: {grund}"})
    tabelle = pd.DataFrame(zeilen).round(1)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    tabelle.to_csv(STECKBRIEF, index=False)
    return tabelle


def antworten_je_ortsteil(ergebnis: pd.DataFrame, modelle: dict[str, Rauschen]) -> float:
    """Wie viele Antworten etwa hinter einem Ortsteilwert stehen: Bei einem Anteil p aus n
    Antworten ist die Varianz p(1-p)/n. Aus der Umzugsabsicht, weil sie kaum geeicht werden muss."""
    p = ergebnis[ergebnis.merkmal == "umzug"].roh.mean() / 100
    return float(p * (1 - p) / (modelle["umzug"].rauschen / 100 ** 2))


def abbildung(ergebnis: pd.DataFrame, modelle: dict[str, Rauschen]):
    """Links: Rohwerte und geglättete Werte für zwei Ortsteile. Rechts: Verlässlichkeit je
    Umfrage-Merkmal."""
    import matplotlib.pyplot as plt

    from stadtentwicklung import plots

    beispiel = "hochschule"
    d = ergebnis[ergebnis.merkmal == beispiel]
    einzeln = 1.96 * np.sqrt(modelle[beispiel].rauschen)
    geglaettet = 1.96 * d.se.median()

    plots.use_style()
    fig = plt.figure(figsize=(9, 7.4))
    unten = plots.title_block(
        fig, "Bürgerumfrage je Ortsteil, 2011–2023",
        "Umfragewerte schwanken stark, geglättet zeigen sie den echten Wandel",
        "Links: Anteil mit Hochschulabschluss in zwei Ortsteilen. Punkte sind die einzelnen "
        "Bürgerumfragen, die Linie der geglättete Wert, das Band die Spanne, in der der wahre "
        "Wert mit 95 % Wahrscheinlichkeit liegt. Rechts: wie viel der Unterschiede zwischen "
        "Ortsteilen desselben Stadtbezirks echt ist und nicht Zufall der Stichprobe.", width=70)
    plots.tiles(fig, [
        (f"± {plots.de(einzeln)} %-Punkte", "Hochschulabschluss: Spanne einer Umfrage"),
        (f"± {plots.de(geglaettet)} %-Punkte", "nach dem Glätten (typischer Ortsteil)"),
        (f"{plots.de(100 * modelle[beispiel].treffer)} %",
         "weggelassener Umfragen liegen in der Spanne"),
    ], 0.03, unten - 0.02, 0.94)

    oben = unten - 0.15
    links = fig.add_axes([0.08, 0.1, 0.5, oben - 0.1])
    for gebiet, farbe in [("Lindenau", plots.BLUE), ("Grünau-Nord", plots.ORANGE)]:
        g = d[d.gebiet == gebiet].sort_values("jahr")
        links.fill_between(g.jahr, g.wert - 1.96 * g.se, g.wert + 1.96 * g.se, color=farbe,
                           alpha=0.14, lw=0)
        links.plot(g.jahr, g.wert, color=farbe, lw=2)
        links.plot(g.jahr, g.roh, "o", ms=6, color=farbe, mec="white", mew=1.2)
        links.text(2023.4, g.wert.iloc[-1], gebiet, color=plots.INK, fontsize=9,
                   fontweight=600, va="center")
    links.set_xlim(2010.5, 2026.2)
    links.set_ylim(0, None)
    links.set_xticks(JAHRE)
    links.set_ylabel("Anteil mit Hochschulabschluss (%)", color=plots.SECONDARY)
    links.grid(axis="y", color=plots.GRID, lw=0.8)
    links.set_axisbelow(True)
    for seite in ["top", "right", "left"]:
        links.spines[seite].set_visible(False)
    links.spines["bottom"].set_color(plots.AXIS)
    links.tick_params(colors=plots.SECONDARY, length=0)

    rechts = fig.add_axes([0.74, 0.1, 0.23, oben - 0.1])
    werte = sorted(((100 * r.verlaesslichkeit, NACH_KURZ[k]) for k, r in modelle.items()),
                   key=lambda e: e[0])
    for i, (wert, m) in enumerate(werte):
        farbe = plots.AXIS if m.verworfen else plots.BLUE
        rechts.barh(i, wert, height=0.5, color=farbe)
        rechts.text(wert + 2, i, f"{plots.de(wert)} %" + ("  verworfen" if m.verworfen else ""),
                    va="center", fontsize=8.5, color=plots.INK if not m.verworfen else plots.MUTED)
    kurzname = {"miete": "Grundmiete", "belastung": "Mietbelastung", "umzug": "Umzugsabsicht",
                "einkommen": "Einkommen", "hochschule": "Hochschulabschluss"}
    rechts.set_yticks(range(len(werte)), [kurzname[m.kurz] for _, m in werte])
    rechts.set_xlim(0, 100)
    rechts.set_xticks([])
    rechts.set_title("Anteil echter Unterschiede\nzwischen Nachbar-Ortsteilen", fontsize=9, loc="left",
                     color=plots.SECONDARY)
    for seite in rechts.spines.values():
        seite.set_visible(False)
    rechts.tick_params(length=0, colors=plots.INK)
    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bürgerumfrage, Bevölkerungsstatistik); "
             "Glättung: eigene Berechnung", fontsize=7.5, color=plots.MUTED)
    return plots.save(fig, "umfrage_glaettung")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bis", type=int, help="nur Daten bis zu diesem Jahr verwenden")
    args = parser.parse_args()
    ergebnis, modelle = aufbereiten(args.bis)
    if args.bis is None:
        MERKMALE_DATEI.parent.mkdir(parents=True, exist_ok=True)
        ergebnis[ergebnis.merkmal.isin(VERWENDET)].to_parquet(MERKMALE_DATEI, index=False)
        print(MERKMALE_DATEI.relative_to(config.ROOT), f"({len(VERWENDET)} Merkmale)")
        tabelle = steckbrief(ergebnis, modelle)
        with pd.option_context("display.width", 160, "display.max_colwidth", 60):
            print(tabelle.drop(columns=["name", "thema", "einheit"]).to_string(index=False))
        print(abbildung(ergebnis, modelle).relative_to(config.ROOT))
        print(f"etwa {antworten_je_ortsteil(ergebnis, modelle):.0f} Antworten je Ortsteil und Frage")
    for kurz, r in modelle.items():
        print(f"{kurz:12s} Eichung {' '.join(f'{f:.2f}' for f in r.eichung.values())}  ")
        print(f"{'':12s} Rauschen ±{np.sqrt(r.rauschen):5.2f}   echte Streuung um Stadtbezirk "
              f"±{np.sqrt(r.streuung):5.2f}   ähnlich über {r.laenge:4.1f} Umfragen   "
              f"verlässlich {r.verlaesslichkeit:.0%}   in 95-%-Spanne {r.treffer:.0%}")


if __name__ == "__main__":
    main()

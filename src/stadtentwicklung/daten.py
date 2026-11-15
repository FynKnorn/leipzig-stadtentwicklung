"""Schritt 1: alle kleinräumigen Zahlen der Stadt Leipzig laden und in eine lange Tabelle bringen.

Das Amt für Statistik und Wahlen veröffentlicht rund 50 Reihen für die Stadt, die 10 Stadtbezirke
und die 63 Ortsteile: Einwohner, Alter, Umzüge, Mieten, Einkommen, Arbeitslose, Wahlen und mehr.
Jede Reihe ist eine CSV-Datei mit einer Zeile je Gebiet und Merkmal und einer Spalte je Jahr (bei
Wahlen je Wahltag). Daraus wird eine lange Tabelle: eine Zeile je Reihe, Gebiet, Merkmal und Jahr.

    python -m stadtentwicklung.daten          # laden (nur was fehlt), aufbereiten, Abdeckung zeigen
    python -m stadtentwicklung.daten --neu    # alles neu herunterladen
"""

import argparse
import csv
import json
import re
import time
from urllib.parse import parse_qs, urlparse

import geopandas as gpd
import pandas as pd
import requests

from stadtentwicklung import config

STATISTIK_API = "https://statistik.leipzig.de/opendata/api/kdvalues"
STATISTIK_DIR = config.RAW_DIR / "statistik"
KATALOG = STATISTIK_DIR / "katalog.csv"
ORTSTEILE = config.RAW_DIR / "ortsteile.json"
TABELLE = config.INTERIM_DIR / "statistik.parquet"
ABDECKUNG = config.TABLES_DIR / "abdeckung.csv"

STADT = "Stadt Leipzig"
STADTBEZIRKE = ["Mitte", "Nordost", "Ost", "Südost", "Süd", "Südwest", "West", "Alt-West",
                "Nordwest", "Nord"]


# Manche Server der Stadt schließen die Verbindung bei der Standard-Kennung von Python sofort
KENNUNG = {"User-Agent": "Mozilla/5.0 (compatible; leipzig-stadtentwicklung)"}


def _holen(url: str, params: dict | None = None, timeout: int = 180) -> bytes | None:
    """Lädt eine Adresse; bis zu drei Versuche, weil die Server manchmal langsam oder leer antworten."""
    for versuch in range(3):
        try:
            antwort = requests.get(url, params=params, headers=KENNUNG, timeout=timeout)
            antwort.raise_for_status()
            if antwort.content.strip():
                return antwort.content
        except requests.RequestException:
            pass
        time.sleep(5 * (versuch + 1))
    return None


def katalog() -> pd.DataFrame:
    """Alle Reihen im Datenportal der Stadt, die über die Statistik-Schnittstelle kommen."""
    inhalt = _holen(config.PORTAL_SUCHE, {"q": "kleinräumig", "rows": 500}, timeout=60)
    if inhalt is None:
        raise RuntimeError("Datenportal der Stadt nicht erreichbar")
    zeilen = []
    for paket in json.loads(inhalt)["result"]["results"]:
        for quelle in paket["resources"]:
            if "kdvalues" not in quelle["url"]:
                continue
            frage = parse_qs(urlparse(quelle["url"]).query)
            titel = re.sub(r"\s*\((Jahreszahlen, )?kleinräumig\)\s*$", "", paket["title"])
            zeilen.append({"kategorie": int(frage["kategorie_nr"][0]),
                           "rubrik": int(frage["rubrik_nr"][0]),
                           "periode": frage["periode"][0], "reihe": titel.strip(),
                           "lizenz": paket.get("license_id", "")})
            break
    tabelle = (pd.DataFrame(zeilen).drop_duplicates(["kategorie", "rubrik"])
               .sort_values(["kategorie", "rubrik"]).reset_index(drop=True))
    tabelle["datei"] = [f"k{k:02d}_r{r:02d}.csv" for k, r in zip(tabelle.kategorie, tabelle.rubrik)]
    return tabelle


def laden(neu: bool = False) -> None:
    """Lädt jede Reihe als CSV nach data/raw/statistik (nur was fehlt) und die Ortsteil-Grenzen."""
    STATISTIK_DIR.mkdir(parents=True, exist_ok=True)
    reihen = katalog()
    reihen.to_csv(KATALOG, index=False)
    fehlt = []
    for z in reihen.itertuples():
        ziel = STATISTIK_DIR / z.datei
        if ziel.exists() and not neu:
            continue
        frage = {"kategorie_nr": z.kategorie, "rubrik_nr": z.rubrik, "periode": z.periode,
                 "format": "csv"}
        inhalt = _holen(STATISTIK_API, frage)
        if inhalt is None:
            fehlt.append(z.reihe)
        else:
            ziel.write_bytes(inhalt)
        print(f"  {z.datei}  {z.reihe}{'  FEHLT' if inhalt is None else ''}")
    if not ORTSTEILE.exists() or neu:
        inhalt = _holen(config.ORTSTEILE_URL)
        if inhalt is None:
            raise RuntimeError("Ortsteil-Grenzen nicht erreichbar")
        ORTSTEILE.write_bytes(inhalt)
    print(f"{len(reihen) - len(fehlt)} von {len(reihen)} Reihen da"
          + (f", es fehlen: {', '.join(fehlt)}" if fehlt else ""))


def ortsteile() -> gpd.GeoDataFrame:
    """Die 63 Ortsteile mit Nummer (ot), Name und Fläche."""
    karte = gpd.read_file(ORTSTEILE).to_crs(config.CRS)
    karte = karte.rename(columns={"OT": "ot", "Name": "name"})[["ot", "name", "geometry"]]
    karte["flaeche_km2"] = karte.area / 1e6
    return karte.sort_values("ot").reset_index(drop=True)


def _zahl(text: pd.Series) -> pd.Series:
    """Zahlen kommen als Text mit Dezimalkomma ("6,04"), ganze Zahlen ohne Tausenderpunkt.
    Zeichen der amtlichen Statistik: "-" heißt genau null, "." geheim gehalten (zu wenige Fälle)."""
    text = text.astype("string").str.strip()  # ganz leere Spalten wären sonst Kommazahlen
    text = text.mask(text == "-", "0")
    zahlen = pd.to_numeric(text.str.replace(",", ".", regex=False), errors="coerce")
    return zahlen.astype("float64")


def _lesen(pfad) -> pd.DataFrame:
    """Liest eine Reihe als Text. Manche Merkmale enthalten Kommas ohne Anführungszeichen
    ("Land- und Forstwirtschaft, Fischerei"); vorn steht immer das Gebiet, hinten die Werte,
    alles dazwischen gehört zum Merkmal."""
    with open(pfad, encoding="utf-8-sig", newline="") as datei:
        kopf, *zeilen = csv.reader(datei)
    n = len(kopf) - 2  # Anzahl Jahre oder Wahltage
    daten, zustand = [], {}
    for z in zeilen:
        if len(z) < n + 2:
            continue
        gebiet, merkmal = z[0].strip(), ",".join(z[1:len(z) - n])
        # je Gebiet: übergeordnete Merkmale als (Einrückung, Name), schon gesehene Merkmale
        s = zustand.setdefault(gebiet, {"stapel": [], "gesehen": set(), "letztes": None,
                                        "zusatz": None})
        # Die Einrückung ist eine Gliederung: "   unter 15 Jahre" gibt es unter Männern und
        # unter Frauen. Deshalb wird der volle Pfad gespeichert, z. B.
        # "Einwohner insgesamt › Männer › unter 15 Jahre".
        tiefe, name = len(merkmal) - len(merkmal.lstrip()), merkmal.strip()
        while s["stapel"] and s["stapel"][-1][0] >= tiefe:
            s["stapel"].pop()
        s["stapel"].append((tiefe, name))
        pfad = " › ".join(teil[1] for teil in s["stapel"])
        # Manche Dateien wiederholen Namen ohne Einrückung (SGB II: Männer und Frauen unter
        # "Erwerbsfähige" und noch einmal unter "Nichterwerbsfähige"). Die Wiederholung bekommt
        # das Merkmal davor als Zusatz: "Männer (Nichterwerbsfähige)".
        if pfad in s["gesehen"]:
            s["zusatz"] = s["zusatz"] or s["letztes"]
            eindeutig = f"{pfad} ({s['zusatz']})"
        else:
            s["zusatz"], eindeutig = None, pfad
        s["gesehen"].add(pfad)
        s["letztes"] = pfad
        daten.append([gebiet, eindeutig, *z[len(z) - n:]])
    return pd.DataFrame(daten, columns=kopf, dtype="string")


def aufbereiten() -> pd.DataFrame:
    """Alle Reihen als eine lange Tabelle nach data/interim/statistik.parquet."""
    reihen = pd.read_csv(KATALOG)
    namen = set(ortsteile().name)
    teile = []
    for z in reihen.itertuples():
        pfad = STATISTIK_DIR / z.datei
        if not pfad.exists() or pfad.stat().st_size == 0:
            continue
        roh = _lesen(pfad)
        zeiten = [s for s in roh.columns if re.fullmatch(r"(\d\d\.\d\d\.)?\d{4}", s)]
        lang = roh.melt(id_vars=["Gebiet", "Sachmerkmal"], value_vars=zeiten,
                        var_name="stichtag", value_name="wert")
        lang["wert"] = _zahl(lang.wert)
        lang["jahr"] = lang.stichtag.str[-4:].astype(int)
        lang["reihe"], lang["datei"] = z.reihe, z.datei.removesuffix(".csv")
        teile.append(lang.dropna(subset=["wert"]))
    tabelle = pd.concat(teile, ignore_index=True).rename(
        columns={"Gebiet": "gebiet", "Sachmerkmal": "merkmal"})
    doppelt = tabelle.duplicated(["datei", "merkmal", "gebiet", "stichtag"]).sum()
    if doppelt:
        print(f"Achtung: {doppelt} doppelte Werte (gleiche Reihe, Merkmal, Gebiet, Stichtag)")
    tabelle["ebene"] = "unbekannt"
    tabelle.loc[tabelle.gebiet.isin(namen), "ebene"] = "Ortsteil"
    tabelle.loc[tabelle.gebiet.isin(STADTBEZIRKE), "ebene"] = "Stadtbezirk"
    tabelle.loc[tabelle.gebiet == STADT, "ebene"] = "Stadt"
    unbekannt = sorted(tabelle.loc[tabelle.ebene == "unbekannt", "gebiet"].unique())
    if unbekannt:
        print("Gebiete ohne Zuordnung:", ", ".join(unbekannt[:10]))
    spalten = ["datei", "reihe", "merkmal", "ebene", "gebiet", "jahr", "stichtag", "wert"]
    tabelle = tabelle[spalten]
    for spalte in ["datei", "reihe", "merkmal", "ebene", "gebiet", "stichtag"]:
        tabelle[spalte] = tabelle[spalte].astype("category")  # spart Platz in der Parquet-Datei
    config.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    tabelle.to_parquet(TABELLE, index=False)
    return tabelle


def reihe(tabelle: pd.DataFrame, datei: str, merkmal: str, ebene: str = "Ortsteil") -> pd.DataFrame:
    """Ein Merkmal als Tabelle: eine Zeile je Gebiet, eine Spalte je Jahr."""
    teil = tabelle[(tabelle.datei == datei) & (tabelle.merkmal == merkmal) & (tabelle.ebene == ebene)]
    return teil.pivot_table(index="gebiet", columns="jahr", values="wert", observed=True)


def abdeckung(tabelle: pd.DataFrame) -> pd.DataFrame:
    """Je Reihe: wie viele Merkmale, welche Jahre, wie viele der 63 Ortsteile, wie viele Lücken."""
    ot = tabelle[tabelle.ebene == "Ortsteil"]
    zeilen = []
    for (datei, reihe), teil in ot.groupby(["datei", "reihe"], observed=True):
        jahre = sorted(teil.jahr.unique())
        merkmale = teil.merkmal.nunique()
        zeitpunkte = teil.stichtag.nunique()  # 2020 gab es zwei OBM-Wahlgänge im selben Jahr
        moeglich = merkmale * zeitpunkte * 63
        zeilen.append({"datei": datei, "reihe": reihe, "merkmale": merkmale,
                       "von": jahre[0], "bis": jahre[-1], "zeitpunkte": zeitpunkte,
                       "ortsteile": teil.gebiet.nunique(),
                       "luecken_prozent": round(100 * (1 - len(teil) / moeglich), 1)})
    tabelle = pd.DataFrame(zeilen).sort_values(["von", "reihe"]).reset_index(drop=True)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    tabelle.to_csv(ABDECKUNG, index=False)
    return tabelle


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--neu", action="store_true", help="alles neu herunterladen")
    args = parser.parse_args()
    laden(neu=args.neu)
    tabelle = aufbereiten()
    print(f"\n{len(tabelle):,} Werte".replace(",", "."), "in", TABELLE.relative_to(config.ROOT))
    with pd.option_context("display.width", 140, "display.max_rows", 100):
        print(abdeckung(tabelle).drop(columns="datei").to_string(index=False))


if __name__ == "__main__":
    main()

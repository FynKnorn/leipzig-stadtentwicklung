"""Pfade und feste Einstellungen an einer Stelle."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"          # unverändert heruntergeladen
INTERIM_DIR = DATA_DIR / "interim"  # Zwischenstände
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = RESULTS_DIR / "figures"
TABLES_DIR = RESULTS_DIR / "tables"

# Koordinatensystem aller Geodaten: UTM Zone 33N (ETRS89), wie die Ortsteil-Grenzen der Stadt
CRS = "EPSG:25833"

# Offene Daten der Stadt Leipzig: Katalog des Portals und Grenzen der 63 Ortsteile
# (beides vom Amt für Statistik und Wahlen, Lizenz dl-de/by-2-0)
PORTAL_SUCHE = "https://opendata.leipzig.de/api/3/action/package_search"
ORTSTEILE_URL = ("https://static.leipzig.de/fileadmin/mediendatenbank/leipzig-de/Stadt/"
                 "02.1_Dez1_Allgemeine_Verwaltung/12_Statistik_und_Wahlen/Geodaten/"
                 "Ortsteile_Leipzig_UTM33N.json")
QUELLE_STATISTIK = "Daten: Stadt Leipzig, Amt für Statistik und Wahlen, dl-de/by-2-0"

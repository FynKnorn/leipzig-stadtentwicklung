# Stadtentwicklung in Leipzig: Wie sich die 63 Ortsteile verändern

Plagwitz, Lindenau und Connewitz haben sich in 15 Jahren stark verändert. Welche Viertel sind als Nächstes dran? Das Projekt verfolgt alle 63 Ortsteile mit den offenen kleinräumigen Zahlen des Amts für Statistik und Wahlen über die Jahre: Einwohner und Alter, Umzüge, Mieten, Einkommen, Arbeit. Es ordnet die Entwicklung in typische Verläufe und sucht mit einer „Zeitmaschine“ Ortsteile, die heute so dastehen wie andere vor zehn Jahren. Ob das trägt, zeigt ein Rückblick-Test: Die Methode sieht nur Daten bis 2016 und muss vorhersagen, was bis 2023 passiert ist. Am Ende steht ein PDF-Bericht für Laien mit einem Lebenslauf jedes Ortsteils. Das Projekt ist unabhängig und nicht im Auftrag der Stadt entstanden.

<details>
<summary>English summary</summary>

How are Leipzig's 63 districts (Ortsteile) changing, and which neighbourhood comes next? The project follows every district through the city's open small-area statistics (population and age, migration, rents, income, employment), places each district's path on a common map of development (principal components), groups typical trajectories and uses a "time machine" to find districts that look today like others did ten years ago. A backtest checks whether this works: the method only sees data up to 2016 and has to predict what happened by 2023. The result is a plain-language PDF report in German with a short profile of every district. Status: step 1 of 8 done. All 48 small-area series (340,794 values, mostly 2000–2025, all 63 districts) load with one command. First look: rents of existing contracts rose by 38 % citywide from 2011 to 2023, most in Lindenau (+53 %), Reudnitz-Thonberg and Plagwitz (+50 % each), while the population grew by 22 % to 634,000.

</details>

![Grundmiete je Ortsteil: Anstieg von 2011/13 bis 2021/23](results/figures/mieten_2011_2023.png)

## Stand

Schritt 1 fertig: **Alle Daten sind offen und mit einem Befehl ladbar.** `python -m stadtentwicklung.daten` holt 48 kleinräumige Reihen des Amts für Statistik und Wahlen und die Grenzen der 63 Ortsteile und macht daraus eine lange Tabelle mit 340.794 Werten (Reihe, Merkmal, Gebiet, Jahr). Die meisten Reihen reichen von 2000 bis 2025 und decken alle 63 Ortsteile ab. Mieten, Einkommen und Zufriedenheit kommen aus der Bürgerumfrage (alle zwei Jahre, 2011 bis 2023) und fehlen in kleinen Ortsteilen öfter: Für den Mietvergleich haben 12 der 63 Ortsteile zu wenige Antworten. Beim Einlesen zu beachten: „-“ heißt in der amtlichen Statistik genau null, „.“ geheim gehalten; manche Merkmale sind durch Einrückung gegliedert, manche Namen enthalten Kommas. Übersicht je Reihe: [Abdeckung](results/tables/abdeckung.csv).

Erster Blick: Die Grundmiete laufender Verträge ist in Leipzig von 2011 bis 2023 um 38 % gestiegen (5,00 auf 6,88 €/m²), am stärksten in Lindenau (+53 %), Reudnitz-Thonberg und Plagwitz (je +50 %; je Ortsteil das Mittel der Umfragen 2011/13 gegen 2021/23). Im selben Zeitraum wuchs die Stadt um 22 % auf 634.000 Einwohner (`python -m stadtentwicklung.ueberblick`).

## Fahrplan

| | Schritt | Stand |
|---|---|---|
| 1 | Daten laden und prüfen: alle kleinräumigen Reihen der Stadt, Ortsteil-Grenzen, Abdeckung je Reihe und Jahr | fertig |
| 2 | Merkmale wählen und aufbereiten: Anteile statt Zählungen, Unsicherheit der Umfragewerte, Lücken | |
| 3 | Karte der Entwicklung: alle Ortsteile und Jahre in einem gemeinsamen Raum (Hauptkomponenten), Wege von 2011 bis heute | |
| 4 | Typen der Entwicklung: Verläufe gruppieren, Steckbrief je Typ | |
| 5 | Zeitmaschine: für jeden Ortsteil der ähnlichste frühere Zustand eines anderen Ortsteils | |
| 6 | Rückblick-Test: nur Daten bis 2016, Vorhersage bis 2023, gegen einfache Grundlinien | |
| 7 | Ausblick: welche Ortsteile als Nächstes unter Druck geraten, mit Unsicherheit; Abgleich mit Plänen der Stadt und Berichten | |
| 8 | Schaubilder und PDF-Bericht mit Lebenslauf aller 63 Ortsteile | |

## Daten

| Was | Quelle | Lizenz |
|---|---|---|
| Kleinräumige Zahlen für Stadt, Stadtbezirke und Ortsteile (rund 50 Reihen) | Stadt Leipzig, Amt für Statistik und Wahlen, über [opendata.leipzig.de](https://opendata.leipzig.de) | dl-de/by-2-0 |
| Grenzen der 63 Ortsteile | Stadt Leipzig, Amt für Statistik und Wahlen | dl-de/by-2-0 |

Daten liegen nicht im Repo, sondern in `data/` (von Git ignoriert) und sind mit einem Befehl neu ladbar.

## Einrichten und loslegen

```bash
conda env create -f environment.yml
conda activate leipzig-stadtentwicklung
python -m stadtentwicklung.daten
```

Nach Änderungen an `environment.yml`: `conda env update -f environment.yml --prune`.

## Aufbau

Die Ordner folgen [Cookiecutter Data Science](https://cookiecutter-data-science.drivendata.org/).

| Ordner | Inhalt |
|---|---|
| `src/stadtentwicklung/` | der Code als Python-Paket, je Schritt ein Modul |
| `notebooks/` | Notebooks zum Nachvollziehen |
| `data/` | Daten (nicht im Repo) |
| `results/` | Abbildungen und Tabellen |
| `tests/` | Tests |

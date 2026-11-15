# Stadtentwicklung in Leipzig: Wie sich die 63 Ortsteile verändern

Plagwitz, Lindenau und Connewitz haben sich in 15 Jahren stark verändert. Welche Viertel sind als Nächstes dran? Das Projekt verfolgt alle 63 Ortsteile mit den offenen kleinräumigen Zahlen des Amts für Statistik und Wahlen über die Jahre: Einwohner und Alter, Umzüge, Mieten, Einkommen, Arbeit. Es ordnet die Entwicklung in typische Verläufe und sucht mit einer „Zeitmaschine“ Ortsteile, die heute so dastehen wie andere vor zehn Jahren. Ob das trägt, zeigt ein Rückblick-Test: Die Methode sieht nur Daten bis zu einem Stichjahr und muss vorhersagen, was in den vier Jahren danach passiert ist (2015 → 2019 und 2019 → 2023). Am Ende steht ein PDF-Bericht für Laien mit einem Lebenslauf jedes Ortsteils. Das Projekt ist unabhängig und nicht im Auftrag der Stadt entstanden.

<details>
<summary>English summary</summary>

How are Leipzig's 63 districts (Ortsteile) changing, and which neighbourhood comes next? The project follows every district through the city's open small-area statistics (population and age, migration, rents, income, employment), places each district's path on a common map of development (principal components), groups typical trajectories and uses a "time machine" to find districts that look today like others did ten years ago. A backtest checks whether this works: the method only sees data up to a cut-off year and has to predict the following four years (2015 → 2019 and 2019 → 2023). The result is a plain-language PDF report in German with a short profile of every district. Status: steps 1 to 5 of 8 done. All 48 small-area series (340,794 values, mostly 2000–2025, all 63 districts) load with one command. First look: rents of existing contracts rose by 38 % citywide from 2011 to 2023, most in Lindenau (+53 %), Reudnitz-Thonberg and Plagwitz (+50 % each), while the population grew by 22 % to 634,000. Step 2 builds 13 indicators per district and survey year (2011–2023). The five survey-based ones (roughly 65 answers per district) are smoothed over time and towards the city district (small area estimation with a Gaussian process) and carry honest error bands: 91–95 % of held-out survey values fall inside the 95 % band. Step 3 condenses them into a common map (principal components, 74 % of the variance on two axes: "high turnover vs. settled" and "pricier, more academic vs. simpler"). Inner districts move up (most: Neustadt-Neuschönefeld, Lindenau, Reudnitz-Thonberg, Altlindenau), the outskirts fall behind: 25 of the 31 districts more than 5 km from the centre lost ground relative to the city. Step 4 groups the districts into six types of development (Ward clustering on start position and change; 92 % of assignments survive re-clustering with survey noise): rapid upgrading (5 districts), catching up (15), already up (9), inner city building boom (3), prefab estates in transition (7) and quiet residential areas (24). Step 5, the time machine, finds for every district today the most similar other district ten years earlier; upgrading appears to travel through the east of Leipzig (Volkmarsdorf today ≈ Neustadt-Neuschönefeld 2011/13, Anger-Crottendorf ≈ Reudnitz-Thonberg, Schönefeld-Abtnaundorf ≈ Anger-Crottendorf).

</details>

![Aufwertung je Ortsteil von 2011/13 bis 2021/23: Karte und stärkste Veränderungen](results/figures/karte_entwicklung.png)

## Stand

Schritt 1 fertig: **Alle Daten sind offen und mit einem Befehl ladbar.** `python -m stadtentwicklung.daten` holt 48 kleinräumige Reihen des Amts für Statistik und Wahlen und die Grenzen der 63 Ortsteile und macht daraus eine lange Tabelle mit 340.794 Werten (Reihe, Merkmal, Gebiet, Jahr). Die meisten Reihen reichen von 2000 bis 2025 und decken alle 63 Ortsteile ab. Mieten, Einkommen und Zufriedenheit kommen aus der Bürgerumfrage (alle zwei Jahre, 2011 bis 2023) und fehlen in kleinen Ortsteilen öfter: Für den Mietvergleich haben 12 der 63 Ortsteile zu wenige Antworten. Beim Einlesen zu beachten: „-“ heißt in der amtlichen Statistik genau null, „.“ geheim gehalten; manche Merkmale sind durch Einrückung gegliedert, manche Namen enthalten Kommas. Übersicht je Reihe: [Abdeckung](results/tables/abdeckung.csv).

Erster Blick: Die Grundmiete laufender Verträge ist in Leipzig von 2011 bis 2023 um 38 % gestiegen (5,00 auf 6,88 €/m²), am stärksten in Lindenau (+53 %), Reudnitz-Thonberg und Plagwitz (je +50 %; je Ortsteil das Mittel der Umfragen 2011/13 gegen 2021/23). Im selben Zeitraum wuchs die Stadt um 22 % auf 634.000 Einwohner (`python -m stadtentwicklung.ueberblick`).

![Grundmiete je Ortsteil: Anstieg von 2011/13 bis 2021/23](results/figures/mieten_2011_2023.png)

Schritt 2 fertig: **13 Merkmale je Ortsteil und Umfragejahr, Umfragewerte mit ehrlicher Fehlerspanne.** `python -m stadtentwicklung.merkmale` macht daraus eine Tabelle: 63 Ortsteile × 7 Umfragejahre (2011 bis 2023) × 13 Merkmale aus fünf Themen. Das sind Bevölkerung (Wachstum, Alter, Kinder, Haushalte mit einer Person, Migrationshintergrund), Bewegung (Zuzüge, Neubau), soziale Lage (SGB-II-Quote, Beschäftigte), Wohnen (Grundmiete, Umzugsabsicht) sowie Bildung und Einkommen. Es zählen Anteile statt Zählungen, Geld steht relativ zur Stadt (Leipzig = 100). Was geprüft und verworfen wurde, steht mit Grund im [Steckbrief der Merkmale](results/tables/merkmale.csv).

Die fünf Merkmale aus der Bürgerumfrage sind Stichproben mit geschätzt rund 65 Antworten je Ortsteil und schwanken von Umfrage zu Umfrage stark (Hochschulabschluss: ± 7 Prozentpunkte). Das Rauschen ist in kleinen und großen Ortsteilen gleich groß und lässt sich über die Zeit vom echten Wandel trennen: Echte Unterschiede wiederholen sich in den nächsten Umfragen, Rauschen nicht. Danach wird jeder Wert geglättet, gestützt auf die anderen Jahre und den Stadtbezirk (Small Area Estimation), und bekommt eine Fehlerspanne. Gegenprobe: Lässt man einzelne Umfragewerte weg und schätzt sie aus den übrigen, liegen 91 bis 95 % in der 95-%-Spanne.

Zwei Funde dabei. Erstens unterscheidet sich die Mietbelastung zwischen Nachbar-Ortsteilen kaum mehr, als das Rauschen erklärt, und fliegt deshalb raus. Zweitens liegen die Ortsteilwerte zu Bildung und Einkommen ab 2015 im Mittel deutlich über dem Stadtwert (Hochschulabschluss 2015: 40 statt 24 %), wahrscheinlich weil nur der Stadtwert hochgerechnet ist. Sie werden deshalb je Jahr auf den Stadtwert geeicht. Mit `--bis 2015` rechnet alles nur mit Daten bis 2015, für den Rückblick-Test.

![Umfragewerte vor und nach dem Glätten](results/figures/umfrage_glaettung.png)

Schritt 3 fertig: **Eine gemeinsame Karte für alle Ortsteile und Jahre.** `python -m stadtentwicklung.karte` verdichtet die 13 Merkmale zu Hauptkomponenten. Jedes Jahr ist auf Leipzig im Schnitt zentriert (gewichtet nach Einwohnern). Wer sich auf der Karte bewegt, verändert sich also anders als die Stadt. Jedes der fünf Themen zählt gleich viel. Zuzüge und Neubau werden logarithmisch gerechnet und Extremwerte gekappt, damit Einzelereignisse wie eine große Unterkunft (Mockau-Nord 2023: 64 Zuzüge je 100 Einwohner) die Karte nicht allein bestimmen. Zwei Achsen zeigen 74 % der Unterschiede:

- **Achse 1, Kommen und Gehen (42 %):** viele Zuzüge, Umzugsabsicht, Haushalte mit einer Person, Migrationshintergrund und SGB II stehen gegen viele Beschäftigte, höheres Einkommen und höheres Alter.
- **Achse 2, Aufwertung (31 %):** hohe Grundmiete, Hochschulabschluss und Einkommen stehen gegen SGB II und höheres Alter.

Die Fehlerspanne der Umfragewerte wird auf die Achsen übertragen ([Ladungen](results/tables/karte_ladungen.csv), [Wege aller Ortsteile](results/tables/karte_wege.csv)). Die Abbildung oben zeigt Achse 2 als **Aufwertungs-Index**: Wie hat sich ein Ortsteil von 2011/13 bis 2021/23 gegenüber Leipzig verändert? Das innere Leipzig zieht nach oben, der Stadtrand fällt zurück. Von den 31 Ortsteilen, die mehr als 5 km vom Zentrum entfernt liegen, fallen 25 zurück, innerhalb von 5 km nur 13 von 32. Am stärksten nach oben ziehen Neustadt-Neuschönefeld, Lindenau, Reudnitz-Thonberg und Altlindenau (je etwa +0,9, gleichauf), alle zugleich weg vom Kommen und Gehen hin zu mehr Sesshaftigkeit. Am stärksten zurück fallen Heiterblick, Dölitz-Dösen, Miltitz, Baalsdorf und Grünau-Ost. Die Unsicherheit einer Veränderung liegt bei etwa ± 0,2 (95 %).

Schritt 4 fertig: **Sechs Typen der Entwicklung.** `python -m stadtentwicklung.typen` fasst Ortsteile mit ähnlicher Lage 2011/13 und ähnlicher Veränderung bis 2021/23 zusammen. Grundlage sind die drei Achsen aus Schritt 3, gruppiert nach Ward. Ab fünf Typen sind sich Ward und k-Means weitgehend einig, bei sechs trennt sich die Innenstadt mit Bauboom ab. Benannt wird jeder Typ über einen Ankerort, damit die Namen nicht an zufälligen Gruppennummern hängen. Wie sicher eine Zuordnung ist, prüft eine Gegenprobe: Die Lage wird 300-mal im Rahmen der Unsicherheit der Umfragewerte verwackelt und neu gruppiert. Im Mittel bleiben 92 % der Ortsteile in ihrem Typ, nur Lößnig, Mockau-Süd und Sellerhausen-Stünz liegen unter 70 % ([Typ je Ortsteil](results/tables/typen_ortsteile.csv), [Steckbriefe](results/tables/typen_steckbriefe.csv)).

| Typ | Ortsteile | kennzeichnend (Median 2011/13 → 2021/23) |
|---|---|---|
| Schnelle Aufwertung | 5, z. B. Lindenau, Neustadt-Neuschönefeld | SGB-II-Quote 30 → 12 %, Grundmiete 96 → 104 (Leipzig = 100) |
| Aufholende Mitte | 15, z. B. Stötteritz, Leutzsch, Connewitz | SGB-II-Quote 24 → 13 %, Hochschulabschluss 19 → 25 % |
| Schon oben | 9, z. B. Schleußig, Südvorstadt, Plagwitz | Grundmiete 108 → 111, hoch gestartet und oben geblieben |
| Innenstadt im Bauboom | 3, Zentrum, Zentrum-Ost, Zentrum-Südost | Neubau 0,5 → 11 je 100 Wohnungen |
| Plattenbau im Umbruch | 7, z. B. Grünau, Paunsdorf, Mockau-Nord | Migrationshintergrund 7 → 23 %, Grundmiete fällt relativ |
| Ruhige Wohnlagen | 24, vor allem am Stadtrand | Durchschnittsalter steigt, Grundmiete 102 → 99 |

![Sechs Typen der Entwicklung auf je einer kleinen Leipzig-Karte](results/figures/typen_entwicklung.png)

Schritt 5 fertig: **Die Zeitmaschine.** `python -m stadtentwicklung.zeitmaschine` vergleicht jeden Ortsteil heute (2021/23) mit allen anderen Ortsteilen vor zehn Jahren (2011/13). Gemessen wird in demselben Raum wie Karte und Typen, also über 13 Merkmale relativ zu Leipzig. Der ähnlichste frühere Zustand ist der Zwilling. Was danach im Zwilling passiert ist, ist ein Hinweis, keine Vorhersage. Ob solche Hinweise taugen, prüft Schritt 6. Ein Paar gilt als klar, wenn es ähnlicher ist als 80 % aller Ortsteil-Paare und derselbe Zwilling in mindestens 70 % der verwackelten Läufe herauskommt. Das trifft auf 32 von 63 Ortsteilen zu ([alle Paare](results/tables/zeitmaschine.csv)).

Die Aufwertung scheint durch den Leipziger Osten zu wandern. Volkmarsdorf steht heute da wie Neustadt-Neuschönefeld 2011/13, Neustadt-Neuschönefeld wie Lindenau, Anger-Crottendorf wie Reudnitz-Thonberg und Schönefeld-Abtnaundorf wie Anger-Crottendorf. In allen vier Zwillingen hat sich die SGB-II-Quote danach etwa halbiert. Lindenau, Altlindenau und Reudnitz-Thonberg gleichen heute Connewitz 2011/13, und dort hat sich danach kaum noch etwas verschoben.

![Zeitmaschine: sechs Ortsteile und ihre Zwillinge vor zehn Jahren](results/figures/zeitmaschine.png)

Schritt 6 fertig: **Der Rückblick-Test.** `python -m stadtentwicklung.rueckblick` gibt jedem Verfahren nur die Daten bis zu einem Stichjahr (2015 oder 2019), aufbereitet wie in Schritt 2, aber ohne ein späteres Jahr. Daraus sagt es vorher, wie stark jeder Ortsteil in den vier Jahren danach aufwertet. Die Zeitmaschine (drei Zwillinge, vor dem Test festgelegt) tritt gegen drei einfache Regeln an: Nichts ändert sich, der Trend der letzten vier Jahre geht weiter, oder der Ortsteil macht, was seine Nachbarn gemacht haben. Gemessen wird, wie gut die Reihenfolge aller 63 Ortsteile stimmt (Rangkorrelation, 90-%-Spanne durch Ziehen mit Zurücklegen) und wie viele der zehn vorne gesehenen Ortsteile wirklich unter den zehn stärksten waren ([Kennzahlen](results/tables/rueckblick.csv), [je Ortsteil](results/tables/rueckblick_ortsteile.csv)).

Die Zeitmaschine besteht nur zur Hälfte. Für 2019 → 2023 trifft sie die Reihenfolge besser als jede einfache Regel (0,38 gegenüber höchstens 0,14; in 92 % der Ziehungen vorn). Für 2015 → 2019 hat sie keine Aussagekraft (−0,01). Damals konnte sie nur Zwillinge aus 2011 nutzen. Volkmarsdorf und Anger-Crottendorf sah sie in beiden Tests vorne, beide haben sich bisher aber kaum bewegt. In beiden Tests liegen 3 ihrer 10 Tipps richtig (gewürfelt: 1,6). Etwa die Hälfte der echten Veränderung in vier Jahren ist Messrauschen der Bürgerumfrage, mehr als rund 0,7 kann deshalb kein Verfahren erreichen. Der Ausblick in Schritt 7 ist darum ein vorsichtiger Hinweis, keine Vorhersage.

![Rückblick-Test: Tipp der Zeitmaschine und echte Aufwertung, 2015 → 2019 und 2019 → 2023](results/figures/rueckblick.png)

Schritt 7 fertig: **Das Lagebild: Wo es seit 2023 vermutlich aufwertet.** Die Umfragewerte reichen nur bis 2023, und geprüft ist der Schritt über vier Jahre. Der Ausblick schätzt deshalb, was 2023 bis 2027 vermutlich passiert, also eher, was gerade läuft, als was kommt. `python -m stadtentwicklung.ausblick` lässt dafür die Zeitmaschine mit allen Daten bis 2023 laufen. Für jeden Ortsteil zeigt sie, was in seinen drei ähnlichsten Zwillingen (Stand 2011 bis 2019) in den vier Jahren danach passiert ist. Wie sicher ein Hinweis ist, zeigen 300 Läufe, in denen die Umfragewerte im Rahmen ihrer Unsicherheit verwackelt werden. Gezählt wird, wie oft ein Ortsteil dabei unter den zehn stärksten Hinweisen landet ([alle Ortsteile](results/tables/ausblick.csv)). „Aufwertung“ heißt hier: Die Zusammensetzung verschiebt sich zu höheren Mieten, mehr Hochschulabschlüssen und weniger SGB II. Ob Menschen verdrängt werden, zeigen diese Daten nicht.

Die stärksten Hinweise zeigen wieder auf den Leipziger Osten: Volkmarsdorf (in 98 % der Läufe unter den zehn stärksten), Neustadt-Neuschönefeld (97 %), Anger-Crottendorf (86 %) und Schönefeld-Abtnaundorf (79 %). 6 der 10 stärksten Hinweise liegen ganz oder teilweise in einem [sozialen Erhaltungsgebiet](https://www.leipzig.de/leipzig-strategie/stadtentwicklung/stadterneuerung/soziale-erhaltungssatzungen/die-gebiete) der Stadt. Zufällig wären es etwa 2 (p = 0,003). Schönefeld kam erst 2025 dazu, nach dem Ende unserer Daten. Unabhängig ist dieser Abgleich nicht, denn die Stadt prüft ihre Gebiete teils mit denselben Daten. Die Erhaltungsgebiete im Westen (Lindenau, Plagwitz, Connewitz) haben schwache Hinweise, weil sie schon oben angekommen sind. Nicht auf der Liste der Stadt steht Mockau-Süd (54 %), das heute weit unter dem Leipziger Schnitt liegt. Vorsicht bei Volkmarsdorf, Anger-Crottendorf und Schönefeld-Abtnaundorf: Die Zeitmaschine sah sie schon 2015 und 2019 vorne, aufgewertet haben sie seitdem aber nur langsam. Das passt zu Stimmen aus dem Viertel, nach denen der Druck im Osten „erst allmählich“ entsteht ([L-IZ, Januar 2022](https://www.l-iz.de/politik/leipzig/2022/01/das-viertel-waechst-die-mieten-steigen-mit-zuzug-neubau-und-sanierung-geht-auch-verdraengung-einher-427212)).

**Erste Prüfung bis 2025.** Die SGB-II-Quote gibt es schon bis 2025. Bei 8 der 10 stärksten Hinweise ist sie 2023 → 2025 schneller gesunken als in Leipzig, bei den übrigen Ortsteilen nur bei 43 %. Gemessen wird relativ, denn in Prozentpunkten fällt sie schon rechnerisch dort stärker, wo sie hoch ist. Die Reihenfolge trifft mit 0,30 (90-%-Spanne 0,05 bis 0,52) besser als zwei einfache Regeln: „sie fällt, wo sie hoch ist“ (0,16) und „sie fällt weiter, wo sie schon gefallen ist“ (−0,01). Volkmarsdorf bewegt sich jetzt: 26 → 22 %. Die SGB-II-Quote ist nur ein Teil des Aufwertungs-Index, und 6 kleine Ortsteile haben keine Werte. Die Schätzung ist am 15.11.2026 im Repo festgehalten, bevor die Umfragewerte für 2025 erschienen sind. Sobald es sie gibt, prüft derselbe Befehl die ganze Schätzung.

![Lagebild: wo es seit 2023 vermutlich aufwertet, erste Prüfung mit der SGB-II-Quote bis 2025, soziale Erhaltungsgebiete der Stadt](results/figures/ausblick.png)

Schritt 8 im Entwurf: **Der Bericht.** `python -m stadtentwicklung.bericht <ziel.pdf>` druckt 22 Seiten über Chrome: Titelblatt der Reihe „Leipzig in Daten“, Inhalt und Impressum, das Wichtigste auf einer Seite, je Schritt eine Seite mit Abbildung, den Abgleich mit den Erhaltungsgebieten, die drei Prüfungen des Lagebilds, Grenzen, Technik und den Lebenslauf aller 63 Ortsteile. Die Abbildungen entstehen dafür ein zweites Mal in Berichtsfassung (`--abbildungen`). Das Titelbild ist eine Luftaufnahme des Völkerschlachtdenkmals von Wikimedia Commons (RealPixelStreet, CC BY-SA 4.0); `python -m stadtentwicklung.titelbild` lädt das Original und setzt es per Code in warmes Abendlicht.

## Fahrplan

| | Schritt | Stand |
|---|---|---|
| 1 | Daten laden und prüfen: alle kleinräumigen Reihen der Stadt, Ortsteil-Grenzen, Abdeckung je Reihe und Jahr | fertig |
| 2 | Merkmale wählen und aufbereiten: Anteile statt Zählungen, Unsicherheit der Umfragewerte, Lücken | fertig |
| 3 | Karte der Entwicklung: alle Ortsteile und Jahre in einem gemeinsamen Raum (Hauptkomponenten), Wege von 2011 bis heute | fertig |
| 4 | Typen der Entwicklung: Verläufe gruppieren, Steckbrief je Typ | fertig |
| 5 | Zeitmaschine: für jeden Ortsteil der ähnlichste frühere Zustand eines anderen Ortsteils | fertig |
| 6 | Rückblick-Test: nur Daten bis zum Stichjahr, Vorhersage über vier Jahre (2015 → 2019, 2019 → 2023), gegen einfache Grundlinien | fertig |
| 7 | Lagebild: wo es seit 2023 vermutlich aufwertet, mit Unsicherheit und erster Prüfung bis 2025; Abgleich mit den Erhaltungsgebieten der Stadt | fertig |
| 8 | Schaubilder und PDF-Bericht mit Lebenslauf aller 63 Ortsteile | Entwurf |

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

Danach die Schritte der Reihe nach (`merkmale`, `karte`, `typen`, `zeitmaschine`, `rueckblick`, `ausblick`) und zum Schluss den Bericht:

```bash
python -m stadtentwicklung.bericht "/mnt/c/Users/PC/Desktop/Projekte/Stadtentwicklung/Wandel-der-Ortsteile_Leipzig_2026-11.pdf"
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

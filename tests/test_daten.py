import pandas as pd

from stadtentwicklung.daten import _lesen, _zahl


def test_zahl_liest_dezimalkomma_und_zeichen_der_statistik():
    werte = _zahl(pd.Series(["6,04651162790698", "1896", " 12,5 ", "-", ".", ""]))
    assert werte.iloc[0] == 6.04651162790698
    assert werte.iloc[1] == 1896
    assert werte.iloc[2] == 12.5
    assert werte.iloc[3] == 0  # "-" heißt genau null
    assert werte.iloc[4:].isna().all()  # "." heißt geheim gehalten


def test_lesen_kommas_gliederung_und_wiederholungen(tmp_path):
    zeilen = [
        '"Gebiet","Sachmerkmal","2020","2021"',
        'Zentrum,Land- und Forstwirtschaft, Fischerei,"1","2"',  # Komma ohne Anführungszeichen
        'Zentrum,Einwohner insgesamt,"10","11"',
        'Zentrum,   Männer,"5","5"',
        'Zentrum,      unter 15 Jahre,"1","1"',
        'Zentrum,   Frauen,"5","6"',
        'Zentrum,      unter 15 Jahre,"2","2"',
        'Zentrum,Männer,"4","4"',  # wie im SGB-II-Datensatz: ohne Einrückung ...
        'Zentrum,Frauen,"4","4"',
        'Zentrum,Nichterwerbsfähige,"3","3"',
        'Zentrum,Männer,"1","1"',  # ... und dieselben Namen noch einmal
        'Zentrum,Frauen,"2","2"',
    ]
    datei = tmp_path / "reihe.csv"
    datei.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    merkmale = list(_lesen(datei).Sachmerkmal)
    assert merkmale[0] == "Land- und Forstwirtschaft, Fischerei"
    assert "Einwohner insgesamt › Männer › unter 15 Jahre" in merkmale
    assert "Einwohner insgesamt › Frauen › unter 15 Jahre" in merkmale
    assert merkmale[-2:] == ["Männer (Nichterwerbsfähige)", "Frauen (Nichterwerbsfähige)"]
    assert len(set(merkmale)) == len(merkmale)

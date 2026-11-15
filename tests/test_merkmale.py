import numpy as np
import pandas as pd

from stadtentwicklung.merkmale import Rauschen, eichen, glaetten, nachbarn, rauschen_schaetzen


def test_nachbarn_zaehlt_den_ortsteil_selbst_nicht_mit():
    jahre = [2011, 2013, 2015]
    y = pd.DataFrame([[10.0] * 3, [20.0] * 3, [30.0] * 3, [99.0] * 3], index=list("abcd"),
                     columns=jahre)
    ew = pd.DataFrame([[1000.0] * 3, [1000.0] * 3, [2000.0] * 3, [500.0] * 3], index=list("abcd"),
                      columns=jahre)
    b = nachbarn(y, ew, ["Ost", "Ost", "Ost", "West"])
    assert np.allclose(b.loc["a"], (20 * 1000 + 30 * 2000) / 3000)
    assert np.allclose(b.loc["c"], 15)
    assert b.loc["d"].isna().all()  # allein im Stadtbezirk: kein Vergleichswert


def test_eichen_trifft_den_stadtwert():
    y = pd.DataFrame({2015: [40.0, 20.0, np.nan], 2017: [50.0, 30.0, 10.0]}, index=list("abc"))
    ew = pd.DataFrame({2015: [100.0, 300.0, 50.0], 2017: [100.0, 300.0, 100.0]}, index=list("abc"))
    stadt = pd.Series({2015: 20.0, 2017: 25.0})
    geeicht, faktoren = eichen(y, ew, stadt)
    mittel = (geeicht * ew).sum() / ew.where(y.notna()).sum()
    assert np.allclose(mittel, stadt)
    assert faktoren[2015] == round(20 / 25, 3)


def test_rauschen_schaetzen_trennt_echtes_und_rauschen():
    zufall = np.random.default_rng(1)
    echt = zufall.normal(0, 4, (2000, 1)) * np.ones((1, 7))  # dauerhafte Abweichung, Varianz 16
    u = pd.DataFrame(echt + zufall.normal(0, 2, (2000, 7)))  # Rauschen mit Varianz 4
    r = rauschen_schaetzen(u)
    assert abs(r.rauschen - 4) < 0.4
    assert abs(r.streuung - 16) < 1.5
    assert r.laenge > 5  # dauerhaft: Umfragen bleiben sich lange ähnlich


def test_glaetten_fuellt_luecken_mit_groesserer_unsicherheit():
    r = Rauschen(rauschen=4.0, streuung=16.0, laenge=3.0)
    y = np.array([5.0, 6.0, np.nan, 7.0, 6.0])
    wert, se = glaetten(y, r)
    assert np.isfinite(wert).all()
    assert 4 < wert[2] < 8
    assert se[2] > se[1]
    leer, se_leer = glaetten(np.full(3, np.nan), r)
    assert np.allclose(leer, 0) and np.allclose(se_leer, 4)  # ohne Umfrage: Stadtbezirk, volle Streuung

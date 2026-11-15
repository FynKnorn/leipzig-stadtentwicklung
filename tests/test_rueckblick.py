import numpy as np
import pandas as pd
import pytest

from stadtentwicklung.rueckblick import frueher_zwillinge, treffer, vorhersagen


def raum(werte: dict) -> pd.DataFrame:
    """werte: {(gebiet, jahr): x} → eine Spalte x mit Index (gebiet, jahr)."""
    index = pd.MultiIndex.from_tuples(list(werte), names=["gebiet", "jahr"])
    return pd.DataFrame({"x": list(werte.values())}, index=index, dtype=float)


def test_zwillinge_nur_aus_der_vergangenheit_und_nie_man_selbst():
    z = raum({("a", 2011): 0, ("a", 2013): 5, ("a", 2015): 5,
              ("b", 2011): 4, ("b", 2013): 5, ("b", 2015): 6,
              ("c", 2011): 9, ("c", 2013): 5, ("c", 2015): 9})
    jetzt = z.xs(2015, level="jahr")
    zw, schritt = frueher_zwillinge(jetzt, z, 2015, anzahl=1)
    # 2013 läge näher, aber 2013 + 4 = 2017 liegt nach dem Stichjahr; a 2011 wäre für a selbst am nächsten
    assert zw.loc["a", "zwilling_1"] == "b 2011"
    assert schritt.loc["a", "x"] == 2  # b: 4 → 6
    assert zw.loc["b", "zwilling_1"] == "a 2011" or zw.loc["b", "zwilling_1"] == "c 2011"


def test_vorhersage_lehnt_daten_aus_der_zukunft_ab():
    z = raum({("a", 2011): 0, ("a", 2015): 1, ("a", 2019): 2,
              ("b", 2011): 1, ("b", 2015): 1, ("b", 2019): 1})
    with pytest.raises(AssertionError):
        vorhersagen(z, 2015, {"a": ["b"], "b": ["a"]})


def test_trend_und_nachbarn():
    z = raum({("a", 2011): 0, ("a", 2015): 1, ("b", 2011): 1, ("b", 2015): 4})
    schritte, _ = vorhersagen(z, 2015, {"a": ["b"], "b": ["a"]})
    assert schritte["Trend"].loc["a", "x"] == 1
    assert schritte["Nachbarn"].loc["a", "x"] == 3  # was b in den vier Jahren gemacht hat
    assert (schritte["Keine Veränderung"].x == 0).all()


def test_treffer_zaehlt_gemeinsame_spitze():
    wahr = pd.Series([5, 4, 3, 2, 1.0], index=list("abcde"))
    assert treffer(pd.Series([1, 9, 8, 0, 0.0], index=list("abcde")), wahr, top=2) == 1
    assert np.isclose(treffer(pd.Series(0.0, index=list("abcde")), wahr, top=2), 4 / 5)

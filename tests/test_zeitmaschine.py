import numpy as np
import pandas as pd

from stadtentwicklung.zeitmaschine import abstaende, fenster, zwillinge


def test_fenster_mittelt_je_ortsteil():
    index = pd.MultiIndex.from_tuples([("a", 2011), ("a", 2013), ("a", 2023)], names=["gebiet", "jahr"])
    werte = pd.DataFrame({"x": [1.0, 3.0, 10.0]}, index=index)
    assert fenster(werte, [2011, 2013]).loc["a", "x"] == 2


def test_kein_ortsteil_ist_sein_eigener_zwilling():
    heute = pd.DataFrame({"x": [0.0, 5.0, 9.0]}, index=["a", "b", "c"])
    frueher = pd.DataFrame({"x": [0.0, 4.0, 10.0]}, index=["a", "b", "c"])
    d = abstaende(heute, frueher)
    assert np.isinf(d.loc["a", "a"])
    z = zwillinge(d, anzahl=2)
    assert z.loc["a", "zwilling_1"] == "b"  # a selbst (Abstand 0) zählt nicht
    assert z.loc["b", "zwilling_1"] == "a" and z.loc["b", "abstand_1"] == 5
    assert z.loc["c", "zwilling_1"] == "b" and z.loc["c", "zwilling_2"] == "a"

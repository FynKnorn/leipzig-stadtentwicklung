import numpy as np
import pandas as pd
import pytest

from stadtentwicklung import typen


def test_angleichen_findet_vertauschte_nummern_wieder():
    alt = np.array([1, 1, 2, 2, 3, 3])
    neu = np.array([3, 3, 1, 1, 2, 2])  # dieselben Gruppen, andere Nummern
    assert (typen.angleichen(neu, alt) == alt).all()


def test_lage_nimmt_mittel_aus_zwei_jahren_an_beiden_enden():
    punkte = pd.DataFrame({"gebiet": ["a"] * 4, "jahr": [2011, 2013, 2021, 2023],
                           "achse_1": [0.0, 2.0, 4.0, 6.0], "achse_2": [1.0] * 4,
                           "achse_3": [0.0, 0.0, 0.0, 2.0]})
    x = typen.lage(punkte).loc["a"]
    assert x.start_achse_1 == 1 and x.schritt_achse_1 == 4
    assert x.schritt_achse_2 == 0 and x.schritt_achse_3 == 1


def test_benennen_meldet_zwei_ankerorte_im_selben_typ(monkeypatch):
    monkeypatch.setattr(typen, "TYPEN", {"A": ("x", "", []), "B": ("y", "", [])})
    assert list(typen.benennen(pd.Series({"x": 1, "y": 2}))) == ["A", "B"]
    with pytest.raises(ValueError):
        typen.benennen(pd.Series({"x": 1, "y": 1}))

import numpy as np
import pandas as pd

from stadtentwicklung.karte import gewichte, standardisieren, wege


def test_standardisieren_zentriert_jedes_jahr_auf_leipzig_im_schnitt():
    index = pd.MultiIndex.from_product([["a", "b", "c"], [2011, 2013]], names=["gebiet", "jahr"])
    werte = pd.DataFrame({"zuzug": [5, 6, 10, 12, 20, 30], "alter": [40, 41, 45, 44, 50, 52],
                          "neubau": [0, 1, 2, 3, 1, 0]}, index=index, dtype=float)
    ew = pd.Series([100, 100, 300, 300, 100, 100], index=index, dtype=float)
    z, _ = standardisieren(werte, ew)
    for jahr in [2011, 2013]:
        teil = z.xs(jahr, level="jahr")
        g = ew.xs(jahr, level="jahr")
        assert np.allclose((teil.mul(g, axis=0)).sum() / g.sum(), 0)


def test_gewichte_geben_jedem_thema_dieselbe_varianz():
    w = gewichte(["wachstum", "alter", "kinder", "allein", "migration", "zuzug", "neubau",
                  "miete", "umzug"])
    assert np.isclose((w[["wachstum", "alter", "kinder", "allein", "migration"]] ** 2).sum(), 1)
    assert np.isclose((w[["zuzug", "neubau"]] ** 2).sum(), 1)
    assert np.isclose((w[["miete", "umzug"]] ** 2).sum(), 1)


def test_wege_mitteln_start_und_ende_ueber_zwei_jahre():
    punkte = pd.DataFrame({
        "gebiet": ["a"] * 4, "jahr": [2011, 2013, 2021, 2023],
        "achse_1": [0.0, 2.0, 4.0, 6.0], "achse_2": [0.0, 0.0, 1.0, 3.0],
        "se_1": [0.0] * 4, "se_2": [0.0] * 4,
    })
    w = wege(punkte).loc["a"]
    assert w.achse_1_start == 1 and w.achse_1_ende == 5
    assert w.schritt_2 == 2
    assert np.isclose(w.strecke, np.hypot(4, 2))

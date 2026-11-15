import numpy as np
import pandas as pd

from stadtentwicklung.ausblick import TOP, abgleich, erhaltungsgebiet


def test_abgleich_zaehlt_treffer_und_erwartung():
    n = 20
    ergebnis = pd.DataFrame({"hinweis": np.arange(n, 0, -1.0),
                             "erhaltungsgebiet": [""] * n}, index=[f"o{i}" for i in range(n)])
    ergebnis.iloc[:TOP, 1] = "Gebiet"  # alle zehn vorderen geschützt, sonst keiner
    treffer, erwartet, p = abgleich(ergebnis)
    assert treffer == TOP and np.isclose(erwartet, TOP * TOP / n)
    assert p < 1e-4


def test_ortsteil_in_zwei_gebieten():
    assert erhaltungsgebiet()["Leutzsch"] == "Alt-Lindenau (2020), Leutzsch (2022)"

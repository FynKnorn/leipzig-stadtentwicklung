import numpy as np
from PIL import Image

from stadtentwicklung import titelbild


def test_zuschnitt_hat_das_format_des_titelblatts():
    bild = titelbild.zuschnitt(Image.new("RGB", (4000, 2250), "gray"))
    assert bild.size == (titelbild.BREITE, int(titelbild.BREITE / titelbild.SEITENVERHAELTNIS))


def test_abendlicht_macht_warm_und_nicht_gelb():
    grau = Image.fromarray(np.full((200, 280, 3), 128, dtype=np.uint8))
    a = np.asarray(titelbild.abendlicht(grau)).astype(float)
    unten = a[150:, :, :].reshape(-1, 3).mean(axis=0)  # unterhalb von Himmel und Dunst
    rot, gruen, blau = unten
    assert rot > gruen > blau                    # warm: Rot vor Grün vor Blau
    assert rot - gruen >= 0.3 * (rot - blau)     # orange statt gelb: Grün liegt nicht dicht bei Rot
    assert a.shape == (200, 280, 3)

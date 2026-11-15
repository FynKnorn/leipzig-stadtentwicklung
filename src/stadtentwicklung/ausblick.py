"""Schritt 7: Ausblick. Wo wertet es seit 2023 vermutlich auf, und was zeigen die Zahlen bis 2025?

Die Umfragewerte (Miete, Einkommen, Bildung) reichen nur bis 2023, der getestete Schritt ist vier
Jahre lang: Der Ausblick schätzt also, was 2023–2027 vermutlich passiert, eher eine Lagebild-
Schätzung als eine Vorhersage. Die SGB-II-Quote gibt es schon bis 2025; daran wird der Ausblick
zur Halbzeit geprüft (halbzeit). Festgehalten im Repo am 15.11.2026, bevor die Umfragewerte für
2025 erschienen sind; sobald es sie gibt, prüft derselbe Befehl die ganze Vorhersage.

Dasselbe Verfahren wie im Rückblick-Test (Schritt 6), jetzt mit allen Daten bis 2023: Für jeden
Ortsteil die drei ähnlichsten früheren Zustände anderer Ortsteile (Stand 2011 bis 2019) und ihre
Veränderung in den vier Jahren danach. Der Rückblick-Test hat gezeigt, dass das ein Hinweis ist,
keine Vorhersage: Für 2019 → 2023 traf es die Reihenfolge besser als einfache Regeln, für
2015 → 2019 nicht, und von zehn Tipps lagen jeweils drei richtig. Für 2023 stehen mehr frühere
Zustände zur Wahl (fünf Startjahre statt einem oder drei), wie beim Test, der bestanden wurde.

- Hinweis: vorhergesagte Veränderung auf dem Aufwertungs-Index bis 2027.
- Sicherheit: Die Lage aller Ortsteile wird 300-mal im Rahmen der Unsicherheit der Umfragewerte
  verwackelt; Anteil der Läufe, in denen der Ortsteil unter den zehn mit dem stärksten Hinweis ist.
- Daneben die Lage heute (Index, Grundmiete, SGB-II-Quote): Aufwertung trifft Menschen mit wenig
  Einkommen dort eher, wo es heute noch günstig ist.

    python -m stadtentwicklung.ausblick
"""

import numpy as np
import pandas as pd

from stadtentwicklung import config, daten, karte, merkmale, rueckblick

LAEUFE = 300
TOP = rueckblick.TOP
ERGEBNIS = config.TABLES_DIR / "ausblick.csv"
HEUTE = ["miete", "sgb2", "hochschule"]

# Soziale Erhaltungsgebiete der Stadt (Milieuschutz), Stand 15.11.2026, Ortsteile wie auf
# leipzig.de/leipzig-strategie/stadtentwicklung/stadterneuerung/soziale-erhaltungssatzungen/die-gebiete
# genannt. Die Gebiete decken Ortsteile meist nur teilweise ab. Südvorstadt: Satzung im Februar 2025
# aufgehoben, deshalb nicht dabei.
ERHALTUNGSGEBIETE = {
    "Alt-Lindenau (2020)": ["Altlindenau", "Leutzsch"],
    "Lindenau (2020)": ["Lindenau", "Plagwitz"],
    "Am Lene-Voigt-Park (2020)": ["Reudnitz-Thonberg", "Anger-Crottendorf"],
    "Eisenbahnstraße (2020)": ["Neustadt-Neuschönefeld", "Volkmarsdorf", "Sellerhausen-Stünz"],
    "Connewitz (2020)": ["Connewitz"],
    "Eutritzsch (2020)": ["Eutritzsch"],
    "Plagwitz/Kleinzschocher (2022)": ["Plagwitz", "Kleinzschocher"],
    "Leutzsch (2022)": ["Leutzsch"],
    "Schönefeld (2025)": ["Schönefeld-Abtnaundorf"],
}


def erhaltungsgebiet() -> pd.Series:
    """Je Ortsteil die sozialen Erhaltungsgebiete, die ihn ganz oder teilweise abdecken."""
    gebiete = {}
    for gebiet, ortsteile in ERHALTUNGSGEBIETE.items():
        for ot in ortsteile:
            gebiete.setdefault(ot, []).append(gebiet)
    return pd.Series({ot: ", ".join(g) for ot, g in gebiete.items()}, name="erhaltungsgebiet")


def abgleich(ergebnis: pd.DataFrame) -> tuple[int, float, float]:
    """Wie viele der zehn Ortsteile mit dem stärksten Hinweis liegen in einem sozialen
    Erhaltungsgebiet, wie viele wären es bei zufällig gezogenen zehn, und wie wahrscheinlich ist
    so viel Übereinstimmung durch Zufall (hypergeometrisch)?"""
    from math import comb
    n, k = len(ergebnis), int((ergebnis.erhaltungsgebiet != "").sum())
    treffer = int((ergebnis.nlargest(TOP, "hinweis").erhaltungsgebiet != "").sum())
    p = sum(comb(k, i) * comb(n - k, TOP - i) for i in range(treffer, min(k, TOP) + 1)) / comb(n, TOP)
    return treffer, TOP * k / n, p


def halbzeit(ergebnis: pd.DataFrame, seed: int = 0) -> tuple[pd.DataFrame, dict]:
    """Halbzeit-Prüfung mit der SGB-II-Quote, die es schon bis 2025 gibt. Gemessen wird die
    relative Veränderung 2023 → 2025 gegenüber Leipzig (in Prozentpunkten fiele sie schon rechnerisch
    dort stärker, wo sie hoch ist). Daneben zwei einfache Regeln: Sie fällt dort, wo sie hoch ist
    (Niveau), oder dort, wo sie 2019 → 2023 schon gefallen ist (Trend)."""
    tabelle = pd.read_parquet(daten.TABELLE)
    sgb = merkmale.berechnen(tabelle)["sgb2"]
    stadt = daten.reihe(tabelle, "k04_r04", "SGB-II-Quote", "Stadt").iloc[0]
    jahre = [j for j in sgb.columns if j > 2023]
    ende = max(jahre)
    d = pd.DataFrame({"hinweis": ergebnis.hinweis, "sgb2_2019": sgb[2019], "sgb2_2023": sgb[2023],
                      f"sgb2_{ende}": sgb[ende]}).dropna()
    d["sgb2_relativ"] = 100 * (np.log(d[f"sgb2_{ende}"] / d.sgb2_2023)
                               - np.log(stadt[ende] / stadt[2023]))
    regeln = {"Zeitmaschine": d.hinweis, "Niveau": d.sgb2_2023,
              "Trend": -(np.log(d.sgb2_2023 / d.sgb2_2019) - np.log(stadt[2023] / stadt[2019]))}
    zufall = np.random.default_rng(seed)
    ziehung = zufall.integers(0, len(d), (rueckblick.ZIEHUNGEN, len(d)))
    wahr = -d.sgb2_relativ.to_numpy()
    rangfolge = {}
    for name, x in regeln.items():
        boot = rueckblick.kennzahlen(x.to_numpy()[ziehung], wahr[ziehung], np.zeros(ziehung.shape))
        rangfolge[name] = (rueckblick.kennzahlen(x.to_numpy(), wahr, np.zeros(len(d)))["rangfolge"],
                           *np.nanquantile(boot["rangfolge"], [0.05, 0.95]))
    vorne = d.hinweis.rank(ascending=False) <= TOP
    zusammen = {"ende": ende, "ortsteile": len(d), "leipzig_2023": stadt[2023],
                f"leipzig_{ende}": stadt[ende],
                "top_schneller": int((d.sgb2_relativ[vorne] < 0).sum()),
                "rest_schneller_anteil": float((d.sgb2_relativ[~vorne] < 0).mean()),
                "top_relativ": float(d.sgb2_relativ[vorne].mean()),
                "rest_relativ": float(d.sgb2_relativ[~vorne].mean()), "rangfolge": rangfolge}
    return d.drop(columns="hinweis"), zusammen


def schon_vorne() -> list[str]:
    """Ortsteile, die die Zeitmaschine in jedem Rückblick-Test unter den zehn stärksten Hinweisen
    hatte, die aber nie unter den zehn stärksten echten Aufwertungen waren."""
    o = pd.read_csv(rueckblick.ORTSTEILE, index_col=0)
    tipps = [set(t.Zeitmaschine.nlargest(TOP).index) for _, t in o.groupby("stichjahr")]
    echt = set().union(*[set(t.wirklich.nlargest(TOP).index) for _, t in o.groupby("stichjahr")])
    return sorted(set.intersection(*tipps) - echt)


def abbildung(ergebnis: pd.DataFrame, pruefung: dict):
    """Links: Leipzig-Karte nach Hinweis 2023–2027, Ortsteile mit sozialem Erhaltungsgebiet
    umrandet. Rechts: die zehn stärksten Hinweise mit Sicherheit und der Halbzeit-Prüfung
    (SGB-II-Quote 2023 → 2025)."""
    import geopandas as gpd
    import matplotlib.pyplot as plt
    from matplotlib.colorbar import ColorbarBase
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.lines import Line2D

    from stadtentwicklung import daten, plots, ueberblick

    top = ergebnis.nlargest(TOP, "hinweis")
    treffer, erwartet, _ = abgleich(ergebnis)
    vorne = schon_vorne()
    ende = pruefung["ende"]
    karte_ot = daten.ortsteile()
    karte_ot["hinweis"] = karte_ot.name.map(ergebnis.hinweis)
    geschuetzt = karte_ot[karte_ot.name.map(ergebnis.erhaltungsgebiet) != ""]

    plots.use_style()
    fig = plt.figure(figsize=(12.5, 9.2))
    kopf = plots.title_block(
        fig, f"Lagebild: Wo es seit 2023 vermutlich aufwertet, mit erster Prüfung bis {ende}",
        "Die Hinweise zeigen nach Osten, dort sinkt die SGB-II-Quote schneller als in Leipzig",
        "Die Umfragewerte reichen nur bis 2023. Die Zeitmaschine schätzt daraus, wo die "
        "Aufwertung 2023 bis 2027 vermutlich ankommt, also was gerade passiert. Die SGB-II-Quote "
        f"gibt es schon bis {ende}: eine erste Prüfung. Umrandet: Ortsteile ganz oder teilweise in "
        "einem sozialen Erhaltungsgebiet der Stadt (Milieuschutz).", width=95)
    plots.tiles(fig, [
        (f"{treffer} von {TOP}",
         f"stärksten Hinweisen liegen in einem Erhaltungsgebiet (zufällig: {plots.de(erwartet)})"),
        (f"{pruefung['top_schneller']} von {TOP}",
         f"SGB II bis {ende} schneller gesunken als Leipzig (Rest: "
         f"{plots.de(100 * pruefung['rest_schneller_anteil'])} %)"),
        (plots.de(pruefung["rangfolge"]["Zeitmaschine"][0], 2),
         f"Reihenfolge der Halbzeit-Prüfung (einfache Regeln: höchstens "
         f"{plots.de(max(r[0] for n, r in pruefung['rangfolge'].items() if n != 'Zeitmaschine'), 2)})"),
    ], 0.03, kopf - 0.015, 0.94)
    unten_rand = 0.1
    hoehe = kopf - 0.13 - unten_rand

    # --- links: Karte ---
    farben = LinearSegmentedColormap.from_list("hinweis", [plots.ORANGE, "#efede7", plots.BLUE])
    grenze = 0.5
    norm = Normalize(-grenze, grenze)
    ax = fig.add_axes([0.03, unten_rand + 0.03, 0.52, hoehe - 0.03])
    karte_ot.plot(ax=ax, color=[farben(norm(np.clip(v, -grenze, grenze)))
                                for v in karte_ot.hinweis], edgecolor="white", linewidth=0.6)
    gpd.GeoSeries([geschuetzt.union_all()], crs=karte_ot.crs).boundary.plot(
        ax=ax, color=plots.INK, linewidth=1.4)
    rang = {name: i for i, name in enumerate(top.index, start=1)}
    ueberblick.beschriften(ax, karte_ot, top.hinweis, text=lambda name, _: f"{rang[name]}  {name}")
    ax.set_axis_off()
    ax.set_aspect("equal", adjustable="datalim")
    leiste = fig.add_axes([0.07, unten_rand - 0.005, 0.2, 0.011])
    ColorbarBase(leiste, cmap=farben, norm=norm, orientation="horizontal")
    leiste.set_xticks([])
    leiste.set_frame_on(False)
    leiste.text(0, -1.4, "← fällt eher zurück", transform=leiste.transAxes, ha="left", va="top",
                fontsize=8, color=plots.SECONDARY)
    leiste.text(1, -1.4, "wertet eher auf →", transform=leiste.transAxes, ha="right", va="top",
                fontsize=8, color=plots.SECONDARY)
    fig.legend(handles=[Line2D([], [], color=plots.INK, lw=1.4)],
               labels=["Ortsteil mit sozialem Erhaltungsgebiet (ganz oder teilweise)"],
               loc="center left", bbox_to_anchor=(0.3, unten_rand), fontsize=8,
               handlelength=1.6, labelcolor=plots.SECONDARY)

    # --- rechts: Rangliste ---
    bx = fig.add_axes([0.62, unten_rand, 0.35, hoehe])
    bx.set_xlim(0, 1)
    bx.set_ylim(TOP + 0.2, -1.1)
    bx.set_axis_off()
    balken_x, balken_b = 0.47, 0.22
    bx.text(0, -0.9, "Die zehn stärksten Hinweise", fontsize=9, fontweight=600, va="bottom")
    bx.text(balken_x, -0.9, "unter den zehn stärksten\n(von 300 Läufen)", fontsize=7.5,
            color=plots.MUTED, va="bottom", linespacing=1.2)
    bx.text(1, -0.9, f"SGB II 2023 → {ende}\n(Leipzig {plots.de(pruefung['leipzig_2023'])} → "
            f"{plots.de(pruefung[f'leipzig_{ende}'])} %)", fontsize=7.5,
            color=plots.MUTED, va="bottom", ha="right", linespacing=1.2)
    for y, (name, r) in enumerate(top.iterrows()):
        geschuetzt_text = r.erhaltungsgebiet.split(",")[0].strip() if r.erhaltungsgebiet else ""
        bx.text(0, y, str(y + 1), fontsize=9, color=plots.MUTED, va="center")
        bx.text(0.05, y, name + (" *" if name in vorne else ""), fontsize=9.5, fontweight=600,
                va="center", color=plots.INK)
        bx.text(0.05, y + 0.36, f"Erhaltungsgebiet {geschuetzt_text}" if geschuetzt_text
                else "kein Erhaltungsgebiet", fontsize=7.5, va="center",
                color=plots.SECONDARY if geschuetzt_text else plots.MUTED)
        bx.plot([balken_x, balken_x + balken_b], [y, y], color=plots.GRID, lw=6,
                solid_capstyle="round")
        bx.plot([balken_x, balken_x + balken_b * r.top_anteil], [y, y], color=plots.BLUE, lw=6,
                solid_capstyle="round")
        bx.text(balken_x + balken_b + 0.025, y, f"{plots.de(100 * r.top_anteil)} %", fontsize=8.5,
                va="center", color=plots.INK)
        if np.isfinite(r.sgb2_relativ):
            schneller = r.sgb2_relativ < 0  # schneller gesunken als in Leipzig
            bx.text(1, y, f"{plots.de(r.sgb2_2023)} → {plots.de(r[f'sgb2_{ende}'])} %", fontsize=9,
                    va="center", ha="right", fontweight=700 if schneller else 400,
                    color=plots.BLUE if schneller else plots.SECONDARY)
        else:
            bx.text(1, y, "keine Werte", fontsize=8, va="center", ha="right", color=plots.MUTED)
    if vorne:
        bx.text(0, TOP + 0.15, "* schon 2015 und 2019 unter den Tipps, aber beide Male nicht\n"
                "   unter den zehn stärksten Aufwertungen", fontsize=7.5, color=plots.SECONDARY,
                va="top", linespacing=1.35)
    bx.text(1, TOP + 0.15, "blau: schneller gesunken\nals in Leipzig", fontsize=7.5, ha="right",
            color=plots.BLUE, va="top", linespacing=1.35)

    fig.text(0.03, 0.012, config.QUELLE_STATISTIK + " (Bevölkerungsstatistik, Bürgerumfrage, "
             "Arbeitsagentur, Bautätigkeit), Ortsteil-Grenzen; soziale Erhaltungsgebiete: Stadt "
             "Leipzig, leipzig.de (Stand 11/2026); Ausblick: eigene Berechnung", fontsize=7.5,
             color=plots.MUTED)
    return plots.save(fig, "ausblick")


def hinweis(z: pd.DataFrame, stichjahr: int, achse: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    zw, schritt = rueckblick.frueher_zwillinge(z.xs(stichjahr, level="jahr"), z, stichjahr)
    return zw, schritt @ achse


def main() -> None:
    lang = pd.read_parquet(merkmale.MERKMALE_DATEI)
    streuung, achse = rueckblick.massstab(lang)
    z, se = karte.raum(lang, streuung)
    stichjahr = int(z.index.get_level_values("jahr").max())
    zw, h = hinweis(z, stichjahr, achse)

    zufall = np.random.default_rng(0)
    laeufe = []
    for _ in range(LAEUFE):
        wackel = z + zufall.normal(0, 1, z.shape) * se.to_numpy()
        laeufe.append(hinweis(wackel, stichjahr, achse)[1])
    laeufe = pd.DataFrame(laeufe)
    vorne = laeufe.rank(axis=1, ascending=False) <= TOP

    ergebnis = zw[["zwilling_1", "zwilling_2", "zwilling_3"]].copy()
    ergebnis["hinweis"] = h
    ergebnis["hinweis_unten"] = laeufe.quantile(0.05)
    ergebnis["hinweis_oben"] = laeufe.quantile(0.95)
    ergebnis["top_anteil"] = vorne.mean()
    ergebnis["index_heute"] = z.xs(stichjahr, level="jahr") @ achse
    ergebnis["bisher"] = ergebnis.index_heute - z.xs(stichjahr - rueckblick.HORIZONT,
                                                     level="jahr") @ achse
    werte = karte.breit(lang).xs(stichjahr, level="jahr")
    for m in HEUTE:
        ergebnis[f"{m}_heute"] = werte[m]
    ergebnis["erhaltungsgebiet"] = erhaltungsgebiet().reindex(ergebnis.index).fillna("")
    sgb2, pruefung = halbzeit(ergebnis)
    ergebnis = ergebnis.join(sgb2)
    typen = pd.read_csv(config.TABLES_DIR / "typen_ortsteile.csv", index_col=0).typ
    ergebnis.insert(0, "typ", typen.reindex(ergebnis.index))
    ergebnis = ergebnis.sort_values("hinweis", ascending=False)
    config.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    ergebnis.round(3).to_csv(ERGEBNIS)

    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(ergebnis.drop(columns=["zwilling_3", "hinweis_unten", "hinweis_oben"])
              .round(2).head(15).to_string())
    treffer, erwartet, p = abgleich(ergebnis)
    print(f"Erhaltungsgebiete: {treffer} der Top {TOP} (zufällig erwartet {erwartet:.1f}, "
          f"p = {p:.4f})")
    print("schon 2015 und 2019 vorne, nie getroffen:", ", ".join(schon_vorne()))
    print(f"Halbzeit {stichjahr} → {pruefung['ende']} ({pruefung['ortsteile']} Ortsteile mit Werten): "
          f"SGB II schneller gesunken als in Leipzig bei {pruefung['top_schneller']} der Top {TOP}, "
          f"bei den übrigen {100 * pruefung['rest_schneller_anteil']:.0f} %; relativ "
          f"{pruefung['top_relativ']:+.1f} % vs. {pruefung['rest_relativ']:+.1f} %")
    for name, (r, u, o) in pruefung["rangfolge"].items():
        print(f"  Rangfolge {name}: {r:.2f} [{u:.2f}; {o:.2f}]")
    print(ERGEBNIS.relative_to(config.ROOT))
    print(abbildung(ergebnis, pruefung).relative_to(config.ROOT))


if __name__ == "__main__":
    main()

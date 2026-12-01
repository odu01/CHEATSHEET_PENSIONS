#!/usr/bin/env python3
"""odcitaj_boxploty_pomb.py — percentily POMB odčítané z obrázkov boxplotov v reporte RRZ.

Report má boxploty POMB starobných dôchodcov pred a po solidarizácii podľa roku
priznania len ako obrázky zo Staty (hárok `boxploty`), bez čísel. Tento skript ich
z obrázkov odčíta: krabica je 25. – 75. percentil, čiara v nej medián, fúzy 5. a 95.
percentil (legenda obrázka).

    python3 tools/odcitaj_boxploty_pomb.py <report.xlsx>

Zapisuje data/vstup/pomb_boxplot.csv. Plný report ani obrázky sa do repozitára
nedávajú — po novom reporte sa skript spustí znova.

Postup pre každý obrázok „… pred a po solidarizácii, podľa roku priznania-RRRR“:
  1. kalibrácia osi y z popisov osi (rovnomerne po 0,5, najnižší je 0,0):
     hodnota(y) = 0,5 · (y_0 − y) / d, kde y_0 je riadok popisu 0,0 a d rozostup popisov
  2. krabice podľa farby výplne (modrá = pred, červená = po), zľava doprava = roky
     priznania od 2004 po rok stavu
  3. horný a dolný okraj krabice = riadok obrysu tesne nad a pod výplňou, medián =
     najtmavšie riadky vnútri výplne, fúzy = posledný nebiely pixel nad a pod krabicou
     v jej strede

Presnosť: jeden pixel je asi 0,009 POMB; odčítanie je na ±1 pixel, teda ±0,01 POMB.
Kontroly (pri zlyhaní skript skončí chybou):
  • priemerný POMB z reportu (data/rrz_pomb.csv) leží pre každý rok priznania vnútri
    odčítanej krabice — inak je zlá kalibrácia alebo priradenie rokov;
  • ten istý rok priznania odčítaný z obrázkov troch stavov sa líši najviac o 0,03
    (v reporte 11/2026 najviac 0,01).

Pozor: samostatný obrázok „po solidarizácii“ (bez „pred a po“) ukazuje pri dolných
percentiloch nižší POMB než „pred solidarizáciou“ a jeho čiara priemeru (0,92) nesedí
na tabuľky reportu (0,97) — preto sa berie len kombinovaný obrázok.

Obmedzenie: je to odčítanie z grafu, nie export čísel. Presné percentily dá len Stata;
keď ich report začne zapisovať do hárku, tento skript sa nahradí importom.
"""

from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

try:
    import numpy as np
    import openpyxl
    from PIL import Image
except ImportError:
    sys.exit("Chýba numpy, openpyxl alebo Pillow. Nainštaluj: pip install numpy openpyxl pillow")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "vstup" / "pomb_boxplot.csv"
PRVY_ROK = 2004
MODRA, CERVENA = (94, 121, 185), (224, 82, 82)    # výplň krabíc v obrázkoch Staty


def kalibracia(im: np.ndarray) -> tuple[float, float]:
    """Riadok popisu 0,0 a rozostup popisov osi y v pixeloch.

    Vstup:  im (np.ndarray, výška × šírka × 3) — obrázok RGB
    Výstup: (y_0, d) — riadok stredu popisu „0.0“ a vzdialenosť susedných popisov
    Príklad: kalibracia(obrazok) → (295.0, 54.0)
    """
    tmave = (im[:, 36:62].sum(axis=2) < 400).any(axis=1)
    riadky = np.where(tmave)[0]
    zhluky, cur = [], [riadky[0]]
    for y in riadky[1:]:
        if y <= cur[-1] + 1:
            cur.append(y)
        else:
            zhluky.append(cur)
            cur = [y]
    zhluky.append(cur)
    stredy = [(z[0] + z[-1]) / 2 for z in zhluky if len(z) <= 14]
    if len(stredy) < 4:
        sys.exit("Kalibrácia: na osi y sa nenašli aspoň štyri popisy.")
    d = np.diff(stredy)
    if d.max() - d.min() > 2:
        sys.exit(f"Kalibrácia: popisy osi y nie sú rovnomerne (rozostupy {d}).")
    return stredy[-1], float(d.mean())


def krabice(im: np.ndarray, rgb: tuple[int, int, int], y_max: int) -> tuple[np.ndarray, list]:
    """Krabice jednej farby v ploche grafu, zľava doprava.

    Vstup:  im — obrázok; rgb — farba výplne; y_max (int) — spodok plochy grafu
    Výstup: (maska výplne, list (x1, x2) — stĺpce krabice)
    """
    maska = np.all(np.abs(im - np.array(rgb)) < 30, axis=-1)
    maska[y_max:, :] = False                      # legenda pod grafom
    xs = np.where(maska.sum(axis=0) > 5)[0]
    skupiny, cur = [], [xs[0]]
    for x in xs[1:]:
        if x == cur[-1] + 1:
            cur.append(x)
        else:
            skupiny.append(cur)
            cur = [x]
    skupiny.append(cur)
    return maska, [(g[0], g[-1]) for g in skupiny if len(g) >= 4]


def odcitaj(im: np.ndarray, maska: np.ndarray, x1: int, x2: int) -> dict:
    """Riadky piatich percentilov jednej krabice.

    Vstup:  im, maska — obrázok a maska výplne; x1, x2 — stĺpce krabice
    Výstup: dict p05, p25, p50, p75, p95 → riadok v pixeloch (float)
    """
    xc = (x1 + x2) // 2
    # Riadok výplne musí byť zafarbený aspoň z polovice šírky krabice — sivomodrá
    # zarážka fúzu má farbu blízko výplne a pri roku 2016 sa inak zarátala do krabice.
    sirka = x2 - x1 + 1
    plne = np.where(maska[:, x1:x2 + 1].sum(axis=1) >= (sirka + 1) // 2)[0]
    ftop, fbot = int(plne.min()), int(plne.max())
    p75, p25 = ftop - 1, fbot + 1                 # obrys tesne nad a pod výplňou
    jas = im[ftop:fbot + 1, x1 + 2:x2 - 1].sum(axis=2).mean(axis=1)
    p50 = ftop + float(np.where(jas < jas.min() + 60)[0].mean())

    def fuz(y: int, krok: int) -> int:
        posledny, medzera = y, 0
        while 0 < y < im.shape[0] - 1:
            y += krok
            if any(im[y, xc + dx].sum() < 700 for dx in (-1, 0, 1)):
                posledny, medzera = y, 0
            else:
                medzera += 1
                if medzera > 2:
                    break
        return posledny

    return {"p05": fuz(p25, +1), "p25": p25, "p50": p50, "p75": p75, "p95": fuz(p75, -1)}


def obrazky(report: Path) -> list[tuple[int, np.ndarray]]:
    """Obrázky boxplotov POMB pred a po solidarizácii z hárku `boxploty`.

    Vstup:  report — cesta k plnému reportu RRZ
    Výstup: list (rok stavu, obrázok RGB) zoradený podľa roku
    """
    wb = openpyxl.load_workbook(report)
    if "boxploty" not in wb.sheetnames:
        sys.exit("V reporte chýba hárok boxploty.")
    ws = wb["boxploty"]
    nadpisy = []
    for row in ws.iter_rows():
        for c in row:
            m = re.search(r"POMB starobných dôchodcov pred a po solidarizácii.*-(\d{4})\s*$", str(c.value or ""))
            if m:
                nadpisy.append((c.row - 1, c.column - 1, int(m.group(1))))
    out = []
    for img in ws._images:
        r, k = img.anchor._from.row, img.anchor._from.col
        blizky = [(abs(r - nr) + abs(k - nk), rok) for nr, nk, rok in nadpisy if abs(r - nr) <= 3 and abs(k - nk) <= 3]
        if blizky:
            out.append((min(blizky)[1], np.array(Image.open(io.BytesIO(img._data())).convert("RGB")).astype(int)))
    if len(out) != len(nadpisy) or not out:
        sys.exit(f"Hárok boxploty: {len(nadpisy)} nadpisov POMB pred a po, ale {len(out)} obrázkov pri nich.")
    return sorted(out, key=lambda x: x[0])


def main(report: Path) -> None:
    """Odčíta všetky obrázky a zapíše data/vstup/pomb_boxplot.csv.

    Vstup:  report — cesta k plnému reportu RRZ (.xlsx)
    Výstup: žiadny; zapíše CSV rok stavu × druh × rok priznania × miera → p05 … p95 (POMB)
    Príklad: main(Path("Summary_Report_auto.xlsx"))
    """
    with (ROOT / "data" / "rrz_pomb.csv").open(encoding="utf-8") as fh:
        priemery = {(int(r["rok"]), int(r["rok_priznania"]), r["miera"]): float(r["pomb"])
                    for r in csv.DictReader(fh) if r["druh"] == "Starobný"}
    rows = []
    for rok, im in obrazky(report):
        y0, d = kalibracia(im)
        hodnota = lambda y: 0.5 * (y0 - y) / d
        for rgb, miera, mpriem in ((MODRA, "Pred solidarizáciou", "Pred solidarizáciou"),
                                   (CERVENA, "Po solidarizácii", "Priemerný POMB")):
            maska, bx = krabice(im, rgb, int(y0) + 5)
            if len(bx) != rok - PRVY_ROK + 1:
                sys.exit(f"{rok}, {miera}: {len(bx)} krabíc, čaká sa {rok - PRVY_ROK + 1} "
                         f"(roky priznania {PRVY_ROK} – {rok}).")
            for i, (x1, x2) in enumerate(bx):
                rp = PRVY_ROK + i
                p = {k: round(hodnota(v), 3) for k, v in odcitaj(im, maska, x1, x2).items()}
                if not p["p05"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p95"]:
                    sys.exit(f"{rok}, {miera}, {rp}: percentily nie sú vzostupne {p}.")
                priem = priemery.get((rok, rp, mpriem))
                if priem is not None and not p["p25"] <= priem <= p["p75"]:
                    sys.exit(f"{rok}, {miera}, {rp}: priemer z reportu {priem} je mimo krabice "
                             f"{p['p25']} – {p['p75']} — skontroluj kalibráciu.")
                rows.append([rok, "Starobný", rp, miera, p["p05"], p["p25"], p["p50"], p["p75"], p["p95"]])
    # Ten istý rok priznania je na obrázku každého stavu: odčítania sa musia zhodovať
    # (poberatelia medzi stavmi len ubúdajú). Overené: najviac 0,01 POMB.
    podla = {}
    for rok, _, rp, miera, *p in rows:
        podla.setdefault((rp, miera), {})[rok] = p
    for (rp, miera), stavy in podla.items():
        if len(stavy) > 1 and rp < min(stavy):
            hodnoty = list(stavy.values())
            rozdiel = max(abs(a - b) for h in hodnoty for g in hodnoty for a, b in zip(h, g))
            if rozdiel > 0.03:
                sys.exit(f"{miera}, rok priznania {rp}: odčítania z obrázkov rôznych stavov sa "
                         f"líšia o {rozdiel:.3f} POMB — skontroluj odčítanie.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        # druh — filter stránky Mzdové body vyberá druh dôchodku; boxploty sú len pre starobný
        w.writerow(["rok", "druh", "rok_priznania", "miera", "p05", "p25", "p50", "p75", "p95"])
        w.writerows(rows)
    print(f"{OUT.relative_to(ROOT)} — {len(rows)} riadkov")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Použitie: python3 tools/odcitaj_boxploty_pomb.py <report.xlsx>")
    main(Path(sys.argv[1]))

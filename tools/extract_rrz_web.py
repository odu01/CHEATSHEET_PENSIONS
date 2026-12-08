#!/usr/bin/env python3
"""extract_rrz_web.py — z exportu Staty pre web (hárky Web_*) vyrobí overený výťah.

Export vzniká v do-file 03_Export_Web.do podľa zadania docs/STATA_EXPORT_PRE_WEB.md
a nesie len agregáty určené na zverejnenie. Skript skontroluje, že export sedí na
zadanie (hárky, hlavičky, číselníky, hranice dôvernosti, súčty), a skopíruje hárky
s vypočítanými hodnotami do data/zdroj/RRZ_web_agregaty.xlsx, z ktorého číta
tools/import_rrz.py.

    python3 tools/extract_rrz_web.py <export.xlsx>

Kontroly (pri zlyhaní skript skončí chybou s menom hárku a riadku):
  • všetky povinné hárky a presne tie stĺpce, ktoré zadanie predpisuje;
  • kódy dôchodkov, pohlaví, vekových skupín a druhov z číselníka zadania;
  • dôvernosť: priemer len pri počte ≥ 10, percentily len pri počte ≥ 50;
  • percentily vzostupne;
  • muži + ženy = spolu (počet) vo Web_percentily;
  • súčet pásiem vo Web_pasma50 = počet riadku spolu/spolu vo Web_percentily;
  • vo Web_vek_stav_odchody stav + odchody = spolu.

Obmedzenie: zhodu s hárkami manažérskeho reportu (Popisne_statistiky, decily) overuje
až import, lebo report môže byť z iného mesiaca než export.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("Chýba openpyxl. Nainštaluj: pip install openpyxl")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "zdroj" / "RRZ_web_agregaty.xlsx"

PCT19 = [f"p{k:02d}" for k in range(5, 100, 5)]
HARKY = {
    "Web_popis": ["harok", "polozka", "popis"],
    "Web_percentily": ["rok", "stav", "dochodok", "pohlavie", "vek_skupina", "pocet", "priemer", *PCT19],
    "Web_pasma50": ["rok", "stav", "dochodok", "pasmo_od", "pocet"],
    "Web_POMB_percentily": ["rok", "stav", "druh", "rok_priznania", "miera", "pocet", "priemer",
                            "p05", "p25", "p50", "p75", "p95"],
    "Web_vek_stav_odchody": ["rok", "vek", "druh", "pohlavie", "pocet_stav", "pocet_odchody", "pocet_spolu"],
    "Web_ODP_novopriznani_rok": ["rok", "pohlavie", "odp_rokov", "pocet"],
    "Web_novopriznani_mesacne": ["mesiac", "druh", "pocet_novych", "pocet_realne",
                                 "priemer_novych_realne", "priemer_vyplacanych_realne"],
}
DOCHODKY = {"celkovy", "sd_vsetci", "sd_realny", "sd_solo", "psd", "inv_do70", "inv_nad70", "vd", "sir"}
VEKY = {
    "celkovy": ["60-62", "63-64", "65-69", "70-74", "75-79", "80+"],
    "sd_vsetci": ["60-62", "63-64", "65-69", "70-74", "75-79", "80+"],
    "sd_realny": ["60-62", "63-64", "65-69", "70-74", "75-79", "80+"],
    "sd_solo": ["60-62", "63-64", "65-69", "70-74", "75-79", "80+"],
    "psd": ["do 60", "60-62", "63-64"],
    "inv_do70": ["do 40", "40-49", "50-59", "60-64"],
    "inv_nad70": ["do 40", "40-49", "50-59", "60-64"],
    "vd": ["do 60", "60-69", "70-79", "80+"],
    "sir": ["do 15", "15-26"],
}
DRUHY_VEK = {"sd", "psd", "inv_do70", "inv_nad70", "vd", "sir", "cudzina", "vysluhovy"}
DRUHY_NOVO = {"sd", "psd", "inv_do70", "inv_nad70", "vd", "sir"}


def riadky(wb, harok: str) -> list[dict]:
    """Riadky hárku ako slovníky podľa hlavičky; overí hlavičku.

    Vstup:  wb — zošit (openpyxl), harok (str) — názov hárku
    Výstup: list[dict] — riadky bez hlavičky, prázdne riadky vynechané
    Príklad: riadky(wb, "Web_pasma50")[0] → {"rok": 2024, "stav": 202412, …}
    """
    if harok not in wb.sheetnames:
        sys.exit(f"V exporte chýba hárok {harok}.")
    rows = [list(r) for r in wb[harok].iter_rows(values_only=True)]
    head = [str(v).strip() if v is not None else "" for v in rows[0]]
    while head and head[-1] == "":
        head.pop()
    if head != HARKY[harok]:
        sys.exit(f"{harok}: hlavička {head} nesedí na zadanie {HARKY[harok]}.")
    return [dict(zip(head, r)) for r in rows[1:] if any(v is not None for v in r)]


def chyba(harok: str, r: dict, sprava: str) -> None:
    """Ukončí skript so správou o konkrétnom riadku."""
    sys.exit(f"{harok}: {sprava} — riadok {r}")


def skontroluj(wb) -> None:
    """Všetky kontroly z hlavičky modulu.

    Vstup:  wb — zošit exportu
    Výstup: žiadny; pri chybe sys.exit
    """
    P = riadky(wb, "Web_percentily")
    spolu = {}
    for r in P:
        if r["dochodok"] not in DOCHODKY:
            chyba("Web_percentily", r, "neznámy dôchodok")
        if r["pohlavie"] not in ("spolu", "muzi", "zeny"):
            chyba("Web_percentily", r, "neznáme pohlavie")
        if r["vek_skupina"] != "spolu" and (r["pohlavie"] != "spolu"
                                            or r["vek_skupina"] not in VEKY[r["dochodok"]]):
            chyba("Web_percentily", r, "veková skupina mimo zadania")
        n = r["pocet"] or 0
        if r["priemer"] is not None and n < 10:
            chyba("Web_percentily", r, "priemer pri menej než 10 osobách")
        hodnoty = [r[k] for k in PCT19]
        if any(v is not None for v in hodnoty):
            if n < 50:
                chyba("Web_percentily", r, "percentily pri menej než 50 osobách")
            if any(a > b + 1e-9 for a, b in zip(hodnoty, hodnoty[1:])):
                chyba("Web_percentily", r, "percentily nie sú vzostupne")
        if r["vek_skupina"] == "spolu":
            spolu[(r["rok"], r["dochodok"], r["pohlavie"])] = n
    for (rok, doch, pohl), n in spolu.items():
        if pohl == "spolu" and spolu.get((rok, doch, "muzi"), 0) + spolu.get((rok, doch, "zeny"), 0) != n:
            sys.exit(f"Web_percentily: {rok} {doch} — muži + ženy ≠ spolu.")

    pasma = {}
    for r in riadky(wb, "Web_pasma50"):
        if r["dochodok"] not in DOCHODKY or r["pasmo_od"] % 50 or not 0 <= r["pasmo_od"] <= 2000:
            chyba("Web_pasma50", r, "neznámy dôchodok alebo pásmo")
        pasma[(r["rok"], r["dochodok"])] = pasma.get((r["rok"], r["dochodok"]), 0) + r["pocet"]
    for (rok, doch), n in pasma.items():
        if n != spolu.get((rok, doch, "spolu")):
            sys.exit(f"Web_pasma50: {rok} {doch} — súčet pásiem {n} ≠ počet {spolu.get((rok, doch, 'spolu'))}.")

    for r in riadky(wb, "Web_POMB_percentily"):
        if r["druh"] not in ("sd", "inv_do70", "inv_nad70") or r["miera"] not in ("po", "pred"):
            chyba("Web_POMB_percentily", r, "neznámy druh alebo miera")
        n = r["pocet"] or 0
        if r["priemer"] is not None and n < 10:
            chyba("Web_POMB_percentily", r, "priemer pri menej než 10 osobách")
        if r["p50"] is not None and n < 50:
            chyba("Web_POMB_percentily", r, "percentily pri menej než 50 osobách")

    for r in riadky(wb, "Web_vek_stav_odchody"):
        if r["druh"] not in DRUHY_VEK or r["pohlavie"] not in ("muzi", "zeny"):
            chyba("Web_vek_stav_odchody", r, "neznámy druh alebo pohlavie")
        if r["pocet_stav"] + r["pocet_odchody"] != r["pocet_spolu"]:
            chyba("Web_vek_stav_odchody", r, "stav + odchody ≠ spolu")

    for r in riadky(wb, "Web_ODP_novopriznani_rok"):
        if r["pohlavie"] not in ("muzi", "zeny"):
            chyba("Web_ODP_novopriznani_rok", r, "neznáme pohlavie")

    for r in riadky(wb, "Web_novopriznani_mesacne"):
        if r["druh"] not in DRUHY_NOVO:
            chyba("Web_novopriznani_mesacne", r, "neznámy druh")
        if r["priemer_novych_realne"] is not None and (r["pocet_realne"] or 0) < 10:
            chyba("Web_novopriznani_mesacne", r, "priemer pri menej než 10 osobách")


def main(src: Path) -> None:
    """Skontroluje export a zapíše výťah.

    Vstup:  src — cesta k exportu (.xlsx)
    Výstup: žiadny; zapíše OUT a vypíše jeho veľkosť
    Príklad: main(Path("Web_agreg_data.xlsx"))
    """
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    skontroluj(wb)
    out = openpyxl.Workbook()
    out.remove(out.active)
    for harok in HARKY:
        ws = out.create_sheet(harok)
        for r in wb[harok].iter_rows(values_only=True):
            if any(v is not None for v in r):
                ws.append(list(r[:len(HARKY[harok])]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    print(f"{OUT.relative_to(ROOT)} — {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Použitie: python3 tools/extract_rrz_web.py <export.xlsx>")
    main(Path(sys.argv[1]))

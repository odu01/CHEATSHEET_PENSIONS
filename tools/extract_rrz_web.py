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
  • vo Web_vek_stav_odchody stav + odchody = spolu;
  • vo Web_prechody stavy zo zadania (docs/STATA_EXPORT_PRECHODY.md), počty > 0, žiadne
    bez → odchod; stav na konci obdobia = stav na začiatku nasledujúceho a obdobie
    „spolu“ začína a končí na tých istých stavoch ako prvé a posledné obdobie;
  • vo Web_prechodni tie isté obdobia a druhy zo zadania.

Doplnkové hárky (docs/STATA_EXPORT_DOPLNOK.md, HARKY_DOPLNOK) sú nepovinné: keď v exporte
sú, skontroluje sa hlavička, dôvernosť a súčty (pásma ODP a kvintily = spolu, mesiace
úspory 01 – 12) a skopírujú sa do výťahu; keď chýbajú, skript to len vypíše.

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
    "Web_prechody": ["obdobie", "mesiac_od", "mesiac_do", "skupina", "stav_od", "stav_do", "pocet"],
    "Web_prechodni": ["obdobie", "mesiac_od", "mesiac_do", "druh", "pocet"],
}
# Doplnkový export (docs/STATA_EXPORT_DOPLNOK.md) — nepovinné, kým nie je dodaný.
PCT7 = ["p05", "p10", "p25", "p50", "p75", "p90", "p95"]
HARKY_DOPLNOK = {
    "Web_uspora_pilier2_mesacne": ["mesiac", "druh", "pocet_znizenych", "uspora_eur"],
    "Web_dozitie": ["rok", "pohlavie", "vek", "odp_pasmo", "expozicia_mesiace", "odchody",
                    "pocet_stav", "priemer_eur"],
    "Web_dozitie_kvintil": ["rok", "pohlavie", "vek", "kvintil", "expozicia_mesiace", "odchody",
                            "pocet_stav", "priemer_eur"],
    "Web_novi_odstup_dv": ["rok", "pohlavie", "druh", "odstup_mesiace", "pocet"],
    "Web_odchod_rocnik": ["rocnik", "pohlavie", "kompletny", "pocet", "pocet_psd", "pocet_v_dv",
                          "pocet_odklad", "pocet_z_inv", "priemer_dv_mesiace", "priemer_vek_mesiace",
                          "p10_odstup", "p25_odstup", "p50_odstup", "p75_odstup", "p90_odstup"],
    "Web_percentily_vek1": ["rok", "stav", "dochodok", "pohlavie", "vek", "pocet", "priemer", *PCT7],
    "Web_vdovstvo": ["rok", "pohlavie", "vek_skupina", "pocet", "priemer_eur", "pocet_s_vlastnym"],
}
ODP_PASMA = {"spolu", "do 30", "30-34", "35-39", "40-44", "45+"}
KVINTILY = {"spolu", "1", "2", "3", "4", "5"}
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
# Web_prechody: skupina → (stavy na začiatku, stavy na konci). Vdovský a sirotský sa
# poberá popri vlastnom dôchodku, preto sa osoba zaraďuje v každej skupine zvlášť.
PRECHODY_STAVY = {
    "vlastny": ({"bez", "sd", "psd", "inv_do70", "inv_nad70"}, {"sd", "psd", "inv_do70", "inv_nad70", "odchod"}),
    "vd": ({"bez", "vd"}, {"vd", "odchod"}),
    "sir": ({"bez", "sir"}, {"sir", "odchod"}),
}
# Prechody, ktoré by podľa pravidiel nemali nastať (zadanie: zapísať, nezahadzovať).
NEMOZNE = {("sd", "psd"), ("sd", "inv_do70"), ("sd", "inv_nad70"), ("psd", "inv_do70"), ("psd", "inv_nad70")}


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
    zadanie = HARKY.get(harok) or HARKY_DOPLNOK[harok]
    if head != zadanie:
        sys.exit(f"{harok}: hlavička {head} nesedí na zadanie {zadanie}.")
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

    skontroluj_prechody(wb)
    skontroluj_doplnok(wb)


def skontroluj_doplnok(wb) -> None:
    """Kontroly doplnkových hárkov, ktoré export obsahuje (chýbajúce sa preskočia).

    Vstup:  wb — zošit exportu
    Výstup: žiadny; pri chybe sys.exit, chýbajúce hárky vypíše
    Kontroly: dôvernosť (priemer pri ≥ 10, percentily pri ≥ 50 osobách), percentily
    vzostupne, súčet pásiem ODP a kvintilov = riadok spolu, mesiace úspory 01 – 12
    v každom celom roku, odchody ≤ expozícia.
    """
    for harok in HARKY_DOPLNOK:
        if harok not in wb.sheetnames:
            print(f"  (doplnkový hárok {harok} v exporte nie je — preskočený)")
            continue
        R = riadky(wb, harok)
        for r in R:
            n = r.get("pocet") if "pocet" in r else r.get("pocet_stav")
            if r.get("priemer", r.get("priemer_eur")) is not None and (n or 0) < 10:
                chyba(harok, r, "priemer pri menej než 10 osobách")
            pct = [r[k] for k in PCT7 if k in r]
            if any(v is not None for v in pct):
                if (n or 0) < 50:
                    chyba(harok, r, "percentily pri menej než 50 osobách")
                if any(a > b + 1e-9 for a, b in zip(pct, pct[1:])):
                    chyba(harok, r, "percentily nie sú vzostupne")
        if harok == "Web_uspora_pilier2_mesacne":
            roky = {}
            for r in R:
                if r["druh"] not in ("sd", "psd") or len(str(r["mesiac"])) != 7:
                    chyba(harok, r, "neznámy druh alebo mesiac (RRRR-MM)")
                roky.setdefault((r["druh"], str(r["mesiac"])[:4]), set()).add(int(str(r["mesiac"])[5:]))
            posledny = max(rok for _, rok in roky)
            for (druh, rok), mes in roky.items():
                if rok != posledny and mes != set(range(1, 13)):
                    sys.exit(f"{harok}: {druh} {rok} nemá všetkých 12 mesiacov.")
        if harok == "Web_odchod_rocnik":
            for r in R:
                ods = [r[f"p{k}_odstup"] for k in (10, 25, 50, 75, 90)]
                if any(v is not None for v in ods):
                    if (r["pocet"] or 0) < 50:
                        chyba(harok, r, "percentily pri menej než 50 osobách")
                    if any(a > b + 1e-9 for a, b in zip(ods, ods[1:])):
                        chyba(harok, r, "percentily nie sú vzostupne")
                if r["pocet_psd"] + r["pocet_v_dv"] + r["pocet_odklad"] != r["pocet"]:
                    chyba(harok, r, "PSD + v dôchodkovom veku + odklad ≠ počet")
                # Prechod z invalidného dôchodku je mimo počtu: v dôchodkovom veku
                # nastane mechanicky a nadhodnotil by odchody „presne v dôchodkovom veku“.
                if (r["pocet_z_inv"] or 0) < 0:
                    chyba(harok, r, "záporný počet prechodov z invalidného dôchodku")
        if harok in ("Web_dozitie", "Web_dozitie_kvintil"):
            pasmo = "odp_pasmo" if harok == "Web_dozitie" else "kvintil"
            povolene = ODP_PASMA if harok == "Web_dozitie" else KVINTILY
            suma, spolu = {}, {}
            for r in R:
                if str(r[pasmo]) not in povolene or r["pohlavie"] not in ("muzi", "zeny"):
                    chyba(harok, r, f"neznáme pohlavie alebo {pasmo}")
                if r["odchody"] > r["expozicia_mesiace"]:
                    chyba(harok, r, "odchodov je viac než osobomesiacov")
                k = (r["rok"], r["pohlavie"], r["vek"])
                cil = spolu if str(r[pasmo]) == "spolu" else suma
                a = cil.setdefault(k, [0, 0])
                a[0] += r["expozicia_mesiace"]; a[1] += r["odchody"]
            for k, v in spolu.items():
                if suma.get(k, [0, 0]) != v:
                    sys.exit(f"{harok}: {k} — súčet cez {pasmo} {suma.get(k)} ≠ spolu {v}.")


def skontroluj_prechody(wb) -> None:
    """Kontroly hárkov Web_prechody a Web_prechodni (vnútorná súdržnosť).

    Vstup:  wb — zošit exportu
    Výstup: žiadny; pri chybe sys.exit, nemožné prechody len vypíše
    Príklad: stav predčasného na konci obdobia 2024 (Σ · → psd) musí byť stav na
             začiatku obdobia 2025 (Σ psd → ·), lebo 2024 končí a 2025 začína 202412.
    """
    obdobia, zac, kon = {}, {}, {}
    for r in riadky(wb, "Web_prechody"):
        if r["skupina"] not in PRECHODY_STAVY:
            chyba("Web_prechody", r, "neznáma skupina")
        od_ok, do_ok = PRECHODY_STAVY[r["skupina"]]
        if r["stav_od"] not in od_ok or r["stav_do"] not in do_ok:
            chyba("Web_prechody", r, "stav mimo zadania")
        if r["stav_od"] == "bez" and r["stav_do"] == "odchod":
            chyba("Web_prechody", r, "bez → odchod sa nezapisuje")
        if not isinstance(r["pocet"], int) or r["pocet"] <= 0:
            chyba("Web_prechody", r, "počet musí byť celé číslo > 0")
        od, do = r["mesiac_od"], r["mesiac_do"]
        if not (isinstance(od, int) and isinstance(do, int) and 1 <= od % 100 <= 12
                and 1 <= do % 100 <= 12 and od < do):
            chyba("Web_prechody", r, "mesiac_od a mesiac_do musia byť RRRRMM, od < do")
        if obdobia.setdefault(r["obdobie"], (od, do)) != (od, do):
            chyba("Web_prechody", r, "obdobie má rôzne mesiace")
        if (r["stav_od"], r["stav_do"]) in NEMOZNE:
            print(f"  Web_prechody {r['obdobie']}: {r['stav_od']} → {r['stav_do']} {r['pocet']} "
                  f"osôb (podľa pravidiel by nemalo nastať; ponechané)")
        if r["stav_od"] != "bez":
            zac[(od, r["stav_od"])] = zac.get((od, r["stav_od"]), 0) + r["pocet"]
        if r["stav_do"] != "odchod":
            kon[(do, r["stav_do"])] = kon.get((do, r["stav_do"]), 0) + r["pocet"]
    if "spolu" not in obdobia or len(obdobia) < 2:
        sys.exit(f"Web_prechody: čakajú sa ročné obdobia a „spolu“, sú {sorted(obdobia)}.")
    # Stav v mesiaci je jeden, nech sa naň pozerá z ktoréhokoľvek obdobia.
    for (mes, druh), n in kon.items():
        if (mes, druh) in zac and zac[(mes, druh)] != n:
            sys.exit(f"Web_prechody: {druh} v {mes} — koniec jedného obdobia {n} ≠ začiatok "
                     f"ďalšieho {zac[(mes, druh)]}.")
    for druh in DRUHY_NOVO:
        od, do = obdobia["spolu"]
        for k, mes in ((zac, od), (kon, do)):
            vals = {n for (m, d), n in k.items() if m == mes and d == druh}
            if len(vals) > 1:
                sys.exit(f"Web_prechody: {druh} v {mes} má v rôznych obdobiach rôzny stav {vals}.")

    for r in riadky(wb, "Web_prechodni"):
        if r["druh"] not in DRUHY_NOVO:
            chyba("Web_prechodni", r, "neznámy druh")
        if obdobia.get(r["obdobie"]) != (r["mesiac_od"], r["mesiac_do"]):
            chyba("Web_prechodni", r, "obdobie nesedí na Web_prechody")
        if not isinstance(r["pocet"], int) or r["pocet"] < 0:
            chyba("Web_prechodni", r, "počet musí byť celé číslo ≥ 0")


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
    for harok, stlpce in {**HARKY, **HARKY_DOPLNOK}.items():
        if harok not in wb.sheetnames:
            continue
        ws = out.create_sheet(harok)
        for r in wb[harok].iter_rows(values_only=True):
            if any(v is not None for v in r):
                ws.append(list(r[:len(stlpce)]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    print(f"{OUT.relative_to(ROOT)} — {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Použitie: python3 tools/extract_rrz_web.py <export.xlsx>")
    main(Path(sys.argv[1]))

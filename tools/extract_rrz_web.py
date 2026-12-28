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

Hárky dodané v tvare autorky (DODANE: úspora za II. pilier, prežívanie a riziko odchodu
podľa decilu, doba poberania × ODP, percentily po rokoch veku) výťah overí, uplatní
dôvernosť (priemer pri < 10, percentily a medián pri < 50 osobách vymaže; riziko odchodu
vynechá pri < 10 odchodoch na decil) a zapíše v dlhom tvare s kódmi (HARKY_ODVODENE).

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
# Hárky, ktoré autorka dodala 12/2026 namiesto časti doplnku, v jej vlastnom tvare
# (široké tabuľky, slovenské popisy). Výťah ich prevedie do dlhého tvaru s kódmi
# (HARKY_ODVODENE), aby import nezávisel od rozloženia hárku v Excele.
DODANE_USPORA = "Web_uspora_II.pilier"
DODANE_USPORA_HLAVICKA = ["rok", "mesiac", "uspora_kratenie", "pocet_osob", "uspora_kumul_rok"]
DODANE = {
    "Ocak_dlzka_zivota_decil": ["pohlSkupina", *[f"D{k}" for k in range(1, 11)]],
    "Prezitie_decil_vek": ["vek_cely", "pohlSkupina", *[f"D{k}" for k in range(1, 11)]],
    "Riziko_exitu_decil_vekskup": ["vek_skup", "pohlSkupina", *[f"D{k}" for k in range(1, 11)]],
    "Dlzka_SD_ODP_suhrn_exit": ["rok", "odpPasmo", "pohlSkupina", "pocet_osob", "priemer_rokov",
                                "median_rokov"],
    "Dlzka_SD_ODP_matica_exit": ["rok", "pohlSkupina", "odpPasmo", "dlzka_0_4", "dlzka_5_14",
                                 "dlzka_15_19", "dlzka_20_24", "dlzka_25_29", "dlzka_30_34",
                                 "dlzka_35_39", "dlzka_40_viac"],
    "Boxploty_percentily_vek": ["typ_dochodku", "rok", "vek_cely", "pocet", "priemer", *PCT7],
}
HARKY_ODVODENE = {
    "Web_dozitie_decil": ["pohlavie", "decil", "e65"],
    "Web_prezitie_decil": ["pohlavie", "decil", "vek", "prezitie_pct"],
    "Web_riziko_decil": ["pohlavie", "vek_skupina", "decil", "riziko_pct"],
    "Web_doba_odp": ["rok", "pohlavie", "odp_pasmo", "pocet", "priemer_rokov", "median_rokov"],
    "Web_doba_odp_matica": ["rok", "pohlavie", "odp_pasmo", "dlzka", "pocet"],
    "Web_box_vek": ["rok", "dochodok", "vek", "pocet", "priemer", *PCT7],
}
DECILY = [f"D{k}" for k in range(1, 11)]
ODP_PASMA_DOBA = ["<20", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50+"]
DLZKY = {"dlzka_0_4": "0-4", "dlzka_5_14": "5-14", "dlzka_15_19": "15-19", "dlzka_20_24": "20-24",
         "dlzka_25_29": "25-29", "dlzka_30_34": "30-34", "dlzka_35_39": "35-39",
         "dlzka_40_viac": "40+"}
# Boxploty: v reporte sú predčasný, invalidné a vdovský za všetkých poberateľov (počty
# sedia na rrz_davky_druh, definícia „Všetci poberatelia“), starobný v troch definíciách.
# Názvy druhov v hárku autorky → kódy ako vo Web_percentily. Druhy okrem starobného sú
# v reálnom vymedzení (nekrátené pri súbehu, bez výsluhového a cudzinového dôchodku).
# Celkový príjem je bez poberateľov s výsluhovým a cudzinovým dôchodkom (celkovy_bez_vc) —
# od 12/2026 rovnako ako `celkovy` vo Web_percentily a Web_pasma50 (kód ostal kvôli histórii).
BOX_DOCHODOK = {"Reálny celkový dôchodkový príjem SD": "celkovy_bez_vc",
                "Starobný dôchodok": "sd_vsetci", "Nekrátený SD bez iných dôchodkov": "sd_realny",
                "Sólo starobný dôchodok": "sd_solo", "Reálny predčasný dôchodok": "psd",
                "Reálny invalidný dôchodok do 70": "inv_do70",
                "Reálny invalidný dôchodok nad 70": "inv_nad70",
                "Reálny vdovský/Vdovecký dôchodok": "vd", "Reálny sirotský dôchodok": "sir"}
RIZIKO_VEKY = {"55-59": (55, 59), "60-62": (60, 62), "63-64": (63, 64), "65-69": (65, 69),
               "70-74": (70, 74), "75-79": (75, 79), "80+": (80, 200)}
# Riziko odchodu je podiel odchodov — priemer ukazovateľa 0/1. Počty osôb v hárku nie sú,
# preto sa skupina zverejní len vtedy, keď na decil pripadá v priemere aspoň 10 odchodov
# starobných dôchodcov (odchody skupiny vo Web_vek_stav_odchody za všetky roky / 10).
RIZIKO_MIN_ODCHODOV_NA_DECIL = 10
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
    zadanie = HARKY.get(harok) or HARKY_DOPLNOK.get(harok) or DODANE[harok]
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
            if harok == "Web_uspora_pilier2_mesacne" and DODANE_USPORA in wb.sheetnames:
                print(f"  (úspora II. piliera z hárku {DODANE_USPORA} — prevedie sa)")
            else:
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


def _r(v, nd: int):
    """Zaokrúhli číslo (aj float32 šum zo Staty); None nechá."""
    return None if v is None else round(float(v), nd)


def prevod_uspory(wb) -> list[list] | None:
    """Hárok úspory v tvare autorky → riadky Web_uspora_pilier2_mesacne.

    Vstup:  wb — zošit exportu; hárok DODANE_USPORA má dva bloky vedľa seba
            (stĺpce A – E starobný, G – K predčasný dôchodok)
    Výstup: [[mesiac, druh, pocet_znizenych, uspora_eur], …] alebo None, keď hárok chýba
    Kontroly: hlavička oboch blokov, kumulatívna úspora = priebežný súčet mesiacov roka,
            celé roky majú 12 mesiacov. Výmenu blokov zachytí import (súčet ≠ report).
    Príklad: prevod_uspory(wb)[0] → ["2024-01", "sd", 37618, 2738209.62]
    """
    if DODANE_USPORA not in wb.sheetnames:
        return None
    rows = [list(r) for r in wb[DODANE_USPORA].iter_rows(values_only=True)]
    for od in (0, 6):
        head = [str(v).strip() if v is not None else "" for v in rows[0][od:od + 5]]
        if head != DODANE_USPORA_HLAVICKA:
            sys.exit(f"{DODANE_USPORA}: hlavička bloku od stĺpca {od + 1} {head} ≠ {DODANE_USPORA_HLAVICKA}.")
    out, mesiace = [], {}
    for od, druh in ((0, "sd"), (6, "psd")):
        kumul = {}
        for r in rows[1:]:
            rok, mes, uspora, pocet, kum = r[od:od + 5]
            if mes is None:
                continue
            mes = str(mes)
            if len(mes) != 7 or int(mes[:4]) != rok:
                sys.exit(f"{DODANE_USPORA}: mesiac {mes} nesedí na rok {rok} ({druh}).")
            kumul[rok] = kumul.get(rok, 0.0) + uspora
            if abs(kumul[rok] - kum) > 0.01:
                sys.exit(f"{DODANE_USPORA}: {druh} {mes} — kumulatív {kum:,.2f} ≠ súčet {kumul[rok]:,.2f}.")
            mesiace.setdefault((druh, rok), set()).add(int(mes[5:]))
            out.append([mes, druh, int(pocet), round(float(uspora), 2)])
    posledny = max(rok for _, rok in mesiace)
    for (druh, rok), mes in mesiace.items():
        if rok != posledny and mes != set(range(1, 13)):
            sys.exit(f"{DODANE_USPORA}: {druh} {rok} nemá všetkých 12 mesiacov.")
    out.sort(key=lambda x: (x[0], x[1] != "sd"))
    return out


def prevod_dozitia(wb) -> dict[str, list[list]]:
    r"""Prežívanie, dožitie a riziko odchodu podľa decilu dôchodku → tri dlhé hárky.

    Vstup:  wb — zošit exportu (Prezitie_decil_vek, Ocak_dlzka_zivota_decil,
            Riziko_exitu_decil_vekskup, Web_vek_stav_odchody)
    Výstup: {"Web_prezitie_decil": riadky, "Web_dozitie_decil": riadky, "Web_riziko_decil": riadky}
    Kontroly: krivka prežívania začína na 100 % v 65 rokoch, neklesá nahor a chýbajúce
            hodnoty sú len na jej konci; dožitie sa zhoduje s výpočtom z krivky
            $e_{65} = \sum_{x=66}^{100} l_x / 100 + 0{,}5$ (± 0,05) a chýba práve vtedy,
            keď krivka nie je úplná.
    Dôvernosť: riziko odchodu sa vynechá v skupine vek × pohlavie, kde na decil pripadá
            menej než RIZIKO_MIN_ODCHODOV_NA_DECIL odchodov (odhad z Web_vek_stav_odchody).
    Obmedzenie: odhad počtu odchodov na decil predpokladá rovnako veľké decily v každej
            vekovej skupine; pri skupinách blízko hranice to nemusí platiť.
    Príklad: prevod_dozitia(wb)["Web_dozitie_decil"][0] → ["spolu", "D1", 16.3]
    """
    if "Prezitie_decil_vek" not in wb.sheetnames:
        return {}
    krivky: dict = {}
    for r in riadky(wb, "Prezitie_decil_vek"):
        for d in DECILY:
            krivky.setdefault((r["pohlSkupina"], d), {})[int(r["vek_cely"])] = _r(r[d], 1)
    prezitie = []
    for (pohl, d), kr in krivky.items():
        if pohl not in ("spolu", "muzi", "zeny"):
            sys.exit(f"Prezitie_decil_vek: neznáme pohlavie {pohl}.")
        if sorted(kr) != list(range(65, 101)) or kr[65] != 100:
            sys.exit(f"Prezitie_decil_vek: {pohl} {d} — krivka nemá veky 65 – 100 alebo nezačína na 100.")
        hodnoty = [kr[v] for v in range(65, 101)]
        prve_chyba = next((i for i, v in enumerate(hodnoty) if v is None), len(hodnoty))
        if any(v is not None for v in hodnoty[prve_chyba:]):
            sys.exit(f"Prezitie_decil_vek: {pohl} {d} — chýbajúca hodnota uprostred krivky.")
        if any(a < b for a, b in zip(hodnoty[:prve_chyba], hodnoty[1:prve_chyba])):
            sys.exit(f"Prezitie_decil_vek: {pohl} {d} — prežívanie s vekom rastie.")
        prezitie += [[pohl, d, v, kr[v]] for v in range(65, 101) if kr[v] is not None]

    dozitie = []
    for r in riadky(wb, "Ocak_dlzka_zivota_decil"):
        for d in DECILY:
            kr = krivky[(r["pohlSkupina"], d)]
            uplna = all(kr[v] is not None for v in range(66, 101))
            e65 = _r(r[d], 1)
            if (e65 is None) == uplna:
                sys.exit(f"Ocak_dlzka_zivota_decil: {r['pohlSkupina']} {d} — dožitie je/chýba, "
                         f"hoci krivka prežívania {'je' if uplna else 'nie je'} úplná.")
            if uplna and abs(sum(kr[v] for v in range(66, 101)) / 100 + 0.5 - e65) > 0.05:
                sys.exit(f"Ocak_dlzka_zivota_decil: {r['pohlSkupina']} {d} — {e65} nesedí na krivku prežívania.")
            dozitie.append([r["pohlSkupina"], d, e65])

    odchody: dict = {}
    for r in riadky(wb, "Web_vek_stav_odchody"):
        if r["druh"] != "sd":
            continue
        for sk, (lo, hi) in RIZIKO_VEKY.items():
            if lo <= r["vek"] <= hi:
                for pohl in (r["pohlavie"], "spolu"):
                    odchody[(sk, pohl)] = odchody.get((sk, pohl), 0) + r["pocet_odchody"]
    riziko, vynechane = [], []
    for r in riadky(wb, "Riziko_exitu_decil_vekskup"):
        sk, pohl = r["vek_skup"], r["pohlSkupina"]
        if sk not in RIZIKO_VEKY:
            sys.exit(f"Riziko_exitu_decil_vekskup: neznáma veková skupina {sk}.")
        if odchody.get((sk, pohl), 0) / 10 < RIZIKO_MIN_ODCHODOV_NA_DECIL:
            vynechane.append(f"{sk} {pohl}")
            continue
        riziko += [[pohl, sk, d, _r(r[d], 2)] for d in DECILY if r[d] is not None]
    if vynechane:
        print(f"  riziko odchodu vynechané (< {RIZIKO_MIN_ODCHODOV_NA_DECIL} odchodov na decil): "
              + ", ".join(vynechane))
    return {"Web_prezitie_decil": prezitie, "Web_dozitie_decil": dozitie, "Web_riziko_decil": riziko}


def prevod_doby(wb) -> dict[str, list[list]]:
    """Dĺžka poberania SD odchádzajúcich podľa pásma ODP → súhrn a matica v dlhom tvare.

    Vstup:  wb — zošit exportu (Dlzka_SD_ODP_suhrn_exit, Dlzka_SD_ODP_matica_exit)
    Výstup: {"Web_doba_odp": riadky, "Web_doba_odp_matica": riadky}
    Dôvernosť: priemer sa vymaže pri < 10 osobách, medián pri < 50 osobách.
    Kontroly: pásma ODP zo zoznamu, muži + ženy = spolu, súčet riadku matice = počet
            osôb v súhrne.
    Príklad: prevod_doby(wb)["Web_doba_odp"][0] → [2024, "spolu", "<20", 592, 18.05, 18]
    """
    if "Dlzka_SD_ODP_suhrn_exit" not in wb.sheetnames:
        return {}
    suhrn, pocty = [], {}
    for r in riadky(wb, "Dlzka_SD_ODP_suhrn_exit"):
        pasmo = str(r["odpPasmo"]).removeprefix("ODP ")
        if pasmo not in ODP_PASMA_DOBA or r["pohlSkupina"] not in ("spolu", "muzi", "zeny"):
            chyba("Dlzka_SD_ODP_suhrn_exit", r, "neznáme pásmo ODP alebo pohlavie")
        n = int(r["pocet_osob"] or 0)
        pocty[(r["rok"], r["pohlSkupina"], pasmo)] = n
        suhrn.append([r["rok"], r["pohlSkupina"], pasmo, n,
                      _r(r["priemer_rokov"], 2) if n >= 10 else None,
                      _r(r["median_rokov"], 1) if n >= 50 else None])
    for (rok, pohl, pasmo), n in pocty.items():
        if pohl == "spolu" and pocty.get((rok, "muzi", pasmo), 0) + pocty.get((rok, "zeny", pasmo), 0) != n:
            sys.exit(f"Dlzka_SD_ODP_suhrn_exit: {rok} {pasmo} — muži + ženy ≠ spolu.")
    matica = []
    for r in riadky(wb, "Dlzka_SD_ODP_matica_exit"):
        pasmo = str(r["odpPasmo"]).removeprefix("ODP ")
        k = (r["rok"], r["pohlSkupina"], pasmo)
        if sum(r[s] for s in DLZKY) != pocty.get(k):
            sys.exit(f"Dlzka_SD_ODP_matica_exit: {k} — súčet riadku ≠ počet osôb v súhrne {pocty.get(k)}.")
        matica += [[*k, DLZKY[s], int(r[s])] for s in DLZKY]
    poradie = {p: i for i, p in enumerate(ODP_PASMA_DOBA)}
    pohl_poradie = {"spolu": 0, "muzi": 1, "zeny": 2}
    suhrn.sort(key=lambda x: (x[0], pohl_poradie[x[1]], poradie[x[2]]))
    matica.sort(key=lambda x: (x[0], pohl_poradie[x[1]], poradie[x[2]]))
    return {"Web_doba_odp": suhrn, "Web_doba_odp_matica": matica}


def prevod_boxplotov(wb) -> dict[str, list[list]]:
    """Percentily dôchodku po rokoch veku → Web_box_vek so zaokrúhlením a dôvernosťou.

    Vstup:  wb — zošit exportu (Boxploty_percentily_vek)
    Výstup: {"Web_box_vek": [[rok, dochodok, vek, pocet, priemer, p05 … p95], …]}
    Dôvernosť: priemer sa vymaže pri < 10 osobách, percentily pri < 50 osobách
            (v dodanom hárku sú vyplnené aj pri menších skupinách).
    Kontroly: druh dôchodku zo zoznamu BOX_DOCHODOK, percentily vzostupne.
    Príklad: prevod_boxplotov(wb)["Web_box_vek"][0] → [2024, "sd_vsetci", 55, 5, None, …]
    """
    if "Boxploty_percentily_vek" not in wb.sheetnames:
        return {}
    out, vymazane = [], 0
    for r in riadky(wb, "Boxploty_percentily_vek"):
        doch = BOX_DOCHODOK.get(r["typ_dochodku"])
        if doch is None:
            chyba("Boxploty_percentily_vek", r, "neznámy druh dôchodku")
        n = int(r["pocet"] or 0)
        pct = [_r(r[k], 2) for k in PCT7]
        if any(v is not None for v in pct) and n < 50:
            pct, vymazane = [None] * len(PCT7), vymazane + 1
        if any(a > b for a, b in zip(pct, pct[1:]) if a is not None and b is not None):
            chyba("Boxploty_percentily_vek", r, "percentily nie sú vzostupne")
        out.append([r["rok"], doch, int(r["vek_cely"]), n, _r(r["priemer"], 2) if n >= 10 else None, *pct])
    poradie = {d: i for i, d in enumerate(BOX_DOCHODOK.values())}
    out.sort(key=lambda x: (x[0], poradie[x[1]], x[2]))
    print(f"  boxploty: percentily vymazané v {vymazane} riadkoch s menej než 50 osobami")
    return {"Web_box_vek": out}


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
    # Hárky v tvare autorky (DODANE) → hárky s kódmi; vlastný hárok podľa zadania má prednosť.
    odvodene = {**prevod_dozitia(wb), **prevod_doby(wb), **prevod_boxplotov(wb)}
    uspora = prevod_uspory(wb)
    if uspora is not None and "Web_uspora_pilier2_mesacne" not in wb.sheetnames:
        odvodene = {"Web_uspora_pilier2_mesacne": uspora, **odvodene}
    for harok, rows in odvodene.items():
        ws = out.create_sheet(harok)
        ws.append(HARKY_DOPLNOK.get(harok) or HARKY_ODVODENE[harok])
        for r in rows:
            ws.append(r)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    print(f"{OUT.relative_to(ROOT)} — {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Použitie: python3 tools/extract_rrz_web.py <export.xlsx>")
    main(Path(sys.argv[1]))

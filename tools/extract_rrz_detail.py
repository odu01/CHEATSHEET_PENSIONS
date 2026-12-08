#!/usr/bin/env python3
"""extract_rrz_detail.py — z plného reportu RRZ vyberie vývoj dávok podľa druhu dôchodku.

Hlavný výťah (extract_rrz_sheets.py) nesie hárky `statistiky` a `parametre` a v nich je
rozpad podľa druhu dôchodku len za posledný mesiac. Vývoj za predchádzajúce roky je v
dvoch iných hárkoch reportu. Tento skript z nich vyberie presne to, čo web zobrazuje —
nič viac, lebo repozitár je zároveň zverejnený web:

  Popisne_statistiky              rok × druh × skupina → počet, priemer, medián a
                                  smerodajná odchýlka (bloky „všetci poberatelia",
                                  „nekrátené bez INÝCH dôchodkov", „sólo", „krátené bez
                                  INÝCH", „nekrátené s výsluhovým" a „nekrátené
                                  s cudzinovým"; pri menej než 10 osobách len počet;
                                  extrémy, šikmosť a špicatosť sa nepublikujú)
  Poc_davok_podla_druhu_doch_mes  mesiac × druh → počet vyplácaných dávok
                                  (šesť druhov dôchodku; výsluhové a cudzinové dávky sa
                                  nepublikujú)
  Rocne_naklady_podla_druhu_doch  rok → rozklad medziročnej zmeny nákladov na starobné
                                  dôchodky na príspevky faktorov (t−1 a t), v eurách;
                                  ostatné stĺpce hárku (náklady podľa druhu, pomocné
                                  stĺpce grafu) sa nepublikujú
  Mesacne_naklady_podla_druhu     mesiac → náklady na osem položiek (šesť druhov,
                                  13. dôchodok, štátne dávky) a ich súčet, v eurách;
                                  medzimesačný rozklad vpravo sa nepublikuje. Z hárku sa
                                  berie aj počet mesiacov v roku (či je rozklad za celý rok)
  Priemerne_dochodky_mesacne      mesiac → priemerný dôchodok šiestich druhov za všetkých
                                  poberateľov; priemery novopriznaných, starých,
                                  odchádzajúcich a sólo dôchodkov sa nepublikujú
  Data_decilove_rozdelenie        medián každého decilu (= 5., 15., …, 95. percentil)
                                  troch mier dôchodku za 2024 – 2026 — z nich sú boxploty
  Distribucia_SD_50               počet reálnych SD po pásmach 50 € podľa pohlavia,
                                  posledný mesiac — boxplot mužov a žien
  Poc_sucasne_pober_doch_mesacne  počet osôb s 1, 2, 3 a 4 dôchodkami po mesiacoch
  Poc_SD_doch_prijem_nad_1000     podiel SD s celkovým príjmom nad 1 000 a 1 500 € a nad
                                  50 / 75 / 100 % priemernej mzdy
  New_SD, New_PSD, New_INVdo70,   noví poberatelia každého druhu po mesiacoch podľa pôvodu
  New_INVnad70, New_VD, New_SIR   (noví v systéme, z invalidného, z predčasného)
  Pocet_exitov_SD_mesacne         odchody starobných dôchodcov po mesiacoch
  Poc_pober_podla_dlzky_poberania odchádzajúci poberatelia SD podľa dĺžky poberania
                                  (roky) a pohlavia; súhrnná tabuľka vpravo sa nepublikuje
                                  (priemer a medián sú v hlavnom výťahu)
  Pocet_poberatelov_SD_podla_ODP  starobní a novopriznaní dôchodcovia podľa obdobia
                                  dôchodkového poistenia (roky) a pohlavia → hárky
                                  ODP_starobni a ODP_novopriznani
  Znizenie_sd_percent_II_pilier   priemerné a mediánové % krátenia SD za II. pilier podľa
                                  roku priznania; len roky s aspoň 10 krátenými dôchodkami
                                  a bez súm v eurách
  Pocet_pober_podla_veku_druhu    poberatelia podľa veku × druhu × pohlavia (osem druhov,
                                  len stav; novopriznaní a odchádzajúci sa nepublikujú)
  Pocet_poberatelov_podla_veku    poberatelia a priemerný príjem zo SP podľa veku; len
                                  veky s aspoň 10 poberateľmi
  Statistiky_doch_podla_pohlavia  počet, priemer, medián a smerodajná odchýlka podľa
                                  druhu za mužov a ženy, bloky „nekrátené bez INÝCH
                                  dôchodkov" (reálny dôchodok) a „všetci poberatelia"
  Prac_*                          pracujúci dôchodcovia: poberatelia a podiel pracujúcich
                                  podľa decilu × veku × pohlavia, typ práce podľa decilu
                                  a veku, matice decil dôchodku × decil pracovného príjmu;
                                  veková skupina 55 – 59 (desiatky osôb) sa vynecháva

    python3 tools/extract_rrz_detail.py <cesta_k_reportu.xlsx>

Zapisuje data/zdroj/RRZ_detail_druhy.xlsx. Hodnoty sa berú vypočítané (data_only).
Keď report zmení názvy stĺpcov alebo blokov, skript skončí chybou s menom toho, čo
nenašiel — ticho vybraté zlé stĺpce sú horšie než spadnutý výťah.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("Chýba openpyxl. Nainštaluj: pip install openpyxl")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "zdroj" / "RRZ_detail_druhy.xlsx"

# Bloky hárku Popisne_statistiky, ktoré sa publikujú: text v zátvorke hlavičky
# stĺpca „Pocet (…)". Ostatné bloky (krátené, s výsluhovým, s cudzinovým) nie.
BLOKY = (
    "vsetci poberatelia",
    "poberatelia nekratenych dochodkov bez INYCH dochodkov",
    "solo poberatelia",
    # skupiny mimo reálneho vymedzenia — stránka Podľa veku, pohlavia a kategórie
    "poberatelia kratenych dochodkov bez INYCH dochodkov",
    "poberatelia nekratenych dochodkov s vysluhovym dochodkom",
    "poberatelia nekratenych dochodkov s cudzinovym dochodkom",
)

# Stĺpce mesačného hárku, ktoré sa publikujú — šesť druhov dôchodku v poradí reportu.
MESACNE_STLPCE = (
    "Mesiac",
    "Starobné dôchodkové dávky",
    "Predčasné starobné dôchodkové dávky",
    "Invalidné dôchodkové dávky do 70%",
    "Invalidné dôchodkové dávky nad 70%",
    "Vdovské/vdovecké dôchodkové dávky",
    "Sirotské dôchodkové dávky",
)
# Mesačné náklady podľa druhu (v eurách) — osem položiek a súčet v poradí reportu.
NAKLADY_STLPCE = (
    "Mesiac",
    "Náklady na starobné dôchodky",
    "Náklady na predčasné starobné dôchodky",
    "Náklady na invalidné dôchodky do 70%",
    "Náklady na invalidné dôchodky nad 70%",
    "Náklady na vdovské/vdovecké dôchodky",
    "Náklady na sirotské dôchodky",
    "Náklady na 13. dôchodky",
    "Náklady na štátne dávky",
    "Súčet nákladov",
)
# Priemerný dôchodok za všetkých poberateľov druhu — šesť druhov v poradí reportu.
PRIEMER_STLPCE = (
    "Mesiac",
    "Priemerný starobný dôchodok",
    "Priemerný predčasný starobný dôchodok",
    "Priemerný invalidný dôchodok do 70%",
    "Priemerný invalidný dôchodok nad 70%",
    "Priemerný vdovský/vdovecký dôchodok",
    "Priemerný sirotský dôchodok",
)
# Hárky o pracujúcich dôchodcoch — bloky „Rok … | …" pod sebou, prvý stĺpec prázdny.
PRAC_HARKY = (
    "Prac_pocet_decil_vek", "Prac_podiel_decil_vek",
    "Prac_pocet_decil_vek_muzi", "Prac_podiel_decil_vek_muzi",
    "Prac_pocet_decil_vek_zeny", "Prac_podiel_decil_vek_zeny",
    "Prac_pocet_typprace_decil", "Prac_pocet_typprace_vek",
    "Prac_pocet_decildoch_decilprac", "Prac_podiel_decildoch_decilprac",
    "Prac_pocet_decilprac_vek_pohl", "Prac_podiel_decilprac_vek_pohl",
)
# Hárky prílevu do jednotlivých druhov — stĺpce A–F (mesiac, štyri pôvody, súčet).
NEW_HARKY = ("New_SD", "New_PSD", "New_INVdo70", "New_INVnad70", "New_VD", "New_SIR")

# Veková skupina s desiatkami osôb: podiely z nej sú šum a bunky sú malé.
VYNECHAT_STLPCE = {"55-59"}

# Stĺpce rozkladu v hárku Rocne_naklady_podla_druhu_doch v poradí, v akom sa
# publikujú: rok, zmena spolu, 12 príspevkov (faktor × t−1/t) a kontrola reportu.
ROZKLAD_STLPCE = (
    "Rok",
    "Medziročná zmena nákladov na starobné dôchodky",
    "Príspevok nových poberateľov z predošlého roka na zmene",
    "Príspevok nových poberateľov z daného roka na zmene",
    "Príspevok valorizácie novopriznaných dôchodkov z predošlého roka na zmene",
    "Príspevok valorizácie novopriznaných dôchodkov z daného roka na zmene",
    "Príspevok paušálnej januárovej valorizácie z predchádzajúceho roka na zmene",
    "Príspevok paušálnej januárovej valorizácie z daného roka na zmene",
    "Príspevok zomrelých poberateľov z predošlého roka na zmene",
    "Príspevok zomrelých poberateľov z daného roka na zmene",
    "Príspevok ostatných faktorov z predošlého roka na zmene",
    "Príspevok ostatných faktorov z daného roka na zmene",
    "Príspevok prerušeného poberania dôchodku z predošlého roka na zmene",
    "Príspevok prerušeného poberania dôchodku z daného roka na zmene",
)


def popisne_bloky(ws) -> list[list]:
    """Vyberie z hárku Popisne_statistiky publikované bloky, stĺpce A–F.

    Vstup:  ws — hárok openpyxl (read-only), bloky pod sebou, každý s hlavičkou
            „Rok | Typ dochodku | Pocet (…) | Priemer davok (…) | …"
    Výstup: list riadkov (list[6]) — hlavička bloku, jeho dátové riadky a prázdny
            riadok ako oddeľovač; poradie blokov ako v BLOKY. Stĺpec E je medián —
            stredná čiara boxplotov, F smerodajná odchýlka (v tabuľke dávok podľa druhu).
    Príklad: 3 bloky × (1 hlavička + 18 riadkov) → 60 riadkov vrátane oddeľovačov
    """
    rows = [list(r[:6]) for r in ws.iter_rows(values_only=True)]
    out = []
    for blok in BLOKY:
        head = f"Pocet ({blok})"
        start = next((i for i, r in enumerate(rows)
                      if r[0] == "Rok" and str(r[2] or "").strip() == head), None)
        if start is None:
            sys.exit(f"Popisne_statistiky: nenašiel sa blok s hlavičkou „{head}“")
        if not str(rows[start][5] or "").startswith("Standardna odchylka"):
            sys.exit("Popisne_statistiky: stĺpec F nie je smerodajná odchýlka.")
        out.append(rows[start])
        for r in rows[start + 1:]:
            if not isinstance(r[0], (int, float)):
                break
            if isinstance(r[2], (int, float)) and r[2] < 10:
                r = r[:3] + [None] * 3          # priemer z pár osôb sa nezverejňuje
            out.append(r)
        out.append([None] * 6)
    return out


def mesacne_stlpce(ws, harok: str, stlpce: tuple[str, ...]) -> list[list]:
    """Vyberie z mesačného hárku stĺpce podľa názvu, len riadky mesiacov.

    Vstup:  ws — hárok openpyxl (read-only); 1. riadok hlavička, ďalej riadok za mesiac
            so stĺpcom „Mesiac" ako dátum (pri viacerých stĺpcoch „Mesiac" platí prvý)
            harok (str) — meno hárku do chybovej správy
            stlpce (tuple[str]) — názvy stĺpcov v poradí výstupu, prvý je „Mesiac"
    Výstup: list riadkov (list[len(stlpce)]) — hlavička stlpce a riadky mesiacov
    Príklad: mesacne_stlpce(ws, "Poc_davok_podla_druhu_doch_mes", MESACNE_STLPCE)
             → 01/2024 – 09/2026 = 1 + 33 riadkov
    """
    rows = list(ws.iter_rows(values_only=True))
    head = [str(v).strip() if v is not None else "" for v in rows[0]]
    idx = []
    for name in stlpce:
        if name not in head:
            sys.exit(f"{harok}: chýba stĺpec „{name}“")
        idx.append(head.index(name))
    out = [list(stlpce)]
    for r in rows[1:]:
        if isinstance(r[idx[0]], datetime):
            vals = [r[i] for i in idx]
            if any(not isinstance(v, (int, float)) for v in vals[1:]):
                sys.exit(f"{harok}: mesiac {r[idx[0]]:%Y-%m} nemá všetky hodnoty")
            out.append(vals)
    if len(out) == 1:
        sys.exit(f"{harok}: ani jeden riadok mesiaca")
    return out


def bloky_prac(ws) -> list[list]:
    """Skopíruje hárok s blokmi pracujúcich dôchodcov bez prázdneho stĺpca A.

    Vstup:  ws — hárok Prac_* (read-only); bloky s hlavičkou „Rok RRRR (stav RRRRMM) | …"
            v stĺpci B, pod ňou riadky s popisom v B a číslami vpravo
    Výstup: list riadkov — hlavičky a dátové riadky blokov; stĺpce, ktorých hlavička je
            vo VYNECHAT_STLPCE, sa vynechajú vo všetkých riadkoch
    Príklad: Prac_pocet_decil_vek → 3 bloky × (1 + 10 riadkov), 7 vekových skupín → 6
    """
    rows = [list(r[1:]) for r in ws.iter_rows(values_only=True)]
    head = next((r for r in rows if isinstance(r[0], str) and r[0].startswith("Rok ")), None)
    if head is None:
        sys.exit(f"{ws.title}: nenašla sa hlavička bloku „Rok …“")
    keep = [i for i, v in enumerate(head) if not (isinstance(v, str) and v.strip() in VYNECHAT_STLPCE)]
    out = []
    for r in rows:
        if r and isinstance(r[0], str):
            vals = [r[i] if i < len(r) else None for i in keep]
            while vals and vals[-1] is None:
                vals.pop()
            out.append(vals)
    return out


def pohlavie_bloky(ws) -> list[list]:
    """Z hárku Statistiky_doch_podla_pohlavia vyberie bloky mužov a žien.

    Vstup:  ws — hárok (read-only); bloky pod sebou s hlavičkou „Rok | Typ dochodku |
            Pocet muzov (…) | Priemer davok (…) | Median davok (…) | Standardna odchylka …"
    Výstup: list riadkov (list[6]) — hlavička bloku a jeho riadky, stĺpce A–F, pre bloky
            „nekratenych dochodkov bez INYCH dochodkov" (reálny dôchodok) a „vsetci
            poberatelia"; iné bloky, ak by pribudli, nie
    Príklad: 4 bloky × (1 + 18 riadkov) → 76 riadkov
    """
    rows = [list(r[:6]) for r in ws.iter_rows(values_only=True)]
    out, berem, blokov = [], False, 0
    for r in rows:
        if r[0] == "Rok":
            head = str(r[2] or "")
            berem = "nekratenych dochodkov bez INYCH" in head or "vsetci poberatelia" in head
            if berem:
                if not (str(r[4] or "").startswith("Median")
                        and str(r[5] or "").startswith("Standardna odchylka")):
                    sys.exit("Statistiky_doch_podla_pohlavia: stĺpce E a F nie sú medián a "
                             "smerodajná odchýlka.")
                out.append(r)
                blokov += 1
            continue
        if berem and isinstance(r[0], (int, float)):
            out.append(r)
    if blokov != 4:
        sys.exit("Statistiky_doch_podla_pohlavia: čakajú sa štyri bloky (muži a ženy, "
                 "„nekrátené bez INÝCH“ a „všetci poberatelia“).")
    return out


def cela_tabulka(ws, stlpcov: int) -> list[list]:
    """Prvých `stlpcov` stĺpcov hárku, riadky s aspoň jednou hodnotou.

    Vstup:  ws — hárok (read-only), stlpcov (int) — koľko stĺpcov od A
    Výstup: list riadkov (list[stlpcov])
    Príklad: cela_tabulka(Data_decilove_rozdelenie, 10) → 11 riadkov (hlavička + D1–D10)
    """
    return [list(r[:stlpcov]) for r in ws.iter_rows(values_only=True)
            if any(v is not None for v in r[:stlpcov])]


def stlpce(ws, od: int, do: int, min_pocet: tuple[int, int] | None = None) -> list[list]:
    """Stĺpce od … do (0-based, vrátane) hárku, riadky s aspoň jednou hodnotou.

    Vstup:  ws — hárok (read-only); od, do (int) — prvý a posledný stĺpec;
            min_pocet — (index stĺpca s počtom, minimum) alebo None; riadky s menším
            počtom sa vynechajú (priemer z pár osôb sa nezverejňuje)
    Výstup: list riadkov (list[do − od + 1]); hlavičky (text v stĺpci počtu) ostávajú
    Príklad: stlpce(Pocet_poberatelov_SD_podla_ODP, 8, 13) → blok novopriznaných
    """
    out = []
    for r in ws.iter_rows(values_only=True):
        vals = list(r[od:do + 1])
        vals += [None] * (do + 1 - od - len(vals))
        if not any(v is not None for v in vals):
            continue
        if min_pocet:
            i, n = min_pocet
            v = vals[i]
            if isinstance(v, (int, float)) and v < n:
                continue
        out.append(vals)
    return out


def mesiacov_v_roku(ws) -> dict[int, int]:
    """Koľko mesiacov má hárok mesačných nákladov v každom roku.

    Vstup:  ws — hárok Mesacne_naklady_podla_druhu (read-only); stĺpec A je dátum mesiaca
    Výstup: dict {rok (int): počet rôznych mesiacov (int)}
    Príklad: 01/2024 – 06/2026 → {2024: 12, 2025: 12, 2026: 6}
    """
    seen: dict[int, set[int]] = {}
    for r in ws.iter_rows(values_only=True):
        if isinstance(r[0], datetime):
            seen.setdefault(r[0].year, set()).add(r[0].month)
    return {y: len(m) for y, m in seen.items()}


def rozklad_sd(ws, mesiacov: dict[int, int]) -> list[list]:
    """Vyberie rozklad zmeny nákladov na starobné dôchodky a pridá počet mesiacov.

    Vstup:  ws — hárok Rocne_naklady_podla_druhu_doch (read-only); 1. riadok hlavička,
            pod ňou riadok za každý rok, pre ktorý report rozklad počíta
            mesiacov — výstup mesiacov_v_roku (dict {rok: počet mesiacov})
    Výstup: list riadkov (list[15]) — hlavička ROZKLAD_STLPCE + „Mesiacov v roku" a riadok
            za rok; hodnoty v eurách, ako ich počíta report
    Príklad: 2025 → [2025, 420892121.9, 219512940.7, …, 12]
    """
    rows = list(ws.iter_rows(values_only=True))
    head = [str(v).strip() if v is not None else "" for v in rows[0]]
    idx = []
    for name in ROZKLAD_STLPCE[1:]:
        if name not in head:
            sys.exit(f"Rocne_naklady_podla_druhu_doch: chýba stĺpec „{name}“")
        idx.append(head.index(name))
    # „Rok" je v hárku viackrát (aj pri nákladoch podľa druhu) — rok rozkladu je
    # stĺpec hneď pred zmenou spolu.
    if idx[0] == 0 or head[idx[0] - 1] != "Rok":
        sys.exit("Rocne_naklady_podla_druhu_doch: pred zmenou spolu nie je stĺpec „Rok“")
    idx.insert(0, idx[0] - 1)
    out = [list(ROZKLAD_STLPCE) + ["Mesiacov v roku"]]
    for r in rows[1:]:
        rok = r[idx[0]]
        if not isinstance(rok, (int, float)):
            continue
        vals = [r[i] for i in idx]
        if any(not isinstance(v, (int, float)) for v in vals):
            sys.exit(f"Rocne_naklady_podla_druhu_doch: rok {rok} nemá všetky príspevky")
        # Príspevky sa musia sčítať na zmenu spolu — to isté overuje stĺpec Kontrola reportu.
        if abs(sum(vals[2:]) - vals[1]) > 1:
            sys.exit(f"Rocne_naklady_podla_druhu_doch: rok {rok} — príspevky "
                     f"{sum(vals[2:]):,.0f} € sa nerovnajú zmene {vals[1]:,.0f} €")
        if int(rok) not in mesiacov:
            sys.exit(f"Mesacne_naklady_podla_druhu: chýbajú mesiace roku {int(rok)}")
        out.append(vals + [mesiacov[int(rok)]])
    if len(out) == 1:
        sys.exit("Rocne_naklady_podla_druhu_doch: rozklad nie je ani za jeden rok")
    return out


def main(src: Path) -> None:
    """Zapíše výťah RRZ_detail_druhy.xlsx z plného reportu.

    Vstup:  src — cesta k plnému reportu (.xlsx)
    Výstup: žiadny; zapíše OUT a vypíše jeho veľkosť
    Príklad: main(Path("Summary_Report_auto.xlsx"))
    """
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    for name in ("Popisne_statistiky", "Poc_davok_podla_druhu_doch_mes",
                 "Rocne_naklady_podla_druhu_doch", "Mesacne_naklady_podla_druhu",
                 "Data_decilove_rozdelenie", "Distribucia_SD_50",
                 "Poc_sucasne_pober_doch_mesacne", "Poc_SD_doch_prijem_nad_1000",
                 "Statistiky_doch_podla_pohlavia", "Pocet_exitov_SD_mesacne",
                 "Poc_pober_podla_dlzky_poberania", "Pocet_poberatelov_SD_podla_ODP",
                 "Znizenie_sd_percent_II_pilier", "Pocet_pober_podla_veku_druhu",
                 "Pocet_poberatelov_podla_veku", "Priemerne_dochodky_mesacne",
                 *NEW_HARKY, *PRAC_HARKY):
        if name not in wb.sheetnames:
            sys.exit(f"V zošite chýba hárok {name}")
    mesiacov = mesiacov_v_roku(wb["Mesacne_naklady_podla_druhu"])
    out = openpyxl.Workbook()
    out.remove(out.active)
    for name, rows in (("Popisne_statistiky", popisne_bloky(wb["Popisne_statistiky"])),
                       ("Poc_davok_podla_druhu_doch_mes",
                        mesacne_stlpce(wb["Poc_davok_podla_druhu_doch_mes"],
                                       "Poc_davok_podla_druhu_doch_mes", MESACNE_STLPCE)),
                       ("Mesacne_naklady_podla_druhu",
                        mesacne_stlpce(wb["Mesacne_naklady_podla_druhu"],
                                       "Mesacne_naklady_podla_druhu", NAKLADY_STLPCE)),
                       ("Priemerne_dochodky_mesacne",
                        mesacne_stlpce(wb["Priemerne_dochodky_mesacne"],
                                       "Priemerne_dochodky_mesacne", PRIEMER_STLPCE)),
                       ("Rozklad_zmeny_SD",
                        rozklad_sd(wb["Rocne_naklady_podla_druhu_doch"], mesiacov)),
                       ("Data_decilove_rozdelenie",
                        cela_tabulka(wb["Data_decilove_rozdelenie"], 10)),
                       ("Distribucia_SD_50", cela_tabulka(wb["Distribucia_SD_50"], 5)),
                       ("Poc_sucasne_pober_doch_mesacne",
                        cela_tabulka(wb["Poc_sucasne_pober_doch_mesacne"], 6)),
                       ("Poc_SD_doch_prijem_nad_1000",
                        cela_tabulka(wb["Poc_SD_doch_prijem_nad_1000"], 13)),
                       ("Statistiky_doch_podla_pohlavia",
                        pohlavie_bloky(wb["Statistiky_doch_podla_pohlavia"])),
                       *((h, cela_tabulka(wb[h], 6)) for h in NEW_HARKY),
                       ("Pocet_exitov_SD_mesacne", cela_tabulka(wb["Pocet_exitov_SD_mesacne"], 2)),
                       ("Poc_pober_podla_dlzky_poberania",
                        stlpce(wb["Poc_pober_podla_dlzky_poberania"], 0, 3)),
                       ("ODP_starobni", stlpce(wb["Pocet_poberatelov_SD_podla_ODP"], 0, 5)),
                       ("ODP_novopriznani", stlpce(wb["Pocet_poberatelov_SD_podla_ODP"], 8, 13)),
                       ("Znizenie_sd_II_pilier",
                        stlpce(wb["Znizenie_sd_percent_II_pilier"], 0, 4, (2, 10))),
                       ("Pocet_pober_podla_veku_druhu",
                        stlpce(wb["Pocet_pober_podla_veku_druhu"], 0, 17)),
                       ("Pocet_poberatelov_podla_veku",
                        stlpce(wb["Pocet_poberatelov_podla_veku"], 0, 3, (2, 10))),
                       *((h, bloky_prac(wb[h])) for h in PRAC_HARKY)):
        ws = out.create_sheet(name)
        for r in rows:
            ws.append(r)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    print(f"{OUT.relative_to(ROOT)} — {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))

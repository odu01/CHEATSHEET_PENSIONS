#!/usr/bin/env python3
"""import_rrz.py — manažérsky report RRZ (hárky `statistiky`, `parametre`) na tidy CSV.

Zdroj je data/zdroj/RRZ_statistiky_parametre.xlsx (vyrobený skriptom
extract_rrz_sheets.py z plného reportu). Spusti po každej výmene zdroja:

    python3 tools/import_rrz.py

Čo tento skript rieši:

1. HÁROK JE ZOSTAVA, NIE TABUĽKA. `statistiky` je manažérsky prehľad: dlaždice,
   nadpisy sekcií a medzi nimi roztrúsené tabuľky, ktorých čísla sú k dispozícii
   priamo v hárku. Každá tabuľka sa preto hľadá podľa svojho NADPISU, nie podľa
   čísla riadku — po doplnení riadku v reporte sa import nerozsype, len sa posunie.
   Hneď za tým sa kontroluje, že hlavička sedí; ak nie, import spadne s menom
   tabuľky. Ticho načítané zlé stĺpce sú horšie než spadnutý import.

2. TRI DEFINÍCIE TOHO ISTÉHO DÔCHODKU. Hárok dáva každý počet aj priemer v troch
   pohľadoch: „všetci poberatelia", „nekrátené bez INÉHO dôchodku" a „sólo".
   Líšia sa o desiatky eur (SD 2026: 688,88 / 721,50 / 748,41 €), takže sú to tri
   rady jednej veličiny, nie tri veličiny — idú do jedného súboru ako rozmer
   `pohlad`, aby sa nedali omylom zmiešať do jedného radu.

3. PODIELY SA DOPOČÍTAVAJÚ, NEPREBERAJÚ. Hárok nesie podiel na dávkach len pre
   pohľad „všetci" (stĺpec H). Dopočítavame ho pre všetky tri pohľady z počtov v
   tom istom riadku, takže podiel vždy sedí k počtu vedľa neho. Pre „všetkých"
   kontrolujeme zhodu s hárkom.

4. ODVODY A VALORIZÁCIA SÚ V HÁRKU ZLOMKY. 0,04 je 4 %. Na webe sa percentá
   formátujú z čísla v percentách, takže prevádzame tu — raz, nie v každom view.

5. DÔCHODKOVÝ VEK JE TEXT. „63 r. a 8 mes." sa prevádza na mesiace (764) aj na
   roky (63,67). Ročník 1969 a mladší nemá číslo, ale pravidlo („−6 mesiacov" za
   dieťa), takže do číselného radu nepatrí a zostáva v poznámke manifestu.

6. ROK 2026 JE POLROK. Počty a priemery sú stav k júnu 2026, ale náklady a počty
   novopriznaných sú súčet za január – jún. Nie je to to isté a v grafe sa to
   nesmie čítať ako celý rok — preto to nesie `note` pri datasete aj podnadpis
   kariet.
"""

from __future__ import annotations

import csv
import math
import re
import sys
from datetime import datetime
from pathlib import Path

import rozdelenie          # tools/rozdelenie.py — percentily z priemeru, mediánu a SD

try:
    import openpyxl
except ImportError:
    sys.exit("Chýba openpyxl. Nainštaluj: pip install openpyxl")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "zdroj" / "RRZ_statistiky_parametre.xlsx"
# Vývoj podľa druhu dôchodku (12/2024, 12/2025, 06/2026 a mesačne) a rozklad zmeny
# nákladov na starobné dôchodky — z iných hárkov reportu, preto vlastný výťah:
# python3 tools/extract_rrz_detail.py <report.xlsx>
SRC_DETAIL = ROOT / "data" / "zdroj" / "RRZ_detail_druhy.xlsx"
OUT = ROOT / "data"

# Pohľady na ten istý dôchodok — poradie určuje poradie v grafe.
POHLADY = ["Všetci poberatelia", "Nekrátené bez iného dôchodku", "Sólo poberatelia"]
# Druhy dôchodku v poradí, v akom ich vykazuje report.
DRUHY = ["Starobný dôchodok", "Predčasný dôchodok", "Invalidný dôchodok do 70 %",
         "Invalidný dôchodok nad 70 %", "Vdovský/vdovecký dôchodok", "Sirotský dôchodok"]

written: list[tuple[str, int]] = []


# ── pomôcky ──────────────────────────────────────────────────────────────────

def clean(v) -> str:
    """Text bunky na jednom riadku, bez dvojitých medzier.

    Poznámkové indexy („Starobný dôchodoka", „Všetci poberateliac") sa tu
    zámerne NEodstraňujú: pravidlo „zahoď koncové malé písmeno" zožralo aj
    nadpis „…podľa pohlavia". Názvy druhov a pohľadov si preto skript drží sám
    (DRUHY, POHLADY) a bunky overuje len na začiatok textu.
    """
    if v is None:
        return ""
    return re.sub(r"\s+", " ", str(v).replace("\n", " ")).strip()


def num(v):
    """Číslo bunky; „–" a prázdno sú chýbajúca hodnota, nie nula."""
    if v is None or (isinstance(v, str) and v.strip() in {"", "–", "-", "—"}):
        return None
    return float(v)


def r(v, nd=2):
    if v is None:
        return ""
    x = round(float(v), nd)
    return int(x) if nd == 0 else x


def find(ws, text: str, col: int = 1, start: int = 1) -> int:
    """Riadok, v ktorom daný stĺpec začína daným textom. Nenájdené = chyba."""
    for row in range(start, ws.max_row + 1):
        if clean(ws.cell(row, col).value).startswith(text):
            return row
    sys.exit(f"V hárku '{ws.title}' sa nenašiel riadok začínajúci '{text}'.")


def expect(ws, row: int, col: int, text: str, table: str) -> None:
    got = clean(ws.cell(row, col).value)
    if not got.startswith(text):
        sys.exit(f"Tabuľka '{table}': v {ws.cell(row, col).coordinate} sa čakalo "
                 f"'{text}', je tam '{got}'. Zmenilo sa rozloženie hárku — oprav import.")


def write_csv(name: str, header: list[str], rows: list[list]) -> None:
    path = OUT / name
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    written.append((name, len(rows)))


def months(text: str):
    """„63 r. a 8 mes." → 764 mesiacov. Iný tvar = None (je to pravidlo, nie číslo)."""
    m = re.match(r"(\d+)\s*r\.?\s*a\s*(\d+)\s*mes", clean(text))
    return int(m.group(1)) * 12 + int(m.group(2)) if m else None


# ── hárok `statistiky` ───────────────────────────────────────────────────────

def davky_podla_druhu(ws) -> None:
    """6 druhov × 3 pohľady → počet, priemer, podiel na dávkach."""
    top = find(ws, "Dôchodkové dávky, počty poberateľov")
    head, first = top + 2, top + 4
    expect(ws, head, 1, "Druh dôchodku", "dávky podľa druhu")
    expect(ws, head + 1, 2, "Počet", "dávky podľa druhu")

    raw = []
    for i in range(len(DRUHY)):
        row = first + i
        expect(ws, row, 1, DRUHY[i][:12], "dávky podľa druhu")
        raw.append([num(ws.cell(row, c).value) for c in (2, 3, 4, 5, 6, 7, 8)])

    totals = [sum(x[i] for x in raw) for i in (0, 2, 4)]
    out = []
    for druh, x in zip(DRUHY, raw):
        for j, pohlad in enumerate(POHLADY):
            pocet, priemer = x[2 * j], x[2 * j + 1]
            out.append([druh, pohlad, int(pocet), r(priemer), r(100 * pocet / totals[j], 4)])
        # Podiel za „všetkých" hárok uvádza sám — musí sedieť na dopočítaný.
        if abs(100 * x[0] / totals[0] - 100 * x[6]) > 0.001:
            sys.exit(f"Podiel za '{druh}' nesedí na hárok — skontroluj stĺpec H.")
    write_csv("rrz_davky_druh.csv",
              ["druh", "pohlad", "pocet", "priemer_eur", "podiel_pct"], out)


def sd_vyvoj(ws) -> None:
    top = find(ws, "Priemerný starobný dôchodok – vývoj")
    expect(ws, top + 2, 1, "Rok", "vývoj SD")
    out = []
    for i in range(3):
        row = top + 4 + i
        rok = int(ws.cell(row, 1).value)
        for j, pohlad in enumerate(POHLADY):
            out.append([rok, pohlad, int(num(ws.cell(row, 2 + 2 * j).value)),
                        r(num(ws.cell(row, 3 + 2 * j).value))])
    write_csv("rrz_sd_vyvoj.csv", ["rok", "pohlad", "pocet", "priemer_eur"], out)


def sd_pohlavie(ws) -> None:
    top = find(ws, "Starobný dôchodok podľa pohlavia")
    expect(ws, top + 2, 2, "Muži", "SD podľa pohlavia")
    expect(ws, top + 2, 4, "Ženy", "SD podľa pohlavia")
    out = []
    for i in range(3):
        row = top + 4 + i
        rok = int(ws.cell(row, 1).value)
        for pohlavie, c in (("Muži", 2), ("Ženy", 4)):
            out.append([rok, pohlavie, int(num(ws.cell(row, c).value)),
                        r(num(ws.cell(row, c + 1).value))])
    write_csv("rrz_sd_pohlavie.csv", ["rok", "pohlavie", "pocet", "priemer_eur"], out)


def vstup_vystup(ws) -> None:
    top = find(ws, "Novopriznaní a odchádzajúci poberatelia")
    expect(ws, top + 2, 2, "Novopriznaní", "novopriznaní a odchádzajúci")
    out = []
    for i in range(3):
        row = top + 4 + i
        rok = int(ws.cell(row, 1).value)
        for smer, c in (("Novopriznaní", 2), ("Odchádzajúci", 4)):
            out.append([rok, smer, int(num(ws.cell(row, c).value)),
                        r(num(ws.cell(row, c + 1).value))])
    write_csv("rrz_vstup_vystup.csv", ["rok", "smer", "pocet", "priemer_eur"], out)


def kratenie(ws) -> None:
    top = find(ws, "Krátenie dôchodkov za účasť v II. pilieri")
    expect(ws, top + 2, 4, "Priemerné krátenie", "krátenie za II. pilier")
    out = []
    for druh, head in (("Starobný dôchodok", top + 3), ("Predčasný dôchodok", top + 7)):
        expect(ws, head, 1, druh, "krátenie za II. pilier")
        for i in range(3):
            row = head + 1 + i
            out.append([int(ws.cell(row, 1).value), druh,
                        int(num(ws.cell(row, 2).value)),
                        r(num(ws.cell(row, 4).value)),
                        r(num(ws.cell(row, 5).value)),
                        r(num(ws.cell(row, 6).value) / 1e6, 2)])
    write_csv("rrz_kratenie.csv",
              ["rok", "druh", "pocet", "kratenie_pct", "kratenie_eur", "uspora_mil_eur"], out)


def doba_poberania(ws) -> None:
    """Priemer a medián dĺžky poberania SD u odchádzajúcich; tabuľka je v stĺpci D."""
    # Hľadá sa až POD nadpisom tabuľky: „Ženy" je aj hlavička tabuľky podľa
    # pohlavia o sedemdesiat riadkov vyššie a prvý nález by trafil ju.
    top = find(ws, "Priemerná a mediánová dĺžka poberania", col=4)
    out = []
    for pohlavie in ("Muži", "Ženy"):
        head = find(ws, pohlavie, col=4, start=top)
        expect(ws, head, 5, "Priemer", "dĺžka poberania")
        expect(ws, head, 7, "Medián", "dĺžka poberania")
        for i in range(3):
            row = head + 1 + i
            out.append([int(ws.cell(row, 4).value), pohlavie,
                        r(num(ws.cell(row, 5).value)), r(num(ws.cell(row, 7).value), 0)])
    out.sort(key=lambda x: (x[0], x[1]))
    write_csv("rrz_doba_poberania.csv",
              ["rok", "pohlavie", "priemer_rokov", "median_rokov"], out)


def naklady(ws) -> None:
    top = find(ws, "Náklady podľa druhu dôchodku")
    head = find(ws, "Druh dôchodku", start=top)
    expect(ws, head, 2, "2024", "náklady podľa druhu")
    podiel_head = find(ws, "Druh dôchodku", start=head + 1)

    druhy, sumy = [], {}
    row = head + 1
    while clean(ws.cell(row, 1).value) not in {"Spolu", ""}:
        d = clean(ws.cell(row, 1).value)
        druhy.append(d)
        sumy[d] = [num(ws.cell(row, c).value) for c in (2, 3, 4)]
        row += 1
    expect(ws, row, 1, "Spolu", "náklady podľa druhu")
    spolu = [num(ws.cell(row, c).value) for c in (2, 3, 4)]

    podiely = {}
    for i, d in enumerate(druhy):
        prow = podiel_head + 1 + i
        expect(ws, prow, 1, d[:10], "podiel na nákladoch")
        podiely[d] = [num(ws.cell(prow, c).value) for c in (2, 3, 4)]

    out = []
    for j, rok in enumerate((2024, 2025, 2026)):
        if abs(sum(sumy[d][j] for d in druhy) - spolu[j]) > 1:
            sys.exit(f"Náklady {rok}: súčet druhov nesedí na riadok 'Spolu'.")
        for d in druhy:
            out.append([rok, d, r(sumy[d][j] / 1e6, 2), r(podiely[d][j], 4)])
    write_csv("rrz_naklady_druh.csv", ["rok", "druh", "naklady_mil_eur", "podiel_pct"], out)


def decily(ws) -> None:
    """Hranice decilov dôchodkového príjmu — popisy osi X pri grafoch pracujúcich."""
    first = find(ws, "D1", col=8)
    out = []
    for i in range(10):
        label = clean(ws.cell(first + i, 8).value)
        m = re.match(r"D(\d+)\s*(\d+)\s*–\s*(\d+)", label)
        if not m:
            sys.exit(f"Popis decilu sa nedá prečítať: {label!r}")
        d, lo, hi = int(m.group(1)), int(m.group(2)), int(m.group(3))
        out.append([f"D{d}", d, lo, hi, hi - lo])
    write_csv("rrz_decily.csv", ["decil", "poradie", "od_eur", "do_eur", "sirka_eur"], out)


# ── hárok `parametre` ────────────────────────────────────────────────────────

def veliciny(ws) -> dict:
    top = find(ws, "Výpočtové veličiny a valorizačné parametre")
    head = top + 2
    expect(ws, head, 1, "Ukazovateľ", "výpočtové veličiny")
    roky = [int(ws.cell(head, c).value) for c in (2, 3, 4)]
    keys = {"Aktuálna dôchodková hodnota": ("adh_eur", 1),
            "Štandardná valorizácia": ("valorizacia_pct", 100),
            "Životné minimum": ("zivotne_minimum_eur", 1),
            "Referenčná suma": ("referencna_suma_eur", 1)}
    data = {rok: {} for rok in roky}
    for i in range(4):
        row = head + 1 + i
        label = clean(ws.cell(row, 1).value)
        key, scale = next((v for k, v in keys.items() if label.startswith(k)), (None, None))
        if key is None:
            sys.exit(f"Neznámy parameter v riadku {row}: {label!r}")
        for j, rok in enumerate(roky):
            v = num(ws.cell(row, 2 + j).value)
            data[rok][key] = r(v * scale, 4) if v is not None else ""
    cols = [k for k, _ in keys.values()]
    write_csv("par_veliciny.csv", ["rok"] + cols,
              [[rok] + [data[rok].get(c, "") for c in cols] for rok in roky])
    return data


def dochodkovy_vek(ws) -> None:
    top = find(ws, "Dôchodkový vek podľa ročníka narodenia")
    head = top + 2
    expect(ws, head, 2, "Bez detí", "dôchodkový vek")
    deti = ["0 detí", "1 dieťa", "2 deti", "3 a viac detí"]
    out, row = [], head + 1
    while True:
        rocnik = clean(ws.cell(row, 1).value)
        if not re.fullmatch(r"\d{4}", rocnik):
            break
        for j, d in enumerate(deti):
            mes = months(ws.cell(row, 2 + j).value)
            if mes is None:
                sys.exit(f"Dôchodkový vek {rocnik}/{d} sa nedá prečítať.")
            out.append([int(rocnik), d, mes, r(mes / 12, 2)])
        row += 1
    write_csv("par_dochodkovy_vek.csv",
              ["rocnik", "deti", "vek_mesiacov", "vek_rokov"], out)


def minimalny_dochodok(ws) -> None:
    top = find(ws, "Minimálny dôchodok podľa počtu rokov")
    head = top + 2
    expect(ws, head, 2, "Násobok", "minimálny dôchodok")
    roky = [int(re.search(r"\d{4}", clean(ws.cell(head, c).value)).group()) for c in (3, 4)]
    out, row = [], head + 1
    while True:
        label = clean(ws.cell(row, 1).value)
        m = re.match(r"(\d+)\s*rok", label)
        if not m:
            break
        nasobok = num(ws.cell(row, 2).value)
        for j, rok in enumerate(roky):
            out.append([int(m.group(1)), rok, r(nasobok, 3), r(num(ws.cell(row, 3 + j).value))])
        row += 1
    write_csv("par_minimalny_dochodok.csv",
              ["roky_poistenia", "rok", "nasobok_zm", "suma_eur"], out)


def trinasty(ws) -> None:
    top = find(ws, "Výška 13. dôchodku podľa druhu dávky")
    head = top + 2
    expect(ws, head, 1, "Druh poberaného dôchodku", "13. dôchodok")
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        druh = clean(ws.cell(row, 1).value)
        out.append([druh, "2024", r(num(ws.cell(row, 2).value))])
        out.append([druh, "2025–2028", r(num(ws.cell(row, 4).value))])
        row += 1
    write_csv("par_trinasty_dochodok.csv", ["druh", "obdobie", "suma_eur"], out)


def vypocet(ws) -> None:
    top = find(ws, "Modelová matica výpočtu novopriznaného")
    head = top + 2
    expect(ws, head, 2, "POMB", "modelový výpočet")
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        pomb, odp = num(ws.cell(row, 2).value), int(num(ws.cell(row, 3).value))
        # Os kategórií potrebuje krátky a jednoznačný popis prípadu: názov
        # profilu sa opakuje pre dve dĺžky kariéry, takže sám o sebe nestačí.
        pripad = f"POMB {pomb:.1f} · {odp} rokov".replace(".", ",")
        out.append([clean(ws.cell(row, 1).value), pripad, r(pomb, 2), odp,
                    r(num(ws.cell(row, 4).value)), r(num(ws.cell(row, 5).value)),
                    clean(ws.cell(row, 6).value)])
        row += 1
    write_csv("par_vypocet.csv",
              ["profil", "pripad", "pomb", "odp_rokov", "zakladna_eur",
               "po_valorizacii_eur", "komentar"], out)


def pomb_uprava(ws) -> None:
    top = find(ws, "Úprava priemerného osobného mzdového bodu")
    head = top + 2
    expect(ws, head, 1, "Rok priznania", "úprava POMB")
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        label = clean(ws.cell(row, 1).value)
        # Posledný riadok je „2016+" — pre os treba číslo, pre tabuľku to „+".
        rok = int(re.match(r"(\d{4})", label).group(1))
        out.append([label, rok,
                    r(100 * num(ws.cell(row, 2).value), 1),
                    r(100 * num(ws.cell(row, 4).value), 1),
                    r(num(ws.cell(row, 6).value), 2)])
        row += 1
    write_csv("par_pomb_uprava.csv",
              ["rok_priznania", "rok", "nad_125_pct", "pod_1_pct", "max_pomb"], out)


def odvody(ws) -> None:
    top = find(ws, "Sadzby odvodov na starobné poistenie")
    head = top + 2
    expect(ws, head, 2, "I. pilier – zamestnanec", "sadzby odvodov")
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        vals = [num(ws.cell(row, c).value) for c in (2, 3, 4, 5, 6)]
        if abs(vals[0] + vals[1] - vals[2]) > 1e-9 or abs(vals[2] + vals[3] - vals[4]) > 1e-9:
            sys.exit(f"Sadzby za obdobie {clean(ws.cell(row, 1).value)} nesedia v súčte.")
        out.append([clean(ws.cell(row, 1).value)] + [r(100 * v, 3) for v in vals])
        row += 1
    write_csv("par_odvody.csv",
              ["obdobie", "zamestnanec_pct", "zamestnavatel_pct", "i_pilier_pct",
               "ii_pilier_pct", "spolu_pct"], out)


def narok(ws) -> None:
    top = find(ws, "Podmienky nároku na dôchodok")
    head = top + 2
    expect(ws, head, 2, "Podmienka nároku", "podmienky nároku")
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        out.append([clean(ws.cell(row, 1).value), clean(ws.cell(row, 2).value)])
        row += 1
    write_csv("par_narok.csv", ["druh", "podmienka"], out)


def psd_pravidla(ws) -> None:
    top = find(ws, "Predčasný starobný dôchodok – prahové hodnoty")
    head = top + 2
    expect(ws, head, 1, "Parameter", "pravidlá PSD")
    # Nadpisy stĺpcov sú dátumy („Do 14. 5. 2024"); do hlavičky CSV idú ako
    # stabilné názvy stĺpcov a ľudské znenie nesie manifest.
    out, row = [], head + 1
    while clean(ws.cell(row, 1).value):
        a, b = clean(ws.cell(row, 2).value), clean(ws.cell(row, 5).value)
        out.append([clean(ws.cell(row, 1).value), a, b, "áno" if a != b else "nie"])
        row += 1
    write_csv("par_psd_pravidla.csv",
              ["parameter", "do_15_5_2024", "od_15_5_2024", "zmena"], out)


# ── KPI dlaždice ─────────────────────────────────────────────────────────────

# Dlaždice hlavičky: mierka a jednotka sa NEHÁDAJÚ z popisu. Hárok drží podiely
# ako zlomky (0,2903), krátenie už ako percento (9,29) a náklady v eurách —
# jediný spoľahlivý spôsob, ako to rozlíšiť, je povedať to pri každom čísle.
#   nadpis v hárku -> (krátky názov, jednotka, násobok, desatinné miesta)
KPI = {
    "VYPLÁCANÉ DÁVKY":              ("Vyplácané dávky", "dôchodkov", 1, 0),
    "POBERATELIA STAROBNÉHO DÔCH.": ("Poberatelia starobného dôchodku", "osôb", 1, 0),
    "PRIEMERNÝ STAROBNÝ DÔCHODOK":  ("Priemerný starobný dôchodok", "EUR", 1, 2),
    "NÁKLADY NA DÔCHODKY":          ("Náklady na dôchodky", "mld. EUR", 1e-9, 2),
    "NOVOPRIZNANÝ STAROBNÝ DÔCH.":  ("Novopriznaný starobný dôchodok", "EUR", 1, 2),
    "MUŽI VS. ŽENY":                ("Muži vs. ženy", "%", 100, 2),
    "PRACUJÚCI DÔCHODCOVIA":        ("Pracujúci dôchodcovia", "%", 100, 2),
    "KRÁTENIE SD ZA II. PILIER":    ("Krátenie SD za II. pilier", "%", 1, 2),
}


def kpi(ws) -> None:
    """Osem čísel z hlavičky hárku aj s popisom, ktorý im dal autor reportu."""
    rows = []
    for top in (find(ws, "VYPLÁCANÉ DÁVKY"), find(ws, "NOVOPRIZNANÝ STAROBNÝ")):
        for col in (1, 2, 4, 6):
            label = clean(ws.cell(top, col).value)
            if not label:
                continue
            if label not in KPI:
                sys.exit(f"Nová dlaždica v hlavičke: {label!r} — doplň ju do KPI.")
            nazov, jednotka, scale, nd = KPI[label]
            rows.append([nazov, r(num(ws.cell(top + 1, col).value) * scale, nd),
                         jednotka, clean(ws.cell(top + 2, col).value)])
    if len(rows) != len(KPI):
        sys.exit(f"V hlavičke je {len(rows)} dlaždíc, čakalo sa {len(KPI)}.")
    write_csv("rrz_kpi.csv", ["ukazovatel", "hodnota", "jednotka", "popis"], rows)


# ── výťah `RRZ_detail_druhy.xlsx` ─────────────────────────────────────────────

# Blok hárku Popisne_statistiky (text v zátvorke hlavičky) → definícia v CSV.
DETAIL_POHLADY = {
    "vsetci poberatelia": "Všetci poberatelia",
    "poberatelia nekratenych dochodkov bez INYCH dochodkov": "Nekrátené bez iného dôchodku",
    "solo poberatelia": "Sólo poberatelia",
}
# Názvy druhov v Popisne_statistiky → názvy, aké nesie rrz_davky_druh.csv.
# Bloky Popisne_statistiky so skupinami mimo reálneho vymedzenia → kategória na webe.
KATEGORIE_BLOKY = {
    "poberatelia kratenych dochodkov bez INYCH dochodkov": "Krátený pri súbehu",
    "poberatelia nekratenych dochodkov s vysluhovym dochodkom": "S výsluhovým dôchodkom",
    "poberatelia nekratenych dochodkov s cudzinovym dochodkom": "S dôchodkom z cudziny",
}
DETAIL_DRUHY = {
    "Starobný dôchodok": DRUHY[0], "Predčasný dôchodok": DRUHY[1],
    "Invalidný dôchodok do 70": DRUHY[2], "Invalidný dôchodok nad 70": DRUHY[3],
    "Vdovský/Vdovecký dôchodok": DRUHY[4], "Sirotský dôchodok": DRUHY[5],
}


def davky_druh_vyvoj(ws) -> list:
    """Počet a priemer podľa roku, druhu a definície → rrz_davky_druh_vyvoj.csv.

    Vstup:  ws — hárok Popisne_statistiky z výťahu; bloky pod sebou, každý s hlavičkou
            „Rok | Typ dochodku | Pocet (…) | Priemer davok (…)"
    Výstup: žiadny; CSV s riadkom rok × druh × definícia (3 × 6 × 3 = 54 riadkov),
            stĺpce počet, priemer, medián a smerodajná odchýlka
    Príklad: (2026, Starobný dôchodok, Nekrátené bez iného dôchodku) → 1015460, 721.5, 659.7, …
    """
    out = []
    pohlad = None
    for row in ws.iter_rows(values_only=True):
        if row[0] == "Rok":
            m = re.match(r"Pocet \((.+)\)$", clean(row[2]))
            if not m or m.group(1) not in DETAIL_POHLADY | KATEGORIE_BLOKY:
                sys.exit(f"Popisne_statistiky: neznámy blok „{clean(row[2])}“ — oprav DETAIL_POHLADY.")
            pohlad = DETAIL_POHLADY.get(m.group(1))     # skupiny mimo definícií → kategorie()
            if pohlad is None:
                continue
            if not clean(row[5]).startswith("Standardna odchylka"):
                sys.exit("Popisne_statistiky: stĺpec F nie je smerodajná odchýlka — vyrob výťah znova.")
            continue
        if not isinstance(row[0], (int, float)) or pohlad is None:
            continue
        typ = clean(row[1])
        if typ not in DETAIL_DRUHY:
            sys.exit(f"Popisne_statistiky: neznámy druh „{typ}“ — oprav DETAIL_DRUHY.")
        out.append([int(row[0]), DETAIL_DRUHY[typ], pohlad, int(num(row[2])), r(num(row[3])),
                    r(num(row[4])), r(num(row[5]))])
    if {x[2] for x in out} != set(DETAIL_POHLADY.values()):
        sys.exit("Popisne_statistiky: vo výťahu nie sú všetky tri definície.")
    order = {d: i for i, d in enumerate(DRUHY)}
    porder = {p: i for i, p in enumerate(POHLADY)}
    out.sort(key=lambda x: (x[0], porder[x[2]], order[x[1]]))
    write_csv("rrz_davky_druh_vyvoj.csv",
              ["rok", "druh", "pohlad", "pocet", "priemer_eur", "median_eur", "sd_eur"], out)
    return out


def davky_mesacne(ws) -> None:
    """Počet vyplácaných dávok podľa druhu po mesiacoch → rrz_davky_mesacne.csv.

    Vstup:  ws — hárok Poc_davok_podla_druhu_doch_mes z výťahu; hlavička + riadok za mesiac,
            stĺpec A dátum, ďalej šesť druhov v poradí DRUHY
    Výstup: žiadny; CSV s riadkom mesiac × druh (30 mesiacov × 6 = 180 riadkov)
    Príklad: (2026-06, Starobný dôchodok) → 1125948
    """
    rows = list(ws.iter_rows(values_only=True))
    if clean(rows[0][0]) != "Mesiac" or len(rows[0]) < 7:
        sys.exit("Poc_davok_podla_druhu_doch_mes: hlavička nesedí — vyrob výťah znova.")
    out = []
    for row in rows[1:]:
        if row[0] is None:
            continue
        mesiac = row[0].strftime("%Y-%m")
        for druh, v in zip(DRUHY, row[1:7]):
            out.append([mesiac, druh, int(num(v))])
    write_csv("rrz_davky_mesacne.csv", ["mesiac", "druh", "pocet"], out)


# Faktory rozkladu v poradí stĺpcov hárku Rozklad_zmeny_SD; každý má dva stĺpce
# za sebou — príspevok z predošlého roka (t−1) a z bežného roka (t).
ROZKLAD_FAKTORY = ["Noví poberatelia", "Valorizácia nových", "Paušálna valorizácia",
                   "Zomrelí", "Ostatné faktory", "Prerušenie poberania"]
RIMSKE = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def rozklad_sd(ws) -> None:
    """Rozklad medziročnej zmeny nákladov na starobné dôchodky → rrz_rozklad_naklady_sd.csv.

    Vstup:  ws — hárok Rozklad_zmeny_SD z výťahu; hlavička + riadok za rok:
            rok, zmena spolu (€), 12 príspevkov (6 faktorov × t−1, t) v €, počet mesiacov
    Výstup: žiadny; CSV s riadkom rok × faktor × obdobie (13 riadkov za rok vrátane súčtu),
            v mil. €. Stĺpec `porovnanie` je popis snímky posuvníka; pri neúplnom roku
            nesie rozsah mesiacov, lebo report vtedy porovnáva rovnaké mesiace oboch rokov.
    Príklad: 2026 so 6 mesiacmi → porovnanie „2025 → 2026 (I.–VI.)“, súčet 238,88 mil. €
    """
    rows = list(ws.iter_rows(values_only=True))
    if clean(rows[0][0]) != "Rok" or len(rows[0]) != 15 or clean(rows[0][14]) != "Mesiacov v roku":
        sys.exit("Rozklad_zmeny_SD: hlavička nesedí — vyrob výťah znova.")
    out = []
    for row in rows[1:]:
        if not isinstance(row[0], (int, float)):
            continue
        rok, mesiacov = int(row[0]), int(row[14])
        porovnanie = f"{rok - 1} → {rok}"
        if mesiacov < 12:
            porovnanie += f" (I.–{RIMSKE[mesiacov]}.)"
        prispevky = [num(v) / 1e6 for v in row[2:14]]
        if abs(sum(prispevky) - num(row[1]) / 1e6) > 1e-6:
            sys.exit(f"Rozklad_zmeny_SD: {rok} — príspevky sa nesčítajú na zmenu spolu.")
        for i, faktor in enumerate(ROZKLAD_FAKTORY):
            for j, obdobie in enumerate(("t-1", "t")):
                out.append([rok, porovnanie, faktor, obdobie, r(prispevky[2 * i + j]), 0])
        out.append([rok, porovnanie, "Zmena spolu", "spolu", r(num(row[1]) / 1e6), 1])
    write_csv("rrz_rozklad_naklady_sd.csv",
              ["rok", "porovnanie", "faktor", "obdobie", "zmena_mil_eur", "je_spolu"], out)


# ── pracujúci dôchodcovia (hárky Prac_* z výťahu) ──────────────────────────────

POHLAVIA_PRAC = {"": "Spolu", "_muzi": "Muži", "_zeny": "Ženy"}
POHLAVIE_SLOVO = {"spolu": "Spolu", "muzi": "Muži", "zeny": "Ženy"}
TYP_PRACE = {
    "nie je poistenec": ("Nepracuje", "Nepracuje"),
    "len zamestnanec": ("Len zamestnanec", "Úzka definícia"),
    "len SZCO": ("Len SZČO", "Úzka definícia"),
    "len dohoda": ("Len dohoda", "Úzka definícia"),
    "zamestnanec + SZCO": ("Zamestnanec + SZČO", "Úzka definícia"),
    "zamestnanec + dohoda": ("Zamestnanec + dohoda", "Úzka definícia"),
    "SZCO + dohoda": ("SZČO + dohoda", "Úzka definícia"),
    "zamestnanec + SZCO + dohoda": ("Zamestnanec + SZČO + dohoda", "Úzka definícia"),
    "pracovny vztah s nulovým VZ": ("Pracovný vzťah s nulovým VZ", "Len v širokej definícii"),
    "iny vztah (DPO, opatrovatel, MD...)": ("Iný vzťah (DPO, opatrovateľ, MD …)", "Iný vzťah"),
}


def vek_label(v) -> str:
    """„63-64" → „63 – 64", „80+" zostáva."""
    return clean(v).replace("-", " – ")


def prac_bloky(ws) -> list[dict]:
    """Bloky hárku Prac_* z výťahu.

    Vstup:  ws — hárok; hlavička bloku „Rok 2026 (stav 202606) | … | …" v stĺpci A,
            pod ňou riadky „popis | čísla"
    Výstup: list dict {rok (int), stav (str RRRR-MM), casti (list[str] — časti hlavičky
            za rokom), stlpce (list[str]), riadky (list[(str, list[float|None])])}
    Príklad: Prac_pocet_decil_vek → 3 bloky, každý s 10 riadkami decilov a 6 vekmi
    """
    out, cur = [], None
    for r in ws.iter_rows(values_only=True):
        a = clean(r[0]) if r and r[0] is not None else ""
        m = re.match(r"Rok (\d{4}) \(stav (\d{4})(\d{2})\) \| (.+)$", a)
        if m:
            cur = {"rok": int(m.group(1)), "stav": f"{m.group(2)}-{m.group(3)}",
                   "casti": [c.strip() for c in m.group(4).split("|")],
                   "stlpce": [clean(v) for v in r[1:] if v is not None], "riadky": []}
            out.append(cur)
        elif cur and a:
            cur["riadky"].append((a, [num(v) for v in r[1:1 + len(cur["stlpce"])]]))
    if not out:
        sys.exit(f"{ws.title}: vo výťahu nie je ani jeden blok „Rok …“ — vyrob výťah znova.")
    return out


def decil(text: str) -> tuple[str, float | None, float | None]:
    """Kód a hranice decilu z popisu v reporte.

    Vstup:  text — „Doch. D1 (11.00-448.00 €)", „Prac. D1 (do 199.50 €)" alebo
            „Prac. D10 (nad 3155.61 €)"
    Výstup: (kód „D1"…„D10", dolná hranica €, horná hranica €); otvorená strana je None
    Príklad: decil("Prac. D10 (nad 3155.61 €)") → ("D10", 3155.61, None)
    """
    m = re.match(r"(?:Doch|Prac)\. (D\d+) \((.+?) ?€\)$", clean(text))
    if not m:
        sys.exit(f"Neznámy popis decilu „{text}“ — oprav funkciu decil().")
    kod, rozsah = m.group(1), m.group(2).strip()
    if rozsah.startswith("do "):
        return kod, None, float(rozsah[3:])
    if rozsah.startswith("nad "):
        return kod, float(rozsah[4:]), None
    od, do = rozsah.split("-")
    return kod, float(od), float(do)


def pracujuci(det) -> None:
    """Pracujúci dôchodcovia → štyri CSV podľa granularity a jedno s hranicami decilov.

      rrz_prac_decil_vek.csv  rok × pohlavie × decil × vek → poberatelia, podiel pracujúcich
      rrz_prac_typ_decil.csv  rok × decil × typ práce → počet (aj nepracujúci)
      rrz_prac_typ_vek.csv    rok × vek × typ práce → počet pracujúcich (úzka definícia)
      rrz_prac_matice.csv     rok × pohlavie × vek × decil dôchodku × decil pracovného príjmu
                              → počet a podiel na všetkých pracujúcich danej skupiny (%)
      rrz_prac_decily.csv     rok × druh decilu × decil → hranice v €

    Decil dôchodku je decil CELKOVÉHO dôchodkového príjmu poberateľov SD (vrátane
    vdovského a pod.) — hárky ho volajú „decil starobného dôchodku", ale hranice sú
    tie isté ako v rrz_decily.csv. Pracujúci sú v úzkej definícii.

    Vstup:  det — výťah RRZ_detail_druhy.xlsx (openpyxl)
    Výstup: žiadny; zapíše CSV. Hranice decilov sa kontrolujú: rovnaký decil v tom istom
            roku musí mať vo všetkých hárkoch tie isté hranice, inak import spadne.
    Príklad: 2026, Spolu, D10, 65 – 69 → 45 969 poberateľov, 31,9 % pracuje
    """
    hranice: dict[tuple, tuple] = {}

    def zapis_decil(rok, druh, text):
        kod, od, do = decil(text)
        key = (rok, druh, kod)
        if key in hranice and hranice[key] != (od, do):
            sys.exit(f"Decil {kod} ({druh}, {rok}) má v hárkoch rôzne hranice: "
                     f"{hranice[key]} a {(od, do)}")
        hranice[key] = (od, do)
        return kod

    # 1. decil × vek × pohlavie
    out = []
    for suf, pohl in POHLAVIA_PRAC.items():
        pocty = prac_bloky(det[f"Prac_pocet_decil_vek{suf}"])
        podiely = prac_bloky(det[f"Prac_podiel_decil_vek{suf}"])
        for bp, bq in zip(pocty, podiely):
            if bp["rok"] != bq["rok"] or bp["stlpce"] != bq["stlpce"]:
                sys.exit(f"Prac_*_decil_vek{suf}: bloky počtov a podielov si nesedia.")
            for (lab, ns), (lab2, ps) in zip(bp["riadky"], bq["riadky"]):
                kod = zapis_decil(bp["rok"], "Dôchodkový príjem", lab)
                for vek, n, pct in zip(bp["stlpce"], ns, ps):
                    out.append([bp["rok"], pohl, kod, vek_label(vek), int(n), r(pct, 1)])
    write_csv("rrz_prac_decil_vek.csv",
              ["rok", "pohlavie", "decil", "vekova_skupina", "poberatelia", "podiel_pct"], out)

    # 2. typ práce × decil
    out = []
    for b in prac_bloky(det["Prac_pocet_typprace_decil"]):
        kody = [zapis_decil(b["rok"], "Dôchodkový príjem", c) for c in b["stlpce"]]
        for lab, ns in b["riadky"]:
            if lab not in TYP_PRACE:
                sys.exit(f"Prac_pocet_typprace_decil: neznámy typ práce „{lab}“ — oprav TYP_PRACE.")
            typ, skup = TYP_PRACE[lab]
            for kod, n in zip(kody, ns):
                out.append([b["rok"], kod, typ, skup, int(n)])
    write_csv("rrz_prac_typ_decil.csv", ["rok", "decil", "typ_prace", "definicia", "pocet"], out)

    # 3. typ práce × vek
    out = []
    for b in prac_bloky(det["Prac_pocet_typprace_vek"]):
        for lab, ns in b["riadky"]:
            if lab not in TYP_PRACE:
                sys.exit(f"Prac_pocet_typprace_vek: neznámy typ práce „{lab}“ — oprav TYP_PRACE.")
            typ, skup = TYP_PRACE[lab]
            for vek, n in zip(b["stlpce"], ns):
                out.append([b["rok"], vek_label(vek), typ, skup, int(n)])
    write_csv("rrz_prac_typ_vek.csv", ["rok", "vekova_skupina", "typ_prace", "definicia", "pocet"], out)

    # 4. matice: všetky veky (decildoch_decilprac) a po vekových skupinách (vek_pohl)
    out = []
    for harok_n, harok_p in (("Prac_pocet_decildoch_decilprac", "Prac_podiel_decildoch_decilprac"),
                             ("Prac_pocet_decilprac_vek_pohl", "Prac_podiel_decilprac_vek_pohl")):
        for bp, bq in zip(prac_bloky(det[harok_n]), prac_bloky(det[harok_p])):
            if bp["casti"] != bq["casti"] or bp["rok"] != bq["rok"]:
                sys.exit(f"{harok_n}: bloky počtov a podielov si nesedia.")
            skup = bp["casti"][0]
            mv = re.match(r"Vek (.+), (spolu|muzi|zeny)$", skup)
            if mv:
                vek, pohl = vek_label(mv.group(1)), POHLAVIE_SLOVO[mv.group(2)]
            elif skup.lower() in POHLAVIE_SLOVO:
                vek, pohl = "Všetky", POHLAVIE_SLOVO[skup.lower()]
            else:
                sys.exit(f"{harok_n}: neznáma skupina „{skup}“.")
            kody_d = [zapis_decil(bp["rok"], "Dôchodkový príjem", c) for c in bp["stlpce"]]
            spolu = 0.0
            for (lab, ns), (_, ps) in zip(bp["riadky"], bq["riadky"]):
                kod_p = zapis_decil(bp["rok"], "Pracovný príjem", lab)
                for kod_d, n, pct in zip(kody_d, ns, ps):
                    out.append([bp["rok"], pohl, vek, kod_d, kod_p, int(n or 0), r(pct, 3)])
                    spolu += pct or 0
            if abs(spolu - 100) > 0.05:
                sys.exit(f"{harok_p}: matica {bp['rok']} {skup} sa nesčíta na 100 % ({spolu:.2f}).")
    write_csv("rrz_prac_matice.csv",
              ["rok", "pohlavie", "vekova_skupina", "decil_dochodku", "decil_prace", "pocet", "podiel_pct"], out)

    # 5. hranice decilov
    poradie = {"Dôchodkový príjem": 0, "Pracovný príjem": 1}
    out = [[rok, druh, kod, int(kod[1:]), r(od), r(do)]
           for (rok, druh, kod), (od, do) in hranice.items()]
    out.sort(key=lambda x: (x[0], poradie[x[1]], x[3]))
    write_csv("rrz_prac_decily.csv", ["rok", "druh_decilu", "decil", "poradie", "od_eur", "do_eur"], out)


# ── percentily na boxploty ────────────────────────────────────────────────────

# Stĺpce hárku Data_decilove_rozdelenie (bez roka) → miera v CSV a blok Popisne_statistiky,
# ktorý nesie presný medián tej istej miery (None = medián sa odhadne z decilov).
MIERY_DECIL = {
    "med_sd": ("Starobný dôchodok — všetci poberatelia", "Všetci poberatelia"),
    "med_real": ("Reálny starobný dôchodok", "Nekrátené bez iného dôchodku"),
    "med_celkovy": ("Celkový dôchodkový príjem", None),
}
PERCENTILY = [5, 15, 25, 35, 45, 50, 55, 65, 75, 85, 95]


def percentil_z_histogramu(pasma: list[tuple[float, float]], p: float) -> float:
    """Percentil z početností po pásmach lineárnou interpoláciou vnútri pásma.

    Vstup:  pasma — list (dolná hranica €, počet), zoradený; šírka pásma = rozdiel
            susedných hraníc (posledné pásmo ako predposledné), p — percentil 0–100
    Výstup: float — € mesačne
    Príklad: pásma po 50 €, p = 50 → hodnota, pod ktorou je polovica dôchodkov
    """
    total = sum(n for _, n in pasma)
    ciel = total * p / 100
    kum = 0.0
    for i, (od, n) in enumerate(pasma):
        sirka = (pasma[i + 1][0] - od) if i + 1 < len(pasma) else (od - pasma[i - 1][0])
        if kum + n >= ciel and n > 0:
            return od + sirka * (ciel - kum) / n
        kum += n
    return pasma[-1][0]


def percentily(det) -> None:
    """Percentily výšky dôchodku → rrz_percentily.csv (krabicové grafy).

    Dva zdroje, rovnaké stĺpce:
      • Data_decilove_rozdelenie — medián každého decilu je presne 5., 15., …, 95.
        percentil celého rozdelenia (decil k pokrýva percentily 10k−10 až 10k);
        medián (50. percentil) je z Popisne_statistiky, pri celkovom príjme, kde tam nie je,
        priemer 45. a 55. percentilu
      • Distribucia_SD_50 — reálny SD po pásmach 50 € podľa pohlavia, posledný mesiac;
        percentily lineárnou interpoláciou vnútri pásma (chyba najviac pol pásma)

    Vstup:  det — výťah RRZ_detail_druhy.xlsx
    Výstup: žiadny; CSV s riadkom rok × miera × pohlavie a stĺpcami p05 … p95
    Príklad: 2026, Reálny starobný dôchodok, Spolu → p25 = 535,1 €, p50 = 659,7 €, p75 = 847,7 €
    """
    # mediány z Popisne_statistiky: (rok, blok) → medián SD
    mediany, blok = {}, None
    for row in det["Popisne_statistiky"].iter_rows(values_only=True):
        if row[0] == "Rok":
            m = re.match(r"Pocet \((.+)\)$", clean(row[2]))
            blok = DETAIL_POHLADY.get(m.group(1)) if m else None
            if clean(row[4]) and not clean(row[4]).startswith("Median"):
                sys.exit("Popisne_statistiky: stĺpec E nie je medián — vyrob výťah znova.")
            continue
        if isinstance(row[0], (int, float)) and clean(row[1]) == "Starobný dôchodok" and blok:
            mediany[(int(row[0]), blok)] = num(row[4])

    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    if head[0] != "decil" or len(rows) != 11:
        sys.exit("Data_decilove_rozdelenie: čaká sa hlavička „decil“ a 10 decilov.")
    out = []
    roky = sorted({int(h[-4:]) for h in head[1:]})
    for rok in roky:
        for pref, (miera, blok_med) in MIERY_DECIL.items():
            col = head.index(f"{pref}{rok}")
            dec = [num(r_[col]) for r_ in rows[1:]]          # p5, p15, …, p95
            p = dict(zip([5, 15, 25, 35, 45, 55, 65, 75, 85, 95], dec))
            if blok_med and (rok, blok_med) in mediany:
                p[50] = mediany[(rok, blok_med)]
                metoda = "mediány decilov; medián presný"
            else:
                p[50] = (p[45] + p[55]) / 2
                metoda = "mediány decilov; medián ako priemer 45. a 55. percentilu"
            out.append([rok, miera, "Spolu", *[r(p[k], 1) for k in PERCENTILY], metoda])

    hist = list(det["Distribucia_SD_50"].iter_rows(values_only=True))
    if [clean(v) for v in hist[0][:5]] != ["pasmo_od", "pasmo_stred", "muzi", "zeny", "spolu"]:
        sys.exit("Distribucia_SD_50: hlavička nesedí — vyrob výťah znova.")
    rok_hist = roky[-1]
    for col, pohl in ((2, "Muži"), (3, "Ženy"), (4, "Spolu")):
        pasma = [(float(h[0]), float(h[col] or 0)) for h in hist[1:] if isinstance(h[0], (int, float))]
        out.append([rok_hist, "Reálny starobný dôchodok (pásma po 50 €)", pohl,
                    *[r(percentil_z_histogramu(pasma, k), 1) for k in PERCENTILY],
                    "histogram po 50 €; lineárna interpolácia v pásme"])
    write_csv("rrz_percentily.csv",
              ["rok", "miera", "pohlavie", *[f"p{k:02d}" for k in PERCENTILY], "metoda"], out)


def kvantil(body: list[tuple[float, float]], p: float) -> float:
    """Kvantil z bodov distribučnej funkcie lineárnou interpoláciou.

    Vstup:  body — list (suma €, F ∈ [0, 1]) zoradený podľa sumy; p (float) — 0 až 1
    Výstup: float — suma €, pod ktorou je podiel p poberateľov
    Príklad: kvantil([(0, 0), (500, 0.5), (1000, 1)], 0.25) → 250.0
    """
    for (x0, f0), (x1, f1) in zip(body, body[1:]):
        if f1 >= p and f1 > f0:
            return x0 + (x1 - x0) * (p - f0) / (f1 - f0)
    return body[-1][0]


def cdf_z_decilov(hranice: list[tuple], med: list[float], pocty: list[float]) -> list[tuple[float, float]]:
    """Body distribučnej funkcie skupiny z jej počtov v deciloch celého rozdelenia.

    Vnútri decilu ide lomená čiara cez (dolná hranica, medián decilu, horná hranica);
    horná polovica D10 nie je priamka po maximum (4 000+ €) — väčšina je tesne nad
    mediánom. Chvost je Paretov: 1 − F(x) ∝ x^(−α), α z mediánov D9 a D10 (85. a 95.
    percentil celku): 0,15 / 0,05 = (m10 / m9)^α.

    Vstup:  hranice (list[(od, do)], 10) — hranice decilov €; med (list[float], 10) —
            medián každého decilu; pocty (list[float], 10) — počet skupiny v decile
    Výstup: list (suma €, F ∈ [0, 1]) zoradený podľa sumy
    Príklad: cdf_z_decilov(hranice_2026, mediany_2026, pocty_muzov) → [(6.0, 0.0), …]
    Predpoklad: tvar rozdelenia vnútri decilu je pre každú skupinu rovnaký.
    """
    alfa = math.log(3) / math.log(med[9] / med[8])
    n = sum(pocty)
    body, kum = [(hranice[0][0], 0.0)], 0.0
    for i, ((od, do), m, k) in enumerate(zip(hranice, med, pocty)):
        body.append((m, (kum + k / 2) / n))
        if i == 9:
            for q in (0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 0.98):
                body.append((m * (1 - q) ** (-1 / alfa), (kum + k / 2 + q * k / 2) / n))
        kum += k
        body.append((do, kum / n))
    return body


def percentily_vek(det) -> None:
    """Percentily celkového dôchodkového príjmu podľa veku → rrz_percentily_vek.csv.

    Report dáva počet poberateľov SD v každom decile celkového dôchodkového príjmu
    a vekovej skupine (Prac_pocet_decil_vek), hranice decilov a medián každého decilu
    (Data_decilove_rozdelenie). Z toho sa dá poskladať rozdelenie každej vekovej
    skupiny: vnútri decilu ide distribučná funkcia lomenou čiarou cez (dolná hranica,
    medián decilu, horná hranica); horná polovica D10 má Paretov chvost. Predpoklad:
    tvar rozdelenia vnútri decilu je pre všetky veky rovnaký. Chyba je preto najväčšia
    v širokých krajných decilech (D1 6 – 476 €, D10 1 112 – 4 393 €), teda pri 5. a
    95. percentile skupín, ktoré majú v krajnom decile veľa ľudí.

    Vstup:  det — výťah RRZ_detail_druhy.xlsx
    Výstup: žiadny; CSV rok × dôchodok × veková skupina → p05, p25, p50, p75, p95
    Príklad: 2026, 65 – 69 → medián okolo 760 €
    Kontrola: za všetky veky spolu musia vyjsť mediány decilov 1, 3, 8 a 10 (± 3 €).
    """
    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    mediany = {}
    for b in prac_bloky(det["Prac_pocet_decil_vek"]):
        col = head.index(f"med_celkovy{b['rok']}")
        mediany[b["rok"]] = [num(r_[col]) for r_ in rows[1:]]

    out = []
    for b in prac_bloky(det["Prac_pocet_decil_vek"]):
        hranice = [decil(lab)[1:] for lab, _ in b["riadky"]]
        med = mediany[b["rok"]]
        pocty_vek = list(zip(*[ns for _, ns in b["riadky"]]))      # [vek][decil]
        spolu = [sum(ns) for _, ns in b["riadky"]]
        test = cdf_z_decilov(hranice, med, spolu)
        for p, k in ((0.05, 0), (0.25, 2), (0.75, 7), (0.95, 9)):
            # Decily bez skupiny 55 – 59 nemajú presne po 10 %, preto tolerancia 3 €.
            if abs(kvantil(test, p) - med[k]) > 3:
                sys.exit(f"percentily_vek: {b['rok']} — {p:.0%} sa nezhoduje s mediánom D{k + 1}.")
        for vek, pocty in zip(b["stlpce"], pocty_vek):
            body = cdf_z_decilov(hranice, med, pocty)
            out.append([b["rok"], "Celkový dôchodkový príjem", vek_label(vek),
                        *[r(kvantil(body, p), 1) for p in (0.05, 0.25, 0.5, 0.75, 0.95)]])
    write_csv("rrz_percentily_vek.csv",
              ["rok", "dochodok", "vekova_skupina", "p05", "p25", "p50", "p75", "p95"], out)


# Dôchodok vo filtri stránky Rozptyl → (druh v reporte, blok hárku
# Statistiky_doch_podla_pohlavia). Ostatné druhy sú v reálnom vymedzení ako na celom webe.
REALNE_BLOK = "nekratenych dochodkov bez INYCH dochodkov"
VSETCI_BLOK = "vsetci poberatelia"
ROZPATIE_POHLAVIE = [
    ("Starobný — všetci poberatelia", "Starobný dôchodok", VSETCI_BLOK),
    ("Starobný — reálny", "Starobný dôchodok", REALNE_BLOK),
    ("Predčasný", "Predčasný dôchodok", REALNE_BLOK),
    ("Invalidný do 70 %", "Invalidný dôchodok do 70 %", REALNE_BLOK),
    ("Invalidný nad 70 %", "Invalidný dôchodok nad 70 %", REALNE_BLOK),
    ("Vdovský/vdovecký", "Vdovský/vdovecký dôchodok", REALNE_BLOK),
    ("Sirotský", "Sirotský dôchodok", REALNE_BLOK),
]
BOX_BODY = [5, 25, 50, 75, 95]


def percentily_pohlavie(det) -> None:
    """Rozpätie dôchodku mužov a žien pre každý dôchodok vo filtri → rrz_percentily_pohlavie.csv.

    Tri zdroje podľa toho, čo report dáva:
      • celkový dôchodkový príjem — počty poberateľov SD v deciloch celkového príjmu za
        mužov a ženy (Prac_pocet_decil_vek_muzi/_zeny, súčet vekových skupín), hranice a
        mediány decilov; rovnaká metóda ako percentily podľa veku (cdf_z_decilov)
      • reálny starobný dôchodok v poslednom roku — počty po pásmach 50 € podľa pohlavia
        (Distribucia_SD_50), lineárna interpolácia v pásme
      • ostatné — priemer, medián a smerodajná odchýlka za mužov a ženy
        (Statistiky_doch_podla_pohlavia) → posunuté lognormálne rozdelenie
        (tools/rozdelenie.py); medián je presný, ostatné percentily odhad
    Sólo poberatelia nemajú v reporte rozpad podľa pohlavia, preto tu nie sú.

    Vstup:  det — výťah RRZ_detail_druhy.xlsx
    Výstup: žiadny; CSV rok × dôchodok × pohlavie (Muži, Ženy) → p05, p25, p50, p75, p95, metóda
    Príklad: 2026, Starobný — reálny, Ženy → p50 = 594,7 €
    Kontrola: v poslednom roku sa odhad z momentov pri reálnom SD nesmie od pásiem líšiť
    o viac než 30 € v žiadnom z piatich percentilov — inak tvar rozdelenia nesedí a
    odhad ostatných druhov by nebol dôveryhodný.
    """
    out = []
    # 1. celkový príjem
    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    for suf, pohl in (("_muzi", "Muži"), ("_zeny", "Ženy")):
        for b in prac_bloky(det[f"Prac_pocet_decil_vek{suf}"]):
            med = [num(r_[head.index(f"med_celkovy{b['rok']}")]) for r_ in rows[1:]]
            hranice = [decil(lab)[1:] for lab, _ in b["riadky"]]
            body = cdf_z_decilov(hranice, med, [sum(ns) for _, ns in b["riadky"]])
            out.append([b["rok"], "Celkový dôchodkový príjem", pohl,
                        *[r(kvantil(body, p / 100), 1) for p in BOX_BODY],
                        "počty v deciloch celkového príjmu"])

    # 2. momenty podľa druhu a pohlavia
    mom, pohl, blok = {}, None, None
    for row in det["Statistiky_doch_podla_pohlavia"].iter_rows(values_only=True):
        if row[0] == "Rok":
            text = clean(row[2])
            pohl = "Muži" if "muzov" in text else "Ženy"
            blok = next((b for b in (REALNE_BLOK, VSETCI_BLOK) if b in text), None)
            continue
        if isinstance(row[0], (int, float)) and blok:
            mom[(int(row[0]), DETAIL_DRUHY[clean(row[1])], blok, pohl)] = (
                num(row[3]), num(row[4]), num(row[5]))
    roky = sorted({k[0] for k in mom})

    # 3. pásma reálneho SD v poslednom roku
    hist = list(det["Distribucia_SD_50"].iter_rows(values_only=True))
    pasma = {pohl_: [(float(h[0]), float(h[col] or 0)) for h in hist[1:]
                     if isinstance(h[0], (int, float))]
             for col, pohl_ in ((2, "Muži"), (3, "Ženy"))}

    for rok in roky:
        for nazov, druh, blok_ in ROZPATIE_POHLAVIE:
            for pohl_ in ("Muži", "Ženy"):
                key = (rok, druh, blok_, pohl_)
                if key not in mom:
                    sys.exit(f"Statistiky_doch_podla_pohlavia: chýba {key}.")
                odhad = rozdelenie.percentily(*mom[key], BOX_BODY)
                if odhad is None:
                    sys.exit(f"percentily_pohlavie: {key} — priemer, medián a SD nemajú "
                             f"posunuté lognormálne rozdelenie.")
                if nazov == "Starobný — reálny" and rok == roky[-1]:
                    hodnoty = [percentil_z_histogramu(pasma[pohl_], p) for p in BOX_BODY]
                    for p, h, o in zip(BOX_BODY, hodnoty, odhad):
                        if abs(h - o) > 30:
                            sys.exit(f"percentily_pohlavie: {rok} {pohl_} p{p} — odhad z "
                                     f"momentov {o:.0f} € vs. pásma {h:.0f} €.")
                    metoda = "histogram po 50 €; lineárna interpolácia v pásme"
                else:
                    hodnoty = odhad
                    metoda = "odhad z priemeru, mediánu a smerodajnej odchýlky"
                out.append([rok, nazov, pohl_, *[r(v, 1) for v in hodnoty], metoda])

    poradie = {n: i for i, n in enumerate(["Celkový dôchodkový príjem",
                                           *[x[0] for x in ROZPATIE_POHLAVIE]])}
    out.sort(key=lambda x: (x[0], poradie[x[1]], x[2] != "Muži"))
    write_csv("rrz_percentily_pohlavie.csv",
              ["rok", "dochodok", "pohlavie", "p05", "p25", "p50", "p75", "p95", "metoda"], out)


# Miery hárku Data_decilove_rozdelenie → názov dôchodku vo filtri webu (rovnaký ako
# na stránke Rozptyl dôchodkov).
MIERY_DECIL_WEB = {"med_celkovy": "Celkový dôchodkový príjem",
                   "med_sd": "Starobný — všetci poberatelia",
                   "med_real": "Starobný — reálny"}
SKUPINY_DOCHODKOV = {1: "1 dôchodok", 2: "2 dôchodky", 3: "3 dôchodky", 4: "4 dôchodky"}


def decily_mediany(det) -> None:
    """Medián v každom decile troch mier dôchodku → rrz_decily_mediany.csv.

    Vstup:  det — výťah; hárok Data_decilove_rozdelenie (decil × miera × rok)
    Výstup: žiadny; CSV rok × dôchodok × decil → medián decilu (€)
    Príklad: 2026, Celkový dôchodkový príjem, D10 → 1265.6
    """
    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    roky = sorted({int(h[-4:]) for h in head[1:]})
    out = []
    for rok in roky:
        for pref, nazov in MIERY_DECIL_WEB.items():
            col = head.index(f"{pref}{rok}")
            for i, r_ in enumerate(rows[1:], start=1):
                out.append([rok, nazov, clean(r_[0]), i, r(num(r_[col]), 1)])
    write_csv("rrz_decily_mediany.csv", ["rok", "dochodok", "decil", "poradie", "median_eur"], out)


def krivka_z_decilov(med: list[float], hranice: list | None = None) -> list[tuple[float, float]]:
    """Body kumulatívnej distribúcie z mediánov decilov (a hraníc, ak sú).

    Vstup:  med (list[float, 10]) — medián každého decilu = 5., 15., …, 95. percentil;
            hranice (list[(od, do)], 10 | None) — hranice decilov, ak sú známe
    Výstup: list (príjem €, kumulatívny podiel %) zoradený podľa príjmu, od 0 € po 2 000 €;
            nad 95. percentilom Paretov chvost 1 − F = 5 % · (x / p95)^(−α),
            α = ln 3 / ln(p95 / p85)
    Príklad: krivka_z_decilov([391.5, …, 1265.6]) → [(0, 0), (391.5, 5), …, (2000, 99.8)]
    """
    alfa = math.log(3) / math.log(med[9] / med[8])
    body = [(0.0, 0.0)]
    for k in range(10):
        body.append((med[k], 10 * k + 5))
        if hranice and k < 9:
            body.append((hranice[k][1], 10 * k + 10))
    x = (math.floor(med[9] / 50) + 1) * 50
    while x <= 2000:
        body.append((x, 100 - 5 * (x / med[9]) ** (-alfa)))
        x += 50
    return body


def na_krivke(body: list[tuple[float, float]], x: float) -> float:
    """Kumulatívny podiel v bode x lineárnou interpoláciou medzi bodmi krivky."""
    for (x0, f0), (x1, f1) in zip(body, body[1:]):
        if x0 <= x <= x1:
            return f0 if x1 == x0 else f0 + (f1 - f0) * (x - x0) / (x1 - x0)
    return body[-1][1]


def kumulativ_prijem(det) -> None:
    """Kumulatívna distribúcia výšky dôchodku → rrz_kumulativ_prijem.csv.

    Pre tri miery, ktoré majú v reporte mediány decilov (celkový dôchodkový príjem,
    SD všetci poberatelia, SD reálny): v mediáne k-teho decilu je (10k − 5) %
    poberateľov, medzi bodmi lomená čiara, nad 95. percentilom Paretov chvost.
    Celkový príjem má navyše hranice decilov (v hornej hranici k-teho decilu 10k %).
    K tomu tri hranice — 50, 75 a 100 % priemernej mzdy (Poc_SD_doch_prijem_nad_1000):
    pri celkovom príjme s podielom z reportu, pri ostatných mierach s hodnotou krivky.

    Vstup:  det — výťah; Prac_pocet_decil_vek, Data_decilove_rozdelenie,
            Poc_SD_doch_prijem_nad_1000
    Výstup: žiadny; CSV rok × dôchodok × krivka × príjem → kumulatívny podiel (%)
    Príklad: 2026, Celkový dôchodkový príjem, 50 % priemernej mzdy → 853,5 €, 71,8 %
    Pozor: krivka celkového príjmu je za poberateľov SD bez cudzinového a výsluhového
    dôchodku, hranice mzdy z reportu za všetkých poberateľov SD (rozdiel asi 1 p. b.).
    """
    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    hranice_rok = {b["rok"]: [decil(lab)[1:] for lab, _ in b["riadky"]]
                   for b in prac_bloky(det["Prac_pocet_decil_vek"])}
    mzda = {}
    for r_ in list(det["Poc_SD_doch_prijem_nad_1000"].iter_rows(values_only=True))[1:]:
        if isinstance(r_[8], (int, float)) and isinstance(r_[9], (int, float)):
            mzda.setdefault(int(r_[8]), []).append((int(r_[9]), num(r_[11]), num(r_[12])))
    out = []
    for rok in sorted(hranice_rok):
        for pref, nazov in MIERY_DECIL_WEB.items():
            med = [num(r_[head.index(f"{pref}{rok}")]) for r_ in rows[1:]]
            body = krivka_z_decilov(med, hranice_rok[rok] if pref == "med_celkovy" else None)
            for xx, f in body:
                out.append([rok, nazov, "Kumulatívna distribúcia", r(xx, 1), r(f, 2)])
            for pct, x_eur, podiel in mzda.get(rok, []):
                y = podiel if pref == "med_celkovy" else na_krivke(body, x_eur)
                out.append([rok, nazov, f"{pct} % priemernej mzdy", r(x_eur, 2), r(y, 2)])
    write_csv("rrz_kumulativ_prijem.csv",
              ["rok", "dochodok", "krivka", "prijem_eur", "kum_podiel_pct"], out)


def davky_druh_pohlavie(det) -> None:
    """Reálny priemer podľa druhu dôchodku a pohlavia → rrz_davky_druh_pohlavie.csv.

    Vstup:  det — výťah; Statistiky_doch_podla_pohlavia (bloky mužov a žien, nekrátené bez
            INÝCH dôchodkov) a Popisne_statistiky (rovnaký blok za všetkých — „Spolu")
    Výstup: žiadny; CSV rok × druh × pohlavie (Spolu, Muži, Ženy) → počet, priemer
    Príklad: 2026, Starobný dôchodok, Ženy → 601 381, 645,13 €
    Kontrola: muži + ženy = spolu (počet) v každom roku a druhu.
    """
    out, pohl, realne = [], None, False
    for row in det["Statistiky_doch_podla_pohlavia"].iter_rows(values_only=True):
        if row[0] == "Rok":
            pohl = "Muži" if "muzov" in str(row[2]) else "Ženy"
            realne = "nekratenych dochodkov bez INYCH" in str(row[2])
            continue
        if not realne or not isinstance(row[0], (int, float)):
            continue
        typ = clean(row[1])
        if typ not in DETAIL_DRUHY:
            sys.exit(f"Statistiky_doch_podla_pohlavia: neznámy druh „{typ}“.")
        out.append([int(row[0]), DETAIL_DRUHY[typ], pohl, int(num(row[2])), r(num(row[3]))])
    spolu = {}
    blok = None
    for row in det["Popisne_statistiky"].iter_rows(values_only=True):
        if row[0] == "Rok":
            m = re.match(r"Pocet \((.+)\)$", clean(row[2]))
            blok = m.group(1) if m else None
            continue
        if blok == "poberatelia nekratenych dochodkov bez INYCH dochodkov" and isinstance(row[0], (int, float)):
            spolu[(int(row[0]), DETAIL_DRUHY[clean(row[1])])] = (int(num(row[2])), r(num(row[3])))
    for (rok, druh), (n, p) in spolu.items():
        mz = sum(x[3] for x in out if x[0] == rok and x[1] == druh and x[2] in ("Muži", "Ženy"))
        if mz != n:
            sys.exit(f"Statistiky_doch_podla_pohlavia: {rok} {druh} — muži + ženy {mz} ≠ spolu {n}.")
        out.append([rok, druh, "Spolu", n, p])
    poradie_p = {"Spolu": 0, "Muži": 1, "Ženy": 2}
    poradie_d = {d: i for i, d in enumerate(DRUHY)}
    out.sort(key=lambda x: (x[0], poradie_d[x[1]], poradie_p[x[2]]))
    write_csv("rrz_davky_druh_pohlavie.csv", ["rok", "druh", "pohlavie", "pocet", "priemer_eur"], out)


def sucasne_poberanie(det) -> None:
    """Koľko dôchodkov poberá jeden človek, po mesiacoch → rrz_sucasne_poberanie.csv.

    Vstup:  det — výťah; hárok Poc_sucasne_pober_doch_mesacne (mesiac, osoby s 1 – 4
            dôchodkami, spolu); rátajú sa všetky druhy vrátane výsluhového, cudzinového
            a štátneho
    Výstup: žiadny; CSV mesiac × počet dôchodkov → osoby
    Príklad: 2026-06, 2 dôchodky → 364 055 osôb
    """
    rows = list(det["Poc_sucasne_pober_doch_mesacne"].iter_rows(values_only=True))
    if not clean(rows[0][1]).startswith("Počet osôb poberajúcich 1"):
        sys.exit("Poc_sucasne_pober_doch_mesacne: hlavička nesedí — vyrob výťah znova.")
    out = []
    for r_ in rows[1:]:
        if r_[0] is None:
            continue
        osoby = [int(num(v)) for v in r_[1:5]]
        if sum(osoby) != int(num(r_[5])):
            sys.exit(f"Poc_sucasne_pober_doch_mesacne: {r_[0]:%Y-%m} sa nesčíta na Spolu.")
        for k, n in zip(range(1, 5), osoby):
            out.append([r_[0].strftime("%Y-%m"), k, SKUPINY_DOCHODKOV[k], n])
    write_csv("rrz_sucasne_poberanie.csv", ["mesiac", "pocet_dochodkov", "skupina", "osoby"], out)


# Prílev do druhov podľa hárkov New_* : hárok → (cieľový stav, [pôvod stĺpca B, C, D, E]).
# None = stĺpec je prázdny. Pozor: v New_INVnad70 je stĺpec C nadpísaný „z invalidného
# dôchodku nad 70 %" a je nulový, kým stĺpec D („x") nesie prechody z invalidného do 70 %.
PRILEV = {
    "New_SD": ("Starobný", ["Bez dôchodku", "Invalidný nad 70 %", "Invalidný do 70 %", "Predčasný"]),
    "New_PSD": ("Predčasný", ["Bez dôchodku", "Invalidný nad 70 %", "Invalidný do 70 %", None]),
    "New_INVdo70": ("Invalidný do 70 %", ["Bez dôchodku", "Invalidný nad 70 %", None, None]),
    "New_INVnad70": ("Invalidný nad 70 %", ["Bez dôchodku", None, "Invalidný do 70 %", None]),
    "New_VD": ("Vdovský/vdovecký", ["Bez dôchodku", None, None, None]),
    "New_SIR": ("Sirotský", ["Bez dôchodku", None, None, None]),
}
# Stav na webe → stĺpec v hárku Poc_davok_podla_druhu_doch_mes (poradie DRUHY).
STAV_DRUH = {"Starobný": 0, "Predčasný": 1, "Invalidný do 70 %": 2, "Invalidný nad 70 %": 3,
             "Vdovský/vdovecký": 4, "Sirotský": 5}


# Hárok New_* → druh, ako ho pomenúva Sociálna poisťovňa (graf priemerov na tej istej
# stránke je z jej údajov a filter druhu musí sedieť na oba grafy). Invalidné dôchodky
# do a nad 70 % sú spolu ako v údajoch SP.
NOVO_DRUH = {"New_SD": "Starobný", "New_PSD": "Predčasný starobný",
             "New_INVdo70": "Invalidný", "New_INVnad70": "Invalidný",
             "New_VD": "Vdovský a vdovecký", "New_SIR": "Sirotský"}
NOVO_POVOD = {"Bez dôchodku": "Noví v systéme", "Predčasný": "Z predčasného"}


def novopriznane(det) -> None:
    """Novopriznané dôchodky po mesiacoch podľa pôvodu → rrz_novopriznane.csv.

    Výpočet reportu RRZ (hárky New_*): nový poberateľ druhu je každý, kto ho
    v mesiaci poberá a v predošlom mesiaci nepoberal — noví v systéme aj prechody
    z iného druhu. Nový starobný dôchodca je teda aj ten, komu sa predčasný alebo
    invalidný dôchodok zmenil na starobný. Pri invalidných dôchodkoch (do a nad 70 %
    spolu) je prechod medzi stupňami samostatný pôvod „Zmena stupňa invalidity“.

    Vstup:  det — výťah; New_SD, New_PSD, New_INVdo70, New_INVnad70, New_VD, New_SIR
            (stĺpce podľa PRILEV — v New_INVnad70 nesie čísla stĺpec „x“)
    Výstup: žiadny; CSV mesiac × druh × pôvod → počet osôb
    Príklad: 2025-03, Starobný, Z predčasného → 2 000 a viac (vlna po 40 rokoch poistenia)
    Kontrola: súčet pôvodov musí dať stĺpec „Súčet“ hárku v každom mesiaci.
    """
    out = {}
    for harok, (ciel, povody) in PRILEV.items():
        druh = NOVO_DRUH[harok]
        for r_ in list(det[harok].iter_rows(values_only=True))[1:]:
            if r_[0] is None:
                continue
            mes = r_[0].strftime("%Y-%m")
            spolu = 0
            for povod, v in zip(povody, r_[1:5]):
                if not povod:
                    continue
                n = int(num(v) or 0)
                spolu += n
                if povod.startswith("Invalidný"):
                    pov = "Zmena stupňa invalidity" if druh == "Invalidný" else "Z invalidného"
                else:
                    pov = NOVO_POVOD[povod]
                key = (mes, druh, pov)
                out[key] = out.get(key, 0) + n
            if spolu != int(num(r_[5])):
                sys.exit(f"{harok} {mes}: súčet pôvodov {spolu} ≠ stĺpec Súčet {int(num(r_[5]))}.")
    poradie_d = {d: i for i, d in enumerate(dict.fromkeys(NOVO_DRUH.values()))}
    poradie_p = {p: i for i, p in enumerate(["Noví v systéme", "Z predčasného", "Z invalidného",
                                             "Zmena stupňa invalidity"])}
    rows = [[m, d, p, n] for (m, d, p), n in out.items()]
    rows.sort(key=lambda x: (x[0], poradie_d[x[1]], poradie_p[x[2]]))
    write_csv("rrz_novopriznane.csv", ["mesiac", "druh", "povod", "pocet"], rows)


def prechody(det) -> None:
    """Prechody medzi stavmi po rokoch → rrz_prechody.csv (prúdový diagram).

    Prílev do každého druhu je z hárkov New_* (noví v systéme = z neaktivity, prechody
    z predčasného a invalidných). Odchody zo stavu, ktoré hárky nemajú, sa dopočítajú
    zo zmeny počtu dávok (Poc_davok_podla_druhu_doch_mes):
        odchod = stav na začiatku + prílev − prechody do iných druhov − stav na konci.
    Zo starobného je odchod takmer výlučne úmrtie („Zomretí"; za 2025 sa zhoduje
    s počtom odchodov v reporte na 0,6 %), z ostatných druhov úmrtie alebo zánik nároku.

    Obdobia: 01/2024 → 12/2024 (prílev II. – XII.), 12/2024 → 12/2025, 12/2025 → 06/2026
    a súčet za celé obdobie 01/2024 → 06/2026 (počet prechodov, jeden človek ich môže mať viac).

    Vstup:  det — výťah; New_*, Poc_davok_podla_druhu_doch_mes
    Výstup: žiadny; CSV obdobie × odkiaľ × kam → počet osôb (+ či je to z reportu)
    Príklad: 2025, Predčasný → Starobný: 19 433
    """
    stav = {}
    for r_ in list(det["Poc_davok_podla_druhu_doch_mes"].iter_rows(values_only=True))[1:]:
        if r_[0] is not None:
            stav[r_[0].strftime("%Y-%m")] = [int(num(v)) for v in r_[1:7]]
    prilev = {}
    for harok, (ciel, povody) in PRILEV.items():
        for r_ in list(det[harok].iter_rows(values_only=True))[1:]:
            if r_[0] is None:
                continue
            mes = r_[0].strftime("%Y-%m")
            for povod, v in zip(povody, r_[1:5]):
                if povod and num(v):
                    key = (mes, povod, ciel)
                    prilev[key] = prilev.get(key, 0) + int(num(v))
    obdobia = [("2024 (II. – XII.)", "2024-01", "2024-12"), ("2025", "2024-12", "2025-12"),
               ("2026 (I. – VI.)", "2025-12", "2026-06"),
               # súčet za celé obdobie — posuvník ho dá na koniec (písmeno sa radí za číslice)
               ("Spolu II/2024 – VI/2026", "2024-01", "2026-06")]
    out = []
    for nazov, od, do in obdobia:
        if od not in stav or do not in stav:
            continue
        toky = {}
        for (mes, povod, ciel), v in prilev.items():
            if od < mes <= do:
                toky[(povod, ciel)] = toky.get((povod, ciel), 0) + v
        for (povod, ciel), v in sorted(toky.items()):
            out.append([nazov, 0, povod, 1, ciel, v, "report"])
        for st, i in STAV_DRUH.items():
            pri = sum(v for (p_, c_), v in toky.items() if c_ == st)
            von = sum(v for (p_, c_), v in toky.items() if p_ == st)
            odchod = stav[od][i] + pri - von - stav[do][i]
            if odchod < 0:
                sys.exit(f"prechody: {nazov} {st} — záporný odchod {odchod}, skontroluj hárky New_*.")
            ciel = "Zomretí" if st == "Starobný" else "Úmrtie alebo zánik nároku"
            out.append([nazov, 0, st, 1, ciel, odchod, "dopočítané zo zmeny stavu"])
    write_csv("rrz_prechody.csv",
              ["obdobie", "vrstva_od", "stav_od", "vrstva_do", "stav_do", "pocet", "zdroj"], out)


def pasma_z_krivky(body: list[tuple[float, float]], sirka: int = 50, do: int = 2000) -> list[tuple[int, float]]:
    """Podiel poberateľov v pásmach po `sirka` € z bodov kumulatívnej distribúcie.

    Vstup:  body — výstup krivka_z_decilov (príjem €, kumulatívny podiel %)
    Výstup: list (začiatok pásma €, podiel poberateľov v pásme %) pre 0 … do − sirka
    Príklad: pásmo 600 – 650 € → F(650) − F(600)
    """
    return [(b, na_krivke(body, b + sirka) - na_krivke(body, b)) for b in range(0, do, sirka)]


def rozdelenie_pasma(det) -> None:
    """Rozdelenie výšky dôchodku po pásmach 50 € pre „horu“ → rrz_rozdelenie_pasma.csv.

    Z tej istej kumulatívnej distribúcie ako rrz_kumulativ_prijem.csv (mediány decilov,
    pri celkovom príjme aj hranice, Paretov chvost): podiel v pásme = F(horná) − F(dolná).
    Medzi mediánmi decilov je rozdelenie rovnomerné, takže hora je schodovitá — presnejšie
    to bez údajov jednotlivcov nejde.

    Vstup:  det — výťah (ako kumulativ_prijem)
    Výstup: žiadny; CSV rok × dôchodok × začiatok pásma → podiel poberateľov (%)
    Príklad: 2026, Starobný — reálny, 650 € → podiel v pásme 650 – 700 €
    """
    rows = list(det["Data_decilove_rozdelenie"].iter_rows(values_only=True))
    head = [clean(v) for v in rows[0]]
    hranice_rok = {b["rok"]: [decil(lab)[1:] for lab, _ in b["riadky"]]
                   for b in prac_bloky(det["Prac_pocet_decil_vek"])}
    out = []
    for rok in sorted(hranice_rok):
        for pref, nazov in MIERY_DECIL_WEB.items():
            med = [num(r_[head.index(f"{pref}{rok}")]) for r_ in rows[1:]]
            body = krivka_z_decilov(med, hranice_rok[rok] if pref == "med_celkovy" else None)
            for b, podiel in pasma_z_krivky(body):
                out.append([rok, nazov, b, r(podiel, 3)])
    write_csv("rrz_rozdelenie_pasma.csv", ["rok", "dochodok", "od_eur", "podiel_pct"], out)



def doba_histogram(det) -> None:
    """Odchádzajúci poberatelia SD podľa dĺžky poberania → rrz_doba_histogram.csv.

    Vstup:  det — výťah; hárok Poc_pober_podla_dlzky_poberania (rok, dĺžka v rokoch, muži,
            ženy) a Pocet_exitov_SD_mesacne (koľko mesiacov má posledný rok)
    Výstup: žiadny; CSV rok × pohlavie × dĺžka poberania → počet osôb; `obdobie` je popis
            snímky, pri neúplnom roku s mesiacmi („2026 (I. – V.)“)
    Príklad: 2025, Ženy, 29 rokov → počet žien, ktorým SD zanikol po 29 rokoch poberania
    """
    rows = list(det["Poc_pober_podla_dlzky_poberania"].iter_rows(values_only=True))
    if not clean(rows[0][1]).startswith("Dĺžka poberania"):
        sys.exit("Poc_pober_podla_dlzky_poberania: hlavička nesedí — vyrob výťah znova.")
    mes = {}
    for r_ in det["Pocet_exitov_SD_mesacne"].iter_rows(values_only=True):
        if isinstance(r_[0], datetime):
            mes[r_[0].year] = max(mes.get(r_[0].year, 0), r_[0].month)
    out, spolu = [], {}
    for r_ in rows[1:]:
        if r_[0] is None:
            continue
        rok = int(r_[0])
        m = mes.get(rok, 12)
        obdobie = str(rok) if m == 12 else f"{rok} (I. – {RIMSKE[m]}.)"
        for pohl, v in (("Muži", r_[2]), ("Ženy", r_[3])):
            out.append([rok, obdobie, pohl, int(r_[1]), int(num(v))])
            spolu[rok] = spolu.get(rok, 0) + int(num(v))
    write_csv("rrz_doba_histogram.csv", ["rok", "obdobie", "pohlavie", "roky_poberania", "pocet"], out)


def odp(det) -> None:
    """Starobní a novopriznaní dôchodcovia podľa obdobia dôchodkového poistenia → rrz_odp.csv.

    Vstup:  det — výťah; hárky ODP_starobni a ODP_novopriznani (rok, ODP v rokoch, počet
            mužov, žien; podiely v reporte sú v rámci pohlavia)
    Výstup: žiadny; CSV rok × skupina × pohlavie × ODP → počet a podiel v rámci pohlavia (%)
    Príklad: 2026, Starobní dôchodcovia, Muži, 46 rokov → 18,1 % mužov
    """
    out = []
    for harok, skupina in (("ODP_starobni", "Starobní dôchodcovia"),
                           ("ODP_novopriznani", "Novopriznaní dôchodcovia")):
        rows = list(det[harok].iter_rows(values_only=True))
        if clean(rows[0][1]) != "ODP":
            sys.exit(f"{harok}: hlavička nesedí — vyrob výťah znova.")
        data = [r_ for r_ in rows[1:] if r_[0] is not None]
        for i, pohl in ((2, "Muži"), (3, "Ženy")):
            sucet = {}
            for r_ in data:
                sucet[r_[0]] = sucet.get(r_[0], 0) + int(num(r_[i]))
            for r_ in data:
                n = int(num(r_[i]))
                pct = n / sucet[r_[0]] * 100
                if abs(pct - num(r_[i + 2])) > 0.01:
                    sys.exit(f"{harok}: podiel {pohl} {r_[0]} / {r_[1]} nesedí s reportom.")
                out.append([int(r_[0]), skupina, pohl, int(r_[1]), n, round(pct, 3)])
    write_csv("rrz_odp.csv", ["rok", "skupina", "pohlavie", "odp_rokov", "pocet", "podiel_pct"], out)


def znizenie_pilier2(det) -> None:
    """Krátenie SD za účasť v II. pilieri podľa roku priznania → rrz_znizenie_pilier2.csv.

    Vstup:  det — výťah; hárok Znizenie_sd_II_pilier (rok stavu, rok priznania, počet
            krátených, priemerné a mediánové % zníženia; len roky s ≥ 10 krátenými)
    Výstup: žiadny; CSV rok × rok priznania → počet, priemer a medián zníženia (%)
    Príklad: 2026, priznaný 2026 → priemer 11,33 %, medián 11,58 %
    """
    rows = list(det["Znizenie_sd_II_pilier"].iter_rows(values_only=True))
    if not clean(rows[0][3]).startswith("Priemerné percentuálne krátenie"):
        sys.exit("Znizenie_sd_II_pilier: hlavička nesedí — vyrob výťah znova.")
    out = [[int(r_[0]), int(r_[1]), int(num(r_[2])), r(num(r_[3]), 3), r(num(r_[4]), 3)]
           for r_ in rows[1:] if r_[0] is not None]
    write_csv("rrz_znizenie_pilier2.csv",
              ["rok", "rok_priznania", "pocet", "priemer_pct", "median_pct"], out)


# Stĺpce hárku Pocet_pober_podla_veku_druhu: druh → (stĺpec mužov; ženy sú hneď vedľa)
VEK_DRUHY = [("Starobný", 2), ("Predčasný", 4), ("Invalidný do 70 %", 6),
             ("Invalidný nad 70 %", 8), ("Vdovský/vdovecký", 10), ("Sirotský", 12),
             ("Výsluhový", 14), ("Z cudziny", 16)]


def vek_druh(det) -> None:
    """Poberatelia podľa veku, druhu dôchodku a pohlavia → rrz_vek_druh.csv.

    Vstup:  det — výťah; hárok Pocet_pober_podla_veku_druhu (rok, vek, osem druhov × muži,
            ženy; stav ku koncu roka, 2026 jún)
    Výstup: žiadny; CSV rok × vek × druh × pohlavie → počet poberateľov (nulové riadky sa
            vynechávajú)
    Príklad: 2026, 66 rokov, Starobný, Ženy → počet žien so starobným dôchodkom vo veku 66
    """
    rows = list(det["Pocet_pober_podla_veku_druhu"].iter_rows(values_only=True))
    if not clean(rows[0][2]).startswith("Počet poberateľov starobného") or clean(rows[1][2]) != "Muži":
        sys.exit("Pocet_pober_podla_veku_druhu: hlavička nesedí — vyrob výťah znova.")
    out = []
    for r_ in rows[2:]:
        if not isinstance(r_[0], (int, float)):
            continue
        for druh, i in VEK_DRUHY:
            for pohl, v in (("Muži", r_[i]), ("Ženy", r_[i + 1])):
                n = int(num(v) or 0)
                if n:
                    out.append([int(r_[0]), int(r_[1]), druh, pohl, n])
    write_csv("rrz_vek_druh.csv", ["rok", "vek", "druh", "pohlavie", "pocet"], out)


# Druh v Popisne_statistiky → názov na webe (rovnaký ako vo filtri stránky Podľa veku,
# pohlavia a kategórie, rrz_vek_druh.csv).
KATEGORIE_DRUH = {"Starobný dôchodok": "Starobný", "Predčasný dôchodok": "Predčasný",
                  "Invalidný dôchodok do 70": "Invalidný do 70 %",
                  "Invalidný dôchodok nad 70": "Invalidný nad 70 %",
                  "Vdovský/Vdovecký dôchodok": "Vdovský/vdovecký",
                  "Sirotský dôchodok": "Sirotský"}
KATEGORIE = ["Reálny dôchodok", "Krátený pri súbehu", "S výsluhovým dôchodkom",
             "S dôchodkom z cudziny", "Ostatné kombinácie"]


def kategorie(det) -> None:
    """Poberatelia každého druhu podľa kategórie a ich dôchodok zo SP → rrz_kategorie.csv.

    Kategórie skladajú všetkých poberateľov druhu: reálny dôchodok (nekrátený, bez
    iného dôchodku), krátený pri súbehu (bez výsluhového a cudzinového), nekrátený
    s výsluhovým dôchodkom, nekrátený s dôchodkom z cudziny a zvyšok („ostatné
    kombinácie“ = všetci − súčet; napr. krátený s výsluhovým). Priemer a medián sú
    dávky druhu zo Sociálnej poisťovne, nie výsluhový ani cudzinový dôchodok.

    Vstup:  det — výťah; hárok Popisne_statistiky (bloky všetci, nekrátené bez INÝCH,
            krátené bez INÝCH, s výsluhovým, s cudzinovým)
    Výstup: žiadny; CSV rok × druh × kategória → počet, podiel na všetkých (%), priemer,
            medián (prázdne pri menej než 10 osobách a pri zvyšku)
    Príklad: 2026, Starobný, S dôchodkom z cudziny → 46 584 osôb, priemer 536,94 €
    Kontrola: zvyšok nesmie byť záporný.
    """
    data, blok = {}, None
    for row in det["Popisne_statistiky"].iter_rows(values_only=True):
        if row[0] == "Rok":
            m = re.match(r"Pocet \((.+)\)$", clean(row[2]))
            kod = m.group(1) if m else None
            blok = ("Všetci" if kod == "vsetci poberatelia"
                    else "Reálny dôchodok" if kod == "poberatelia nekratenych dochodkov bez INYCH dochodkov"
                    else KATEGORIE_BLOKY.get(kod))
            continue
        if blok and isinstance(row[0], (int, float)):
            data[(int(row[0]), KATEGORIE_DRUH[clean(row[1])], blok)] = (
                int(num(row[2]) or 0), num(row[3]), num(row[4]))
    out = []
    for rok in sorted({k[0] for k in data}):
        for druh in KATEGORIE_DRUH.values():
            vsetci = data[(rok, druh, "Všetci")][0]
            spolu = 0
            for kat in KATEGORIE[:-1]:
                n, priem, med = data[(rok, druh, kat)]
                spolu += n
                ok = n >= 10 and priem is not None
                out.append([rok, druh, kat, n, r(100 * n / vsetci, 2),
                            r(priem) if ok else None, r(med) if ok else None])
            zvysok = vsetci - spolu
            if zvysok < 0:
                sys.exit(f"kategorie: {rok} {druh} — kategórie ({spolu}) sú väčšie než všetci ({vsetci}).")
            out.append([rok, druh, KATEGORIE[-1], zvysok, r(100 * zvysok / vsetci, 2), None, None])
    write_csv("rrz_kategorie.csv",
              ["rok", "druh", "kategoria", "pocet", "podiel_pct", "priemer_eur", "median_eur"], out)


# Hárok Priem_POMB_* → druh na webe.
POMB_DRUH = {"Starobný dôchodok": "Starobný", "Invalidný dôchodok do 70": "Invalidný do 70 %",
             "Invalidný dôchodok nad 70": "Invalidný nad 70 %"}


def pomb(det) -> None:
    """Priemerný POMB súčasných poberateľov podľa roku priznania → rrz_pomb.csv.

    Tri stavy (hárky R1 – R3); rok stavu je posledný rok priznania v hárku. Starobný
    dôchodok má aj POMB pred solidarizáciou (Priem_POMB_odsolidariz_R*).

    Vstup:  det — výťah; Priem_POMB_R1 – R3 (rok priznania, druh, počet, priemerný POMB)
            a Priem_POMB_odsolidariz_R1 – R3 (rok priznania, počet, POMB pred solidarizáciou);
            len roky s aspoň 10 poberateľmi
    Výstup: žiadny; CSV rok stavu × druh × rok priznania × miera → počet, POMB
    Príklad: 2026, Starobný, 2024, Priemerný POMB → 43 774 poberateľov, 0,894
    Kontrola: stavy musia byť tri po sebe idúce roky a počty pred a po solidarizácii
    sa musia zhodovať.
    """
    out, roky = [], []
    for i in (1, 2, 3):
        rows = [r_ for r_ in list(det[f"Priem_POMB_R{i}"].iter_rows(values_only=True))[1:]
                if isinstance(r_[0], (int, float))]
        rok = int(max(r_[0] for r_ in rows))
        roky.append(rok)
        pocty = {}
        for r_ in rows:
            druh = POMB_DRUH[clean(r_[1])]
            out.append([rok, druh, int(r_[0]), "Priemerný POMB", int(r_[2]), r(num(r_[3]), 3)])
            if druh == "Starobný":
                pocty[int(r_[0])] = int(r_[2])
        for r_ in list(det[f"Priem_POMB_odsolidariz_R{i}"].iter_rows(values_only=True))[1:]:
            if not isinstance(r_[0], (int, float)):
                continue
            if pocty.get(int(r_[0])) != int(r_[1]):
                sys.exit(f"Priem_POMB_odsolidariz_R{i}: {int(r_[0])} — počet nesedí na Priem_POMB_R{i}.")
            out.append([rok, "Starobný", int(r_[0]), "Pred solidarizáciou", int(r_[1]), r(num(r_[2]), 3)])
    if roky != list(range(roky[0], roky[0] + 3)):
        sys.exit(f"Priem_POMB_R1 – R3: roky stavu {roky} nie sú tri po sebe idúce.")
    poradie_d = {d: i for i, d in enumerate(POMB_DRUH.values())}
    out.sort(key=lambda x: (x[0], poradie_d[x[1]], x[3] != "Priemerný POMB", x[2]))
    write_csv("rrz_pomb.csv", ["rok", "druh", "rok_priznania", "miera", "pocet", "pomb"], out)


def primeranost(det, velic: dict, druhy_vyvoj: list) -> None:
    """Náhradový pomer a rast dôchodkov proti valorizácii a mzdám → dva CSV.

      rrz_nahradovy_pomer.csv  rok × druh → priemerný reálny dôchodok, priemerná mzda,
                               pomer v % (priemer / mzda · 100)
      rrz_rast_davok.csv       rok × ukazovateľ → hodnota v predošlom a v danom roku
                               a medziročný rast v %: štandardná valorizácia, aktuálna
                               dôchodková hodnota, priemerná mzda, priemerný reálny SD

    Náhradový pomer tu znamená pomer priemerného vyplácaného dôchodku k priemernej mzde
    (benefit ratio), nie pomer dôchodku jednotlivca k jeho poslednej mzde.

    Vstup:  det — výťah (Poc_SD_doch_prijem_nad_1000: priemerná mzda za rok);
            velic — {rok: {adh_eur, valorizacia_pct, …}} z veliciny();
            druhy_vyvoj — riadky rrz_davky_druh_vyvoj (rok, druh, definícia, počet,
            priemer, …) z davky_druh_vyvoj()
    Výstup: žiadny; zapíše dve CSV
    Príklad: 2026, Starobný dôchodok → 721,50 / 1 707 € = 42,27 %
    Obmedzenie: priemer je stav ku koncu roka (2026 jún), mzda priemer za rok podľa
    reportu; rast priemerného dôchodku v roku 2026 je jún oproti decembru 2025.
    """
    mzda = {}
    for r_ in list(det["Poc_SD_doch_prijem_nad_1000"].iter_rows(values_only=True))[1:]:
        if isinstance(r_[8], (int, float)) and isinstance(r_[10], (int, float)):
            rok, m = int(r_[8]), num(r_[10])
            if rok in mzda and mzda[rok] != m:
                sys.exit(f"Poc_SD_doch_prijem_nad_1000: {rok} má dve rôzne priemerné mzdy.")
            mzda[rok] = m
    realne = {(x[0], x[1]): x[4] for x in druhy_vyvoj if x[2] == "Nekrátené bez iného dôchodku"}
    out = []
    for (rok, druh), priem in sorted(realne.items(), key=lambda k: (k[0][0], DRUHY.index(k[0][1]))):
        if rok not in mzda:
            sys.exit(f"Poc_SD_doch_prijem_nad_1000: chýba priemerná mzda za rok {rok}.")
        out.append([rok, druh, priem, r(mzda[rok]), r(100 * priem / mzda[rok], 2)])
    write_csv("rrz_nahradovy_pomer.csv",
              ["rok", "druh", "priemer_eur", "priemerna_mzda_eur", "pomer_pct"], out)

    roky = sorted(mzda)
    rast = []
    for prev, rok in zip(roky, roky[1:]):
        val = velic.get(rok, {}).get("valorizacia_pct")
        if val not in ("", None):
            rast.append([rok, "Valorizácia dôchodkov", None, None, r(val, 2)])
        a0, a1 = velic[prev]["adh_eur"], velic[rok]["adh_eur"]
        rast.append([rok, "Aktuálna dôchodková hodnota", a0, a1, r(100 * (a1 / a0 - 1), 2)])
        rast.append([rok, "Priemerná mzda", r(mzda[prev]), r(mzda[rok]),
                     r(100 * (mzda[rok] / mzda[prev] - 1), 2)])
        s0, s1 = realne[(prev, DRUHY[0])], realne[(rok, DRUHY[0])]
        rast.append([rok, "Priemerný reálny starobný dôchodok", s0, s1, r(100 * (s1 / s0 - 1), 2)])
    write_csv("rrz_rast_davok.csv",
              ["rok", "ukazovatel", "hodnota_predtym", "hodnota", "rast_pct"], rast)


def vek_priemer(det) -> None:
    """Priemerný príjem zo SP podľa veku → rrz_vek_priemer.csv.

    Vstup:  det — výťah; hárok Pocet_poberatelov_podla_veku (rok, vek, počet poberateľov,
            priemerný príjem zo SP; všetky druhy spolu, len veky s ≥ 10 poberateľmi)
    Výstup: žiadny; CSV rok × vek → počet poberateľov, priemerný príjem (€ mesačne)
    Príklad: 2026, 75 rokov → priemerný príjem 75-ročného poberateľa zo SP
    """
    rows = list(det["Pocet_poberatelov_podla_veku"].iter_rows(values_only=True))
    if not clean(rows[0][3]).startswith("Priemerný príjem"):
        sys.exit("Pocet_poberatelov_podla_veku: hlavička nesedí — vyrob výťah znova.")
    out = [[int(r_[0]), int(r_[1]), int(num(r_[2])), r(num(r_[3]), 2)]
           for r_ in rows[1:] if isinstance(r_[0], (int, float))]
    write_csv("rrz_vek_priemer.csv", ["rok", "vek", "pocet", "priemer_eur"], out)


def main() -> None:
    if not SRC.exists():
        sys.exit(f"Chýba {SRC.relative_to(ROOT)} — vyrob ho: "
                 f"python3 tools/extract_rrz_sheets.py <report.xlsx>")
    wb = openpyxl.load_workbook(SRC, data_only=True)
    st, par = wb["statistiky"], wb["parametre"]

    kpi(st)
    davky_podla_druhu(st)
    sd_vyvoj(st)
    sd_pohlavie(st)
    vstup_vystup(st)
    kratenie(st)
    doba_poberania(st)
    naklady(st)
    decily(st)

    velic = veliciny(par)
    dochodkovy_vek(par)
    minimalny_dochodok(par)
    trinasty(par)
    vypocet(par)
    pomb_uprava(par)
    odvody(par)
    narok(par)
    psd_pravidla(par)

    if not SRC_DETAIL.exists():
        sys.exit(f"Chýba {SRC_DETAIL.relative_to(ROOT)} — vyrob ho: "
                 f"python3 tools/extract_rrz_detail.py <report.xlsx>")
    det = openpyxl.load_workbook(SRC_DETAIL, data_only=True)
    druhy_vyvoj = davky_druh_vyvoj(det["Popisne_statistiky"])
    davky_mesacne(det["Poc_davok_podla_druhu_doch_mes"])
    rozklad_sd(det["Rozklad_zmeny_SD"])
    pracujuci(det)
    percentily(det)
    percentily_vek(det)
    percentily_pohlavie(det)
    decily_mediany(det)
    kumulativ_prijem(det)
    davky_druh_pohlavie(det)
    prechody(det)
    novopriznane(det)
    rozdelenie_pasma(det)
    sucasne_poberanie(det)
    doba_histogram(det)
    odp(det)
    znizenie_pilier2(det)
    vek_druh(det)
    vek_priemer(det)
    kategorie(det)
    pomb(det)
    primeranost(det, velic, druhy_vyvoj)

    print(f"Z {SRC.name} a {SRC_DETAIL.name} vzniklo {len(written)} súborov:")
    for name, n in written:
        print(f"  data/{name}  ({n} riadkov)")


if __name__ == "__main__":
    main()

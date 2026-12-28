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

6. POSLEDNÝ ROK JE NEÚPLNÝ. Počty a priemery sú stav k poslednému mesiacu v dátach
   (2026: september), náklady a počty novopriznaných súčet od januára po ten mesiac
   a odchody o mesiac menej. Nie je to to isté a v grafe sa to nesmie čítať ako celý
   rok — preto to nesie `note` pri datasete aj obdobie v popise snímky.
"""

from __future__ import annotations

import csv
import math
import re
import sys
from datetime import datetime
from pathlib import Path


try:
    import openpyxl
except ImportError:
    sys.exit("Chýba openpyxl. Nainštaluj: pip install openpyxl")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "zdroj" / "RRZ_statistiky_parametre.xlsx"
# Vývoj podľa druhu dôchodku (december každého roka, posledný mesiac a mesačne) a rozklad zmeny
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


# Pomer celoročnej úspory predošlého roka k jej časti za mesiace I. – m (kľúč m), keď
# export nemá mesačnú úsporu (hárok Web_uspora_pilier2_mesacne). Pre m = 9 ho Kancelária
# RRZ vypočítala z mesačných údajov roka 2025 (1,377). Keď hárok v exporte je, pomer sa
# počíta z neho — zvlášť pre starobný a predčasný dôchodok — a táto tabuľka sa nepoužije.
KRATENIE_FAKTOR_CELY_ROK = {9: 1.377}
USPORA_HAROK = "Web_uspora_pilier2_mesacne"
USPORA_DRUH = {"sd": "Starobný dôchodok", "psd": "Predčasný dôchodok"}


def kratenie_mesacne(web) -> dict | None:
    """Mesačná úspora na znížení za II. pilier z exportu, ak ju export má.

    Vstup:  web — výťah RRZ_web_agregaty.xlsx (openpyxl)
    Výstup: {(druh, rok): {mesiac (int 1–12): úspora €}} alebo None, keď hárok chýba
    Príklad: kratenie_mesacne(web)[("Starobný dôchodok", 2025)][12] → 5 123 456.78
    """
    if USPORA_HAROK not in web.sheetnames:
        return None
    out: dict = {}
    for r_ in web_riadky(web, USPORA_HAROK):
        druh = USPORA_DRUH.get(r_["druh"])
        if druh is None:
            sys.exit(f"{USPORA_HAROK}: neznámy druh „{r_['druh']}“.")
        rok, mes = int(str(r_["mesiac"])[:4]), int(str(r_["mesiac"])[5:7])
        out.setdefault((druh, rok), {})[mes] = num(r_["uspora_eur"])
    return out


def kratenie_pomer(mesacne: dict | None, druh: str, rok: int, mesiacov: int) -> tuple[float, str]:
    """Pomer, ktorým sa úspora za mesiace I. – m roka `rok` prepočíta na celý rok.

    Vstup:  mesacne — výstup kratenie_mesacne() alebo None; druh (str); rok (int);
            mesiacov (int, 1 – 12) — počet mesiacov roka v dátach
    Výstup: (pomer, zdroj) — zdroj je „export“ (z mesačných dát predošlého roka) alebo
            „zadaný“ (KRATENIE_FAKTOR_CELY_ROK)
    Metóda: $f = U_{t-1} / U_{t-1}^{I-m}$, kde $U$ je súčet mesačnej úspory.
    Príklad: kratenie_pomer(None, "Starobný dôchodok", 2026, 9) → (1.377, "zadaný")
    Obmedzenie: predpokladá, že posledné mesiace roka t prinesú rovnaký podiel úspory
    ako v roku t − 1 (rovnaký sezónny profil a tempo prírastku krátených).
    """
    if mesiacov == 12:
        return 1.0, "celý rok"
    predosly = (mesacne or {}).get((druh, rok - 1))
    if predosly is not None:
        if sorted(predosly) != list(range(1, 13)):
            sys.exit(f"{USPORA_HAROK}: rok {rok - 1} ({druh}) nemá všetkých 12 mesiacov.")
        cast = sum(predosly[k] for k in range(1, mesiacov + 1))
        return sum(predosly.values()) / cast, "export"
    if mesiacov not in KRATENIE_FAKTOR_CELY_ROK:
        sys.exit(f"Krátenie za II. pilier: chýba pomer celoročnej úspory pre {mesiacov} mesiacov — "
                 f"dodaj hárok {USPORA_HAROK} v exporte alebo doplň KRATENIE_FAKTOR_CELY_ROK.")
    return KRATENIE_FAKTOR_CELY_ROK[mesiacov], "zadaný"


def kratenie(ws, posledny_mesiac: str, web) -> None:
    r"""Krátenie dôchodkov za II. pilier → rrz_kratenie.csv.

    Vstup:  ws — hárok statistiky (blok „Krátenie dôchodkov za účasť v II. pilieri");
            posledny_mesiac (str, "RRRR-MM") — posledný mesiac dát;
            web — výťah exportu (mesačná úspora, ak ju export má)
    Výstup: žiadny; CSV rok × druh → počet krátených, krátenie v % a €, úspora za
            obdobie roka v dátach, počet mesiacov, pomer na celý rok a úspora za celý rok
    Príklad: 2026, Starobný dôchodok, 9 mesiacov → úspora 55,01 mil. €, celý rok
             odhadom 55,01 · 1,378 = 75,78 mil. € (pomer z mesačnej úspory 2025)
    Metóda: $\hat U_t = U_t^{I-m} \cdot U_{t-1} / U_{t-1}^{I-m}$ (kratenie_pomer).
    Kontrola: keď export má mesačnú úsporu, jej súčet za každý rok v dátach sa musí
    zhodovať s ročnou úsporou v reporte (± 0,1 %).
    Obmedzenie: pri pevnom pomere (bez mesačných dát) je pomer spoločný pre starobný
    aj predčasný dôchodok, hoci krátených predčasných ubúda — rozdelenie je približné.
    """
    rok_dat, mes_dat = int(posledny_mesiac[:4]), int(posledny_mesiac[5:7])
    mesacne = kratenie_mesacne(web)
    top = find(ws, "Krátenie dôchodkov za účasť v II. pilieri")
    expect(ws, top + 2, 4, "Priemerné krátenie", "krátenie za II. pilier")
    out = []
    for druh, head in (("Starobný dôchodok", top + 3), ("Predčasný dôchodok", top + 7)):
        expect(ws, head, 1, druh, "krátenie za II. pilier")
        for i in range(3):
            row = head + 1 + i
            rok = int(ws.cell(row, 1).value)
            if rok > rok_dat:
                sys.exit(f"Krátenie za II. pilier: rok {rok} je po poslednom mesiaci dát {posledny_mesiac}.")
            mesiacov = mes_dat if rok == rok_dat else 12
            uspora_eur = num(ws.cell(row, 6).value)
            if mesacne is not None:
                mes = mesacne.get((druh, rok), {})
                suma = sum(v for k, v in mes.items() if k <= mesiacov)
                if abs(suma - uspora_eur) > 0.001 * uspora_eur:
                    sys.exit(f"{USPORA_HAROK}: {druh} {rok} — súčet mesiacov {suma:,.0f} € "
                             f"nesedí na ročnú úsporu v reporte {uspora_eur:,.0f} €.")
            faktor, _zdroj = kratenie_pomer(mesacne, druh, rok, mesiacov)
            uspora = uspora_eur / 1e6
            obdobie = str(rok) if mesiacov == 12 else f"{rok} – odhad"
            out.append([rok, obdobie, druh,
                        int(num(ws.cell(row, 2).value)),
                        r(num(ws.cell(row, 4).value)),
                        r(num(ws.cell(row, 5).value)),
                        r(uspora, 2), mesiacov, r(faktor, 3), r(uspora * faktor, 2)])
    write_csv("rrz_kratenie.csv",
              ["rok", "obdobie", "druh", "pocet", "kratenie_pct", "kratenie_eur", "uspora_mil_eur",
               "mesiacov", "pomer_cely_rok", "uspora_rok_mil_eur"], out)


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


def naklady(ws) -> dict:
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
    return {(rok, d): v for rok, d, v, _ in out}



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


# Položky mesačných nákladov nad šesť druhov dôchodku — v poradí stĺpcov výťahu.
NAKLADY_NAVYSE = ["13. dôchodok", "Štátne dávky"]


def davky_mesacne(det, rocne: dict) -> None:
    """Počet, priemer a náklady podľa druhu po mesiacoch → rrz_davky_mesacne.csv.

    Vstup:  det — výťah RRZ_detail_druhy.xlsx; hárky Poc_davok_podla_druhu_doch_mes
            (počet šiestich druhov), Priemerne_dochodky_mesacne (priemer za všetkých
            poberateľov) a Mesacne_naklady_podla_druhu (osem položiek a súčet, v eurách);
            hlavička + riadok za mesiac, stĺpec A dátum
            rocne — výstup naklady() (dict {(rok, druh): mil. €}) na kontrolu súčtu
    Výstup: žiadny; CSV s riadkom mesiac × druh: šesť druhov s počtom, priemerom a
            nákladmi, 13. dôchodok a štátne dávky len s nákladmi (33 mesiacov × 8)
    Príklad: (2026-09, Starobný dôchodok) → 1 127 540 dávok, 689,58 €, 777,528 mil. €
    """
    def harok(name: str, stlpcov: int) -> list:
        rows = list(det[name].iter_rows(values_only=True))
        if clean(rows[0][0]) != "Mesiac" or len(rows[0]) < stlpcov:
            sys.exit(f"{name}: hlavička nesedí — vyrob výťah znova.")
        return [r for r in rows[1:] if r[0] is not None]

    pocty = harok("Poc_davok_podla_druhu_doch_mes", 7)
    priemery = harok("Priemerne_dochodky_mesacne", 7)
    naklady_m = harok("Mesacne_naklady_podla_druhu", 10)
    if not ([r[0] for r in pocty] == [r[0] for r in priemery] == [r[0] for r in naklady_m]):
        sys.exit("Počty, priemery a náklady po mesiacoch nemajú rovnaké mesiace.")
    out, za_rok = [], {}
    for rp, ra, rn in zip(pocty, priemery, naklady_m):
        mesiac = rp[0].strftime("%Y-%m")
        if abs(sum(rn[1:9]) - rn[9]) > 1:
            sys.exit(f"Mesacne_naklady_podla_druhu {mesiac}: položky sa nesčítajú na súčet.")
        for k, druh in enumerate(DRUHY + NAKLADY_NAVYSE):
            je_druh = k < len(DRUHY)
            out.append([mesiac, druh,
                        int(num(rp[k + 1])) if je_druh else None,
                        r(ra[k + 1], 2) if je_druh else None,
                        r(rn[k + 1] / 1e6, 3)])
            za_rok[(rp[0].year, druh)] = za_rok.get((rp[0].year, druh), 0) + rn[k + 1] / 1e6
    # Ročné náklady v hárku statistiky sú súčtom tých istých mesiacov — keď nie,
    # report a výťah sú z rôznych mesiacov alebo sa zmenila metodika.
    for (rok, druh), v in rocne.items():
        if abs(za_rok.get((rok, druh), 0) - v) > 0.05:
            sys.exit(f"Náklady {rok} {druh}: súčet mesiacov {za_rok.get((rok, druh), 0):.2f} "
                     f"≠ ročné {v:.2f} mil. € v hárku statistiky.")
    write_csv("rrz_davky_mesacne.csv", ["mesiac", "druh", "pocet", "priemer_eur", "naklady_mil_eur"], out)
    return out


# Druh v grafoch pohybu, krátko (rovnako ako filter druhu na stránke Novopriznané).
KRATKY_DRUH = {"Starobný dôchodok": "Starobný", "Predčasný dôchodok": "Predčasný",
               "Invalidný dôchodok do 70 %": "Invalidný do 70 %",
               "Invalidný dôchodok nad 70 %": "Invalidný nad 70 %",
               "Vdovský/vdovecký dôchodok": "Vdovský/vdovecký", "Sirotský dôchodok": "Sirotský"}


def rast_nakladov(mesacne: list) -> None:
    """Medziročná zmena počtu, priemeru a nákladov podľa druhu → rrz_rast_nakladov.csv.

    Náklady druhu v mesiaci sú počet dávok krát priemerná dávka, takže
    (1 + rast počtu) · (1 + rast priemeru) = 1 + rast nákladov. Graf tak ukáže, či
    náklady rastú preto, že dôchodkov pribúda, alebo preto, že sú vyššie.

    Vstup:  mesacne (list[n] riadkov [mesiac "RRRR-MM", druh, počet, priemer €,
            náklady mil. €]) — výstup davky_mesacne()
    Výstup: žiadny; CSV obdobie × druh → počet a priemer na začiatku a na konci,
            zmena počtu, priemeru a nákladov v %
    Obdobia: každý december oproti predošlému decembru a posledný mesiac dát oproti
             tomu istému mesiacu pred rokom (ak posledný mesiac nie je december).
    Príklad: 2026 (09/2025 → 09/2026), Starobný → počet +0,79 %, priemer +4,42 %,
             náklady +5,24 %
    Obmedzenie: priemer je za všetkých poberateľov druhu, nie reálne vymedzenie;
    rast priemeru nie je len valorizácia (mení sa aj skladba poberateľov).
    """
    data = {(x[0], x[1]): (x[2], x[3], x[4]) for x in mesacne if x[1] in KRATKY_DRUH}
    mesiace = sorted({m for m, _ in data})
    posledny = mesiace[-1]
    dvojice = [(f"{int(m[:4]) - 1}-12", m) for m in mesiace
               if m.endswith("-12") and f"{int(m[:4]) - 1}-12" in mesiace]
    if not posledny.endswith("-12") and f"{int(posledny[:4]) - 1}{posledny[4:]}" in mesiace:
        dvojice.append((f"{int(posledny[:4]) - 1}{posledny[4:]}", posledny))
    if not dvojice:
        sys.exit("rrz_rast_nakladov: v dátach nie je ani jeden mesiac s porovnaním o rok skôr.")
    kratko = lambda m: f"{m[5:7]}/{m[:4]}"
    out = []
    for od, do in dvojice:
        obdobie = f"{do[:4]} ({kratko(od)} → {kratko(do)})"
        for dlhy, druh in KRATKY_DRUH.items():
            n0, p0, c0 = data[(od, dlhy)]
            n1, p1, c1 = data[(do, dlhy)]
            zn, zp, zc = 100 * (n1 / n0 - 1), 100 * (p1 / p0 - 1), 100 * (c1 / c0 - 1)
            # Náklady z hárku nákladov musia sedieť na počet × priemer z ďalších dvoch hárkov.
            if abs((1 + zn / 100) * (1 + zp / 100) - (1 + zc / 100)) > 0.002:
                sys.exit(f"rrz_rast_nakladov: {obdobie} {druh} — rast nákladov {zc:.2f} % nesedí "
                         f"na rast počtu {zn:.2f} % a priemeru {zp:.2f} %.")
            out.append([obdobie, od, do, druh, n0, n1, p0, p1, r(zn, 2), r(zp, 2), r(zc, 2)])
    write_csv("rrz_rast_nakladov.csv",
              ["obdobie", "mesiac_od", "mesiac_do", "druh", "pocet_od", "pocet_do", "priemer_od",
               "priemer_do", "pocet_zmena_pct", "priemer_zmena_pct", "naklady_zmena_pct"], out)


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
    Výstup: (kód „D1"…„D10", dolná hranica €, horná hranica €); otvorená strana je None.
            Decily pracovného príjmu premenuje na P1 – P10 až pracujuci().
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
    tie isté ako hranice decilov v hárku statistiky. Pracujúci sú v úzkej definícii.

    Vstup:  det — výťah RRZ_detail_druhy.xlsx (openpyxl)
    Výstup: žiadny; zapíše CSV. Hranice decilov sa kontrolujú: rovnaký decil v tom istom
            roku musí mať vo všetkých hárkoch tie isté hranice, inak import spadne.
    Príklad: 2026, Spolu, D10, 65 – 69 → 45 969 poberateľov, 31,9 % pracuje
    """
    hranice: dict[tuple, tuple] = {}

    def zapis_decil(rok, druh, text):
        kod, od, do = decil(text)
        # Decily pracovného príjmu sú P1 – P10, aby sa na webe nepliedli s decilmi
        # dôchodku D1 – D10 (v matici sú oba naraz).
        if druh == "Pracovný príjem":
            kod = "P" + kod[1:]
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


SKUPINY_DOCHODKOV = {1: "1 dôchodok", 2: "2 dôchodky", 3: "3 dôchodky", 4: "4 dôchodky"}


def davky_druh_pohlavie(det, mzda: dict) -> None:
    """Reálny priemer podľa druhu dôchodku a pohlavia → rrz_davky_druh_pohlavie.csv.

    Vstup:  det — výťah; Statistiky_doch_podla_pohlavia (bloky mužov a žien, nekrátené bez
            INÝCH dôchodkov) a Popisne_statistiky (rovnaký blok za všetkých — „Spolu")
    Výstup: žiadny; CSV rok × druh × pohlavie (Spolu, Muži, Ženy) → počet, priemer,
            priemerná mzda roka (pre variant „% priemernej mzdy")
    Príklad: 2026, Starobný dôchodok, Ženy → 601 381, 645,13 €, mzda 1 707 €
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
    out = [x + [mzda_roka(mzda, x[0], "rrz_davky_druh_pohlavie")] for x in out]
    write_csv("rrz_davky_druh_pohlavie.csv",
              ["rok", "druh", "pohlavie", "pocet", "priemer_eur", "mzda_eur"], out)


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


# Hodnota stĺpca `tok` pri prúde „zostali v druhu" — prepínač v manifeste ju skrýva
# podľa tohto textu, takže zmena tu = zmena v `toggle` pri prechody_sankey.
ZOSTALI = "Zostali v druhu"
# Zdroj prílevu do pozostalostných dôchodkov (namiesto „Bez dôchodku").
NOVY_NAROK = "Nový pozostalostný"
# Kódy exportu Web_prechody → stavy na webe (rovnaké mená ako STAV_DRUH).
STAV_WEB = {"sd": "Starobný", "psd": "Predčasný", "inv_do70": "Invalidný do 70 %",
            "inv_nad70": "Invalidný nad 70 %", "vd": "Vdovský/vdovecký", "sir": "Sirotský"}
SKUPINY_PRECHODOV = ["vlastny", "vd", "sir"]
PORADIE_STAVOV = ["bez", "sd", "psd", "inv_do70", "inv_nad70", "vd", "sir", "odchod"]
RIM = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def nazov_obdobia(kod: str, od: int, do: int) -> str:
    """Popis obdobia pre posuvník z mesiacov porovnania.

    Zmeny sa udejú v mesiacoch od + 1 až do, preto popis začína mesiacom po `od`.
    Vstup:  kod (str) — obdobie z exportu („2024“, „spolu“); od, do (int) — RRRRMM
    Výstup: str
    Príklad: nazov_obdobia("2024", 202401, 202412) → „2024 (II. – XII.)“;
             ("2025", 202412, 202512) → „2025“; ("spolu", 202401, 202609) →
             „Spolu II/2024 – IX/2026“
    """
    y0, m0 = divmod(od, 100)
    y1, m1 = divmod(do, 100)
    sy, sm = (y0 + 1, 1) if m0 == 12 else (y0, m0 + 1)
    if kod == "spolu":
        return f"Spolu {RIM[sm]}/{sy} – {RIM[m1]}/{y1}"
    if sm == 1 and m1 == 12:
        return str(y1)
    return f"{y1} ({RIM[sm]}. – {RIM[m1]}.)"


def cely_rok(od: int, do: int) -> int | str:
    """Rok, ak obdobie pokrýva celý kalendárny rok (december → december), inak prázdne.

    Podnadpis diagramu hovorí o poslednom celom roku (`"rok": "last"`), takže neúplný
    prvý rok (január → december) ani rozbehnutý posledný rok sa doň nedostanú.
    Vstup:  od, do (int) — RRRRMM
    Výstup: int alebo ""
    Príklad: cely_rok(202412, 202512) → 2025; cely_rok(202512, 202609) → ""
    """
    return do // 100 if od % 100 == 12 and do == (od // 100 + 1) * 100 + 12 else ""


def prechody(det, web) -> None:
    """Presné prechody osôb medzi druhmi → rrz_prechody.csv a rrz_prechodni.csv.

    Zdroj je matica z exportu Staty (Web_prechody, zadanie docs/STATA_EXPORT_PRECHODY.md):
    stav každej osoby v prvom a v poslednom mesiaci obdobia, zvlášť vo vlastnom
    dôchodku (starobný, predčasný, invalidné), vo vdovskom a v sirotskom. Jednotka je
    osoba × skupina, takže kto poberá starobný aj vdovský, je v oboch.
        bez → druh       nový poberateľ (pri vdovskom a sirotskom „Nový pozostalostný“)
        druh → iný druh  prechod;  druh → ten istý  zostali;  druh → odchod  odchod
    Odchod = v poslednom mesiaci obdobia osoba druh nepoberá: úmrtie, zánik nároku aj
    prerušenie výplaty (dáta nemajú dátum úmrtia). Zo starobného je to takmer výlučne
    úmrtie (2025: 42 155 oproti 41 970 odchádzajúcim v reporte).

    Obmedzenie: porovnávajú sa dva mesiace. Kto druh poberal len medzi nimi, v matici
    nie je (Web_prechodni → rrz_prechodni.csv); viac prechodov sa zlúči do jedného
    (bez → predčasný → starobný v jednom roku je bez → starobný).

    Kontroly proti reportu (keď report pokrýva oba mesiace obdobia):
      1, 2  stav na začiatku a na konci = počet dávok v Poc_davok_podla_druhu_doch_mes
            (pri sirotskom smie byť osôb menej než dávok — rozdiel sa vypíše);
      3     prišli z iného stavu ≤ súčet mesačného prílevu z hárkov New_*;
      4     stav na konci − prílev ≤ zostali ≤ min(stav na začiatku, stav na konci).
    Pri 3 a dolnej hranici 4 je tolerancia 0,5 % prílevu (export a New_* sa o desiatky
    osôb rozchádzajú); pri sirotskom sa len vypíšu — export počíta osoby, report dávky.

    Vstup:  det — výťah reportu (Poc_davok_podla_druhu_doch_mes, New_*);
            web — výťah exportu (Web_prechody, Web_prechodni)
    Výstup: žiadny; CSV obdobie × odkiaľ × kam → počet osôb, a obdobie × druh → počet
            osôb, ktoré druh poberali len počas obdobia
    Príklad: 2025, Predčasný → Starobný: 15 879; Predčasný → Predčasný: 22 796;
             len počas roka 2025 v predčasnom: 3 575
    """
    stav = {}
    for r_ in list(det["Poc_davok_podla_druhu_doch_mes"].iter_rows(values_only=True))[1:]:
        if r_[0] is not None:
            stav[r_[0].strftime("%Y-%m")] = [int(num(v)) for v in r_[1:7]]
    prilev = {}
    for harok, (ciel, povody) in PRILEV.items():
        for r_ in list(det[harok].iter_rows(values_only=True))[1:]:
            if r_[0] is not None:
                mes = r_[0].strftime("%Y-%m")
                prilev[(mes, ciel)] = prilev.get((mes, ciel), 0) + sum(
                    int(num(v) or 0) for povod, v in zip(povody, r_[1:5]) if povod)

    riadky_ = web_riadky(web, "Web_prechody")
    obdobia = {}
    for x in riadky_:
        obdobia.setdefault(x["obdobie"], (x["mesiac_od"], x["mesiac_do"]))
    poradie_o = sorted(obdobia, key=lambda k: (k == "spolu", obdobia[k]))
    mes_ = lambda m: f"{m // 100}-{m % 100:02d}"

    for kod in poradie_o:
        od, do = obdobia[kod]
        m0, m1 = mes_(od), mes_(do)
        if m0 not in stav or m1 not in stav:
            print(f"  prechody {kod}: report nemá {m0} a {m1} — kontrola proti reportu vynechaná")
            continue
        P = [x for x in riadky_ if x["obdobie"] == kod]
        for k, druh in STAV_WEB.items():
            zac = sum(x["pocet"] for x in P if x["stav_od"] == k)
            kon = sum(x["pocet"] for x in P if x["stav_do"] == k)
            zostali = sum(x["pocet"] for x in P if x["stav_od"] == k and x["stav_do"] == k)
            i = STAV_DRUH[druh]
            for mes, osoby in ((m0, zac), (m1, kon)):
                davky = stav[mes][i]
                if druh == "Sirotský" and osoby < davky:
                    print(f"  prechody {kod}: sirotský {mes} — {osoby} osôb, {davky} dávok "
                          f"(rozdiel {davky - osoby})")
                elif osoby != davky:
                    sys.exit(f"prechody {kod}: {druh} {mes} — {osoby} osôb ≠ {davky} dávok v reporte.")
            pri = sum(v for (mes, c_), v in prilev.items() if c_ == druh and m0 < mes <= m1)
            # Kontrola 3 a dolná hranica 4 sú to isté tvrdenie: kto je v druhu na konci a
            # nebol na začiatku, musel v niektorom mesiaci prísť. Pri rovnakej jednotke platí
            # presne; export a hárky New_* sa ale o desiatky osôb rozchádzajú (starobný 2026:
            # +62 pri zhodných stavoch), preto tolerancia 0,5 % prílevu s výpisom. Pri
            # sirotskom export počíta osoby podľa identifikátora a report dávky (záznam
            # môže kryť viac sirôt, zmena príjemcu je v exporte odchod + príchod) — len výpis.
            if zostali > min(zac, kon):
                sys.exit(f"prechody {kod}: {druh} — zostali {zostali} nad hornou hranicou {min(zac, kon)}.")
            navyse = (kon - zostali) - pri
            if navyse > 0:
                sprava = (f"prišlo {kon - zostali} osôb, prílev v New_* {pri} (o {navyse} menej; "
                          f"zostali {zostali} pod dolnou hranicou {kon - pri})")
                if druh != "Sirotský" and navyse > 0.005 * pri:
                    sys.exit(f"prechody {kod}: {druh} — {sprava}.")
                print(f"  prechody {kod}: {druh} — {sprava}")

    out = []
    poradie_s = {s_: j for j, s_ in enumerate(PORADIE_STAVOV)}
    for kod in poradie_o:
        od, do = obdobia[kod]
        nazov = nazov_obdobia(kod, od, do)
        rok = cely_rok(od, do)
        P = sorted((x for x in riadky_ if x["obdobie"] == kod),
                   key=lambda x: (SKUPINY_PRECHODOV.index(x["skupina"]),
                                  poradie_s[x["stav_od"]], poradie_s[x["stav_do"]]))
        for x in P:
            a, b = x["stav_od"], x["stav_do"]
            if a == "bez":
                odkial, tok = ("Bez dôchodku" if x["skupina"] == "vlastny" else NOVY_NAROK), "Nový poberateľ"
            else:
                odkial = STAV_WEB[a]
                tok = "Odchod" if b == "odchod" else ZOSTALI if a == b else "Prechod medzi druhmi"
            if b == "odchod":
                kam = "Zomretí" if a == "sd" else "Úmrtie alebo zánik nároku"
            else:
                kam = STAV_WEB[b]
            out.append([nazov, rok, 0, odkial, 1, kam, x["pocet"], tok])
    write_csv("rrz_prechody.csv",
              ["obdobie", "rok", "vrstva_od", "stav_od", "vrstva_do", "stav_do", "pocet", "tok"], out)

    out = []
    poradie_d = list(STAV_WEB)
    for x in sorted(web_riadky(web, "Web_prechodni"),
                    key=lambda x: (poradie_o.index(x["obdobie"]), poradie_d.index(x["druh"]))):
        if x["obdobie"] not in obdobia:
            sys.exit(f"Web_prechodni: obdobie {x['obdobie']} nie je vo Web_prechody.")
        od, do = obdobia[x["obdobie"]]
        out.append([nazov_obdobia(x["obdobie"], od, do), cely_rok(od, do),
                    STAV_WEB[x["druh"]], x["pocet"]])
    write_csv("rrz_prechodni.csv", ["obdobie", "rok", "druh", "pocet"], out)


def obdobie_odchodov(det) -> dict:
    """Popis roka odchodov zo SD: celý rok „2025“, neúplný „2026 (I. – VIII.)“.

    Vstup:  det — výťah; hárok Pocet_exitov_SD_mesacne (mesiace so známymi odchodmi)
    Výstup: {rok (int): popis (str)} pre roky v hárku
    Príklad: obdobie_odchodov(det)[2026] → "2026 (I. – VIII.)"
    """
    mes = {}
    for r_ in det["Pocet_exitov_SD_mesacne"].iter_rows(values_only=True):
        if isinstance(r_[0], datetime):
            mes[r_[0].year] = max(mes.get(r_[0].year, 0), r_[0].month)
    return {rok: str(rok) if m == 12 else f"{rok} (I. – {RIMSKE[m]}.)" for rok, m in mes.items()}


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
    obdobia = obdobie_odchodov(det)
    out, spolu = [], {}
    for r_ in rows[1:]:
        if r_[0] is None:
            continue
        rok = int(r_[0])
        obdobie = obdobia.get(rok, str(rok))
        for pohl, v in (("Muži", r_[2]), ("Ženy", r_[3])):
            out.append([rok, obdobie, pohl, int(r_[1]), int(num(v))])
            spolu[rok] = spolu.get(rok, 0) + int(num(v))
    write_csv("rrz_doba_histogram.csv", ["rok", "obdobie", "pohlavie", "roky_poberania", "pocet"], out)


def odp(det, web) -> None:
    """Starobní a novopriznaní dôchodcovia podľa obdobia dôchodkového poistenia → rrz_odp.csv.

    Starobní sú stav ku koncu roka z reportu (ODP_starobni). Novopriznaní sú z exportu
    za celý rok (Web_ODP_novopriznani_rok: noví poberatelia SD z neaktivity, bez prechodov
    z PSD a INV; 2024 bez januára, posledný rok po posledný mesiac dát) — nie len posledný
    mesiac ako v hárku ODP_novopriznani reportu.

    Vstup:  det — výťah reportu; web — výťah exportu
    Výstup: žiadny; CSV rok × skupina × pohlavie × ODP → počet a podiel v rámci pohlavia (%)
    Príklad: 2026, Starobní dôchodcovia, Muži, 46 rokov → 18,1 % mužov
    """
    out = []
    for harok, skupina in (("ODP_starobni", "Starobní dôchodcovia"),):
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
    nov = web_riadky(web, "Web_ODP_novopriznani_rok")
    sucet = {}
    for o in nov:
        sucet[(o["rok"], o["pohlavie"])] = sucet.get((o["rok"], o["pohlavie"]), 0) + o["pocet"]
    for o in sorted(nov, key=lambda o: (o["rok"], o["pohlavie"] != "muzi", o["odp_rokov"])):
        out.append([o["rok"], "Novopriznaní dôchodcovia", WEB_POHLAVIE[o["pohlavie"]], o["odp_rokov"],
                    o["pocet"], round(100 * o["pocet"] / sucet[(o["rok"], o["pohlavie"])], 3)])
    poradie = {"Starobní dôchodcovia": 0, "Novopriznaní dôchodcovia": 1}
    out.sort(key=lambda x: (x[0], poradie[x[1]], x[2] != "Muži", x[3]))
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


# Druh v Popisne_statistiky → názov na webe (rovnaký ako vo filtri stránky Podľa veku,
# pohlavia a kategórie, rrz_vek_druh.csv).
KATEGORIE_DRUH = {"Starobný dôchodok": "Starobný", "Predčasný dôchodok": "Predčasný",
                  "Invalidný dôchodok do 70": "Invalidný do 70 %",
                  "Invalidný dôchodok nad 70": "Invalidný nad 70 %",
                  "Vdovský/Vdovecký dôchodok": "Vdovský/vdovecký",
                  "Sirotský dôchodok": "Sirotský"}
# Kategórie skladajú všetkých poberateľov druhu bez prekryvu. Reálne vymedzenie =
# sólo poberatelia + reálni s ďalším dôchodkom (sólo je jeho podmnožina).
KATEGORIE = ["Sólo poberatelia", "Reálny, s ďalším dôchodkom", "Krátený pri súbehu",
             "S výsluhovým dôchodkom", "S dôchodkom z cudziny", "Ostatné kombinácie"]
# Bloky z hárku, z ktorých sa kategórie skladajú (kód bloku → kľúč v kategorie()).
KATEGORIE_ZDROJ = {"vsetci poberatelia": "Všetci",
                   "poberatelia nekratenych dochodkov bez INYCH dochodkov": "Reálni",
                   "solo poberatelia": "Sólo"}
# Najväčšia povolená chyba dopočítaného priemeru (€) — priemery sú v hárku vo float32.
KATEGORIE_MAX_CHYBA_EUR = 0.01


def _ulp32(x: float) -> float:
    """Vzdialenosť susedných čísel float32 pri hodnote x (presnosť priemeru v hárku).

    Vstup:  x (float, skalár) — hodnota uložená vo float32
    Výstup: float — veľkosť kroku float32 pri x
    Príklad: _ulp32(722.42) → 6.1e-05
    """
    import math
    return 2.0 ** (math.frexp(abs(x) or 1.0)[1] - 24)


def kategorie(det) -> None:
    """Poberatelia každého druhu podľa kategórie, ich dôchodok a výdavky → rrz_kategorie.csv.

    Kategórie skladajú všetkých poberateľov druhu bez prekryvu: sólo poberatelia
    (nekrátený dôchodok, žiadny ďalší), reálni s ďalším dôchodkom (nekrátený, bez
    výsluhového a cudzinového, ale s iným dôchodkom SP — napr. starobný popri
    krátenom vdovskom), krátený pri súbehu, nekrátený s výsluhovým, nekrátený
    s dôchodkom z cudziny a zvyšok („ostatné kombinácie“ = všetci − súčet).
    Priemer a medián sú dávky druhu zo Sociálnej poisťovne.

    Vstup:  det — výťah; hárok Popisne_statistiky (bloky všetci, nekrátené bez INÝCH,
            sólo, krátené bez INÝCH, s výsluhovým, s cudzinovým)
    Výstup: žiadny; CSV rok × druh × kategória → počet, podiel na všetkých (%), priemer,
            medián, mesačné výdavky (mil. €) a podiel na výdavkoch druhu (%)
    Metóda: priemer reálnych s ďalším dôchodkom je dopočítaný
            $\bar d = (n_R \bar d_R - n_S \bar d_S) / (n_R - n_S)$; zverejní sa, len keď
            je skupina aspoň 10 osôb a chyba z presnosti hárku ≤ 0,01 €. Medián sa
            dopočítať nedá. Výdavky = počet × priemer; zvyšok výdavkov druhu
            (všetci × priemer − známe skupiny) patrí „ostatným kombináciám“ spolu so
            skupinami pod 10 osôb, ktorých priemer sa nezverejňuje.
    Príklad: 2026, Starobný, Sólo poberatelia → 770 195 osôb, priemer 749,16 €
    Kontrola: zvyšok počtu ani výdavkov nesmie byť záporný; sólo ≤ reálni.
    """
    data, blok = {}, None
    for row in det["Popisne_statistiky"].iter_rows(values_only=True):
        if row[0] == "Rok":
            m = re.match(r"Pocet \((.+)\)$", clean(row[2]))
            kod = m.group(1) if m else None
            blok = KATEGORIE_ZDROJ.get(kod) or KATEGORIE_BLOKY.get(kod)
            continue
        if blok and isinstance(row[0], (int, float)):
            data[(int(row[0]), KATEGORIE_DRUH[clean(row[1])], blok)] = (
                int(num(row[2]) or 0), num(row[3]), num(row[4]))
    out = []
    for rok in sorted({k[0] for k in data}):
        for druh in KATEGORIE_DRUH.values():
            n_all, m_all, _ = data[(rok, druh, "Všetci")]
            n_r, m_r, _ = data[(rok, druh, "Reálni")]
            n_s, m_s, med_s = data[(rok, druh, "Sólo")]
            if n_s > n_r:
                sys.exit(f"kategorie: {rok} {druh} — sólo ({n_s}) je viac než reálnych ({n_r}).")
            n_d = n_r - n_s
            chyba = ((n_r * _ulp32(m_r) + n_s * _ulp32(m_s)) / (2 * n_d)) if n_d else None
            m_d = (n_r * m_r - n_s * m_s) / n_d if n_d else None
            skupiny = {"Sólo poberatelia": (n_s, m_s, med_s),
                       "Reálny, s ďalším dôchodkom": (
                           n_d, m_d if chyba is not None and chyba <= KATEGORIE_MAX_CHYBA_EUR else None, None)}
            for kat in KATEGORIE[2:-1]:
                skupiny[kat] = data[(rok, druh, kat)]
            vydavky_druh = n_all * m_all
            spolu_n, spolu_v = 0, 0.0
            riadky = []
            for kat in KATEGORIE[:-1]:
                n, priem, med = skupiny[kat]
                spolu_n += n
                ok = n >= 10 and priem is not None
                v = n * priem if ok else (0.0 if n == 0 else None)
                if v is not None:
                    spolu_v += v
                riadky.append([rok, druh, kat, n, r(100 * n / n_all, 2),
                               r(priem) if ok else None, r(med) if ok and med is not None else None, v])
            zvysok_n = n_all - spolu_n
            zvysok_v = vydavky_druh - spolu_v
            if zvysok_n < 0:
                sys.exit(f"kategorie: {rok} {druh} — kategórie ({spolu_n}) sú väčšie než všetci ({n_all}).")
            if zvysok_v < -1.0:
                sys.exit(f"kategorie: {rok} {druh} — výdavky kategórií prevyšujú výdavky druhu o {-zvysok_v:.0f} €.")
            # zvyšok výdavkov nesie aj skupiny pod 10 osôb; zverejní sa, len keď je za ním ≥ 10 osôb
            n_bez_priemeru = zvysok_n + sum(x[3] for x in riadky if x[7] is None)
            riadky.append([rok, druh, KATEGORIE[-1], zvysok_n, r(100 * zvysok_n / n_all, 2), None, None,
                           max(zvysok_v, 0.0) if n_bez_priemeru >= 10 else (0.0 if n_bez_priemeru == 0 else None)])
            for x in riadky:
                v = x[7]
                x[7] = r(v / 1e6, 3) if v is not None else None
                x.append(r(100 * v / vydavky_druh, 2) if v is not None else None)
            out.extend(riadky)
    write_csv("rrz_kategorie.csv",
              ["rok", "druh", "kategoria", "pocet", "podiel_pct", "priemer_eur", "median_eur",
               "vydavky_mil_eur", "podiel_vydavkov_pct"], out)


def priemerna_mzda(det) -> dict:
    """Priemerná mzda za rok, ktorú používa report.

    Vstup:  det — výťah (Poc_SD_doch_prijem_nad_1000, stĺpce Rok a Priemerná mzda)
    Výstup: dict {rok (int): mzda (float, € mesačne)}
    Príklad: priemerna_mzda(det)[2024] -> 1524.0
    Obmedzenie: jedna hodnota na rok; pri neukončenom roku je to číslo z reportu, nie
    skutočnosť za celý rok.
    """
    mzda = {}
    for r_ in list(det["Poc_SD_doch_prijem_nad_1000"].iter_rows(values_only=True))[1:]:
        if isinstance(r_[0], (int, float)) and isinstance(r_[2], (int, float)):
            rok, m = int(r_[0]), num(r_[2])
            if rok in mzda and mzda[rok] != m:
                sys.exit(f"Poc_SD_doch_prijem_nad_1000: {rok} má dve rôzne priemerné mzdy.")
            mzda[rok] = m
    if not mzda:
        sys.exit("Poc_SD_doch_prijem_nad_1000: chýba priemerná mzda.")
    return mzda


def mzda_roka(mzda: dict, rok: int, kde: str) -> float:
    """Priemerná mzda daného roka, alebo koniec importu, keď chýba.

    Vstup:  mzda (dict) z priemerna_mzda(); rok (int); kde (str) — pre chybovú hlášku
    Výstup: float — € mesačne, zaokrúhlené ako v CSV
    Príklad: mzda_roka({2024: 1524.0}, 2024, "test") -> 1524.0
    """
    if rok not in mzda:
        sys.exit(f"{kde}: chýba priemerná mzda za rok {rok} (Poc_SD_doch_prijem_nad_1000).")
    return r(mzda[rok])


def primeranost(det, velic: dict, druhy_vyvoj: list) -> None:
    """Rast dôchodkov proti valorizácii a mzdám → rrz_rast_davok.csv.

    Pomer dôchodku k priemernej mzde je od 12/2026 variant grafov priemerných dôchodkov
    (stĺpec mzda_eur pri ich datasetoch), nie samostatný súbor.

      rrz_rast_davok.csv       rok × ukazovateľ → hodnota v predošlom a v danom roku
                               a medziročný rast v %: štandardná valorizácia, aktuálna
                               dôchodková hodnota, priemerná mzda, priemerný reálny SD

    Náhradový pomer tu znamená pomer priemerného vyplácaného dôchodku k priemernej mzde
    (benefit ratio), nie pomer dôchodku jednotlivca k jeho poslednej mzde.

    Vstup:  det — výťah (Poc_SD_doch_prijem_nad_1000: priemerná mzda za rok);
            velic — {rok: {adh_eur, valorizacia_pct, …}} z veliciny();
            druhy_vyvoj — riadky rrz_davky_druh_vyvoj (rok, druh, definícia, počet,
            priemer, …) z davky_druh_vyvoj()
    Výstup: žiadny; zapíše CSV
    Príklad: 2026, Priemerná mzda → 1 620 € → 1 707 €, rast 5,37 %
    Obmedzenie: priemer je stav ku koncu roka (posledný rok k poslednému mesiacu), mzda
    priemer za rok podľa reportu; rast priemerného dôchodku v poslednom roku je posledný
    mesiac oproti decembru predošlého roka.
    """
    mzda = priemerna_mzda(det)
    realne = {(x[0], x[1]): x[4] for x in druhy_vyvoj if x[2] == "Nekrátené bez iného dôchodku"}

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


# ─── Agregáty z exportu Staty pre web (data/zdroj/RRZ_web_agregaty.xlsx) ─────────
#
# Export vzniká podľa docs/STATA_EXPORT_PRE_WEB.md a nahrádza všetko, čo web predtým
# dopočítaval (krivky z mediánov decilov, percentily z priemeru a SD, POMB odčítané
# z obrázkov). Výťah a jeho kontroly: tools/extract_rrz_web.py.

SRC_WEB = ROOT / "data" / "zdroj" / "RRZ_web_agregaty.xlsx"
WEB_DOCHODOK = {"celkovy": "Celkový dôchodkový príjem", "sd_vsetci": "Starobný — všetci poberatelia",
                "sd_realny": "Starobný — reálny", "sd_solo": "Starobný — sólo",
                "psd": "Predčasný", "inv_do70": "Invalidný do 70 %", "inv_nad70": "Invalidný nad 70 %",
                "vd": "Vdovský/vdovecký", "sir": "Sirotský"}
WEB_DRUH = {"sd": "Starobný", "psd": "Predčasný", "inv_do70": "Invalidný do 70 %",
            "inv_nad70": "Invalidný nad 70 %", "vd": "Vdovský/vdovecký", "sir": "Sirotský",
            "vysluhovy": "Výsluhový", "cudzina": "Z cudziny"}
WEB_POHLAVIE = {"spolu": "Spolu", "muzi": "Muži", "zeny": "Ženy"}
# dôchodok exportu → (druh, definícia) v rrz_davky_druh_vyvoj.csv na kontrolu s reportom
WEB_KONTROLA = {"sd_vsetci": ("Starobný dôchodok", "Všetci poberatelia"),
                "sd_realny": ("Starobný dôchodok", "Nekrátené bez iného dôchodku"),
                "sd_solo": ("Starobný dôchodok", "Sólo poberatelia"),
                "psd": ("Predčasný dôchodok", "Nekrátené bez iného dôchodku"),
                "inv_do70": ("Invalidný dôchodok do 70 %", "Nekrátené bez iného dôchodku"),
                "inv_nad70": ("Invalidný dôchodok nad 70 %", "Nekrátené bez iného dôchodku"),
                "vd": ("Vdovský/vdovecký dôchodok", "Nekrátené bez iného dôchodku"),
                "sir": ("Sirotský dôchodok", "Nekrátené bez iného dôchodku")}
PCT19 = list(range(5, 100, 5))


def web_riadky(web, harok: str) -> list[dict]:
    """Riadky hárku exportu ako slovníky podľa hlavičky.

    Vstup:  web — výťah RRZ_web_agregaty.xlsx (openpyxl); harok (str)
    Výstup: list[dict] bez hlavičky
    Príklad: web_riadky(web, "Web_pasma50")[0]["pocet"] → 579
    """
    rows = list(web[harok].iter_rows(values_only=True))
    return [dict(zip(rows[0], r_)) for r_ in rows[1:]]


def vek_label_web(v: str) -> str:
    """„60-62“ → „60 – 62“; „80+“, „do 60“ a „spolu“ → „Spolu“ zostávajú."""
    return "Spolu" if v == "spolu" else v.replace("-", " – ")


DECILY_REPORTU = {"Medián celkového": "celkovy", "Medián nekrátených SD": "sd_realny",
                  "Medián všetkých SD": "sd_vsetci"}


def decily_reportu(ws, percentily: list, rovnaky) -> None:
    """Porovná mediány decilov z reportu s percentilmi exportu (p05, p15, …, p95).

    Vstup:  ws — hárok Data_decilove_rozdelenie (hlavička „decil“ a stĺpce „Medián … RRRR“,
            riadky D1 – D10); percentily — riadky Web_percentily (list[dict]); rovnaky —
            funkcia riadok → True, ak sú report a export z toho istého mesiaca
    Výstup: žiadny; pri rozdiele nad 1 € alebo neznámom stĺpci skončí s chybou
    Príklad: „Medián celkového dôchodkového príjmu (bez výsluhových/z cudziny) 2026“, D1 418
             vs. celkovy 2026 p05 417,8 → v poriadku
    """
    rows = list(ws.iter_rows(values_only=True))
    ref = {(p["rok"], p["dochodok"]): p for p in percentily
           if p["pohlavie"] == "spolu" and p["vek_skupina"] == "spolu"}
    for j, nadpis in enumerate(rows[0][1:], start=1):
        if nadpis is None:
            continue
        kod = next((v for k, v in DECILY_REPORTU.items() if str(nadpis).startswith(k)), None)
        if kod is None or not str(nadpis)[-4:].isdigit():
            sys.exit(f"Data_decilove_rozdelenie: neznámy stĺpec „{nadpis}“.")
        p = ref.get((int(str(nadpis)[-4:]), kod))
        if p is None or not rovnaky(p):
            continue
        for i, k in enumerate(range(5, 100, 10), start=1):
            if abs(rows[i][j] - p[f"p{k:02d}"]) > 1.0:
                sys.exit(f"Data_decilove_rozdelenie: {p['rok']} {kod} D{i} {rows[i][j]} vs. "
                         f"Web_percentily p{k:02d} {p[f'p{k:02d}']} — iné vymedzenie v reporte a exporte?")


def web_rozdelenie(web, det, druhy_vyvoj: list, posledny_mesiac: str, mzda_rok: dict) -> None:
    """Rozdelenie výšky dôchodku z exportu → päť CSV pre stránky Rozdelenie a Rozptyl.

      rrz_decily_mediany.csv     rok × dôchodok × decil → medián decilu (p05, p15, …, p95)
      rrz_percentily_vek.csv     rok × starobný (3 definície) × veková skupina → počet
      rrz_percentily_pohlavie.csv rok × dôchodok × pohlavie (muži, ženy) → p05 … p95
      rrz_rozdelenie_pasma.csv   rok × dôchodok × pásmo 50 € → počet a podiel (%)
      rrz_kumulativ_prijem.csv   rok × dôchodok × krivka × suma → kumulatívny podiel (%):
                                 krivka z počtov v pásmach (body na hraniciach pásiem) a
                                 hranice 50, 75 a 100 % priemernej mzdy (lineárne v pásme)

    Vstup:  web — výťah exportu (Web_percentily, Web_pasma50); det — výťah reportu
            (Poc_SD_doch_prijem_nad_1000: priemerná mzda); druhy_vyvoj — riadky
            rrz_davky_druh_vyvoj na kontrolu
    Výstup: žiadny; zapíše CSV
    Príklad: 2026, Starobný — reálny, D1 → p05 z exportu
    Kontrola: počet, priemer a medián sa musia zhodovať s Popisne_statistiky v každom
    roku, v ktorom sú report a export z toho istého mesiaca (posledný rok len vtedy,
    keď stav exportu = posledný mesiac reportu, posledny_mesiac „RRRR-MM“). V tých istých
    rokoch sa mediány decilov celkového príjmu a starobného dôchodku (reálne, všetci)
    zhodujú s hárkom Data_decilove_rozdelenie reportu najviac o 1 € (report zaokrúhľuje na
    celé eurá) — kontrola, že report aj export majú rovnaké vymedzenie.
    """
    P = web_riadky(web, "Web_percentily")
    B = web_riadky(web, "Web_pasma50")
    report = {(x[0], x[1], x[2]): x for x in druhy_vyvoj}
    roky = sorted({p["rok"] for p in P})
    rovnaky = lambda p: p["rok"] != roky[-1] or str(p["stav"]) == posledny_mesiac.replace("-", "")
    for p in P:
        if not rovnaky(p) or p["pohlavie"] != "spolu" or p["vek_skupina"] != "spolu":
            continue
        k = WEB_KONTROLA.get(p["dochodok"])
        if k:
            x = report[(p["rok"], *k)]
            if x[3] != p["pocet"] or abs(x[4] - p["priemer"]) > 0.011 or abs(x[5] - p["p50"]) > 0.011:
                sys.exit(f"Web_percentily: {p['rok']} {p['dochodok']} nesedí s Popisne_statistiky "
                         f"({p['pocet']}, {p['priemer']}, {p['p50']} vs. {x[3]}, {x[4]}, {x[5]}).")

    decily_reportu(det["Data_decilove_rozdelenie"], P, rovnaky)

    poradie = {k: i for i, k in enumerate(WEB_DOCHODOK)}
    P.sort(key=lambda p: (p["rok"], poradie[p["dochodok"]]))
    decily, vek, pohl = [], [], []
    for p in P:
        doch = WEB_DOCHODOK[p["dochodok"]]
        if p["pohlavie"] == "spolu" and p["vek_skupina"] == "spolu":
            for i, k in enumerate(range(5, 100, 10), start=1):
                decily.append([p["rok"], p["stav"], doch, f"D{i}", i, r(p[f"p{k:02d}"], 2)])
        elif p["pohlavie"] == "spolu":
            vek.append([p["rok"], p["stav"], doch, vek_label_web(p["vek_skupina"]), p["pocet"]])
        elif p["vek_skupina"] == "spolu":
            pohl.append([p["rok"], p["stav"], doch, WEB_POHLAVIE[p["pohlavie"]], p["pocet"],
                         *[r(p[f"p{k:02d}"], 2) for k in (5, 25, 50, 75, 95)],
                         mzda_roka(mzda_rok, p["rok"], "rrz_percentily_pohlavie")])
    write_csv("rrz_decily_mediany.csv", ["rok", "stav", "dochodok", "decil", "poradie", "median_eur"], decily)
    write_csv("rrz_percentily_vek.csv", ["rok", "stav", "dochodok", "vekova_skupina", "pocet"], vek)
    write_csv("rrz_percentily_pohlavie.csv",
              ["rok", "stav", "dochodok", "pohlavie", "pocet", "p05", "p25", "p50", "p75", "p95",
               "mzda_eur"], pohl)

    mzda = {}
    for r_ in list(det["Poc_SD_doch_prijem_nad_1000"].iter_rows(values_only=True))[1:]:
        if isinstance(r_[0], (int, float)) and isinstance(r_[1], (int, float)):
            mzda.setdefault(int(r_[0]), []).append((int(r_[1]), num(r_[3]), num(r_[4])))
    pasma, kum = [], []
    skupiny = {}
    for b in B:
        skupiny.setdefault((b["rok"], b["stav"], b["dochodok"]), []).append((b["pasmo_od"], b["pocet"]))
    for (rok, stav, kod), rs in sorted(skupiny.items(), key=lambda k: (k[0][0], poradie[k[0][2]])):
        rs.sort()
        spolu = sum(n for _, n in rs)
        doch = WEB_DOCHODOK[kod]
        body, cum = [(0.0, 0.0)], 0
        for od, n in rs:
            pasma.append([rok, stav, doch, od, n, r(100 * n / spolu, 3),
                          mzda_roka(mzda_rok, rok, "rrz_rozdelenie_pasma")])
            if od < 2000:                      # 2 000 € a viac je otvorené pásmo
                cum += n
                body.append((od + 50.0, 100 * cum / spolu))
        for xx, f in body:
            kum.append([rok, stav, doch, "Kumulatívna distribúcia", r(xx, 1), r(f, 2)])
        for pct, x_eur, podiel in mzda.get(rok, []):
            y = next((f0 + (f1 - f0) * (x_eur - x0) / (x1 - x0)
                      for (x0, f0), (x1, f1) in zip(body, body[1:]) if x0 <= x_eur <= x1), body[-1][1])
            # Pri celkovom príjme má report vlastný podiel; v rokoch, keď je report z toho
            # istého mesiaca ako export, sa musia zhodovať (lineárna interpolácia v pásme).
            if kod == "celkovy" and rovnaky({"rok": rok, "stav": stav}) and abs(y - podiel) > 0.5:
                sys.exit(f"Web_pasma50: {rok} celkový príjem pod {pct} % mzdy {y:.2f} % vs. report {podiel} %.")
            kum.append([rok, stav, doch, f"{pct} % priemernej mzdy", r(x_eur, 2), r(y, 2)])
    write_csv("rrz_rozdelenie_pasma.csv",
              ["rok", "stav", "dochodok", "od_eur", "pocet", "podiel_pct", "mzda_eur"], pasma)
    write_csv("rrz_kumulativ_prijem.csv",
              ["rok", "stav", "dochodok", "krivka", "prijem_eur", "kum_podiel_pct"], kum)


def web_vek(web, det) -> None:
    """Poberatelia podľa veku, druhu a pohlavia k stavu a odchody počas roka → rrz_vek_druh.csv.

    Report (Pocet_pober_podla_veku_druhu) ráta všetkých, ktorí dávku v roku poberali,
    aj tých, čo počas roka odišli (najmä zomreli). Web ukazuje stav k poslednému mesiacu
    roka; odchody sú samostatný stĺpec. `obdobie_odchodov` je popis snímky grafu odchodov:
    neúplný rok nesie mesiace so známymi odchodmi („2026 (I. – VIII.)“).

    Vstup:  web — výťah exportu (Web_vek_stav_odchody); det — výťah reportu
            (Pocet_exitov_SD_mesacne: mesiace so známymi odchodmi)
    Výstup: žiadny; CSV rok × vek × druh × pohlavie → obdobie odchodov, počet k stavu,
            odchody počas roka
    Príklad: 2025, 85 rokov, Starobný, Ženy → „2025“, stav a počet odchodov
    """
    poradie = {d: i for i, d in enumerate(WEB_DRUH.values())}
    obdobie = obdobie_odchodov(det)
    V = web_riadky(web, "Web_vek_stav_odchody")
    chyba = sorted({v["rok"] for v in V} - set(obdobie))
    if chyba:
        sys.exit(f"Web_vek_stav_odchody: roky {chyba} nie sú v Pocet_exitov_SD_mesacne.")
    out = [[v["rok"], obdobie[v["rok"]], v["vek"], WEB_DRUH[v["druh"]], WEB_POHLAVIE[v["pohlavie"]],
            v["pocet_stav"], v["pocet_odchody"]]
           for v in V if v["pocet_spolu"]]
    out.sort(key=lambda x: (x[0], x[2], poradie[x[3]], x[4]))
    write_csv("rrz_vek_druh.csv", ["rok", "obdobie_odchodov", "vek", "druh", "pohlavie", "pocet", "odchody"],
              out)


def web_novopriznani_priemer(web, mzda: dict) -> None:
    """Priemer novopriznaných a vyplácaných dávok v reálnom vymedzení → rrz_novopriznani_priemer.csv.

    Vstup:  web — výťah exportu (Web_novopriznani_mesacne; noví podľa definície New_*)
    Výstup: žiadny; CSV mesiac × druh → počet nových, z toho v reálnom vymedzení, priemer
            novopriznaných a priemer všetkých vyplácaných dávok druhu (oba reálne) a
            priemerná mzda roka, do ktorého mesiac patrí
    Príklad: 2026-06, Starobný → 4 248 nových, priemer 719,09 €, vyplácané 721,50 €
    """
    out = [[n["mesiac"], WEB_DRUH[n["druh"]], n["pocet_novych"], n["pocet_realne"],
            n["priemer_novych_realne"], n["priemer_vyplacanych_realne"],
            mzda_roka(mzda, int(str(n["mesiac"])[:4]), "rrz_novopriznani_priemer")]
           for n in web_riadky(web, "Web_novopriznani_mesacne")]
    write_csv("rrz_novopriznani_priemer.csv",
              ["mesiac", "druh", "pocet_novych", "pocet_realne", "priemer_novych_eur",
               "priemer_vyplacanych_eur", "mzda_eur"], out)


def web_harok(web, harok: str) -> list[dict]:
    """Riadky hárku výťahu; chýbajúci hárok ukončí import s návodom.

    Vstup:  web — výťah exportu; harok (str)
    Výstup: list[dict]
    Príklad: web_harok(web, "Web_box_vek")[0]["dochodok"] → "sd_vsetci"
    """
    if harok not in web.sheetnames:
        sys.exit(f"Vo výťahu {SRC_WEB.name} chýba hárok {harok} — vyrob ho: "
                 f"python3 tools/extract_rrz_web.py <export.xlsx>")
    return web_riadky(web, harok)


def web_dozitie(web) -> None:
    r"""Dožitie, prežívanie a riziko odchodu poberateľov SD podľa decilu dôchodku → tri CSV.

      rrz_dozitie_decil.csv   pohlavie × decil → očakávané roky poberania od 65 rokov
      rrz_prezitie_decil.csv  pohlavie × decil × vek 65 – 100 → % dožívajúcich sa veku
      rrz_riziko_decil.csv    pohlavie × veková skupina × decil → % odchodov za rok

    Vstup:  web — výťah exportu (Web_dozitie_decil, Web_prezitie_decil, Web_riziko_decil)
    Výstup: žiadny; zapíše CSV
    Metóda (autorka): krivka prežívania $l_x$ z ročných mier odchodu zo SD podľa veku,
            $l_{65} = 100$; dožitie $e_{65} = \sum_{x=66}^{100} l_x / 100 + 0{,}5$,
            useknuté na 100 rokoch. Chýba, keď krivka v najvyšších vekoch nie je.
    Obmedzenie: odchod nie je len úmrtie (aj zánik nároku, prerušenie výplaty);
            decil je podľa dôchodku z I. piliera, takže ľudia s krátením za II. pilier,
            s výsluhovým alebo cudzinovým dôchodkom sú v nižších deciloch, než zodpovedá
            ich príjmu. Súvislosť nie je príčinná.
    Príklad: Spolu, D1 → 16,3 roka; D10 → 20,0 roka
    """
    poradie = {p: i for i, p in enumerate(WEB_POHLAVIE)}
    doz = sorted(web_harok(web, "Web_dozitie_decil"),
                 key=lambda v: (poradie[v["pohlavie"]], int(v["decil"][1:])))
    write_csv("rrz_dozitie_decil.csv", ["pohlavie", "decil", "e65_rokov"],
              [[WEB_POHLAVIE[v["pohlavie"]], v["decil"], r(v["e65"], 1)] for v in doz])
    pre = sorted(web_harok(web, "Web_prezitie_decil"),
                 key=lambda v: (poradie[v["pohlavie"]], int(v["decil"][1:]), v["vek"]))
    write_csv("rrz_prezitie_decil.csv", ["pohlavie", "decil", "vek", "prezitie_pct"],
              [[WEB_POHLAVIE[v["pohlavie"]], v["decil"], v["vek"], r(v["prezitie_pct"], 1)] for v in pre])
    veky = ["55-59", "60-62", "63-64", "65-69", "70-74", "75-79", "80+"]
    riz = sorted(web_harok(web, "Web_riziko_decil"),
                 key=lambda v: (poradie[v["pohlavie"]], veky.index(v["vek_skupina"]), int(v["decil"][1:])))
    write_csv("rrz_riziko_decil.csv", ["pohlavie", "vekova_skupina", "decil", "riziko_pct"],
              [[WEB_POHLAVIE[v["pohlavie"]], vek_label_web(v["vek_skupina"]), v["decil"],
                r(v["riziko_pct"], 2)] for v in riz])


ODP_PASMO_DOBA = {"<20": "do 19", "20-24": "20 – 24", "25-29": "25 – 29", "30-34": "30 – 34",
                  "35-39": "35 – 39", "40-44": "40 – 44", "45-49": "45 – 49", "50+": "50+"}
DLZKA_DOBA = {"0-4": "0 – 4", "5-14": "5 – 14", "15-19": "15 – 19", "20-24": "20 – 24",
              "25-29": "25 – 29", "30-34": "30 – 34", "35-39": "35 – 39", "40+": "40+"}


def web_doba_odp(web, det) -> None:
    """Dĺžka poberania SD odchádzajúcich podľa pásma ODP → rrz_doba_odp.csv a rrz_doba_odp_matica.csv.

    Vstup:  web — výťah exportu (Web_doba_odp, Web_doba_odp_matica); det — výťah reportu
            (mesiace so známymi odchodmi → popis neúplného roka)
    Výstup: žiadny; CSV rok odchodu × pohlavie × pásmo ODP → počet, priemer a medián
            rokov poberania; matica rok × pohlavie × pásmo ODP × pásmo dĺžky poberania →
            počet a podiel v riadku (pásme ODP) v %
    Obmedzenie: pásma dĺžky poberania nie sú rovnako široké (0 – 4 a 5 – 14 rokov);
            ODP a dĺžka poberania sú spojené ročníkom a vekom odchodu do dôchodku,
            nie priamo — staršie ročníky žien mali kratšie ODP a skorší dôchodkový vek.
    Príklad: 2024, Ženy, 25 – 29 → medián 33 rokov poberania
    """
    obdobia = obdobie_odchodov(det)
    suhrn = web_harok(web, "Web_doba_odp")
    write_csv("rrz_doba_odp.csv",
              ["rok", "obdobie", "pohlavie", "odp_pasmo", "pocet", "priemer_rokov", "median_rokov"],
              [[v["rok"], obdobia.get(v["rok"], str(v["rok"])), WEB_POHLAVIE[v["pohlavie"]], ODP_PASMO_DOBA[v["odp_pasmo"]], v["pocet"],
                r(v["priemer_rokov"], 1), r(v["median_rokov"], 1)] for v in suhrn])
    matica = web_harok(web, "Web_doba_odp_matica")
    riadok: dict = {}
    for v in matica:
        k = (v["rok"], v["pohlavie"], v["odp_pasmo"])
        riadok[k] = riadok.get(k, 0) + v["pocet"]
    write_csv("rrz_doba_odp_matica.csv",
              ["rok", "obdobie", "pohlavie", "odp_pasmo", "dlzka_poberania", "pocet", "podiel_pct"],
              [[v["rok"], obdobia.get(v["rok"], str(v["rok"])), WEB_POHLAVIE[v["pohlavie"]], ODP_PASMO_DOBA[v["odp_pasmo"]],
                DLZKA_DOBA[v["dlzka"]], v["pocet"],
                r(100 * v["pocet"] / riadok[(v["rok"], v["pohlavie"], v["odp_pasmo"])], 1)
                if riadok[(v["rok"], v["pohlavie"], v["odp_pasmo"])] else ""]
               for v in matica])


# Názvy sedia na hodnoty filtra Dôchodok na stránke Rozptyl. Druhy sú v rovnakom vymedzení
# ako vo Web_percentily (graf mužov a žien) okrem celkového príjmu: ten je po rokoch veku
# bez poberateľov s výsluhovým a cudzinovým dôchodkom, vo Web_percentily za všetkých
# poberateľov SD — nesie to stĺpec `vymedzenie`.
BOX_DOCHODOK = {"celkovy_bez_vc": "Celkový dôchodkový príjem",
                "sd_vsetci": "Starobný — všetci poberatelia", "sd_realny": "Starobný — reálny",
                "sd_solo": "Starobný — sólo", "psd": "Predčasný",
                "inv_do70": "Invalidný do 70 %", "inv_nad70": "Invalidný nad 70 %",
                "vd": "Vdovský/vdovecký", "sir": "Sirotský"}
BOX_VYMEDZENIE = {"celkovy_bez_vc": "Bez výsluhového a cudzinového", "sd_vsetci": "Všetci poberatelia",
                  "sd_solo": "Sólo poberatelia"}
PCT7 = ["p05", "p10", "p25", "p50", "p75", "p90", "p95"]


def web_box_vek(web, mzda: dict) -> None:
    """Percentily dôchodku po rokoch veku → rrz_box_vek.csv.

    Vstup:  web — výťah exportu (Web_box_vek, Web_percentily na kontrolu); mzda — priemerná
            mzda podľa roka (priemerna_mzda) na prepínač % mzdy
    Výstup: žiadny; CSV rok × dôchodok × vek → vymedzenie, počet, priemer, p05 … p95 (prázdne pri
            menej než 10 resp. 50 osobách — urobil výťah) a priemerná mzda roka
    Kontrola: súčet počtov cez vek sa rovná počtu toho istého druhu vo Web_percentily (riadok
            spolu; celkovy_bez_vc ↔ celkovy, od 12/2026 rovnaké vymedzenie) až na osoby mimo
            vekov hárku (nad 100 rokov, pri invalidných mimo 18 – 80) — najviac 0,1 %. Každý
            z deviatich dôchodkov musí byť v každom roku Web_percentily.
    Príklad: 2026, Starobný — reálny, 70 rokov → p05 … p95
    """
    rows = web_harok(web, "Web_box_vek")
    ref = {(p["rok"], p["dochodok"]): p["pocet"] for p in web_riadky(web, "Web_percentily")
           if p["pohlavie"] == "spolu" and p["vek_skupina"] == "spolu"}
    sucty: dict = {}
    for v in rows:
        if v["dochodok"] not in BOX_DOCHODOK:
            sys.exit(f"Web_box_vek: neznámy dôchodok {v['dochodok']}.")
        sucty[(v["rok"], v["dochodok"])] = sucty.get((v["rok"], v["dochodok"]), 0) + v["pocet"]
    # Karta nemá náhradu po vekových skupinách (zmazaná 12/2026): každý z deviatich dôchodkov
    # musí mať percentily po rokoch veku v každom roku exportu, inak by pri ňom ostala prázdna.
    for rok in sorted({k[0] for k in ref}):
        chyba = [BOX_DOCHODOK[d] for d in BOX_DOCHODOK if (rok, d) not in sucty]
        if chyba:
            sys.exit(f"Web_box_vek: {rok} chýba {', '.join(chyba)} — karta na stránke Rozptyl by ostala prázdna.")
    for (rok, doch), n in sucty.items():
        r_ = ref[(rok, "celkovy" if doch == "celkovy_bez_vc" else doch)]
        if not 0 <= r_ - n <= 0.001 * r_:
            sys.exit(f"Web_box_vek: {rok} {doch} — súčet cez vek {n} nesedí na Web_percentily {r_}.")
    rows.sort(key=lambda v: (v["rok"], list(BOX_DOCHODOK).index(v["dochodok"]), v["vek"]))
    write_csv("rrz_box_vek.csv",
              ["rok", "dochodok", "vymedzenie", "vek", "pocet", "priemer_eur", *PCT7, "mzda_eur"],
              [[v["rok"], BOX_DOCHODOK[v["dochodok"]], BOX_VYMEDZENIE.get(v["dochodok"], "Všetci poberatelia"),
                v["vek"], v["pocet"], r(v["priemer"], 2),
                *[r(v[k], 2) for k in PCT7], mzda_roka(mzda, v["rok"], "rrz_box_vek")] for v in rows])


def statistiky_parametre(st, par, posledny_mesiac: str, web) -> tuple:
    """Všetko, čo web berie z hárkov statistiky a parametre reportu.

    Jediné miesto, ktoré tieto dva hárky číta: volá ho main() aj výťah
    (extract_rrz_sheets.py), ktorý si tak zistí, ktoré bunky import naozaj potrebuje,
    a ostatné nezverejní. Funkcia, ktorá by čítala hárky mimo nej, by po výťahu
    našla prázdne bunky.

    Vstup:  st, par — hárky statistiky a parametre (openpyxl Worksheet alebo objekt
            s .cell(r, c), .max_row a .title); posledny_mesiac (str, "RRRR-MM");
            web — výťah exportu (mesačná úspora za II. pilier) alebo objekt s .sheetnames
    Výstup: (ročné náklady podľa druhu — návrat naklady(); veličiny — návrat veliciny())
    Príklad: rocne_naklady, velic = statistiky_parametre(st, par, "2026-09", web)
    """
    kpi(st)
    davky_podla_druhu(st)
    vstup_vystup(st)
    doba_poberania(st)
    rocne_naklady = naklady(st)
    kratenie(st, posledny_mesiac, web)

    velic = veliciny(par)
    dochodkovy_vek(par)
    minimalny_dochodok(par)
    trinasty(par)
    vypocet(par)
    pomb_uprava(par)
    odvody(par)
    narok(par)
    psd_pravidla(par)
    return rocne_naklady, velic


def main() -> None:
    if not SRC.exists():
        sys.exit(f"Chýba {SRC.relative_to(ROOT)} — vyrob ho: "
                 f"python3 tools/extract_rrz_sheets.py <report.xlsx>")
    wb = openpyxl.load_workbook(SRC, data_only=True)
    st, par = wb["statistiky"], wb["parametre"]

    if not SRC_DETAIL.exists():
        sys.exit(f"Chýba {SRC_DETAIL.relative_to(ROOT)} — vyrob ho: "
                 f"python3 tools/extract_rrz_detail.py <report.xlsx>")
    det = openpyxl.load_workbook(SRC_DETAIL, data_only=True)
    if not SRC_WEB.exists():
        sys.exit(f"Chýba {SRC_WEB.relative_to(ROOT)} — vyrob ho: "
                 f"python3 tools/extract_rrz_web.py <export.xlsx>")
    web = openpyxl.load_workbook(SRC_WEB, data_only=True)
    posledny_mesiac = max(r_[0].strftime("%Y-%m") for r_ in
                          list(det["Poc_davok_podla_druhu_doch_mes"].iter_rows(values_only=True))[1:]
                          if r_[0] is not None)
    rocne_naklady, velic = statistiky_parametre(st, par, posledny_mesiac, web)
    druhy_vyvoj = davky_druh_vyvoj(det["Popisne_statistiky"])
    rast_nakladov(davky_mesacne(det, rocne_naklady))
    rozklad_sd(det["Rozklad_zmeny_SD"])
    pracujuci(det)
    mzda = priemerna_mzda(det)
    web_rozdelenie(web, det, druhy_vyvoj, posledny_mesiac, mzda)
    davky_druh_pohlavie(det, mzda)
    prechody(det, web)
    web_novopriznani_priemer(web, mzda)
    sucasne_poberanie(det)
    doba_histogram(det)
    odp(det, web)
    znizenie_pilier2(det)
    web_vek(web, det)
    web_dozitie(web)
    web_doba_odp(web, det)
    web_box_vek(web, mzda)
    vek_priemer(det)
    kategorie(det)
    primeranost(det, velic, druhy_vyvoj)

    print(f"Z {SRC.name} a {SRC_DETAIL.name} vzniklo {len(written)} súborov:")
    for name, n in written:
        print(f"  data/{name}  ({n} riadkov)")


if __name__ == "__main__":
    main()

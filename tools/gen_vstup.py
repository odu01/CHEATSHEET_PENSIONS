#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_vstup.py — vygeneruje syntetické vstupné súbory do data/vstup/.

Prečo tento skript existuje
---------------------------
Web má ukazovatele, ku ktorým ešte nemáme dodané reálne čísla. Prázdna karta
s nápisom „čaká na dáta" nič nehovorí — graf sa nedá posúdiť, ani sa nedá
overiť, či je zvolený tvar grafu ten správny. Preto sa každý taký ukazovateľ
naplní **syntetickými** dátami: číslami z modelu, ktorý je kalibrovaný na
zverejnené kotvy (uvedené nižšie u každého datasetu, s odkazom na zdroj).

Syntetické neznamená vymyslené naslepo. Model drží tie čísla, ktoré sú
zverejnené, a dopočítava len to, čo medzi nimi chýba. Čo je kotva a čo je
dopočítané, je vidieť v komentároch pri každej funkcii a v hlavičke každého
CSV; každá karta na webe má navyše výstražný odznak „Syntetické dáta".

Súbory v data/vstup/ sú zároveň **vstupný formát**: keď prídu reálne čísla,
prepíšu sa hodnoty v tom istom súbore (hlavička sa nemení) a v manifeste sa
zmažú kľúče `illustrative` a `badge` a doplní sa `source`. Nič iné.
Kontrolu tvaru súboru robí `npm run vstup`.

Použitie:  python3 tools/gen_vstup.py            # prepíše data/vstup/*.csv
           python3 tools/gen_vstup.py --check     # len overí, že sú aktuálne

Determinizmus: žiadny generátor náhodných čísel. Rovnaký vstup → rovnaký
výstup po bajtoch, takže CI vie overiť, že commitnuté CSV sedia so skriptom.
"""

from __future__ import annotations

import csv
import io
import math
import sys
from bisect import bisect_right
from pathlib import Path

import rozdelenie          # tools/rozdelenie.py — percentily z priemeru, mediánu a SD

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "vstup"

CHECK = "--check" in sys.argv[1:]

# ─────────────────────────────────────────────────────────────────────────────
# 1. Kotvy: čísla, ktoré sú zverejnené a model ich musí dodržať
# ─────────────────────────────────────────────────────────────────────────────

# Stredná dĺžka života pri narodení, SR, obe pohlavia. Zverejnené body:
#   1970 = 69,7 (minimum radu), 2019 = 77,8, 2021 = 74,6 (pandemický pokles),
#   2022 = 77,0, 2023 = 78,2. Rok 2014–2020 sa držal okolo 77.
#   Zdroj: Eurostat / ŠÚ SR, citované v teraz.sk a openiazoch.sk (2022, 2024).
# Body pred 1970 a po 2024 sú predĺženie radu, nie meranie — pre kohortové
# krivky treba mortalitu od roku 1930 do roku ~2130, inak sa generácia 1930
# ani 2030 nedá dopočítať.
E0_ANCHORS = {
    1930: 52.0, 1935: 54.5, 1940: 57.0, 1945: 58.5, 1950: 62.5, 1955: 67.0,
    1960: 69.8, 1965: 70.3, 1970: 69.7, 1975: 70.2, 1980: 70.4, 1985: 70.8,
    1990: 71.0, 1995: 72.5, 2000: 73.3, 2005: 74.2, 2010: 75.6, 2015: 76.7,
    2019: 77.8, 2020: 76.9, 2021: 74.6, 2022: 77.0, 2023: 78.2, 2024: 78.5,
    2030: 79.6, 2040: 80.9, 2050: 81.9, 2060: 82.8, 2080: 84.2, 2100: 85.4,
    2130: 86.8,
}

# Rozdiel žena − muž v strednej dĺžke života. 2023: muži 75,0 / ženy 81,6
# (UN WPP pre SR) → rozdiel 6,6 roka. Historicky bol väčší, projekcia ho zužuje.
GAP_ANCHORS = {1930: 4.0, 1950: 5.0, 1970: 7.0, 1990: 7.7, 2000: 8.2,
               2010: 7.4, 2023: 6.6, 2040: 5.8, 2060: 5.2, 2130: 4.6}

# Kojenecká úmrtnosť na 1000 živonarodených. Zverejnené body: 1960 = 31,0,
# 1990 = 14,7, 2012 = 5,0 (minimum), 2023 = 5,0. Zdroj: World Bank / UNICEF.
IMR_ANCHORS = {1930: 160.0, 1940: 130.0, 1950: 90.0, 1960: 31.0, 1970: 25.4,
               1980: 20.9, 1990: 14.7, 2000: 8.6, 2010: 5.7, 2012: 5.0,
               2023: 5.0, 2040: 3.6, 2060: 3.0, 2130: 2.6}

# Nádej dožitia vo veku 65 v roku 2023: 18,4 roka (spolu 83,4). Týmto bodom sa
# ladí sklon Gompertzovej zložky — bez neho by model splnil e0 a pomýlil sa
# práve v tom veku, na ktorom dôchodkovému systému záleží najviac.
E65_2023 = 18.4

# II. pilier — zverejnené koncoročné stavy. Čistá hodnota majetku v mil. EUR
# a počet sporiteľov. Zdroj: ADSS, MPSVR, NBS (tlačové správy 2024–2026).
PILIER2_AKTIVA = {  # mil. EUR, koniec obdobia
    "2013-12": 6_090, "2014-12": 6_350, "2015-12": 6_650, "2016-12": 7_320, "2017-12": 8_020, "2018-12": 8_270,
    "2019-12": 9_540, "2020-12": 10_640, "2021-12": 12_240, "2022-12": 11_820,
    "2023-12": 14_060, "2024-12": 16_780, "2025-12": 19_100, "2026-06": 21_570,
}
PILIER2_SPORITELIA = {  # osôb, koniec obdobia
    "2013-12": 1_450_000, "2014-12": 1_451_000, "2015-12": 1_452_000, "2016-12": 1_469_000, "2017-12": 1_487_000,
    "2018-12": 1_509_000, "2019-12": 1_570_000, "2020-12": 1_628_000,
    "2021-12": 1_691_000, "2022-12": 1_748_000, "2023-12": 1_838_665,
    "2024-12": 1_949_000, "2025-12": 2_016_000, "2026-06": 2_048_000,
}


def interp(anchors: dict, x: float) -> float:
    """Lineárna interpolácia medzi kotvami, mimo rozsahu drží krajnú hodnotu."""
    keys = sorted(anchors)
    if x <= keys[0]:
        return float(anchors[keys[0]])
    if x >= keys[-1]:
        return float(anchors[keys[-1]])
    i = bisect_right(keys, x) - 1
    x0, x1 = keys[i], keys[i + 1]
    y0, y1 = anchors[x0], anchors[x1]
    return float(y0 + (y1 - y0) * (x - x0) / (x1 - x0))


# ─────────────────────────────────────────────────────────────────────────────
# 2. Model úmrtnosti (Siler): infantná + pozaďová + Gompertzova zložka
# ─────────────────────────────────────────────────────────────────────────────
#
#   μ(x) = a1·exp(−b1·x)  +  a2  +  a3·exp(b3·x)
#          detská úmrtnosť   úrazy   starnutie
#
# Pre každý rok a pohlavie sa hľadajú dve neznáme:
#   a1  tak, aby q0 sedelo na kojeneckú úmrtnosť daného roku,
#   a3  tak, aby e0 sedelo na strednú dĺžku života daného roku.
# Sklon b3 je jeden pre celý model a je nastavený tak, aby v roku 2023 vyšla
# nádej dožitia vo veku 65 na 18,4 roka. Tri kotvy, tri parametre — nič viac
# sa nedoladzuje.

B1 = 1.4          # ako rýchlo opadá detská úmrtnosť s vekom
A2 = 0.00035      # pozaďová (úrazová) úmrtnosť, nezávislá od veku
OMEGA = 121       # posledný vek tabuľky


def _q0(a1: float, a3: float, b3: float) -> float:
    """Pravdepodobnosť úmrtia v prvom roku života — integrovaná po mesiacoch,
    lebo riziko v prvom roku padá príliš rýchlo na stredový odhad."""
    s = 0.0
    for k in range(12):
        x = (k + 0.5) / 12.0
        s += (a1 * math.exp(-B1 * x) + A2 + a3 * math.exp(b3 * x)) / 12.0
    return 1.0 - math.exp(-s)


def life_table(a1: float, a3: float, b3: float) -> tuple[list[float], list[float]]:
    """Vráti (q, l): pravdepodobnosti úmrtia a prežívajúcich z 1,0 pri narodení."""
    q = [0.0] * OMEGA
    q[0] = _q0(a1, a3, b3)
    for x in range(1, OMEGA):
        mu = a1 * math.exp(-B1 * (x + 0.5)) + A2 + a3 * math.exp(b3 * (x + 0.5))
        q[x] = 1.0 - math.exp(-mu)
    q[OMEGA - 1] = 1.0
    l = [1.0]
    for x in range(OMEGA):
        l.append(l[x] * (1.0 - q[x]))
    return q, l


def ex(l: list[float], x: int) -> float:
    """Nádej dožitia vo veku x z radu prežívajúcich (polročná korekcia)."""
    if l[x] <= 0:
        return 0.0
    total = sum((l[k] + l[k + 1]) / 2.0 for k in range(x, OMEGA))
    return total / l[x]


def _solve(f, lo: float, hi: float, target: float, iters: int = 90) -> float:
    """Bisekcia na monotónnej funkcii. Bez knižníc a bez prekvapení."""
    flo = f(lo)
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        fm = f(mid)
        if (fm > target) == (flo > target):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2.0


def calibrate(e0_target: float, imr_target: float, b3: float) -> tuple[float, float]:
    """Nájde (a1, a3) pre daný rok. a3 rieši e0, a1 rieši kojeneckú úmrtnosť;
    väzba medzi nimi je slabá, tak stačia tri kolá striedania."""
    a1, a3 = 0.02, 1e-5
    for _ in range(3):
        a3 = _solve(lambda v: ex(life_table(a1, v, b3)[1], 0), 1e-7, 5e-3, e0_target)
        a1 = _solve(lambda v: _q0(v, a3, b3), 0.0, 1.0, imr_target / 1000.0)
    return a1, a3


def fit_b3() -> float:
    """Sklon starnutia z kotvy e65 = 18,4 v roku 2023 (pri e0 = 78,2)."""
    def e65_for(b3: float) -> float:
        a1, a3 = calibrate(E0_ANCHORS[2023], IMR_ANCHORS[2023], b3)
        return ex(life_table(a1, a3, b3)[1], 65)
    # vyššie b3 = prudšie starnutie = kratšia nádej dožitia vo vyššom veku
    return _solve(e65_for, 0.060, 0.160, E65_2023, iters=40)


B3 = fit_b3()

# Ročné tabuľky sa používajú opakovane (kohorty aj periódy), tak sa cachujú.
_TABLES: dict[tuple[int, str], tuple[list[float], list[float]]] = {}


def table(year: int, sex: str = "spolu") -> tuple[list[float], list[float]]:
    """Periódová tabuľka pre daný rok a pohlavie (spolu / muzi / zeny)."""
    key = (year, sex)
    if key in _TABLES:
        return _TABLES[key]
    e0 = interp(E0_ANCHORS, year)
    gap = interp(GAP_ANCHORS, year)
    imr = interp(IMR_ANCHORS, year)
    if sex == "muzi":
        e0, imr = e0 - gap / 2.0, imr * 1.12
    elif sex == "zeny":
        e0, imr = e0 + gap / 2.0, imr * 0.88
    a1, a3 = calibrate(e0, imr, B3)
    _TABLES[key] = life_table(a1, a3, B3)
    return _TABLES[key]


def cohort_survival(birth_year: int, sex: str = "spolu", max_age: int = 100) -> list[float]:
    """Podiel generácie, ktorý sa dožil veku x — z úmrtností tých kalendárnych
    rokov, ktoré generácia skutočne prežila (nie z jednej periódovej tabuľky)."""
    out = [1.0]
    l = 1.0
    for age in range(max_age):
        q, _ = table(birth_year + age, sex)
        l *= 1.0 - q[age]
        out.append(l)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# 3. Zápis CSV
# ─────────────────────────────────────────────────────────────────────────────

WRITTEN: list[tuple[str, int]] = []
STALE: list[str] = []
KEPT: list[str] = []


def _synthetic_files() -> set[str]:
    """Ktoré vstupné súbory sú ešte syntetické — podľa manifestu, nie podľa
    zoznamu v tomto skripte.

    Toto je poistka, na ktorej celý rámec stojí: keď niekto dodá reálne čísla a
    v manifeste zmaže `illustrative`, generátor sa toho súboru odvtedy ani
    nedotkne. Inak by `npm run vstup:gen` tiché prepísal reálne dáta modelom a
    nikto by si to nemusel všimnúť.
    """
    import json
    mf = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    out = set()
    for d in mf.get("datasets", {}).values():
        f = d.get("file", "")
        if f.startswith("data/vstup/") and d.get("illustrative"):
            out.add(f.split("/")[-1])
    return out


SYNTHETIC = _synthetic_files()


def write_csv(name: str, header: list[str], rows: list[list]) -> None:
    """Zapíše (alebo pri --check porovná) jeden vstupný súbor."""
    path0 = OUT / name
    if path0.exists() and name not in SYNTHETIC:
        KEPT.append(name)          # už má reálne dáta — nechať na pokoji
        return
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    text = buf.getvalue()
    path = OUT / name
    if CHECK:
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if old != text:
            STALE.append(name)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    WRITTEN.append((name, len(rows)))


def r2(v: float) -> float:
    return round(v + 0.0, 2)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Jednotlivé datasety
# ─────────────────────────────────────────────────────────────────────────────

KOHORTY = [1930, 1950, 1970, 1990, 2010, 2030]


def gen_prezitie_kohort() -> None:
    """Prežitie generácií: koľko % ročníka sa dožilo veku x.

    Kotvy: rada e0 a kojeneckej úmrtnosti (vyššie). Pri generáciách 1990 a
    mladších je väčšina krivky projekcia — generácia 1990 má odžité len ~36
    rokov, generácia 2030 sa ešte nezačala rodiť.
    """
    rows = []
    for c in KOHORTY:
        s = cohort_survival(c, "spolu", 100)
        for age in range(0, 101):
            rows.append([c, age, r2(s[age] * 100.0)])
    write_csv("prezitie_kohort.csv", ["kohorta", "vek", "prezitie_pct"], rows)


VEKY_NADEJE = [0, 10, 45, 65, 80]


def gen_nadej_dozitia() -> None:
    """Nádej dožitia podľa dosiahnutého veku: kto sa dožil veku x, dožije sa
    priemerne veku (x + e_x). Preto krivka pre vek 80 leží najvyššie — nie je
    to chyba, je to prežitie tých, ktorí už prežili rizikový vek.
    """
    rows = []
    for year in range(1970, 2025):
        q, l = table(year, "spolu")
        for age in VEKY_NADEJE:
            rows.append([year, age, r2(age + ex(l, age))])
    write_csv("nadej_dozitia_vek.csv", ["rok", "vek", "nadej_dozitia_celkom"], rows)




def _months(first: str, last: str) -> list[str]:
    y0, m0 = (int(v) for v in first.split("-"))
    y1, m1 = (int(v) for v in last.split("-"))
    out = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def gen_pilier2() -> None:
    """II. pilier: čistá hodnota aktív a počet sporiteľov, mesačne.

    Koncoročné stavy sú zverejnené kotvy (ADSS/MPSVR/NBS). Medzi nimi sa
    interpoluje geometricky — teda hladko, bez vymyslenej mesačnej volatility.
    Rovná krivka je v tomto prípade poctivejšia než vlnky, ktoré by vyzerali
    ako trhový pohyb, hoci žiadny meraný nie je. Pokles v roku 2022 je
    zverejnený medziročný pokles majetku, nie artefakt modelu.
    """
    a_keys = sorted(PILIER2_AKTIVA)
    s_keys = sorted(PILIER2_SPORITELIA)

    def idx(mon: str) -> float:
        y, m = (int(v) for v in mon.split("-"))
        return y * 12 + (m - 1)

    def geo(keys: list[str], data: dict, mon: str) -> float:
        x = idx(mon)
        xs = [idx(k) for k in keys]
        if x <= xs[0]:
            return float(data[keys[0]])
        if x >= xs[-1]:
            return float(data[keys[-1]])
        i = bisect_right(xs, x) - 1
        t = (x - xs[i]) / (xs[i + 1] - xs[i])
        y0, y1 = data[keys[i]], data[keys[i + 1]]
        return float(y0 * (y1 / y0) ** t)

    rows = []
    for mon in _months("2013-12", "2026-06"):
        rows.append([mon, r2(geo(a_keys, PILIER2_AKTIVA, mon)),
                     int(round(geo(s_keys, PILIER2_SPORITELIA, mon)))])
    write_csv("pilier2.csv",
              ["mesiac", "aktiva_mil_eur", "pocet_sporitelov"], rows)


# ─────────────────────────────────────────────────────────────────────────────
# Rozklad zmeny nákladov na starobné dôchodky pred rokom 2025
# ─────────────────────────────────────────────────────────────────────────────

# Roky t, za ktoré sa rozklad t−1 → t dopočítava modelom. Report RRZ počíta
# rozklad z mesačných údajov od 01/2024, takže prvý reálny rok je 2025.
ROZKLAD_ROKY = [2022, 2023, 2024]
ROZKLAD_FAKTORY = ["Noví poberatelia", "Valorizácia nových", "Paušálna valorizácia",
                   "Zomrelí", "Ostatné faktory", "Prerušenie poberania"]
# Mimoriadne zvýšenie dôchodkov v priebehu roka: {rok: mesiac, od ktorého je vyšší
# priemer}. Priemerný starobný dôchodok SP skočil v auguste 2023 o 10,7 %. Mesiac sa
# berie z priemeru, nie z nároku, aby sedel s kotvou nákladov (Σ počet × priemer).
MIMORIADNE = {2023: 8}


def _sp_mesacne(name: str, column: str, druh: str = "Starobný",
                kategoria: str | None = None) -> dict:
    """Mesačná rada starobného dôchodku z reálneho CSV v data/.

    Vstup:  name (str) — súbor v data/, column (str) — stĺpec s hodnotou,
            druh (str), kategoria (str | None) — filter pri sp_priemer_novo_vs_stav
    Výstup: dict {"RRRR-MM": float}
    Príklad: _sp_mesacne("sp_pocty_mesacne.csv", "pocet")["2024-12"] → 1134690.0
    """
    out = {}
    with (ROOT / "data" / name).open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["druh"] != druh or row.get(column) in (None, ""):
                continue
            if kategoria and row.get("kategoria") != kategoria:
                continue
            out[row["mesiac"]] = float(row[column])
    return out


def gen_rozklad_naklady_sd_odhad() -> None:
    """Syntetický rozklad medziročnej zmeny nákladov na SD za 2021 → 2022 až 2023 → 2024.

    Tvar je ten istý ako reálny rozklad RRZ (6 faktorov × príspevok t−1 a t + súčet),
    aby posuvník prešiel z modelu na reálne roky bez zmeny grafu. Model stojí na
    reálnych mesačných údajoch SP a je kalibrovaný na reálny rozklad 2024 → 2025:

      náklady C_t       = κ · Σ_m N_m · A_m  (počet × priemer SP), κ = pomer nákladov RRZ
                          k tomuto súčtu v rokoch 2024 a 2025; C_2024 je reálne číslo RRZ
      zmena spolu       = C_t − C_(t−1)
      paušálna (t)      = k · v_t · C_(t−1), v_t = januárový skok priemeru SP, k z rokov
                          2025 a 2026; mimoriadne zvýšenie v priebehu roka sa pripočíta
                          za mesiace nároku v roku t a zvyšok roka ide do (t−1) roka t+1
      noví (t)          = Σ_m n_m · a_m · (13 − m)        mesiace výplaty v roku t
      noví (t−1)        = Σ_m n_m · a_m · (m − 1) · (1 + v_t)   doplatok do 12 mesiacov
      valorizácia nových = r · v_t · ročný objem kohorty t−1, r = priemer rokov 2025 a 2026;
                          príspevok (t) v pomere k (t−1) ako v roku 2025
      zomrelí, prerušenie = podiel na C_(t−1) z roku 2025
      ostatné faktory   = zvyšok do zmeny spolu, delený na t−1 a t ako v roku 2025

    Vstup:  data/sp_pocty_mesacne.csv, sp_priemer_mesacne.csv, sp_novopriznane_mesacne.csv,
            sp_priemer_novo_vs_stav.csv, rrz_naklady_druh.csv, rrz_rozklad_naklady_sd.csv
    Výstup: data/vstup/rozklad_naklady_sd_odhad.csv — rok × faktor × obdobie (13 riadkov
            za rok), stĺpce ako data/rrz_rozklad_naklady_sd.csv
    Príklad: rok 2023 → porovnanie „2022 → 2023 (syntetické)“, 12 príspevkov a súčet

    Obmedzenia: úmrtia a prerušenia sa hýbu len s objemom nákladov (nadúmrtnosť 2021
    nie je v modeli); januárový skok priemeru zahŕňa okrem valorizácie aj zmenu
    zloženia poberateľov; hotovostné doplatky (napr. august 2023) sa nerozkladajú.
    """
    N = _sp_mesacne("sp_pocty_mesacne.csv", "pocet")
    A = _sp_mesacne("sp_priemer_mesacne.csv", "priemer_eur")
    n = _sp_mesacne("sp_novopriznane_mesacne.csv", "pocet")
    a = _sp_mesacne("sp_priemer_novo_vs_stav.csv", "priemer_eur", kategoria="Novopriznané")

    def mes(y: int, m: int) -> str:
        return f"{y}-{m:02d}"

    def stock(y: int) -> float:
        return sum(N[mes(y, m)] * A[mes(y, m)] for m in range(1, 13)) / 1e6

    def jump(y: int) -> float:
        return A[mes(y, 1)] / A[mes(y - 1, 12)] - 1

    def mid_jump(y: int) -> float:
        m = MIMORIADNE[y]
        return A[mes(y, m)] / A[mes(y, m - 1)] - 1

    def new_paid(y: int, weight) -> float:
        return sum(n.get(mes(y, m), 0) * a.get(mes(y, m), 0) * weight(m)
                   for m in range(1, 13)) / 1e6

    def cohort(y: int) -> float:
        return new_paid(y, lambda m: 12)

    # Reálne kotvy RRZ
    naklady = {}
    with (ROOT / "data" / "rrz_naklady_druh.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["druh"] == "Starobný dôchodok":
                naklady[int(row["rok"])] = float(row["naklady_mil_eur"])
    real = {}
    with (ROOT / "data" / "rrz_rozklad_naklady_sd.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            real[(int(row["rok"]), row["faktor"], row["obdobie"])] = float(row["zmena_mil_eur"])

    kappa = (naklady[2024] / stock(2024) + naklady[2025] / stock(2025)) / 2
    C = {y: kappa * stock(y) for y in range(2021, 2024)}
    C[2024] = naklady[2024]

    # k: paušálna valorizácia RRZ / (januárový skok × náklady predošlého obdobia)
    k25 = real[(2025, "Paušálna valorizácia", "t")] / (jump(2025) * naklady[2024])
    k26 = real[(2026, "Paušálna valorizácia", "t")] / (jump(2026) * real_h1_2025(naklady, real))
    k = (k25 + k26) / 2
    # Noví poberatelia: v rokoch 2025 a 2026 sú príspevky RRZ o 17 – 55 % vyššie, než
    # dá výpočet z novopriznaných dôchodkov SP — RRZ medzi nových starobných ráta aj
    # prechody z predčasného dôchodku, ktorých po náraste predčasných v roku 2024
    # pribudlo. Pred rokom 2024 bolo predčasných málo, preto model berie dôchodky
    # novopriznané podľa SP bez prirážky (s = 1). Je to predpoklad, nie kalibrácia.
    s_t = s_t1 = 1.0
    # Valorizácia nových: pomer k (valorizácia × ročný objem kohorty) je v roku 2025
    # 3,7 a v I. polroku 2026 (po prepočte na rok) 0,6 — model berie ich priemer.
    r25 = real[(2025, "Valorizácia nových", "t-1")] / (jump(2025) * cohort(2024))
    r26 = 2 * real[(2026, "Valorizácia nových", "t-1")] / (jump(2026) * cohort(2025))
    r_val = (r25 + r26) / 2
    val_t_ratio = real[(2025, "Valorizácia nových", "t")] / real[(2025, "Valorizácia nových", "t-1")]

    def share25(faktor: str, obdobie: str) -> float:
        return real[(2025, faktor, obdobie)] / naklady[2024]

    ost = (real[(2025, "Ostatné faktory", "t-1")], real[(2025, "Ostatné faktory", "t")])
    ost_t1 = ost[0] / (ost[0] + ost[1])

    rows = []
    for t in ROZKLAD_ROKY:
        base = C[t - 1]
        v = jump(t)
        prisp = {}
        prisp[("Paušálna valorizácia", "t")] = k * v * base
        prisp[("Paušálna valorizácia", "t-1")] = 0.0
        if t in MIMORIADNE:
            mj, m0 = mid_jump(t), MIMORIADNE[t]
            prisp[("Paušálna valorizácia", "t")] += mj * (1 + v) * base * (13 - m0) / 12
        if t - 1 in MIMORIADNE:
            mj, m0 = mid_jump(t - 1), MIMORIADNE[t - 1]
            prisp[("Paušálna valorizácia", "t-1")] = (
                mj * (1 + jump(t - 1)) * C[t - 2] * (m0 - 1) / 12)
        prisp[("Noví poberatelia", "t")] = s_t * new_paid(t, lambda m: 13 - m)
        prisp[("Noví poberatelia", "t-1")] = s_t1 * new_paid(t - 1, lambda m: m - 1) * (1 + v)
        prisp[("Valorizácia nových", "t-1")] = r_val * v * cohort(t - 1)
        prisp[("Valorizácia nových", "t")] = r_val * v * cohort(t - 1) * val_t_ratio
        for ob in ("t-1", "t"):
            prisp[("Zomrelí", ob)] = share25("Zomrelí", ob) * base
            prisp[("Prerušenie poberania", ob)] = share25("Prerušenie poberania", ob) * base
        spolu = C[t] - C[t - 1]
        zvysok = spolu - sum(prisp.values())
        prisp[("Ostatné faktory", "t-1")] = zvysok * ost_t1
        prisp[("Ostatné faktory", "t")] = zvysok * (1 - ost_t1)

        porovnanie = f"{t - 1} → {t} (syntetické)"
        for f in ROZKLAD_FAKTORY:
            for ob in ("t-1", "t"):
                rows.append([t, porovnanie, f, ob, r2(prisp[(f, ob)]), 0])
        rows.append([t, porovnanie, "Zmena spolu", "spolu", r2(spolu), 1])
        print(f"  rozklad {t - 1} → {t}: spolu {spolu:8.1f}  v = {v * 100:5.2f} %  "
              f"ostatné {zvysok:7.1f} mil. €")
    write_csv("rozklad_naklady_sd_odhad.csv",
              ["rok", "porovnanie", "faktor", "obdobie", "zmena_mil_eur", "je_spolu"], rows)


def real_h1_2025(naklady: dict, real: dict) -> float:
    """Náklady na SD za január – jún 2025 = náklady I. polroka 2026 − zmena spolu 2026.

    Vstup:  naklady (dict {rok: mil. €}) z rrz_naklady_druh, real (dict) z rozkladu RRZ
    Výstup: float — mil. €
    Príklad: 4 638,23 − 238,88 → 4 399,35
    """
    return naklady[2026] - real[(2026, "Zmena spolu", "spolu")]


# ─────────────────────────────────────────────────────────────────────────────
# Boxploty podľa veku — všetko okrem celkového dôchodkového príjmu
# ─────────────────────────────────────────────────────────────────────────────

# Miera na webe → (druh, definícia) v rrz_davky_druh_vyvoj.csv a miera v rrz_percentily.csv,
# ktorej reálny tvar rozdelenia (pomery percentilov k mediánu) sa použije; None =
# vekový profil ani tvar nepoznáme, ide posunuté lognormálne rozdelenie z priemeru,
# mediánu a smerodajnej odchýlky a všetky veky rovnako. Ostatné druhy sú v reálnom
# vymedzení (nekrátené bez iného dôchodku) ako na celom webe.
BOX_MIERY = [
    ("Starobný — všetci poberatelia", "Starobný dôchodok", "Všetci poberatelia",
     "Starobný dôchodok — všetci poberatelia"),
    ("Starobný — reálny", "Starobný dôchodok", "Nekrátené bez iného dôchodku",
     "Reálny starobný dôchodok"),
    ("Starobný — sólo", "Starobný dôchodok", "Sólo poberatelia", "Reálny starobný dôchodok"),
    ("Predčasný", "Predčasný dôchodok", "Nekrátené bez iného dôchodku", None),
    ("Invalidný do 70 %", "Invalidný dôchodok do 70 %", "Nekrátené bez iného dôchodku", None),
    ("Invalidný nad 70 %", "Invalidný dôchodok nad 70 %", "Nekrátené bez iného dôchodku", None),
    ("Vdovský/vdovecký", "Vdovský/vdovecký dôchodok", "Nekrátené bez iného dôchodku", None),
    ("Sirotský", "Sirotský dôchodok", "Nekrátené bez iného dôchodku", None),
]
BOX_P = ["p05", "p25", "p50", "p75", "p95"]
# Vekové skupiny druhov, pre ktoré report rozpad výšky podľa veku nedáva.
BOX_VEKY = {
    "Predčasný": ["do 60", "60 – 62", "63 – 64"],
    "Invalidný do 70 %": ["do 40", "40 – 49", "50 – 59", "60 – 64"],
    "Invalidný nad 70 %": ["do 40", "40 – 49", "50 – 59", "60 – 64"],
    "Vdovský/vdovecký": ["do 60", "60 – 69", "70 – 79", "80+"],
    "Sirotský": ["do 15", "15 – 26"],
}


def _z_momentov(d: dict, body: list[int]) -> list[float]:
    """Percentily druhu z priemeru, mediánu a smerodajnej odchýlky v riadku rrz_davky_druh_vyvoj.

    Vstup:  d — riadok CSV (priemer_eur, median_eur, sd_eur); body (list[int], n) — percentily
    Výstup: list[float] dĺžky n — € mesačne
    Príklad: _z_momentov({"priemer_eur": "740.13", "median_eur": "694.3", "sd_eur": "…"}, [50])
             → [694.3]
    Keď posunuté lognormálne rozdelenie neexistuje, padne generátor — tichý náhradný
    tvar by na webe vyzeral ako odhad, ktorým nie je.
    """
    hodnoty = rozdelenie.percentily(float(d["priemer_eur"]), float(d["median_eur"]),
                                    float(d["sd_eur"]), body)
    if hodnoty is None:
        sys.exit(f"{d['rok']} {d['druh']} ({d['pohlad']}): priemer, medián a SD nemajú "
                 f"posunuté lognormálne rozdelenie.")
    return hodnoty


def gen_boxplot_vek_odhad() -> None:
    """Syntetické percentily výšky dôchodku podľa veku pre boxplot na stránke Rozptyl.

    Reálny je len celkový dôchodkový príjem podľa veku (data/rrz_percentily_vek.csv,
    z decilov × vekových skupín reportu). Pre ostatné miery report dáva boxploty len ako
    obrázky, preto sa do ich príchodu dopočítavajú:

      medián M          z reportu pre každý druh a definíciu (rrz_davky_druh_vyvoj.csv)
      starobný (3 def.) tvar = reálne pomery percentilov k mediánu (rrz_percentily.csv;
                        sólo si požičia tvar reálneho SD); vekový profil z celkového
                        príjmu: medián skupiny M · r_a, r_a = medián skupiny / medián celku,
                        log-rozpätie × s_a, s_a = pomer log(p75/p25) skupiny a celku:
                        p_q = M · r_a · (p_q / p50)^s_a
      ostatné druhy     reálne vymedzenie; posunuté lognormálne rozdelenie s priemerom,
                        mediánom a smerodajnou odchýlkou druhu (tools/rozdelenie.py);
                        profil podľa veku nepoznáme → všetky vekové skupiny rovnaké

    Vstup:  data/rrz_percentily_vek.csv, data/rrz_percentily.csv, data/rrz_davky_druh_vyvoj.csv
    Výstup: data/vstup/boxplot_vek_odhad.csv — rok × dôchodok × veková skupina → p05 … p95
    Príklad: 2026, Starobný — reálny, 65 – 69 → medián okolo 660 × 761 / 714 €

    Obmedzenia: vekový profil starobného je vypožičaný z celkového príjmu (vrátane
    vdovského, ktorý majú najmä starší); tvar ostatných druhov je predpoklad (pri
    reálnom SD sa od skutočných percentilov líši najviac o 18 €); pri ostatných druhoch
    rozdiely medzi vekmi nie sú, kým neprídu reálne čísla.
    """
    def nacitaj(name):
        with (ROOT / "data" / name).open(encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    vek = nacitaj("rrz_percentily_vek.csv")
    perc = {(int(r["rok"]), r["miera"]): r for r in nacitaj("rrz_percentily.csv")
            if r["pohlavie"] == "Spolu"}
    druhy = {(int(r["rok"]), r["druh"], r["pohlad"]): r for r in nacitaj("rrz_davky_druh_vyvoj.csv")}
    roky = sorted({int(r["rok"]) for r in vek})

    rows = []
    for rok in roky:
        c = perc[(rok, "Celkový dôchodkový príjem")]
        c_med, c_iqr = float(c["p50"]), math.log(float(c["p75"]) / float(c["p25"]))
        profil = [(r["vekova_skupina"], float(r["p50"]) / c_med,
                   math.log(float(r["p75"]) / float(r["p25"])) / c_iqr)
                  for r in vek if int(r["rok"]) == rok]
        for nazov, druh, pohlad, tvar in BOX_MIERY:
            d = druhy[(rok, druh, pohlad)]
            med = float(d["median_eur"])
            if tvar:
                t = perc[(rok, tvar)]
                pomery = [float(t[k]) / float(t["p50"]) for k in BOX_P]
                for veks, r_a, s_a in profil:
                    rows.append([rok, nazov, veks, *[r2(med * r_a * q ** s_a) for q in pomery]])
            else:
                hodnoty = _z_momentov(d, [5, 25, 50, 75, 95])
                for veks in BOX_VEKY[nazov]:
                    rows.append([rok, nazov, veks, *[r2(v) for v in hodnoty]])
    write_csv("boxplot_vek_odhad.csv",
              ["rok", "dochodok", "vekova_skupina", "p05", "p25", "p50", "p75", "p95"], rows)



def gen_decily_odhad() -> None:
    """Syntetické mediány decilov pre druhy, ktoré report v decilovom rozdelení nemá.

    Reálne sú tri miery (celkový príjem, SD všetci, SD reálny — data/rrz_decily_mediany.csv).
    Pre ostatné:
      Starobný — sólo   tvar reálneho SD (pomer mediánu decilu k mediánu celku) × medián sólo
      ostatné druhy     reálne vymedzenie; posunuté lognormálne rozdelenie s priemerom,
                        mediánom a smerodajnou odchýlkou druhu z reportu
                        (tools/rozdelenie.py); medián k-teho decilu = (10k − 5). percentil

    Vstup:  data/rrz_decily_mediany.csv, data/rrz_davky_druh_vyvoj.csv
    Výstup: data/vstup/decily_odhad.csv — rok × dôchodok × decil → medián decilu (€);
            vráti dict {(rok, dôchodok): [medián D1 … D10]} pre kumulatívnu distribúciu
    Príklad: 2026, Vdovský/vdovecký, D10 → okolo 700 €
    Obmedzenia: tvar rozdelenia je predpoklad — jednovrcholové, doprava zošikmené;
    druhý vrchol (napr. pomerné dávky) model nepozná.
    """
    def nacitaj(name):
        with (ROOT / "data" / name).open(encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    real = {}
    for r in nacitaj("rrz_decily_mediany.csv"):
        real.setdefault((int(r["rok"]), r["dochodok"]), []).append(float(r["median_eur"]))
    druhy = {(int(r["rok"]), r["druh"], r["pohlad"]): r for r in nacitaj("rrz_davky_druh_vyvoj.csv")}
    roky = sorted({k[0] for k in real})
    rows, mediany = [], {}
    for rok in roky:
        for nazov, druh, pohlad, tvar in BOX_MIERY:
            if nazov in ("Starobný — všetci poberatelia", "Starobný — reálny"):
                continue                                   # tie sú reálne
            d = druhy[(rok, druh, pohlad)]
            med = float(d["median_eur"])
            if tvar:
                ref = real[(rok, "Starobný — reálny")]
                ref_med = float(druhy[(rok, "Starobný dôchodok", "Nekrátené bez iného dôchodku")]["median_eur"])
                hodnoty = [med * v / ref_med for v in ref]
            else:
                hodnoty = _z_momentov(d, [5, 15, 25, 35, 45, 55, 65, 75, 85, 95])
            mediany[(rok, nazov)] = hodnoty
            for i, v in enumerate(hodnoty, start=1):
                rows.append([rok, nazov, f"D{i}", i, r2(v)])
    write_csv("decily_odhad.csv", ["rok", "dochodok", "decil", "poradie", "median_eur"], rows)
    return mediany


def _krivka(med: list[float]) -> list[tuple[float, float]]:
    """Body kumulatívnej distribúcie z mediánov decilov (ako krivka_z_decilov v import_rrz.py).

    Vstup:  med (list[float, 10]) — medián D1 … D10 = 5., 15., …, 95. percentil
    Výstup: list (suma €, kumulatívny podiel %) od 0 € po 2 000 €, nad p95 Paretov chvost
    Príklad: _krivka([85, 116, …, 446]) → [(0, 0), (85, 5), …, (2000, 99.99)]
    """
    alfa = math.log(3) / math.log(med[9] / med[8])
    body = [(0.0, 0.0)] + [(med[k], 10 * k + 5) for k in range(10)]
    x = (math.floor(med[9] / 50) + 1) * 50
    while x <= 2000:
        body.append((x, 100 - 5 * (x / med[9]) ** (-alfa)))
        x += 50
    return body


def _na_krivke(body: list[tuple[float, float]], x: float) -> float:
    """Kumulatívny podiel v bode x lineárnou interpoláciou."""
    for (x0, f0), (x1, f1) in zip(body, body[1:]):
        if x0 <= x <= x1:
            return f0 if x1 == x0 else f0 + (f1 - f0) * (x - x0) / (x1 - x0)
    return body[-1][1]


def gen_rozdelenie_pasma_odhad(mediany: dict) -> None:
    """Syntetické rozdelenie po pásmach 50 € pre druhy bez reálnych decilov („hora“).

    Vstup:  mediany — výstup gen_decily_odhad {(rok, dôchodok): [medián D1 … D10]}
    Výstup: data/vstup/rozdelenie_pasma_odhad.csv — rok × dôchodok × začiatok pásma → podiel (%)
    Príklad: 2026, Vdovský/vdovecký, 150 € → podiel v pásme 150 – 200 €
    """
    rows = []
    for (rok, nazov), med in mediany.items():
        body = _krivka(med)
        for b in range(0, 2000, 50):
            rows.append([rok, nazov, b, round(_na_krivke(body, b + 50) - _na_krivke(body, b) + 0.0, 3)])
    write_csv("rozdelenie_pasma_odhad.csv", ["rok", "dochodok", "od_eur", "podiel_pct"], rows)


def gen_kumulativ_odhad(mediany: dict) -> None:
    """Syntetická kumulatívna distribúcia pre druhy bez reálnych decilov.

    Rovnaká konštrukcia ako reálna krivka v tools/import_rrz.py (krivka_z_decilov):
    v mediáne k-teho decilu (10k − 5) %, medzi bodmi lomená čiara, nad 95. percentilom
    Paretov chvost do 2 000 €. Hranice 50 / 75 / 100 % priemernej mzdy majú x z reportu
    a y z krivky.

    Vstup:  mediany — výstup gen_decily_odhad {(rok, dôchodok): [medián D1 … D10]};
            data/rrz_kumulativ_prijem.csv (sumy hraníc priemernej mzdy)
    Výstup: data/vstup/kumulativ_odhad.csv — rok × dôchodok × krivka × príjem → podiel (%)
    Príklad: 2026, Sirotský — 95 % poberateľov pod 570 €
    """
    with (ROOT / "data" / "rrz_kumulativ_prijem.csv").open(encoding="utf-8") as fh:
        hranice = [(int(r["rok"]), r["krivka"], float(r["prijem_eur"])) for r in csv.DictReader(fh)
                   if r["dochodok"] == "Celkový dôchodkový príjem" and r["krivka"] != "Kumulatívna distribúcia"]
    rows = []
    for (rok, nazov), med in mediany.items():
        alfa = math.log(3) / math.log(med[9] / med[8])
        body = [(0.0, 0.0)] + [(med[k], 10 * k + 5) for k in range(10)]
        x = (math.floor(med[9] / 50) + 1) * 50
        while x <= 2000:
            body.append((x, 100 - 5 * (x / med[9]) ** (-alfa)))
            x += 50
        for xx, f in body:
            rows.append([rok, nazov, "Kumulatívna distribúcia", round(xx + 0.0, 1), r2(f)])
        for rr, krivka, x_eur in hranice:
            if rr != rok:
                continue
            y = body[-1][1]
            for (x0, f0), (x1, f1) in zip(body, body[1:]):
                if x0 <= x_eur <= x1:
                    y = f0 + (f1 - f0) * (x_eur - x0) / (x1 - x0)
                    break
            rows.append([rok, nazov, krivka, r2(x_eur), r2(y)])
    write_csv("kumulativ_odhad.csv", ["rok", "dochodok", "krivka", "prijem_eur", "kum_podiel_pct"], rows)


# ─────────────────────────────────────────────────────────────────────────────

def main() -> int:
    print(f"model úmrtnosti: b3 = {B3:.5f}  (kotva e65 2023 = {E65_2023} r.)")
    for year in (1970, 2000, 2023):
        q, l = table(year, "spolu")
        print(f"  {year}: e0 = {ex(l, 0):.2f}   e65 = {ex(l, 65):.2f}   "
              f"q0 = {q[0] * 1000:.1f} ‰")

    gen_prezitie_kohort()
    gen_nadej_dozitia()
    gen_pilier2()
    gen_rozklad_naklady_sd_odhad()
    gen_boxplot_vek_odhad()
    _med = gen_decily_odhad()
    gen_kumulativ_odhad(_med)
    gen_rozdelenie_pasma_odhad(_med)

    print("\nvstupné súbory:")
    for name, n in WRITTEN:
        print(f"  data/vstup/{name}  —  {n} riadkov  (syntetické)")
    for name in KEPT:
        print(f"  data/vstup/{name}  —  reálne dáta, negenerujem")

    if CHECK and STALE:
        print("\nNeaktuálne súbory (spusť `npm run vstup:gen`):", file=sys.stderr)
        for name in STALE:
            print(f"  data/vstup/{name}", file=sys.stderr)
        return 1
    print("\nHotovo." if not CHECK else "\nVšetky súbory sú aktuálne.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

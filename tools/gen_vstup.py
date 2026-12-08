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

def main() -> int:
    print(f"model úmrtnosti: b3 = {B3:.5f}  (kotva e65 2023 = {E65_2023} r.)")
    for year in (1970, 2000, 2023):
        q, l = table(year, "spolu")
        print(f"  {year}: e0 = {ex(l, 0):.2f}   e65 = {ex(l, 65):.2f}   "
              f"q0 = {q[0] * 1000:.1f} ‰")

    gen_prezitie_kohort()
    gen_pilier2()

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

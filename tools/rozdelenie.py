"""rozdelenie.py — percentily rozdelenia výšky dôchodku z troch momentov.

Report RRZ dáva pre každý druh dôchodku a pohlavie priemer, medián a smerodajnú
odchýlku, ale percentily len pre starobný dôchodok spolu. Krabicový graf potrebuje
5., 25., 75. a 95. percentil, preto sa dopočítajú z posunutého lognormálneho
rozdelenia, ktoré má presne daný priemer, medián aj smerodajnú odchýlku:

    X = c + e^{\\mu + \\sigma Z},  Z ~ N(0, 1)

    \\tilde{x} = c + e^{\\mu}
    \\bar{x} - \\tilde{x} = e^{\\mu} (e^{\\sigma^2/2} - 1)
    s^2 = e^{2\\mu} e^{\\sigma^2} (e^{\\sigma^2} - 1)

Z pomeru (\\bar{x} - \\tilde{x}) / s sa bisekciou určí \\sigma, z rozdielu priemeru a
mediánu e^{\\mu} a z mediánu posun c. Percentil p je c + e^{\\mu + \\sigma z_p}.

Overenie na reálnom starobnom dôchodku (percentily z mediánov decilov, 2024 – 2026):
odchýlka 5., 25., 75. a 95. percentilu najviac 18 €; lognormálne rozdelenie bez posunu
(len z priemeru a mediánu) sa mýlilo až o 80 €.

Obmedzenia: predpokladá jednovrcholové, doprava zošikmené rozdelenie. Kde je v dátach
druhý vrchol — krátené dávky pri súbehu v definícii „všetci poberatelia" — 5. percentil
nadhodnocuje (pri starobnom o 50 €). Keď je priemer pod mediánom alebo je zošikmenie
väčšie, než rodina zvládne, funkcia vráti None a odhad sa nerobí.

Používajú ho tools/import_rrz.py (rozpätie mužov a žien) a tools/gen_vstup.py
(syntetické rozdelenia ostatných druhov).
"""

from __future__ import annotations

import math

# z-skóre N(0, 1) pre percentil
Z = {5: -1.6449, 15: -1.0364, 25: -0.6745, 35: -0.3853, 45: -0.1257, 50: 0.0,
     55: 0.1257, 65: 0.3853, 75: 0.6745, 85: 1.0364, 95: 1.6449}


def _pomer(s: float) -> float:
    """(priemer − medián) / smerodajná odchýlka posunutého lognormálneho rozdelenia s parametrom σ."""
    a = math.exp(s * s / 2)
    return (a - 1) / (a * math.sqrt(math.exp(s * s) - 1))


def posunuty_lognormal(priemer: float, median: float, sd: float) -> tuple[float, float, float] | None:
    """Parametre posunutého lognormálneho rozdelenia z priemeru, mediánu a smerodajnej odchýlky.

    Vstup:  priemer, median, sd (float, skaláry) — € mesačne
    Výstup: (c, m, sigma) — posun c, mierka m = e^μ, tvar σ; None, keď sa rozdelenie
            z tejto rodiny nedá nájsť (priemer ≤ medián alebo príliš veľké zošikmenie)
    Príklad: posunuty_lognormal(832.4, 781.3, 287.9) → (≈ 103, ≈ 679, ≈ 0.38)
    """
    if sd <= 0 or priemer <= median:
        return None
    t = (priemer - median) / sd
    if t >= _pomer(1.0):                    # maximum pomeru je pri σ ≈ 1
        return None
    lo, hi = 1e-4, 1.0
    for _ in range(100):                    # _pomer je na (0, 1) rastúca
        mid = (lo + hi) / 2
        if _pomer(mid) < t:
            lo = mid
        else:
            hi = mid
    s = (lo + hi) / 2
    m = (priemer - median) / (math.exp(s * s / 2) - 1)
    return median - m, m, s


def percentily(priemer: float, median: float, sd: float, body: list[int]) -> list[float] | None:
    """Percentily z priemeru, mediánu a smerodajnej odchýlky.

    Vstup:  priemer, median, sd (float) — € mesačne; body (list[int], n) — percentily
            z kľúčov Z (5, 15, 25, …, 95)
    Výstup: list[float] dĺžky n — € mesačne; medián vyjde presne; None, ak sa rozdelenie
            nedá nájsť (pozri posunuty_lognormal)
    Príklad: percentily(645.1, 594.8, 224.5, [5, 25, 50, 75, 95])
             → [≈ 389, ≈ 489, 594.8, ≈ 744, ≈ 1071]
    """
    par = posunuty_lognormal(priemer, median, sd)
    if par is None:
        return None
    c, m, s = par
    return [c + m * math.exp(Z[p] * s) for p in body]

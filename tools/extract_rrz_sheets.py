#!/usr/bin/env python3
"""extract_rrz_sheets.py — z manažérskeho reportu vyberie dva hárky.

Prečo nie celý zošit. Zdrojový report má ~70 hárkov a 4,4 MB; do projektu sa
majú dostať dva: `statistiky` a `parametre`. Repozitár je zároveň zverejnený
web, takže commitnúť celý zošit by znamenalo zverejniť aj tých ~68 hárkov, o
ktoré nikto nežiadal. Tento skript vyrobí zdroj, ktorý obsahuje presne to, čo
sa publikuje — a ktorý sa dá kedykoľvek porovnať s CSV, ktoré z neho vznikli.

    python3 tools/extract_rrz_sheets.py <cesta_k_reportu.xlsx>

Zapisuje data/zdroj/RRZ_statistiky_parametre.xlsx. Vzorce sa pritom nahradia
vypočítanými hodnotami (načítava sa data_only=True): hárky sú výstupná správa,
nie model, a hodnota je to, čo sa publikuje.

Uložená hodnota vzorca môže byť zastaraná: Stata zapíše do surových hárkov nové
čísla, ale vzorce sa prepočítajú až pri otvorení v Exceli (12/2026 tak report niesol
starú dĺžku poberania). Priamy odkaz na bunku iného hárku (`=Harok!K2`) sa preto berie
zo zdrojovej bunky a rozdiel sa vypíše. Zložené vzorce (súčty, IF, texty) sa prepočítať
nedajú — pri nich ostáva uložená hodnota a skript upozorní, keď odkazujú na hárok,
v ktorom našiel zastaraný odkaz.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("Chýba openpyxl. Nainštaluj: pip install openpyxl")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "zdroj" / "RRZ_statistiky_parametre.xlsx"
SHEETS = ("statistiky", "parametre")
# Report od 11/2026 má hárky s predponou „cheatsheet-“; obsah a rozloženie sú rovnaké.
PREDPONY = ("", "cheatsheet-")


def najdi(wb, name: str) -> str | None:
    """Názov hárku v zošite — s predponou alebo bez nej.

    Vstup:  wb — zošit; name (str) — „statistiky“ alebo „parametre“
    Výstup: str — skutočný názov hárku, alebo None
    Príklad: najdi(wb, "statistiky") → "cheatsheet-statistiky"
    """
    return next((p + name for p in PREDPONY if p + name in wb.sheetnames), None)


# Priamy odkaz na bunku iného hárku: =Harok!K2, ='Hárok s medzerou'!$B$3
ODKAZ = re.compile(r"^=\s*'?([^'!]+)'?!\$?([A-Z]+)\$?(\d+)\s*$")


def rovnake(a, b) -> bool:
    """Zhoda dvoch hodnôt bunky; čísla s relatívnou toleranciou 1e-9 (šum pri zápise).

    Vstup:  a, b — hodnoty buniek (číslo, text, None)
    Výstup: bool
    Príklad: rovnake(8416613983.812404, 8416613983.812403) → True
    """
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
    return a == b


def hodnoty(wb, wf, harok: str) -> dict:
    """Hodnoty buniek hárku; priame odkazy na iné hárky zo zdrojovej bunky.

    Vstup:  wb — zošit s uloženými hodnotami (data_only=True); wf — ten istý zošit so
            vzorcami; harok (str) — názov hárku
    Výstup: {(riadok, stĺpec): hodnota}; vypíše zastarané odkazy a zložené vzorce,
            ktoré čítajú z hárku so zastaraným odkazom
    Príklad: hodnoty(wb, wf, "cheatsheet-statistiky")[(133, 5)] → 16.24 (nie uložených 16.83)
    """
    out, zastarane, zlozene = {}, [], []
    for row in wf[harok].iter_rows():
        for c in row:
            ulozena = wb[harok].cell(c.row, c.column).value
            v = ulozena
            if isinstance(c.value, str) and c.value.startswith("="):
                m = ODKAZ.match(c.value)
                if m and m.group(1) in wb.sheetnames:
                    v = wb[m.group(1)][f"{m.group(2)}{m.group(3)}"].value
                    if not rovnake(v, ulozena):
                        zastarane.append((c.coordinate, c.value, ulozena, v, m.group(1)))
                else:
                    zlozene.append((c.coordinate, c.value))
            if v is not None:
                out[(c.row, c.column)] = v
    for coord, vzorec, stara, nova, _ in zastarane:
        print(f"  {harok}!{coord} {vzorec}: uložená hodnota {stara} je zastaraná → {nova}")
    zdroje = {z[4] for z in zastarane}
    for coord, vzorec in zlozene:
        if any(h in vzorec for h in zdroje):
            print(f"  POZOR {harok}!{coord} {vzorec}: zložený vzorec číta z hárku so zastaraným "
                  f"odkazom — otvor report v Exceli, ulož a spusti výťah znova.")
    return out


def main(src: Path) -> None:
    wb = openpyxl.load_workbook(src, data_only=True)
    wf = openpyxl.load_workbook(src, data_only=False)
    missing = [s for s in SHEETS if najdi(wb, s) is None]
    if missing:
        sys.exit(f"V zošite chýbajú hárky: {', '.join(missing)}")

    out = openpyxl.Workbook()
    out.remove(out.active)
    for name in SHEETS:
        ws, dst = wb[najdi(wb, name)], out.create_sheet(name)
        for (r_, c_), v in hodnoty(wb, wf, najdi(wb, name)).items():
            dst.cell(r_, c_, v)
        # Šírky stĺpcov nesú čitateľnosť hárku, inak by sa otvoril ako kaša.
        for key, dim in ws.column_dimensions.items():
            if dim.width:
                dst.column_dimensions[key].width = dim.width
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT)
    kb = OUT.stat().st_size / 1024
    print(f"{OUT.relative_to(ROOT)} — {len(SHEETS)} hárky, {kb:.0f} KB "
          f"(zdroj mal {src.stat().st_size / 1024 / 1024:.1f} MB a {len(wb.sheetnames)} hárkov)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))

# data/vstup — miesto na ručne dopĺňané dáta

Toto je jediné miesto, kde sa čísla dopĺňajú **ručne**. Ostatné CSV v `data/`
vznikajú skriptom `tools/import_rrz.py` z výťahov v `data/zdroj/` a editovať sa
nemajú — najbližší import ich prepíše.

**Dnes je priečinok prázdny.** Web zobrazuje len dáta Sociálnej poisťovne
v spracovaní Kancelárie RRZ (manažérsky prehľad a export zo Staty, január 2024 –
september 2026). Posledné syntetické súbory — aktíva a sporitelia II. piliera a
prežitie generácií — boli v decembri 2026 zmazané spolu s generátorom
`tools/gen_vstup.py`, lebo nestáli na vlastných dátach. Rozdelenia, boxploty a
rozklad nákladov pred rokom 2024 nahradil už skôr export Staty pre web
(`data/zdroj/RRZ_web_agregaty.xlsx`, `tools/extract_rrz_web.py`).

## Ako pridať ručne dopĺňaný súbor

Len keď dáta nevzniknú z reportu ani z exportu Staty (inak patria do importu).

1. **Ulož súbor** ako `data/vstup/<nazov>.csv` — tidy tvar, jeden riadok za
   kombináciu rozmerov, hlavička bez diakritiky.
2. **V `data/manifest.json`** pridaj dataset s `"file": "data/vstup/<nazov>.csv"`,
   `columns` (typ, `label`, pri hodnotách `measure: true`), `source` a `vintage`.
3. `npm run vstup` — overí hlavičku, typy, prázdne hodnoty, duplicitné kľúče a
   diery v radoch rokov či vekov.
4. `npm run validate && npm run shots` — a pozri sa na obrázky.

Prázdnu hlavičku podľa manifestu vypíše `node tools/check-vstup.mjs --sablona <dataset>`.

Pravidlá z hlavného `CLAUDE.md` platia aj tu: jeden súbor na jednu granularitu,
nikdy dve osi y, provenancia (`source` a `vintage`) je povinná.

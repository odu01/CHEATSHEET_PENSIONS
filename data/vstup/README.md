# data/vstup — miesto na ručne dopĺňané dáta

Toto je jediné miesto, kde sa čísla dopĺňajú **ručne**. Ostatné CSV v `data/`
vznikajú skriptom `tools/import_rrz.py` z výťahov v `data/zdroj/` a editovať sa
nemajú — najbližší import ich prepíše.

Web inak zobrazuje len dáta Sociálnej poisťovne v spracovaní Kancelárie RRZ
(manažérsky prehľad a export zo Staty, január 2024 – september 2026). Syntetické
súbory boli v decembri 2026 zmazané spolu s generátorom `tools/gen_vstup.py`.

## Čo tu je — II. pilier z ADSS

Report RRZ sleduje poberateľov dôchodkov, nie sporiteľov, preto počet klientov a
majetok II. piliera z neho nevzniknú (krátenie dôchodku závisí od rokov účasti, nie
od zostatku na účte). Oba súbory sú ručný prepis verejných prehľadov Asociácie
dôchodkových správcovských spoločností (ADSS); karta uvádza ADSS v zdroji aj v poznámke.

| Súbor | Obsah | Prehľad ADSS |
|---|---|---|
| `pilier2_sporitelia.csv` | `mesiac`, `klienti`, `sporitelia_pis` (predvolená investičná stratégia), `sporitelia_mimo_pis`; stav ku koncu mesiaca, 2024-01 – 2026-10 | „Počet sporiteľov" k 31. 12. 2024, 31. 12. 2025, 31. 10. 2026 |
| `pilier2_aktiva.csv` | `datum`, `stav`, `typ_fondov` (garantované dlhopisové / negarantované), `aktiva_mil_eur` | „Údaje o dôchodkových fondoch" k 27. 12. 2024, 23. 12. 2025, 27. 11. 2026 |

Kontroly pri prepise: PIS + mimo PIS = klienti (okrem 2024-02, rozdiel −46 v prehľade
ADSS); stav k 1. dňu mesiaca sa od konca predošlého mesiaca líši najviac o ±89, ako
uvádza aj poznámka ADSS; súčet fondov sedí na celkový majetok. Kontrolné hodnoty sú
v manifeste (`checks`: klienti 2026-10 = 2 125 174, majetok 11/2026 = 22 222,07 mil. €).

**Po novom prehľade ADSS:** dopíš mesiace do `pilier2_sporitelia.csv`, pridaj dva
riadky stavu do `pilier2_aktiva.csv`, uprav `vintage` a `checks` v manifeste a
podnadpisy kariet s konkrétnymi číslami (stránka II. pilier). Rozdelenia, boxploty a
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

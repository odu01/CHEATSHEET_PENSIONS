# Prehľad dôchodkového systému — odovzdanie projektu

Vitaj. Tento repozitár je **dátové rozhranie k slovenskému dôchodkovému (PAYGO)
systému**: 19 stránok, 63 grafov a tabuliek, 47 datasetov. Je to statický web bez
build stepu — koreň repozitára je priamo to, čo sa nasadí na GitHub Pages.

Tento dokument je úvod pre človeka aj pre Clauda. Operatívne pravidlá projektu
(príkazy, konvencie, pasce) sú v **`CLAUDE.md`** a načítajú sa automaticky v
každej relácii Claude Code v tomto repozitári.

## Čo projekt robí

Graf sa nepridáva kódom. Pridá sa CSV do `data/` a jeden blok do
`data/manifest.json` — ten je kontrakt, ktorý deklaruje datasety, stránky a
views. Validácia potom overí, že všetko, čo stránka načíta, naozaj existuje:
každý dataset, stĺpec, odkaz na view aj cesta k skriptu.

Vďaka tomu sa dá pridať celá stránka bez jediného riadku JavaScriptu — a naopak,
preklep v názve stĺpca spadne pri `npm run validate`, nie až na webe.

## Prvých päť minút

```bash
npm run serve      # http://localhost:8080
npm run validate   # musí prejsť: manifest + vstupné súbory + paleta
npm run shots      # vykreslí 19 stránok × 3 prostredia do screenshots/
```

`npm run shots` potrebuje Playwright (`npm install`); ostatné nemá žiadne
závislosti — d3, Observable Plot a Plotly sú vendorované v `vendor/` na pevných
verziách.

## Odkiaľ sú dáta

| zdroj | čo z neho je | kde |
|---|---|---|
| Manažérsky prehľad dôchodkového systému (Kancelária RRZ) | počty, priemery a náklady podľa druhu po mesiacoch, tri definície priemerného dôchodku, muži vs. ženy, prechody, pracujúci dôchodcovia, krátenie za II. pilier, dĺžka poberania, celá legislatívna parametrika | `data/rrz_*.csv`, `data/par_*.csv` |
| Export agregátov zo Staty (Kancelária RRZ) | percentily, pásma po 50 €, POMB, vek k stavu a odchody, novopriznaní | `data/rrz_*.csv` |
| ADSS — mesačné prehľady (ručný prepis) | klienti II. piliera podľa investičnej stratégie, majetok fondov | `data/vstup/pilier2_*.csv` |

Oba zdroje sú dáta Sociálnej poisťovne v spracovaní Kancelárie RRZ, január 2024 –
september 2026; jedinou výnimkou je II. pilier z ADSS. Verejné zošity SP, Eurostat
ani syntetické rady web nepoužíva.
Výťahy sú commitnuté v `data/zdroj/` a CI overuje, že sa z nich CSV dá znova
vyrobiť **byte na byte**. Generované CSV sa preto neupravujú ručne — najbližší
import ich prepíše a CI to zachytí.

## Čo je hotové a čo zostáva

Hotové: celá dátová vrstva, 2D aj 3D grafy, prúdový diagram prechodov medzi
stavmi, animácia časom, mobilná navigácia, tmavý režim, validácie a CI.

Otvorené / na pokračovanie:
- **Syntetické sú už len dva datasety:** aktíva a sporitelia II. piliera a prežitie
  generácií (Demografia) — nie sú z dôchodkových mikrodát. Všetko ostatné je reálne:
  report RRZ a export Staty (`data/zdroj/RRZ_web_agregaty.xlsx`). Evidencia zadaných
  ukazovateľov: `docs/POZADOVANE_UKAZOVATELE.md`.

## Dokumentácia

| súbor | o čom |
|---|---|
| `CLAUDE.md` | pravidlá projektu — číta ich Claude v každej relácii |
| `README.md` | prehľad, štruktúra priečinkov, ako sa nasadzuje |
| `docs/AKO_PRIDAT_DATA.md` | ako pridať dáta a graf, všetky typy grafov a transformácií |
| `docs/DATOVA_ARCHITEKTURA.md` | prečo sú dáta rozdelené tak, ako sú (vrátane prepočtu „jedna veľká kocka?") |
| `docs/POZADOVANE_UKAZOVATELE.md` | evidencia zadaní a ich stavu |
| `docs/STATA_EXPORT_PRE_WEB.md` | zadanie pre Stata export (nové hárky `Web_*`, hárky, ktoré sa nesmú meniť) |
| `docs/ZDROJOVE_DATA.md` | čo presne je v ktorom zošite |
| `docs/VIZUALNY_AUDIT.md` | posledná vizuálna kontrola a jej nálezy |
| `data/vstup/README.md` | ako doplniť reálne čísla do vstupných súborov |

## Ako s týmto projektom pracovať s Claudom

Claude Code si `CLAUDE.md` načíta sám. Oplatí sa mu zadávať úlohy v jazyku
projektu — „pridaj stránku s X", „nahraď syntetické dáta na stránke Y reálnymi
z tohto zošita", „urob vizuálny audit" — a nechať ho prejsť `npm run validate`
a `npm run shots` pred commitom. Tie dve veci zachytia väčšinu chýb skôr, než
sa dostanú na web.

Čo si pri preberaní overiť ako prvé: ktorá vetva je tá živá a odkiaľ nasadzuje
GitHub Pages (Settings → Pages). História projektu vznikla na vývojovej vetve,
nie na `main`.

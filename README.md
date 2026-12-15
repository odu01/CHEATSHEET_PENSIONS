# CHEATSHEET_PENSIONS

Dynamické grafy a tabuľky k dôchodkovému (PAYGO) systému. Dodáš CSV a jeden blok
do manifestu, web z toho vykreslí graf, tabuľku a export — bez zmeny kódu.
Web je po slovensky a po anglicky (prepínač EN/SK v hlavičke, `?lang=en`).

Statická stránka: žiadny build step, žiadny bundler, žiadne runtime závislosti.
Repozitár *je* stránka.

```bash
npm run serve      # http://localhost:8080
npm run validate   # manifest + vstupné súbory + odkazy + prístupnosť palety
npm run vstup      # čo treba naplniť dátami a či to, čo tam je, sedí
```

## Ako to funguje

```
data/manifest.json   ─┐
data/*.csv           ─┴─►  app.js  ──►  lib/view.js  ──►  graf + legenda + tabuľka + export
```

`data/manifest.json` je jediný kontrakt. Deklaruje **datasety** (súbor, jednotka,
zdroj, vintage), **stránky** (záložky, filtre) a **views** (typ grafu, ktoré stĺpce
kam idú). Pridať graf znamená pridať dáta a JSON, nie kód.

Postup a všetky možnosti: **[docs/AKO_PRIDAT_DATA.md](docs/AKO_PRIDAT_DATA.md)**.
Schéma pre editor: `data/manifest.schema.json`.

## Typy grafov

2D (Observable Plot): `line` · `area` · `area-stacked` · `column` · `bar` ·
`bar-stacked` · `bar-grouped` · `scatter` · `heatmap` · `pyramid` · `waterfall` ·
`bubbles` · `barrank` · `mountain` · `sankey`

Ktorýkoľvek z nich sa dá animovať: `"frame": "mesiac"` z časového stĺpca urobí
posuvník s prehrávaním. Škály sa pritom počítajú zo všetkých snímok, takže
prehrávanie hýbe značkami a nikdy nie osami — a nič sa nespustí samo.

Kumulatívne rozdelenie (Lorenzova krivka) nie je vlastný typ grafu — je to `line`
nad transformáciou `cumsum`. Zdroj dát zostáva tabuľka pásiem, akú zverejňuje SP.

3D (Plotly, načíta sa až na stránke, ktorá ho obsahuje): `surface3d` · `scatter3d`

Bez grafu: `tiles` (kľúčové čísla) · `table`

Dvadsať stránok v deviatich sekciách (sekcie v prvom riadku navigácie, stránky
vybranej sekcie v druhom; na telefóne namiesto pruhov jedna rozbaľovacia ponuka
s celou mapou) a žiadna prázdna karta. Všetky karty stoja na dátach Sociálnej
poisťovne v spracovaní Kancelárie RRZ — manažérsky prehľad dôchodkového systému a
export agregátov zo Staty, obdobie január 2024 až september 2026. Staršie roky sa
objavujú len tam, kde sú vlastnosťou dnešných poberateľov (rok priznania) alebo
históriou parametrov z hárku `parametre`. Verejné zošity SP, Eurostat ani
syntetické rady web nepoužíva. Výnimkou sú počet klientov a majetok II. piliera,
ktoré v dátach RRZ nie sú: sú ručne prepísané z prehľadov ADSS a karta to uvádza
v zdroji.

Evidencia zadaných ukazovateľov je v
**[docs/POZADOVANE_UKAZOVATELE.md](docs/POZADOVANE_UKAZOVATELE.md)**. Posledná vizuálna kontrola a jej nálezy: **[docs/VIZUALNY_AUDIT.md](docs/VIZUALNY_AUDIT.md)**.

Každý graf dostane automaticky tabuľku s presnými hodnotami, export do CSV,
tooltip so všetkými sériami na danom X, ovládanie klávesnicou, prepínanie sérií v
legende a svetlý aj tmavý režim.

## Štruktúra

```
index.html                 shell — hlavička, navigácia, footer
app.js                     controller: manifest → navigácia → načítanie → vykreslenie
style.css                  RRZ téma, 12-stĺpcová mriežka, svetlý + tmavý režim, tlač

lib/theme.js               dizajnové tokeny a paleta (zmerané hodnoty, nie od oka)
lib/format.js              formátovanie čísel, percent, EUR, rokov (sk-SK / en-GB)
lib/i18n.js                anglická verzia: texty rozhrania, preklad manifestu a hodnôt
lib/template.js            čísla v podnadpisoch z dát ({kluc} + values)
lib/data.js                načítanie CSV/TSV/JSON, typovanie, cache
lib/transform.js           deklaratívne transformácie (filter, aggregate, index, …)
lib/charts2d.js            2D grafy nad Observable Plot
lib/charts3d.js            3D grafy, Plotly sa načíta na požiadanie
lib/hover.js               crosshair a tooltipy, hit targety ≥ 24 px
lib/frame.js               čas ako posuvník: prehrávanie, krokovanie, pevné škály
lib/sankey.js              rozloženie prúdového diagramu (jedna mierka pre všetky stĺpce)
lib/table.js               tabuľka s radením, CSV export, stat karty
lib/view.js                zloží jednu kartu: graf + legenda + tabuľka + provenancia

data/manifest.json         KONTRAKT: datasety, stránky, views
data/manifest.en.json      anglický preklad: texty, slovník hodnôt a jednotiek
data/manifest.schema.json  JSON Schema pre editor
data/rrz_*.csv, par_*.csv  manažérsky prehľad RRZ (generované z data/zdroj/)
data/zdroj/*.xlsx          výťahy z reportu a exportu RRZ (len publikované hárky)
data/vstup/                ručný vstup — II. pilier z prehľadov ADSS, postup v data/vstup/README.md

tools/serve.mjs            lokálny server bez závislostí
tools/validate-manifest.mjs kontroluje, že všetko, čo stránka načíta, existuje
tools/check-palette.mjs    premeria paletu proti prístupnostným limitom
tools/screenshots.mjs      vykreslí všetky stránky v oboch režimoch, hľadá chyby
tools/import_rrz.py        prevod manažérskeho prehľadu RRZ na tidy CSV
tools/extract_rrz_sheets.py vyberie z reportu hárky statistiky a parametre
tools/extract_rrz_detail.py vyberie z reportu vývoj podľa druhu a ďalšie publikované hárky
tools/extract_rrz_web.py   overí export Staty (hárky Web_*) a uloží jeho výťah
tools/lib/csv.mjs          jeden parser CSV pre všetky nástroje
tools/check-vstup.mjs      čo je v data/vstup, čo v ňom chýba, či sedí na kontrakt

vendor/                    d3 7.9.0, Observable Plot 0.6.17, Plotly gl3d 3.0.1
```

## Dáta

Web stojí na dátach **Sociálnej poisťovne v spracovaní Kancelárie RRZ**. Zdroje
sú dva, oba za január 2024 až september 2026.

Prvým je **manažérsky prehľad dôchodkového systému Kancelárie RRZ** (hárky
`statistiky` a `parametre` a ďalšie publikované hárky — mesačné počty, priemery a
náklady podľa druhu, prechody, pracujúci dôchodcovia): tri definície priemerného dôchodku vedľa seba, rozdiel medzi mužmi a ženami,
krátenie za II. pilier, dĺžku poberania, náklady podľa druhu a celú legislatívnu
parametriku (dôchodková hodnota, dôchodkový vek, minimálny a 13. dôchodok,
modelový výpočet, sadzby odvodov).

```bash
npm run data:rrz:extract -- <report.xlsx>   # hárky statistiky a parametre
npm run data:rrz:detail -- <report.xlsx>    # vývoj podľa druhu a ďalšie hárky
python3 tools/extract_rrz_web.py <export.xlsx>   # export Staty (hárky Web_*)
npm run data:rrz                            # výťahy -> data/rrz_*.csv a par_*.csv
```

Výťahy existujú zámerne: plný report má okolo sedemdesiat hárkov a 4,3 MB.
Repozitár je zároveň zverejnený web, takže do `data/zdroj/` ide výťah presne z
toho, čo je na stránkach — nie celý zošit. Druhým zdrojom je **export agregátov zo
Staty** (percentily, pásma, POMB, vek k stavu a odchody, novopriznaní), ktorý
`extract_rrz_web.py` pred uložením overí proti zadaniu a hraniciam dôvernosti.

Import kontroluje súčty proti riadkom „Spolu" v reporte (napr. mesačné náklady
podľa druhu sa musia sčítať na ročné) a pri zhodnom mesiaci aj zhodu reportu s
exportom; pri nezhode skončí chybou.

Čo v dátach **nie je**: príjmy systému a saldo, HDP ako menovateľ
pre podiely, priemerná mzda pre náhradový pomer. Web tieto ukazovatele
nezobrazuje — pridaním ďalšieho CSV a bloku do manifestu pribudnú.

Dataset bez `source`, ktorý nie je označený `"illustrative": true`, neprejde
validáciou. Ilustračné datasety dostanú na každej karte výstražný odznak.

## Kontroly

Dáta: všetky CSV spolu majú 392 KB, knižnice 477 KB — na stránku sa teda ťahá
viac kódu než dát, a to je vedomé rozhodnutie (Plot vyžaduje d3 ako externú
závislosť a tree-shaking by potreboval build step). Rozbor v
**[docs/DATOVA_ARCHITEKTURA.md](docs/DATOVA_ARCHITEKTURA.md)**.

`npm run validate` beží aj v CI pred nasadením a overuje:

- každý dataset, stĺpec, view, stránka, `<script src>`, `<link href>` a `import`
  ukazuje na niečo, čo existuje
- každý dataset má zdroj, alebo je označený ako ilustračný
- každý súbor v `data/vstup/` sedí na kontrakt: hlavička, typy, prázdne hodnoty,
  duplicitné kľúče, diery v radoch rokov a vekov
- hodnoty v stĺpcoch s kódovníkom patria do uzavretého slovníka (preklep
  „Muzi" namiesto „Muži" neprejde)
- deklarované kontrolné súčty platia, vrátane krížových medzi dvoma súbormi
- paleta prechádza limitmi pre farbosleposť a kontrast v oboch režimoch
- CSV v `data/` sa zhodujú s výťahmi v `data/zdroj/` (pregenerovaním importu)
- každé číslo v podnadpise zo šablóny (`{kluc}` + `values`) sa dá spočítať z dát,
  po slovensky aj po anglicky
- anglický preklad (`data/manifest.en.json`) je úplný: každý text a každá hodnota
  kategórie má preklad, slovník sa nezráža s menom stĺpca a dve hodnoty nesplynú

Navyše `tools/screenshots.mjs --check` vykreslí všetkých 20 stránok v svetlom aj
tmavom režime, na mobile a po anglicky a spadne na chybe v konzole, na slovenskom
texte v anglickej verzii, na neúspešnej požiadavke, na prázdnej
ploche grafu, na pretekajúcej karte — a na varovaní Observable Plot. To posledné
nie je prepis: Plot kreslí pri varovaní ⚠ priamo do grafu a jeho varovanie
zvyčajne pomenúva skutočnú chybu (stĺpec rokov ponechaný ako text natlačil 55
značiek na os).

Prečo tak dôkladne: pôvodný `DYNAMIC_PYRAMID_WEB` je publikovaný v stave, v ktorom
sa nedá spustiť — má pomiešané názvy súborov s obsahom, chýba mu `worker.js` a
fetchuje cestu, ktorá v repozitári nie je. Nič to nezachytilo, pretože nič
nekontrolovalo, že súbory existujú. Detaily v
[docs/ZHODNOTENIE_PRISTUPU.md](docs/ZHODNOTENIE_PRISTUPU.md) §4.

## Prístupnosť

Farby nie sú vybrané od oka. Každá farba grafu je odtieň z korporátneho manuálu RRZ
(*Rozšírené farebné prostredie pre potreby grafov*: osem rodín, základ a tri tmavšie
a tri svetlejšie kroky — tabuľka `MANUAL` v `lib/theme.js`); `npm run validate:palette`
odmietne farbu, ktorá v manuáli nie je. Zo škály sa berú kroky, ktoré prechádzajú
limitmi: susedné páry CVD ΔE ≥ 8 pod protanopiou a deuteranopiou, normálne videnie
ΔE ≥ 15, kontrast ≥ 3:1 proti vlastnému podkladu režimu. Preto má svetlý režim
tmavšie kroky (korporátna modrá `#13B5EA` má na bielej kontrast 2,4 : 1) a tmavý
režim základné a svetlejšie. Pásmo svetlosti a minimálna sýtosť sú pri odtieňoch
z manuálu len upozornenie (zlatá je menej sýta, než by limit chcel); kontrast a
rozlíšiteľnosť ostávajú tvrdé. Zmerané hodnoty sú v hlavičke `lib/theme.js`.

Ďalej: každá hodnota je dostupná aj bez farby (tabuľka pod grafom), legenda je pri
dvoch a viac sériách vždy prítomná, hit targety majú ≥ 24 px, grafy sa dajú
ovládať klávesnicou a tmavý režim má vlastné odtiene, nie invertované svetlé.

## Nasadenie

Push do `main` → GitHub Actions overí manifest aj paletu a nasadí koreň repozitára
na GitHub Pages. Žiadny build.

## Dokumentácia

- **[docs/AKO_PRIDAT_DATA.md](docs/AKO_PRIDAT_DATA.md)** — pridanie dát a grafu,
  typy grafov, transformácie, riešenie problémov
- **[docs/DATOVA_ARCHITEKTURA.md](docs/DATOVA_ARCHITEKTURA.md)** — prečo sú dáta
  rozdelené tak, ako sú: granularita, kódovníky, kontrolné súčty, a prepočet
  „jedna veľká kocka verzus tabuľka na každý jav" na skutočných dátach
- **[docs/POZADOVANE_UKAZOVATELE.md](docs/POZADOVANE_UKAZOVATELE.md)** — čo má web
  zobrazovať, čo je hotové, čo čaká na dáta a v akom tvare ich dodať
- **[docs/STATA_EXPORT_PRE_WEB.md](docs/STATA_EXPORT_PRE_WEB.md)** — zadanie pre
  Stata do-file (aj na vloženie do AI): ktoré agregáty z mikrodát nahradia všetky
  syntetické a odhadnuté dáta a ktoré hárky reportu sa nesmú zmeniť
- **[docs/STATA_EXPORT_DOPLNOK.md](docs/STATA_EXPORT_DOPLNOK.md)** — doplnkový export
  (zadaný 12/2026, nedodaný): mesačná úspora za II. pilier, úmrtnostné tabuľky
  poberateľov podľa ODP a výšky dôchodku, percentily po rokoch veku, odchod do
  dôchodku voči dôchodkovému veku, vek pri ovdovení
- **[docs/ZDROJOVE_DATA.md](docs/ZDROJOVE_DATA.md)** — história: verejné zošity SP,
  na ktorých web stál do decembra 2026, a pasce v nich (dnes sa nepoužívajú)
- **[docs/ZHODNOTENIE_PRISTUPU.md](docs/ZHODNOTENIE_PRISTUPU.md)** — zhodnotenie
  prístupu z DYNAMIC_PYRAMID_WEB: čo som prevzal, čo nie a prečo

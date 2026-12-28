# CLAUDE.md

Statický web s dynamickými grafmi a tabuľkami k slovenskému dôchodkovému (PAYGO)
systému. **Koreň repozitára JE web** — žiadny build step, žiadny bundler.
Nasadzuje sa cez GitHub Pages priamo z vetvy.

## Prvé, čo treba vedieť

**Graf sa nepridáva kódom.** Pridá sa CSV do `data/` a jeden blok do
`data/manifest.json`. Manifest je kontrakt: deklaruje `datasets`, `pages`,
`views` a `dimensions`. Keď niečo treba zobraziť inak, skoro vždy je odpoveď
v manifeste, nie v JS. Nové typy grafov sú výnimka, nie pravidlo.

Postup a všetky typy grafov: **`docs/AKO_PRIDAT_DATA.md`**.
Prečo sú dáta rozdelené tak, ako sú: **`docs/DATOVA_ARCHITEKTURA.md`**.

## Príkazy

```bash
npm run serve         # http://localhost:8080
npm run validate      # manifest + vstupné súbory + paleta + odtlačky  ← pred každým commitom
npm run stamp         # po zmene app.js, lib/*.js alebo style.css: odtlačky v index.html
npm run shots         # vykreslí 19 stránok × 5 prostredí (SK svetlý/tmavý/mobil, EN, EN mobil)
npm run shots -- --check   # to isté bez ukladania PNG (beží aj v CI)

npm run data:rrz      # výťahy reportu a exportu RRZ -> data/rrz_*.csv, par_*.csv
npm run data:rrz:detail -- <report.xlsx>   # vývoj podľa druhu -> data/zdroj/RRZ_detail_druhy.xlsx
npm run vstup         # kontrolné súčty a kontrakt súborov v data/vstup/ (II. pilier z ADSS)
python3 tools/extract_rrz_web.py <export.xlsx>   # export Staty (hárky Web_*) -> data/zdroj/RRZ_web_agregaty.xlsx
```

`npm run validate` a `npm run shots --check` musia prejsť. CI ich beží tiež a
navyše overuje, že `data/*.csv` sa dá znova vyrobiť zo zošitov **byte na byte**.

## Tri miesta, kde žijú dáta — nemiešať

| | vzniká | ručná úprava |
|---|---|---|
| `data/*.csv` | import z výťahov v `data/zdroj/` | **nie** — import ich prepíše a CI to zachytí |
| `data/vstup/*.csv` | ručne (prepis prehľadov ADSS pre II. pilier) | **áno**, presne na to sú |
| `data/zdroj/*.xlsx` | výťahy z reportu a exportu RRZ | len novým výťahom |

**Len vlastné dáta.** Web stojí výhradne na dátach Sociálnej poisťovne v spracovaní
Kancelárie RRZ (report + export zo Staty, január 2024 – september 2026). Verejné
zošity SP, Eurostat ani syntetické rady sa nepoužívajú (zmazané 12/2026) a roky
pred 2024 sa neukazujú — okrem roku priznania dnešných poberateľov a histórie
parametrov z hárku `parametre`. **Jediná výnimka:** počet klientov a majetok
II. piliera (v dátach RRZ nie sú — report sleduje poberateľov, nie sporiteľov) sú
ručne prepísané z prehľadov ADSS do `data/vstup/pilier2_*.csv`; zdroj pod kartou
je ADSS (`data/vstup/README.md`), poznámka ho neopakuje.

## Pravidlá, ktoré sa nedajú uhádnuť z kódu

- **Jeden súbor na jednu granularitu.** Rovnaký kľúč riadku = ďalší stĺpec, nie
  ďalší súbor. (Jedna veľká kocka bola prepočítaná a zamietnutá — viď
  `docs/DATOVA_ARCHITEKTURA.md`.)
- **Nikdy dve osi y.** Dve veličiny inej mierky = dva grafy.
- **Farba drží entitu, nie poradie.** Farebné sloty sa prideľujú v pevnom
  poradí: najviac 3 pri bodových a bublinových grafoch, 6 pri susediacich
  (stohované, zoskupené). Siedma séria sa skladá do „Ostatné", nefarbí sa.
  `npm run validate` to meria, nehádaj. Entity, ktoré musia mať rovnakú farbu
  v každom grafe, sú v manifeste `colors` — starobný dôchodok (vo všetkých
  definíciách) je modrý, muži tmavomodrí, ženy červené. Druhy dôchodku majú farbu
  rodiny: predčasný červený, invalidné zelené, vdovský, vdovecký a sirotský tmavomodré,
  13. dôchodok fialový, štátne dávky sivé (`other`).
- **Mriežka má 12 stĺpcov** a každý riadok stránky musí dať presne 12
  (`span` pri view). Validácia to odmietne.
- **Vodorovné stĺpce (`bar`) sú len jednosériové alebo stohované**; viac sérií
  vedľa seba vie len zvislý `bar-grouped` — a ten potrebuje krátke popisy osi
  (roky, kódy), inak sa zlejú.
- **Každá karta má tabuľkový dvojník a CSV export**; identita série nikdy nie je
  len farba.
- **Provenancia nie je nepovinná.** Dataset má `source` a `vintage`, alebo
  `illustrative: true` s odznakom. Validácia bez toho neprejde.
- **Tmavý režim je vybraný, nie prevrátený** — vlastné kroky palety.
- **Farby sú len z korporátneho manuálu RRZ** (tabuľka `MANUAL` v `lib/theme.js`,
  osem rodín × 7 krokov). Svetlý režim používa tmavšie kroky, lebo základná modrá
  nemá na bielej kontrast 3 : 1. Farbu mimo manuálu `npm run validate` odmietne;
  pri zmene treba upraviť aj tokeny `--series-*` v `style.css`.

## Pasce, ktoré už raz stáli čas

- Report uložený Statou bez otvorenia v Exceli nesie v hárkoch `cheatsheet-*` **staré
  výsledky vzorcov** (12/2026: dĺžka poberania). `extract_rrz_sheets.py` berie priame
  odkazy (`=Harok!K2`) zo zdrojovej bunky a vypíše rozdiel; zložené vzorce prepočítať
  nevie — keď napíše POZOR, report treba otvoriť v Exceli, uložiť a výťah spustiť znova.
- Stĺpec s rokom musí mať `"type": "year"`. Ako string z neho bude ordinálna os
  s 55 značkami cez seba a Plot nakreslí do grafu ⚠.
- Výška karty je `size` (`s`/`m`/`l`/`xl`/`xxl`). Polomer bubliny je `radius`.
  Zámena zabila graf už dvakrát.
- Dlaždica (`tiles`) berie **posledný riadok** po filtri. Keď filter nechá viac
  riadkov, treba `"agg": "sum"`, inak ukáže posledný a tvári sa normálne.
- Karta na stránke s filtrom nesmie mať **pevný filter na ten istý stĺpec**
  (`"rok": 2024` pod filtrom Rok): pri inom roku ostane prázdna a dlaždica so
  `sum` ukáže nulu. Validácia to odmieta.
- Tabuľka berie názov stĺpca z `label` pri stĺpci datasetu; `labels` vo view to
  prebíja.
- Prúdový diagram má `minWidth` — pod ňou sa plocha posúva nabok vo vlastnom
  ráme, stránka sa neposúva.
- Po zmene kódu (`app.js`, `lib/*.js`, `style.css`) treba `npm run stamp`, inak
  `validate` neprejde. Bez odtlačkov v index.html prehliadač po nasadení až
  10 minút kreslil nový manifest starým kódom — nové voľby ticho ignoroval.
- Pri písaní podnadpisu grafu si **pozri vykreslený graf**. Dve tvrdenia už
  opisovali opak toho, čo krivka robí.
- Číslo v podnadpise, ktoré sa dá spočítať z dát, patrí do **šablóny**
  (`{kluc}` v `subtitle` + `values` vo view, `lib/template.js`), nie do textu —
  inak po ďalšom reporte tvrdí staré číslo. Validácia vyhodnotí každú šablónu
  v SK aj EN. Slovné tvrdenia („takmer štvrtina") šablóna nevie, tie treba
  prečítať ručne. Postup: `docs/AKO_PRIDAT_DATA.md`, časť 3.
- Nová karta, nová hodnota kategórie v dátach alebo zmenený text = aj
  **anglický preklad** v `data/manifest.en.json` (rovnaké kľúče ako manifest,
  slovníky `values` a `units`). Validácia hlási chýbajúci preklad, kolíziu
  slovníka s menom stĺpca aj dve hodnoty s rovnakým prekladom; `shots` hlási
  slovenský znak v anglickej stránke. Postup: `docs/AKO_PRIDAT_DATA.md`, časť 12.

## Jazyk a tón

Web aj dokumentácia sú **po slovensky**, vrátane komentárov v novšom kóde.
Web má aj **anglickú verziu** (prepínač EN/SK v hlavičke, `?lang=en`): štruktúra
je len v slovenskom manifeste, `data/manifest.en.json` nesie texty a slovníky,
texty rozhrania sú v `lib/i18n.js`. Zdroj pod kartou po anglicky: „Social
Insurance Agency; processed by the Office of the Council for Budget Responsibility“.
Podnadpis karty hovorí, čo v dátach vidno, nie čo graf zobrazuje. Čísla sa
formátujú slovensky (desatinná čiarka, medzera v tisícoch; v EN po anglicky) — to robí
`lib/format.js` podľa `unit` v manifeste, neformátuj ručne.

## Čo v repozitári nie je

- `node_modules/` (Playwright je len pre `npm run shots`, inštaluje sa podľa
  potreby; v CI aj v sandboxe môže byť predinštalovaný globálne)
- `screenshots/` — generovaný artefakt
- plný manažérsky report RRZ. V `data/zdroj/` sú dva výťahy: hárky `statistiky`
  a `parametre` (`npm run data:rrz:extract -- <report.xlsx>`) a vývoj podľa druhu
  dôchodku z hárkov `Popisne_statistiky`, `Poc_davok_podla_druhu_doch_mes`,
  `Mesacne_naklady_podla_druhu` (osem položiek nákladov a súčet) a
  `Priemerne_dochodky_mesacne` (priemer šiestich druhov za všetkých poberateľov)
  (`npm run data:rrz:detail -- <report.xlsx>`, len počet, priemer, medián a
  smerodajná odchýlka v troch definíciách a šesť druhov, za mužov a ženy len počet a
  priemer v reálnom vymedzení, plus skupiny mimo reálneho vymedzenia —
  krátení, s výsluhovým a s cudzinovým dôchodkom) spolu s rozkladom zmeny nákladov na starobné
  dôchodky, hárkami o pracujúcich dôchodcoch (`Prac_*`, bez vekovej skupiny
  55 – 59), mediánmi decilov (len kontrola) a hárkami
  `New_*` s prílevom do každého druhu podľa pôvodu (len kontrola prechodov;
  v `New_INVnad70` nesie čísla stĺpec „x", nadpis stĺpca C je chybný), dĺžkou
  poberania odchádzajúcich, ODP starobných, krátením za II. pilier podľa roku priznania a
  priemerným príjmom podľa veku (priemery
  len z vekov, rokov či skupín s ≥ 10 osobami). Zvyšné
  hárky — aj boxploty zo Staty, ktoré sú v reporte len ako obrázky — sa zámerne
  nezverejňujú.
- **Výťahy nesú len to, čo web číta** (upratané 12/2026). Z hárkov `statistiky` a
  `parametre` sa zverejnia len bunky, ktoré prečíta `import_rrz.statistiky_parametre()`
  (výťah ju spustí nad hárkami, ktoré si zapisujú čítané bunky) — nová funkcia, ktorá
  číta tieto hárky, patrí **do nej**, inak po výťahu nájde prázdne bunky. Vo
  `Web_percentily` ide do výťahu 11 percentilov (p05, p15, …, p95 a p25, p75) a vekové
  skupiny len ako počty troch definícií SD. Čo treba dodávať: **`docs/DODAVKA_DAT.md`**.
- Export Staty pre web (`03_Export_Web.do`, zadanie `docs/STATA_EXPORT_PRE_WEB.md`) je
  v `data/zdroj/RRZ_web_agregaty.xlsx`: percentily, pásma po 50 €, vek k stavu a
  odchody, ODP novopriznaných, novopriznaní v reálnom vymedzení a presné prechody osôb
  medzi druhmi (`Web_prechody`, `Web_prechodni`, zadanie `docs/STATA_EXPORT_PRECHODY.md`)
  — z nich je prúdový diagram *Kto sa kam presunul*; jednotka sú osoby, nie dávky.
  Report aj export sú k **septembru 2026**; import pri zhodnom mesiaci kontroluje, že sa zhodujú.
  Doplnkový export (`docs/STATA_EXPORT_DOPLNOK.md`) prišiel 12/2026 čiastočne a v tvare
  autorky: výťah ho cez `DODANE` prevedie na `Web_uspora_pilier2_mesacne`,
  `Web_dozitie_decil`, `Web_prezitie_decil`, `Web_riziko_decil` (riziko len pri ≥ 10
  odchodoch na decil), `Web_doba_odp(_matica)` a `Web_box_vek` (percentily po rokoch veku pre všetkých deväť
  hodnôt filtra na stránke Rozptyl; vymedzenie ako vo `Web_percentily`, kód celkového príjmu
  `celkovy_bez_vc`, stĺpec `vymedzenie`). Hárok podľa zadania má prednosť.
- **Celkový dôchodkový príjem** (`celkovy`) je od 12/2026 všade — `Web_percentily`,
  `Web_pasma50`, `Web_box_vek` aj report (`Data_decilove_rozdelenie`,
  `Poc_SD_doch_prijem_nad_1000`) — súčet dávok poberateľa SD **bez poberateľov
  s výsluhovým a cudzinovým dôchodkom**; krátení ostávajú (krátenie je už v súčte). Import
  porovná decily reportu s percentilmi exportu (≤ 1 €) aj počty boxplotov s `Web_percentily`;
  keď sa vymedzenia rozídu, skončí s chybou.
- Úspora za II. pilier za neúplný rok = úspora I. – m × pomer celoročnej úspory
  predošlého roka k jej časti I. – m. Pomer import počíta z hárku
  `Web_uspora_pilier2_mesacne` zvlášť pre SD a PSD (2026: 1,378 a 1,28; súčet mesiacov
  musí sedieť na ročnú úsporu reportu); `KRATENIE_FAKTOR_CELY_ROK` (1,377) je len záloha,
  keď hárok chýba.
- Decily pracovného príjmu sú **P1 – P10**, decily dôchodku **D1 – D10** (premenúva
  import v `pracujuci()`); v šablónach a filtroch nad `decil_prace` treba písať P.
- Report od 11/2026 má hárky `cheatsheet-statistiky` a `cheatsheet-parametre`;
  `extract_rrz_sheets.py` ich prijme pod oboma názvami. Obdobia posledného roka
  (prechody, rozklad, odchody) sa odvodzujú z dát, nie sú zapísané natvrdo — ale
  podnadpisy s konkrétnymi číslami a kontroly v manifeste treba po novom reporte
  prepočítať (`npm run validate` ukáže, ktoré).
- Zdroj pod kartou je jednotný: „Sociálna poisťovňa; spracovanie: Kancelária Rady
  pre rozpočtovú zodpovednosť“ — bez názvov súborov a hárkov (želanie autorky).
  Karty II. piliera s klientmi a majetkom majú „Asociácia dôchodkových správcovských
  spoločností (ADSS); spracovanie: …“.
- **POMB sa nezobrazuje** (zmazané 12/2026): priemerný POMB podľa roku priznania
  v stave poberateľov skresľuje prežívanie (survivorship bias) — staré ročníky
  tvoria len tí, čo dosiaľ žijú. Hárky ostávajú vo výťahu, import ich nečíta.
- Percentá priemernej mzdy sa počítajú vo **variante** karty (`variants`, `pre`
  s `derive` nad stĺpcom `mzda_eur`), nie v CSV; prepínač pre celú stránku je
  `page.variant`. Postup: `docs/AKO_PRIDAT_DATA.md`, časť 3.
- Poznámka pri view (`note`) je zoznam viet. Reťazec rozsypaný na písmená
  (`list("…")` v pomocnom skripte) natiahol kartu na 5 000 px — validácia ho odmietne.

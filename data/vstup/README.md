# data/vstup — sem sa dopĺňajú dáta

Toto je jediné miesto, kde sa čísla dopĺňajú **ručne**. Ostatné CSV v `data/`
vznikajú skriptom zo zošitov v `data/zdroj/` a editovať sa nemajú — najbližší
import ich prepíše.

Každý súbor tu **už dáta má**. Sú syntetické: z modelu kalibrovaného na
zverejnené čísla, nie meranie. Na weboch má každá karta nad takým súborom
výstražný odznak „Syntetické dáta" a v zdroji vypísané kotvy, na ktorých model
stojí. Dôvod, prečo nie sú karty prázdne: prázdna karta sa nedá posúdiť. Pri
grafe s číslami je hneď vidieť, či je zvolený tvar grafu ten správny, či os
niečo neodreže a či sa dá z toho niečo prečítať.

## Ako doplniť reálne dáta

```bash
npm run vstup            # vypíše, čo ktorý súbor obsahuje a čo v ňom treba
```

1. **Prepíš hodnoty** v príslušnom `data/vstup/*.csv`. Hlavička sa nemení —
   presne tie stĺpce, v tom poradí, s tými istými hodnotami v rozmeroch
   (`Muži`/`Ženy`, názvy kategórií). Riadkov môže byť koľkokoľvek.
2. **V `data/manifest.json`** v príslušnom datasete:
   - zmaž `"illustrative": true`, `"badge"` a `"badgeNote"`,
   - do `"source"` napíš, odkiaľ čísla sú, do `"vintage"` za aké obdobie.
3. `npm run vstup` — overí hlavičku, typy, prázdne hodnoty, duplicitné kľúče a
   diery v radoch rokov či vekov.
4. `npm run validate && npm run shots` — a pozri sa na obrázky.

Krok 2 nie je kozmetika. Kým je `illustrative` nastavené, `npm run vstup:gen`
smie súbor prepísať modelom. Keď ho zmažeš, generátor sa toho súboru už
nedotkne — dáta sú odvtedy tvoje.

Prázdnu hlavičku na začiatok vypíše `node tools/check-vstup.mjs --sablona <dataset>`.

## Čo je v ktorom súbore

| súbor | dataset | riadok = | stránka |
|---|---|---|---|
| `pilier2.csv` | `pilier2` | mesiac | II. pilier |
| `prezitie_kohort.csv` | `prezitie_kohort` | generácia × vek | Demografia |
| `boxplot_vek_odhad.csv` | `boxplot_vek_odhad` | rok × dôchodok × veková skupina (p05 … p95) | Rozptyl dôchodkov (všetko okrem celkového príjmu) |
| `kumulativ_odhad.csv` | `kumulativ_odhad` | rok × dôchodok × krivka × suma | Rozdelenie dôchodkov (všetko okrem celkového príjmu a SD všetci/reálny) |
| `decily_odhad.csv` | `decily_odhad` | rok × dôchodok × decil (medián) | Rozdelenie dôchodkov (všetko okrem celkového príjmu a SD všetci/reálny) |
| `rozdelenie_pasma_odhad.csv` | `rozdelenie_pasma_odhad` | rok × dôchodok × pásmo 50 € | Rozdelenie dôchodkov — hora (všetko okrem celkového príjmu a SD všetci/reálny) |
| `rozklad_naklady_sd_odhad.csv` | `rozklad_naklady_sd_odhad` | rok × faktor × obdobie príspevku | Výdavky (porovnania 2021 → 2022 až 2023 → 2024) |
| `pomb_boxplot.csv` | `pomb_boxplot` | rok stavu × rok priznania × miera (p05 … p95) | Mzdové body (POMB) — **nie syntetické**: odčítané z obrázkov reportu |

`pomb_boxplot.csv` nevyrába generátor. Percentily POMB pred a po solidarizácii sú
v reporte RRZ len ako obrázky zo Staty (hárok `boxploty`) a odčíta ich
`python3 tools/odcitaj_boxploty_pomb.py <report.xlsx>` s presnosťou asi ±0,01 POMB.
Keď report začne percentily zapisovať do hárku, súbor sa nahradí importom do `data/`.

Rozdelenia ostatných druhov (`boxplot_vek_odhad`, `decily_odhad`, `kumulativ_odhad`,
`rozdelenie_pasma_odhad`) sú v reálnom vymedzení ako zvyšok webu. Medián, priemer
a smerodajná odchýlka druhu sú z reportu (`data/rrz_davky_druh_vyvoj.csv`), tvar je
posunuté lognormálne rozdelenie s presne týmito tromi momentmi (`tools/rozdelenie.py`).
Pri reálnom starobnom dôchodku sa takýto odhad od skutočných percentilov líši
najviac o 18 €; pri druhoch s druhým vrcholom (pomerné dávky) bude chyba väčšia.

Rozklad zmeny nákladov na starobné dôchodky sa importuje z reportu RRZ
(`data/rrz_rozklad_naklady_sd.csv`, výťah `npm run data:rrz:detail`) za roky, ktoré
report počíta — od 2024 → 2025. Skoršie porovnania sú v `rozklad_naklady_sd_odhad.csv`
z modelu (`gen_rozklad_naklady_sd_odhad` v `tools/gen_vstup.py`) a vodopád ich k
reálnym pridáva cez `append`. Keď RRZ dodá skoršie roky, patria do reportu a
importu, nie sem: tento súbor sa potom zmaže spolu s jeho datasetom a `append`.

Presné stĺpce, typy a významy sú v manifeste (`data/manifest.json`, kľúč
`columns`) a vypíše ich `npm run vstup`. Tu sú len tie veci, ktoré sa z hlavičky
nevyčítajú:

**`pilier2.csv`** — aktíva a sporitelia zostávajú v dvoch stĺpcoch a v dvoch
grafoch. Nikdy nie dve osi jedného grafu: eurá a osoby sa porovnávať nedajú.

**`prezitie_kohort.csv`** — `prezitie_pct` je podiel *pôvodnej* generácie, ktorý
sa dožil daného veku (kohortná, nie periódová tabuľka). Vo veku 0 je vždy 100.

## Odkiaľ vzali čísla svoje rády

Kotvy sú vypísané v `tools/gen_vstup.py` v sekcii 1, každá s prameňom. Zhrnutie:

- stredná dĺžka života v SR: 1970 = 69,7 · 2019 = 77,8 · 2021 = 74,6 (pandémia)
  · 2022 = 77,0 · 2023 = 78,2 (Eurostat/ŠÚ SR); nádej dožitia vo veku 65 v roku
  2023 = 18,4 roka
- kojenecká úmrtnosť: 1960 = 31 ‰ · 1990 = 14,7 ‰ · 2012–2023 = 5 ‰
- roky 2015–2023 nie sú odhad: počet dôchodkov a priemer za každý december
  generátor **prečíta z reálnych radov** v `data/` (`sp_pocty_mesacne.csv`,
  `sp_priemer_mesacne.csv`), takže úroveň každého roku je číslo SP a model dopĺňa
  len tvar rozdelenia. Preto má animácia cez desať rokov čo ukázať.
- II. pilier: 14,1 mld. € a 1 838 665 sporiteľov ku koncu 2023, 1 949 000
  sporiteľov ku koncu 2024, 19,1 mld. € ku koncu 2025, 21,57 mld. € v 06/2026

Model dopočítava len to, čo medzi kotvami chýba, a pri každom datasete si
kontroluje, že kotvy naozaj drží — inak generátor skončí chybou.

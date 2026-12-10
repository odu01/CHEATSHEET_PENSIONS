# Zadanie pre AI: export dát pre web z do-filu manažérskeho reportu RRZ

> **Stav (12/2026):** export dodaný (`03_Export_Web.do`, stav 2026 = september) a
> zapojený — výťah `data/zdroj/RRZ_web_agregaty.xlsx`, `tools/extract_rrz_web.py`.
> Doplnok — presné prechody medzi druhmi (hárky `Web_prechody`, `Web_prechodni`) — je
> samostatné zadanie v `docs/STATA_EXPORT_PRECHODY.md`; dodané a zapojené 12/2026.

> **Ako použiť.** Celý tento súbor vlož do AI spolu so svojím do-filom, ktorý
> vyrába manažérsky report (Excel). Zadanie pre AI je v časti *Úloha* a všetko
> pod ňou je špecifikácia. Ak do-file nemáš po ruke, AI napíše samostatný blok
> kódu. Vtedy jej ešte povedz názvy svojich premenných (výška dávky, druh
> dôchodku, pohlavie, vek, rok priznania, POMB a príznaky krátenia, súbehu,
> výsluhového a cudzinového dôchodku).

---

## Úloha

Doplň môj Stata do-file tak, aby do toho istého Excelu, do ktorého zapisuje
manažérsky report, zapísal aj **tri nové hárky** `Web_percentily`, `Web_pasma50`
a `Web_POMB_percentily`. Ak to pôjde, pridaj aj dva voliteľné hárky
`Web_ODP_novopriznani_rok` a `Web_novopriznani_mesacne`.

Pravidlá:

1. **Existujúce hárky nemeň.** Ich názvy, hlavičky ani rozloženie stĺpcov
   nemeň. Web ich číta a kontroluje hlavičky (zoznam je v časti *Hárky, ktoré
   sa nesmú zmeniť*).
2. **Rovnaké definície ako report.** Populácie a premenné preber z miest
   do-filu, ktoré dnes vyrábajú hárky `Popisne_statistiky`,
   `Statistiky_doch_podla_pohlavia`, `Data_decilove_rozdelenie`,
   `Pocet_pober_podla_veku_druhu` a `Priem_POMB_R*`. Nevymýšľaj nové filtre.
   Čísla v nových hárkoch sa musia zhodovať s existujúcimi (časť *Kontroly*).
3. **Stav** je posledný mesiac každého roka: 12/2024, 12/2025 a pre rok 2026
   posledný mesiac v dátach. Rok a mesiac ber z tých istých lokálov, ktoré do-file
   zapisuje do hárku `stata_udaje` („Posledný rok dát“, „Posledný mesiac dát“).
4. **Dôvernosť.** Repozitár webu je verejný.
   - Priemer zverejni len pri skupine s aspoň 10 osobami.
   - Percentily zverejni len pri skupine s aspoň 50 osobami.
   - Inak nechaj bunku prázdnu, teda Stata missing. Riadok s počtom však ostáva.
   - Počty v pásmach (`Web_pasma50`) sa neskrývajú.
5. **Požiadavky na kód.**
   - Každý nový `program` aj každá ucelená sekcia má hlavičku z `*` komentárov:
     opis, vstupy (premenné, typ, rozmer), výstupy a príklad.
   - Názvy premenných musia byť opisné (`vyska_davky`, nie `x1`), bez diakritiky.
   - Na koniec každej sekcie daj kontrolné `assert` z časti *Kontroly*.
   - V komentári uveď obmedzenia metódy, napríklad definíciu percentilu.
6. **Formát.** Prvý riadok hárku je hlavička s presnými názvami stĺpcov uvedenými
   nižšie, bez nadpisu nad ňou a bez zlúčených buniek. Hárok má dlhý formát a
   riadky sú zoradené podľa poradia stĺpcov. Eurá zaokrúhli na 2 desatinné
   miesta, POMB na 3.

   ```stata
   export excel using "`report'", sheet("Web_percentily", replace) firstrow(variables)
   ```

---

## Číselníky (spoločné pre nové hárky)

### `dochodok` — ktorá suma sa meria

| kód | čo to je | populácia |
|---|---|---|
| `celkovy` | celkový dôchodkový príjem: súčet všetkých dávok SP poberateľa SD | tá istá populácia a premenná ako `med_celkovy` v hárku `Data_decilove_rozdelenie` (poberatelia SD bez cudzinového a výsluhového dôchodku) |
| `sd_vsetci` | starobný dôchodok | blok „vsetci poberatelia“ v `Popisne_statistiky`, riadok Starobný dôchodok |
| `sd_realny` | starobný dôchodok | blok „poberatelia nekratenych dochodkov bez INYCH dochodkov“, riadok Starobný dôchodok |
| `sd_solo` | starobný dôchodok | blok „solo poberatelia“, riadok Starobný dôchodok |
| `psd` | predčasný starobný dôchodok | blok „nekratenych … bez INYCH“, riadok Predčasný dôchodok |
| `inv_do70` | invalidný dôchodok do 70 % | blok „nekratenych … bez INYCH“, riadok Invalidný dôchodok do 70 |
| `inv_nad70` | invalidný dôchodok nad 70 % | blok „nekratenych … bez INYCH“, riadok Invalidný dôchodok nad 70 |
| `vd` | vdovský/vdovecký dôchodok | blok „nekratenych … bez INYCH“, riadok Vdovský/Vdovecký dôchodok |
| `sir` | sirotský dôchodok | blok „nekratenych … bez INYCH“, riadok Sirotský dôchodok |

Ostatné druhy sú teda v **reálnom vymedzení**: dávka je nekrátená a poberateľ
nemá iný dôchodok, ani výsluhový, ani z cudziny. Meria sa výška dávky daného druhu.

### `pohlavie`

`spolu`, `muzi`, `zeny`

### `vek_skupina` — vek v celých rokoch k stavu

Vek sa ráta rovnako ako v hárku `Pocet_pober_podla_veku_druhu`. Hodnota `spolu`
znamená všetky veky. Skupiny pre jednotlivé dôchodky (pomlčka je obyčajný
spojovník `-`):

| `dochodok` | skupiny |
|---|---|
| `celkovy`, `sd_vsetci`, `sd_realny`, `sd_solo` | `60-62`, `63-64`, `65-69`, `70-74`, `75-79`, `80+` |
| `psd` | `do 60`, `60-62`, `63-64` |
| `inv_do70`, `inv_nad70` | `do 40`, `40-49`, `50-59`, `60-64` |
| `vd` | `do 60`, `60-69`, `70-79`, `80+` |
| `sir` | `do 15`, `15-26` |

Poberatelia mimo uvedených skupín (napríklad starobní pod 60 rokov) sa do riadku
`spolu` započítajú, vlastný riadok nemajú.

---

## Nový hárok 1: `Web_percentily`

**Riadok** = rok × dôchodok × pohlavie × veková skupina.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | 2024, 2025, 2026 |
| `stav` | int | RRRRMM stavu, napr. 202412, 202512, 202606 |
| `dochodok` | str | kód z číselníka |
| `pohlavie` | str | `spolu` / `muzi` / `zeny` |
| `vek_skupina` | str | `spolu` alebo skupina z číselníka |
| `pocet` | int | počet poberateľov v skupine |
| `priemer` | float | priemerná suma, € (prázdne pri `pocet` < 10) |
| `p05`, `p10`, `p15`, … , `p95` | float | 19 percentilov po 5, € (prázdne pri `pocet` < 50) |

**Ktoré kombinácie:**

- a) `pohlavie = spolu`, `vek_skupina = spolu` pre všetkých 9 dôchodkov,
- b) `pohlavie = muzi` a `zeny`, `vek_skupina = spolu` pre všetkých 9 dôchodkov,
- c) `pohlavie = spolu` a každá veková skupina pre daný dôchodok podľa číselníka.

Spolu je to 3 roky × (9 + 18 + 41) = 204 riadkov. Muži a ženy podľa veku netreba.

**Na čo web potrebuje tento hárok:**
- mediány decilov (p05, p15, …, p95),
- boxploty podľa veku a podľa pohlavia (p05, p25, p50, p75, p95),
- hranice decilov (p10, p20, …).

Nahradí syntetické rozdelenia ostatných druhov a sólo, odhad rozpätia mužov a
žien z priemeru, mediánu a smerodajnej odchýlky a percentily celkového príjmu
podľa veku, ktoré sú dnes poskladané z decilov.

**Nápoveda pre Statu.** Postav dlhý súbor: jeden riadok na osobu × dôchodok,
v ktorom osoba je, s premennými `rok stav dochodok pohlavie vek_skupina vyska`.
Potom pre každú kombináciu a – c spusti `preserve` → `collapse` → uloženie do
`tempfile` → `restore` a výsledky spoj cez `append`:

```stata
collapse (count) pocet=vyska (mean) priemer=vyska ///
         (p5) p05=vyska (p10) p10=vyska (p15) p15=vyska ... (p95) p95=vyska, ///
         by(rok stav dochodok pohlavie vek_skupina)
replace priemer = . if pocet < 10
foreach v of varlist p05-p95 {
    replace `v' = . if pocet < 50
}
```

Obmedzenie: `collapse (pXX)` používa predvolenú definíciu percentilu Staty, tú
istú ako `summarize, detail`. Pri riadkoch typu a) sa preto `p50` musí presne
zhodovať s mediánom v `Popisne_statistiky`.

**Príklad riadkov:**

```
rok,stav,dochodok,pohlavie,vek_skupina,pocet,priemer,p05,p10,...,p95
2026,202606,sd_realny,spolu,spolu,1015460,721.50,407.10,...,1248.20
2026,202606,sd_realny,zeny,spolu,601381,645.13,...
2026,202606,psd,spolu,do 60,…,…,…
```

---

## Nový hárok 2: `Web_pasma50`

**Riadok** = rok × dôchodok × pásmo po 50 €.

| stĺpec | typ | význam |
|---|---|---|
| `rok`, `stav`, `dochodok` | | ako v hárku 1, len pohlavie a vek spolu |
| `pasmo_od` | int | dolná hranica pásma: 0, 50, 100, …, 1950, 2000 (2000 = „2 000 € a viac“) |
| `pocet` | int | počet poberateľov, ktorých suma spadá do pásma |

Pásmo sa vypočíta takto: `pasmo_od = min(floor(vyska/50)*50, 2000)`. Každý dôchodok
a rok má všetkých 41 pásiem, aj nulové; doplní ich `fillin` a `replace pocet = 0
if _fillin`. Malé počty sa tu neskrývajú. Spolu je to 3 × 9 × 41 = 1 107 riadkov.

**Na čo web potrebuje tento hárok:** horu „ako sa rozdelenie posúvalo doprava“ a
kumulatívnu distribúciu priamo z počtov. Nahradí syntetické krivky ostatných
druhov a sólo a spresní aj reálne krivky. Tie sú dnes z mediánov decilov
s predpokladom rovnomerného rozdelenia, preto majú schody a plochý chvost od nuly.

---

## Nový hárok 3: `Web_POMB_percentily`

**Riadok** = rok × druh × rok priznania × miera.

| stĺpec | typ | význam |
|---|---|---|
| `rok`, `stav` | int | ako vyššie |
| `druh` | str | `sd`, `inv_do70`, `inv_nad70` |
| `rok_priznania` | int | rok priznania dôchodku, 2004 až rok stavu |
| `miera` | str | `po` = POMB po solidarizácii (ako `Priem_POMB_R*`), `pred` = pred solidarizáciou (ako `Priem_POMB_odsolidariz_R*`; len pri `sd`) |
| `pocet` | int | počet súčasných poberateľov |
| `priemer` | float | priemerný POMB, 3 desatinné miesta (prázdne pri `pocet` < 10) |
| `p05`, `p25`, `p50`, `p75`, `p95` | float | percentily POMB (prázdne pri `pocet` < 50) |

**Na čo web potrebuje tento hárok:** boxploty POMB pred a po solidarizácii.
Dnes sú odčítané z obrázkov hárku `boxploty` s presnosťou ±0,01. Samostatný
obrázok „po solidarizácii“ navyše nesedí na tabuľky reportu: jeho čiara priemeru
je na 0,92, tabuľky dávajú 0,97. Pri písaní exportu preto skontroluj, z akej
premennej ten obrázok vzniká.

---

## Voliteľné hárky

### `Web_ODP_novopriznani_rok`

Rozdelenie novopriznaných starobných dôchodcov podľa ODP za **celý rok**. Dnes je
to len posledný mesiac (1 500 – 2 700 osôb), preto je krivka zubatá.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | rok priznania (2026: január – posledný mesiac) |
| `pohlavie` | str | `muzi` / `zeny` |
| `odp_rokov` | int | roky ODP, rovnako ako v `Pocet_poberatelov_SD_podla_ODP` |
| `pocet` | int | počet |

Populácia sú rovnakí novopriznaní ako v pravom bloku `Pocet_poberatelov_SD_podla_ODP`,
teda noví poberatelia „z neaktivity“ bez prechodov z predčasného a invalidného
dôchodku. Rozdiel je len v tom, že sa sčítajú všetky mesiace roka.

### `Web_novopriznani_mesacne`

Priemer novopriznaných dávok v reálnom vymedzení. Graf „novopriznaný verzus
vyplácaný“ je dnes z údajov SP za všetkých poberateľov.

| stĺpec | typ | význam |
|---|---|---|
| `mesiac` | str | `RRRR-MM` |
| `druh` | str | `sd`, `psd`, `inv_do70`, `inv_nad70`, `vd`, `sir` |
| `pocet_novych` | int | noví poberatelia v mesiaci podľa definície hárkov `New_*` |
| `pocet_realne` | int | z nich nekrátení bez iného dôchodku |
| `priemer_novych_realne` | float | ich priemerná dávka, € (prázdne pri `pocet_realne` < 10) |
| `priemer_vyplacanych_realne` | float | priemer všetkých vyplácaných dávok druhu v reálnom vymedzení v tom mesiaci, € |

---

## Kontroly (`assert` v do-file)

Na konci každej sekcie. Pri zlyhaní má do-file skončiť, nie ticho zapísať zlé čísla.

1. **Monotónnosť.** `p05 <= p10 <= … <= p95` v každom riadku, kde sú vyplnené.
2. **Súčet pohlaví.** V `Web_percentily` platí `pocet` mužov + žien = `pocet`
   spolu, pre každý rok a dôchodok.
3. **Zhoda s `Popisne_statistiky`.** V riadkoch typu a) sa `pocet`, `priemer`
   (± 0,01) a `p50` (± 0,01) zhodujú s blokom a riadkom podľa číselníka.
4. **Zhoda s `Data_decilove_rozdelenie`.** Pri `celkovy`, `sd_vsetci` a
   `sd_realny` (riadky a) sa `p05, p15, …, p95` zhodujú s `med_celkovy*`,
   `med_sd*` a `med_real*` (± 0,5 €).
5. **Zhoda so `Statistiky_doch_podla_pohlavia`.** Pri mužoch a ženách v reálnom
   vymedzení sa zhodujú `pocet`, `priemer` aj `p50` (medián).
6. **Súčet pásiem.** V `Web_pasma50` dáva súčet `pocet` cez pásma `pocet` riadku a)
   z `Web_percentily`.
7. **POMB.** V `Web_POMB_percentily` sa `pocet` a `priemer` zhodujú s
   `Priem_POMB_R*` (`po`) a `Priem_POMB_odsolidariz_R*` (`pred`) na 3 desatinné
   miesta.

---

## Hárky, ktoré sa nesmú zmeniť

Web ich číta cez dva výťahy (`tools/extract_rrz_sheets.py`,
`tools/extract_rrz_detail.py`). Import skončí chybou, keď nenájde hárok alebo
hlavičku. Názvy hárkov ani texty hlavičiek preto nemeň:

| hárok | čo import kontroluje |
|---|---|
| `statistiky`, `parametre` | názvy hárkov a texty tabuliek („Druh dôchodku“, „Počet“, „Rok“, „Muži“, „Ženy“, „Novopriznaní“, „Priemerné krátenie“, „Priemer“, „Medián“, „Ukazovateľ“, „Bez detí“, „Násobok“, „POMB“, „Rok priznania“, „Parameter“ …) |
| `Popisne_statistiky` | bloky s hlavičkou `Rok \| Typ dochodku \| Pocet (…) \| Priemer davok (…) \| Median davok (…) \| Standardna odchylka …`; texty v zátvorke: „vsetci poberatelia“, „poberatelia nekratenych dochodkov bez INYCH dochodkov“, „solo poberatelia“, „poberatelia kratenych dochodkov bez INYCH dochodkov“, „poberatelia nekratenych dochodkov s vysluhovym dochodkom“, „poberatelia nekratenych dochodkov s cudzinovym dochodkom“ |
| `Statistiky_doch_podla_pohlavia` | štyri bloky (muži a ženy × „nekratenych dochodkov bez INYCH“ a „vsetci poberatelia“), stĺpce E a F = medián a smerodajná odchýlka |
| `Poc_davok_podla_druhu_doch_mes` | stĺpce „Mesiac“, „Starobné dôchodkové dávky“, „Predčasné starobné dôchodkové dávky“, „Invalidné dôchodkové dávky do 70%“, „… nad 70%“, „Vdovské/vdovecké dôchodkové dávky“, „Sirotské dôchodkové dávky“ |
| `Rocne_naklady_podla_druhu_doch`, `Mesacne_naklady_podla_druhu` | stĺpce rozkladu („Medziročná zmena nákladov na starobné dôchodky“, „Príspevok … z predošlého / daného roka na zmene“) a počet mesiacov v roku |
| `Data_decilove_rozdelenie` | hlavička `decil, med_celkovyRRRR, med_realRRRR, med_sdRRRR`, 10 decilov |
| `Distribucia_SD_50` | hlavička `pasmo_od, pasmo_stred, muzi, zeny, spolu` |
| `Poc_sucasne_pober_doch_mesacne` | stĺpec B začína „Počet osôb poberajúcich 1“ |
| `Poc_SD_doch_prijem_nad_1000` | stĺpce s rokom, percentom priemernej mzdy, sumou a podielom (I – M) |
| `New_SD`, `New_PSD`, `New_INVdo70`, `New_INVnad70`, `New_VD`, `New_SIR` | poradie stĺpcov ako dnes: mesiac, noví v systéme, tri stĺpce prechodov (pri `New_SD` z INV nad 70, z INV do 70, z PSD), súčet |
| `Pocet_exitov_SD_mesacne` | stĺpce A – B (mesiac, počet odchodov) |
| `Poc_pober_podla_dlzky_poberania` | stĺpec B začína „Dĺžka poberania“; stĺpce A – D |
| `Pocet_poberatelov_SD_podla_ODP` | dva bloky vedľa seba (stĺpce A – F starobní, I – N novopriznaní) |
| `Znizenie_sd_percent_II_pilier` | stĺpec D začína „Priemerné percentuálne krátenie“ |
| `Pocet_pober_podla_veku_druhu` | stĺpec C začína „Počet poberateľov starobného“, v riadku 2 „Muži“ / „Ženy“; osem druhov po dvoch stĺpcoch |
| `Pocet_poberatelov_podla_veku` | stĺpce rok, vek, počet poberateľov, priemerný príjem zo SP |
| `Prac_*` (12 hárkov) | bloky „Rok RRRR (stav RRRRMM) \| …“ |
| `Priem_POMB_R1` – `R3`, `Priem_POMB_odsolidariz_R1` – `R3` | rok priznania, druh, počet, priemerný POMB |
| `boxploty` | nadpisy obrázkov „Boxplot POMB starobných dôchodcov pred a po solidarizácii, podľa roku priznania-RRRR“ (kým neexistuje `Web_POMB_percentily`) |

**Známe chyby reportu, ktoré je dobré pri úprave opraviť:**

- V reporte 11/2026 sú hárky `statistiky` a `parametre` premenované na
  `cheatsheet-statistiky` a `cheatsheet-parametre`. Treba buď vrátiť pôvodné
  názvy, alebo dať vedieť, a import upravím.
- V `New_INVnad70` má stĺpec C chybný nadpis a čísla sú v stĺpci „x“.

---

## Čo do-file nerobí (mimo zadania)

Tieto dáta zo Sociálnej poisťovne nepochádzajú, a keďže web stojí len na vlastných
dátach, od decembra 2026 ich nezobrazuje:

- **II. pilier, aktíva a počet sporiteľov** — ručne prepísané z prehľadov ADSS
  (`data/vstup/pilier2_*.csv`), zdroj na karte je ADSS.
- **Prežitie generácií** (ŠÚ SR, Human Mortality Database) — karta zmazaná; stránka
  Doba poistenia a poberania namiesto nej ukazuje mieru odchodu zo SD podľa veku z
  hárku `Web_vek_stav_odchody`.
- **Rozklad zmeny nákladov pred rokom 2024:** mikrodáta sú až od 2024, syntetické
  porovnania sú z webu vypustené.

## Čo urobí web s novými hárkami

Po dodaní reportu s novými hárkami:

1. Hárky sa pridajú do výťahu `data/zdroj/RRZ_detail_druhy.xlsx`.
2. `tools/import_rrz.py` z nich vyrobí CSV.
3. V manifeste sa grafy prepnú zo syntetických datasetov (`decily_odhad`,
   `kumulativ_odhad`, `rozdelenie_pasma_odhad`, `boxplot_vek_odhad`) a z odhadov
   (`rrz_percentily_pohlavie`, `pomb_boxplot`) na reálne dáta.
4. Syntetické súbory sa zmažú.

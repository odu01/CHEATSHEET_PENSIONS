# Požadované ukazovatele — stav

Zoznam toho, čo má web zobrazovať, ako to zadávaš. Slúži ako evidencia: čo je
hotové, čo beží na syntetických dátach a ktorý súbor to prepne na reálne.

Legenda: **hotové** = na webe s reálnymi dátami · **syntetické** = graf aj čísla
sú na webe, čísla sú z modelu kalibrovaného na zverejnené kotvy a karta to
priznáva odznakom · **chýba zdroj** = nedá sa spočítať z ničoho, čo máme.

Prečo syntetické a nie prázdne: prázdna karta sa nedá posúdiť. Až keď v grafe
niečo je, je vidieť, či je zvolený tvar ten správny, či os niečo neodreže a či sa
z toho dá niečo prečítať. Preto má každý zadaný ukazovateľ dáta a zároveň
pripravený vstupný súbor, do ktorého sa reálne čísla len prepíšu:
[../data/vstup/README.md](../data/vstup/README.md).

---

## Dávka 1 (zadané 2026-08)

### Starobní dôchodcovia po vekoch a podľa pohlavia — počty

| Ukazovateľ | Stav | Kde |
|---|---|---|
| Počet s dôchodkom iba z SP | syntetické | *Podľa veku, pohlavia a kategórie* |
| Počet s dôchodkom z SP, ktorí sú sporiteľmi | syntetické | to isté |
| Počet s dôchodkom z SP, ktorí majú dôchodok z cudziny | syntetické | to isté |
| Počet s dôchodkom z SP, ktorí majú výsluhový dôchodok | syntetické | to isté |

### Tie isté štyri skupiny — priemerný dôchodok

| Ukazovateľ | Stav | Kde |
|---|---|---|
| Priemerný dôchodok, iba z SP | syntetické | *Podľa veku, pohlavia a kategórie* |
| Priemerný dôchodok, sporitelia | syntetické | to isté |
| Priemerný dôchodok, dôchodok z cudziny | syntetické | to isté |
| Priemerný dôchodok, výsluhový dôchodok | syntetické | to isté |

Všetkých osem prepne na reálne **jeden súbor**: `data/vstup/starobni_podla_veku.csv`.

*Od dávky 8 (12/2026) je stránka z reálnych počtov podľa veku × druhu × pohlavia (hárok `Pocet_pober_podla_veku_druhu`). Vlastnosti „sporiteľ v II. pilieri“ podľa veku report nemá; výsluhový a cudzinový dôchodok sú teraz druhy vo filtri. Syntetický súbor je zmazaný.*

### Ostatné z dávky 1

| Ukazovateľ | Stav | Súbor |
|---|---|---|
| Priemerná doba poberania dôchodku pre zomretých starobných dôchodcov | reálne 2024 – 2026 (dávka 8), syntetický rad zmazaný | `data/rrz_doba_poberania.csv`, `data/rrz_doba_histogram.csv` |
| Aktíva dôchodkového systému v II. pilieri | hotové (dávka 15), prehľady ADSS | `data/vstup/pilier2_aktiva.csv` |
| Počet sporiteľov v II. pilieri | hotové (dávka 15), prehľady ADSS | `data/vstup/pilier2_sporitelia.csv` |

Ani jeden z týchto jedenástich ukazovateľov **nie je** v zošitoch, ktoré sú v
`data/zdroj/`. Prehľadal som ich na kľúčové slová (vek, pohlavie, sporiteľ,
cudzina, výsluhové, pilier, doba poberania) — jediná podobná položka je „dôchodky
vyplácané do cudziny", čo je ale niečo iné: dôchodok posielaný do zahraničia, nie
dôchodca, ktorý má aj cudzí dôchodok.

Pri II. pilieri sú koncoročné stavy zverejnené (ADSS, MPSVR, NBS), takže tam nie
je modelovaná úroveň, len mesiace medzi kotvami.

---

## Dávka 2 (zadané 2026-08, grafy bez dát)

Tri tvary grafov zadané obrázkom, bez dát — vymyslené synteticky a s pripraveným
vstupným súborom.

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Prežitie generácií (koľko % ročníka sa dožilo veku) | zmazané v dávke 14 spolu so stránkou Demografia | — | — |
| Nádej dožitia podľa už dosiahnutého veku | zrušené v dávke 10, súbor zmazaný | — | — |
| Kumulatívna distribúcia výdavkov na dôchodky | zrušené v dávke 6, súbor zmazaný v dávke 7 | — | — |

Kumulatívna distribúcia je to čítanie, ktoré sa vo zdravotníctve robí pre
koncentráciu nákladov („koľko % nákladov ide na koľko % pacientov"), tu urobené
za dôchodky: dôchodcovia zoradení od najnižšieho dôchodku na osi x, kumulatívny
podiel výdavkov na osi y, plus diagonála rovnomerného rozdelenia. Model drží
zverejnené počty (1 134 690 dôchodkov, priemer 683,10 €, 107 131 nad 1 000 €,
469 nad 2 000 €, 50 nad 2 500 €, 84 693 poberateľov minimálneho dôchodku), takže
tie štyri čísla na karte sedia; tvar medzi nimi je model.

Reálny vstup, ktorý to prepne, je **tabuľka pásiem** — presne tak, ako ju
Sociálna poisťovňa zverejňuje. Kumulatívnu krivku, histogram aj podiely si web
dopočíta sám transformáciou v manifeste.

---

## Dávka 3 (zadané 2026-08, prúdový diagram prechodov)

Prechody medzi stavmi 2024 → 2025 ako prúdový (alluviálny) diagram — tvar zadaný
obrázkom IHME/OWID (financovanie zdravotníctva), tu urobený za dôchodkové stavy.

*Historický záznam — od dávky 7 je diagram z reálnych prechodov reportu RRZ a
nasledujúci stavový priestor (pracujúci, PN, sólo/kombinácie) sa už nepoužíva.*

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Prechody medzi stavmi, 2024 → 2025 | nahradené reálnymi prechodmi z hárkov `New_*` (dávka 7); syntetický súbor zmazaný | *Pohyb v čase* | `data/rrz_prechody.csv` |

**Tri opravy zadaného stavového priestoru:**

1. „invalid-sólo" a „invalidný dôchodca - sólo" je **ten istý stav** — v oboch
   zoznamoch bol dvakrát. Ostal jeden. (Ak bol zámer rozlíšiť invaliditu do 70 %
   a nad 70 %, je to iný rozpad a doplní sa dvoma riadkami.)
2. V roku 2025 **chýbali pracujúci, PN a neaktívni**. Prechodová matica musí mať
   na oboch stranách rovnaký stavový priestor, inak diagram tvrdí, že každý, kto
   v roku 2024 pracoval, je o rok neskôr dôchodca. V skutočnosti tam zostáva
   88 % ľudí, kde boli.
3. „Zomretý" naopak správne patrí len do cieľového roku — je to absorpčný stav.
   Pridaný je jeho protipól, **„Nový vstup"** (kto dovŕšil 55 alebo dostal
   dôchodok pred 55. rokom), bez ktorého by matica nebola vyrovnaná.

**Doplnené prechody, ktoré vyplývajú zo zákona** a bez nich by diagram nedával
zmysel: predčasný → starobný pri dovŕšení dôchodkového veku (automaticky, a je to
najväčší presun medzi dôchodkovými stavmi — 14 tis. osôb, čo vysvetľuje pokles
stavu predčasných o 8 436); invalidný → starobný pri dovŕšení dôchodkového veku;
vdovský sólo → starobný + vdovský; X + vdovský → X sólo, keď po roku bez podmienok
nárok na vdovský zanikne; a PN → invalidný sólo, čo je hlavná cesta k invalidnému
dôchodku.

**Vynechané prechody, ktoré neexistujú:** starobný → invalidný (po dôchodkovom
veku sa invalidný dôchodok nepriznáva) a starobný → predčasný.

**Čo v tom ešte nie je a ak treba, doplní sa:** pracujúci dôchodca ako vlastný
stav (dnes je v „starobný sólo" — pracujúcich dôchodcov je v SR rádovo 150 tis.),
výsluhový dôchodok a sirotský dôchodok.

Okraje matice sú reálne: riadkové súčty dávajú stav dôchodkov k 12/2024 a
stĺpcové k 12/2025 podľa mesačnej rady SP. Vnútro dofituje iteratívne proporčné
prispôsobenie (IPF), takže sa dá vymeniť za skutočné prechody z osobných účtov
bez toho, aby sa čokoľvek na webe menilo.

---

## Dávka 4 (zadané 2026-11, rozklad zmeny nákladov)

Rozklad zmeny výdavkov 2021 → 2024 na stránke *Výdavky* nahradil rozklad zmeny
**nákladov na starobné dôchodky 2025 oproti 2024**, kde má každý faktor dva
príspevky: z predošlého roka (t−1) a z bežného roka (t) — tvar zadaný obrázkom
z manažérskeho prehľadu RRZ.

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Rozklad zmeny nákladov na SD, t−1 vs. t, posuvník 2024 → 2025 a 2025 → 2026 (I.–VI.) | hotové, import z hárku `Rocne_naklady_podla_druhu_doch` | *Výdavky* | `data/rrz_rozklad_naklady_sd.csv` |
| Rozklad za skoršie roky (2021 → 2022 až 2023 → 2024) | syntetické — report počíta rozklad z mesačných údajov od 01/2024; model z mesačných údajov SP kalibrovaný na 2024 → 2025 | *Výdavky* | `data/vstup/rozklad_naklady_sd_odhad.csv` |
| Náklady podľa druhu ročne 2024 – 2026 | hotové, súčet mesačných nákladov z reportu (2026 = január – september); do dávky 14 hotovostné výdavky SP 2021 – 2026 | *Výdavky* | `data/rrz_davky_mesacne.csv` |

Súčet 420,9 mil. € sedí presne na rozdiel nákladov na starobné dôchodky v
`rrz_naklady_druh.csv` (8 837,51 − 8 416,61). Pozor na rozsah: rozklad je **len za
starobné dôchodky** a v nákladovej metodike RRZ, kým ostatné karty na stránke
ukazujú náklady na všetky druhy. (Hotovostné výdavky SP a ich rozklad 2021 → 2024
boli zmazané v dávke 14.)

Tabuľka na stránke *Rozdelenie dôchodkov* bola odvtedy **po deciloch, nie po
pásmach** (transformácia `quantiles` nad syntetickým `dochodky_pasma.csv`). Od
dávky 6 ju nahradili reálne mediány decilov z reportu RRZ a v dávke 7 bol
syntetický súbor zmazaný.

---

## Dávka 5 (zadané 2026-11, reálny starobný dôchodok)

Na webe sa za priemerný starobný dôchodok berie **reálny** dôchodok — v reporte
RRZ „nekrátené bez iného dôchodku“: nekrátený pre súbeh a bez dôchodku z cudziny
a výsluhového. Je to najmenej skreslený obraz životnej úrovne dôchodcov.
Premenovanie robí kódovník `pohlad_dochodku` v manifeste; CSV z importu RRZ
nesú pôvodný názov, takže kontrolné súčty a porovnanie so zošitom platia ďalej.

| Kde | Čo sa zmenilo |
|---|---|
| *Prehľad* | jediná stránka sekcie — pohltila bývalú *Stav k júnu 2026*; jedna sada dlaždíc bez duplicít (priemerný SD je reálny, RRZ 06/2026); graf „Tri definície jedného dôchodku“ s vysvetlením namiesto celkových mesačných výdavkov (tie sú na stránke *Výdavky*); karta „Koľko poberateľov zachytí ktorá definícia“ |
| *Prehľad* — dlaždice a grafy podľa druhu | horný riadok dlaždíc = reálne priemery piatich druhov so zmenou od 12/2025; „Koľko dôchodkov sa vypláca“ (mesačne 01/2024 – 06/2026), „Priemerná dávka podľa druhu“ a „Koľko poberateľov zachytí ktorá definícia“ (12/2024 → 06/2026) majú posuvník a prehrávanie; dáta z nového výťahu `RRZ_detail_druhy.xlsx` |
| každá karta s výškou SD | riadok **Definícia** pod grafom: „reálny starobný dôchodok“, kde to platí, inak čo presne karta ukazuje (priemer SP vrátane krátených, sólo, syntetické rozdelenie, celkový dôchodkový príjem) |

**Kde reálny dôchodok nie je a prečo:** mesačné rady SP (*Priemerné dôchodky*,
*Novopriznané*, bublinový graf na *Pohyb v čase*) majú len priemer sólo a
kráteného dôchodku; syntetické rozdelenie na *Rozdelenie dôchodkov* je
kalibrované na čísla SP; decily RRZ sú o celkovom dôchodkovom príjme. Reálny
dôchodok sa tam dá dať, až keď príde rad v tejto definícii.

Počty poberateľov zostávajú za všetkých poberateľov — reálna definícia je
o výške dôchodku, nie o veľkosti systému.

## Dávka 6 (zadané 2026-11, pracujúci dôchodcovia a boxploty)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Pracujúci v číslach, podiel podľa decilu a veku (muži/ženy), typ práce podľa decilu a veku | hotové, hárky `Prac_*` | *Pracujúci dôchodcovia* | `data/rrz_prac_decil_vek.csv`, `rrz_prac_typ_decil.csv`, `rrz_prac_typ_vek.csv` |
| Matice decil dôchodku × decil pracovného príjmu (spolu/muži/ženy × vek), hranice decilov | hotové | *Matice pracujúcich* | `data/rrz_prac_matice.csv`, `rrz_prac_decily.csv` |
| Boxploty troch mier výšky dôchodku 2024 – 2026 a mužov a žien | hotové, z mediánov decilov a histogramu po 50 € | *Rozptyl dôchodkov* | `data/rrz_percentily.csv` |
| Boxplot podľa veku — celkový dôchodkový príjem | hotové, z decilov × vekových skupín (`Prac_pocet_decil_vek`) a mediánov decilov | *Rozptyl dôchodkov* | `data/rrz_percentily_vek.csv` |
| Boxplot podľa veku — tri definície SD a ostatné druhy | **syntetické** — v reporte len obrázky zo Staty; medián sedí na report | *Rozptyl dôchodkov* | `data/vstup/boxplot_vek_odhad.csv` |
| Kumulatívna distribúcia celkového príjmu s hranicami 50/75/100 % priemernej mzdy | hotové, z decilov + hárok `Poc_SD_doch_prijem_nad_1000` | *Rozdelenie dôchodkov* | `data/rrz_kumulativ_prijem.csv` |
| Medián v každom decile s filtrom dôchodku a roku | hotové pre celkový príjem, SD všetci a reálny (`Data_decilove_rozdelenie`); ostatné druhy **syntetické** | *Rozdelenie dôchodkov* | `data/rrz_decily_mediany.csv`, `data/vstup/decily_odhad.csv` |
| Grafy hárkov Analyza_A, B, C (9 grafov) | hotové, s posuvníkom 2024 – 2026 | *Pracujúci dôchodcovia* | `rrz_prac_typ_decil`, `rrz_prac_decil_vek`, `rrz_prac_typ_vek`, `rrz_prac_matice` |
| Koľko dôchodkov poberá jeden človek (1 – 4) | hotové, hárok `Poc_sucasne_pober_doch_mesacne` | *Počty* | `data/rrz_sucasne_poberanie.csv` |
| Boxploty podľa roku priznania (všetky druhy, POMB) | **chýbajú čísla** — v reporte len obrázky zo Staty | — | — |

Decil v hárkoch `Prac_*` je decil **celkového dôchodkového príjmu** (hranice sedia
s `rrz_decily.csv`), hoci ho hárky volajú „decil starobného dôchodku". Matice
nezahŕňajú dôchodcov, ktorí pracujú len ako SZČO (2026: 11 904 zo 126 496).

Na chýbajúce boxploty stačí zo Staty tabuľka percentilov, napr.
`collapse (p5) p05=suma (p25) p25=suma (p50) p50=suma (p75) p75=suma (p95) p95=suma, by(rok druh vekova_skupina)`
— riadok = krabica; graf je už hotový typ `boxplot`. Pre boxplot podľa veku stačí
prepísať `data/vstup/boxplot_vek_odhad.csv` (stĺpce rok, dochodok, vekova_skupina,
p05 … p95; názvy dôchodkov ako vo filtri stránky) a v manifeste zmazať `illustrative`.

---

## Dávka 7 (zadané 2026-11, Pohyb v čase z reálnych prechodov)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Kto sa kam presunul — prílev z neaktivity, prechody medzi druhmi, odchody; posuvník 2024, 2025, 2026 (I. – VI.) a súčet | hotové, hárky `New_SD`, `New_PSD`, `New_INVdo70`, `New_INVnad70`, `New_VD`, `New_SIR`; odchody dopočítané zo zmeny stavu (`Poc_davok_podla_druhu_doch_mes`) | *Pohyb v čase* | `data/rrz_prechody.csv` |
| Kam sa druhy dôchodku pohli — index 01/2024 = 100 na oboch osiach, mesačné snímky | hotové, počty, priemery a náklady z reportu (do dávky 14 mesačná rada SP od 2012) | *Pohyb v čase* | `data/rrz_davky_mesacne.csv` |
| Ako sa rozdelenie posúvalo doprava — hora po pásmach 50 € s filtrom dôchodku | hotové pre celkový príjem, SD všetci a reálny; ostatné **syntetické** | *Rozdelenie dôchodkov* | `data/rrz_rozdelenie_pasma.csv`, `data/vstup/rozdelenie_pasma_odhad.csv` |

Odchody z iných druhov než starobného nevedia oddeliť úmrtie od zániku nároku
(sirotský po skončení štúdia, vdovský po roku) — diagram ich vedie spolu ako
„Úmrtie alebo zánik nároku". Na rozdelenie stačí zo Staty počet ukončených dávok
podľa dôvodu (úmrtie / iný) × druh × mesiac.

V hárku `New_INVnad70` má stĺpec C nadpis „z invalidného dôchodku nad 70 %"
(prechod sám do seba) a samé nuly, čísla sú v stĺpci bez nadpisu („x"). Import
ich berie ako prechod z invalidného do 70 % — zrkadlo stĺpca C v `New_INVdo70`.
Pri ďalšom reporte to treba overiť; ak by „x" bol iný pôvod, zmení sa len
rozdelenie medzi prechodom a dopočítanými odchodmi invalidných do 70 %.

Hora vznikla z kumulatívnej distribúcie (mediány decilov), takže najnižších 5 %
je rozprestretých od nuly — presnejší tvar dá až histogram po 50 € pre každý
druh (dnes je v reporte len pre reálny SD, `Distribucia_SD_50`).

---

## Dávka 8 (zadané 2026-12, doba poberania, ODP, II. pilier, reálne vekové dáta)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Po koľkých rokoch poberania SD zanikol — muži a ženy, posuvník rokov | hotové, hárok `Poc_pober_podla_dlzky_poberania`; 2026 január – máj | *Doba poistenia a poberania* | `data/rrz_doba_histogram.csv` |
| Starobní a novopriznaní dôchodcovia podľa dĺžky ODP | hotové, hárok `Pocet_poberatelov_SD_podla_ODP` | *Doba poistenia a poberania* | `data/rrz_odp.csv` |
| Krátenie SD za II. pilier podľa roku priznania (priemer, medián), vždy posledný stav | hotové, hárok `Znizenie_sd_percent_II_pilier` (roky s ≥ 10 krátenými) | *II. pilier* | `data/rrz_znizenie_pilier2.csv` |
| Úspora z krátenia za II. pilier | hotové, z hlavného výťahu | *II. pilier* | `data/rrz_kratenie.csv` |
| Pyramída a podiel žien podľa veku s filtrom druhu dôchodku | hotové, hárok `Pocet_pober_podla_veku_druhu` — **nahradilo syntetické** `starobni_podla_veku.csv` | *Demografia* (do 12/2026 *Podľa veku a pohlavia*) | `data/rrz_vek_druh.csv` |
| Ktoré dôchodky sa vyplácajú v akom veku | hotové, ten istý hárok | *Počty* | `data/rrz_vek_druh.csv` |
| Priemerný príjem zo SP podľa veku | hotové, hárok `Pocet_poberatelov_podla_veku` (veky s ≥ 10 poberateľmi) | *Priemerné dôchodky* | `data/rrz_vek_priemer.csv` |
| Koľko dôchodkov sa mesačne priznalo, s filtrom druhu | hotové; od dávky 9 podľa reportu RRZ (hárky `New_*`) | *Novopriznané* | `data/rrz_novopriznane.csv` |

Zrušené: syntetická priemerná doba poberania 2000 – 2024 a tabuľka doby poberania
(reálne sú priemer a medián 2024 – 2026), počet pracujúcich podľa decilu a pásma
pracovného príjmu podľa decilu (stránka *Pracujúci*), graf počtu príchodov a
odchodov (rovnaké čísla nesie prúdový diagram).

Stále syntetické, lebo report ich nemá: aktíva a sporitelia II. piliera, prežitie
generácií a nádej dožitia, rozklad nákladov pred 2024 → 2025, rozdelenie (decily,
kumulatívna distribúcia, hora) pre ostatné druhy a sólo SD a boxploty podľa veku
okrem celkového príjmu (v reporte len obrázky zo Staty).

---

## Dávka 9 (zadané 2026-12, reálne vymedzenie všade, texty kariet)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Tri definície jedného dôchodku — všetkých šesť druhov | hotové, hárok `Popisne_statistiky` | *Prehľad* | `data/rrz_davky_druh_vyvoj.csv` |
| Koľko poberateľov zachytí ktorá definícia — podiel podľa druhu | hotové, ten istý hárok | *Počty* | `data/rrz_davky_druh_vyvoj.csv` |
| Počet dôchodcov spolu k poslednému mesiacu (namiesto ročnej štatistiky SP 12/2024) | hotové, hárok `Poc_sucasne_pober_doch_mesacne` | *Prehľad* | `data/rrz_sucasne_poberanie.csv` |
| Rozpätie dôchodku mužov a žien s filtrom dôchodku (fúzy 5. a 95. percentil) | hotové: celkový príjem z decilov, reálny SD 2026 z pásiem, ostatné z priemeru, mediánu a SD (`Statistiky_doch_podla_pohlavia`); sólo nie je | *Rozptyl dôchodkov* | `data/rrz_percentily_pohlavie.csv` |
| Koľko dôchodkov sa mesačne priznalo, podľa pôvodu (výpočet reportu RRZ) | hotové, hárky `New_*` — **nahradilo údaje SP** | *Novopriznané* | `data/rrz_novopriznane.csv` |

Ostatné druhy v rozdelení a boxplotoch sú v reálnom vymedzení; syntetický tvar je
posunuté lognormálne rozdelenie z priemeru, mediánu a smerodajnej odchýlky
(`tools/rozdelenie.py`). Zrušené: poradie najčastejšie priznávaného dôchodku
(*Pohyb v čase*).

---

## Dávka 10 (zadané 2026-12, kategórie poberateľov, POMB, upratanie textov)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Poberatelia mimo reálneho vymedzenia (krátení, s výsluhovým, s cudzinovým dôchodkom) | hotové, hárok `Popisne_statistiky` — **nahradilo syntetické kategórie** zrušené v dávke 8 | *Podľa veku, pohlavia a kategórie* | `data/rrz_kategorie.csv` |
| Dôchodok zo SP podľa kategórie | hotové, ten istý hárok | *Podľa veku, pohlavia a kategórie* | `data/rrz_kategorie.csv` |
| Priemerný POMB podľa roku priznania (SD aj pred solidarizáciou, invalidné) | hotové, hárky `Priem_POMB_R1` – `R3`, `Priem_POMB_odsolidariz_R1` – `R3` | *Mzdové body (POMB)* | `data/rrz_pomb.csv` |
| Súčasní poberatelia podľa roku priznania | zrušené na želanie | — | — |
| Boxploty POMB pred a po solidarizácii podľa roku priznania | hotové, **odčítané z obrázkov** v hárku `boxploty` (±0,01 POMB, `tools/odcitaj_boxploty_pomb.py`); samostatný obrázok „po solidarizácii“ nesedí na tabuľky reportu, berie sa kombinovaný | *Mzdové body (POMB)* | `data/vstup/pomb_boxplot.csv` |
| Koľko poberateľov zachytí ktorá definícia — pribudli všetci poberatelia (100 %) | hotové | *Počty* | `data/rrz_davky_druh_vyvoj.csv` |

Zrušené: podiel žien podľa veku, nádej dožitia podľa dosiahnutého veku a dlaždice
„Kto sa dožije dôchodku“ (*Demografia*; súbor `nadej_dozitia_vek.csv` zmazaný).
Ďalší kandidát z reportu: priemerné ODP podľa roku priznania a pohlavia
(`Priemer_ODP_podla_roku_priz_sd`).

---

## Dávka 11 (zadané 2026-12, primeranosť dôchodkov)

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Náhradový pomer: priemerný reálny dôchodok podľa druhu ako % priemernej mzdy | hotové, `Popisne_statistiky` + priemerná mzda z `Poc_SD_doch_prijem_nad_1000`; 2024 – 2026 | *Priemerné dôchodky* | `data/rrz_nahradovy_pomer.csv` |
| Valorizácia, aktuálna dôchodková hodnota, priemerná mzda a priemerný reálny SD — medziročný rast | hotové, hárok `parametre` + tie isté hárky; 2025 – 2026 | *Priemerné dôchodky* | `data/rrz_rast_davok.csv` |

Dlhší rad (od roku 2012) by potreboval priemernú mzdu a infláciu zo ŠÚ SR alebo
Eurostatu; sieťová politika prostredia tieto hostiteľa zatiaľ blokuje.

---

## Dávka 12 (dodané 2026-12, export Staty pre web)

Export `03_Export_Web.do` (hárky `Web_*`, výťah `data/zdroj/RRZ_web_agregaty.xlsx`)
nahradil všetky syntetické rozdelenia a odhady:

| Graf | Predtým | Teraz |
|---|---|---|
| Medián v každom decile, kumulatívna distribúcia, hora — ostatné druhy a sólo | syntetické | reálne (`Web_percentily`, `Web_pasma50`) |
| Tie isté grafy — celkový príjem, SD všetci a reálny | z mediánov decilov (schody, chvost od nuly) | z percentilov a počtov v pásmach |
| Boxplot podľa veku — všetko okrem celkového príjmu | syntetické | reálne |
| Rozpätie mužov a žien | odhad z priemeru, mediánu a SD; sólo chýbalo | reálne, aj sólo |
| Boxploty POMB pred a po solidarizácii | odčítané z obrázkov | reálne (`Web_POMB_percentily`), aj invalidné |
| Pyramída a skladba podľa veku | všetci, čo dávku v roku poberali (aj zomrelí) | stav k poslednému mesiacu (`Web_vek_stav_odchody`) |
| ODP novopriznaných | posledný mesiac roka | celý rok (`Web_ODP_novopriznani_rok`) |
| Novopriznaný verzus vyplácaný | priemery SP za všetkých poberateľov | reálne vymedzenie (`Web_novopriznani_mesacne`) |
| Rozklad nákladov 2021 → 2024 | syntetické | vypustené (mikrodáta od 2024) |

Stav 2026 je v exporte september, v reporte jún.

---

## Dávka 13 (zadané 2026-12, údaje k septembru 2026)

Nový manažérsky prehľad (stav september 2026, odchody január – august) nahradil júnové
údaje na celom webe; report aj export sú teraz z toho istého mesiaca a import kontroluje
ich zhodu. Obdobia posledného roka sa odvodzujú z dát. Zdroj pod kartami je jednotný
(„Sociálna poisťovňa; spracovanie: Kancelária Rady pre rozpočtovú zodpovednosť“), bez
názvov súborov a hárkov.

Mesačné hotovostné výdavky (stránky Výdavky a Sezónnosť) boli v tejto dávke ešte zo
zverejnených údajov Sociálnej poisťovne (po apríl 2026) — nahradila ich dávka 14.

---

## Dávka 14 (zadané 2026-12, len vlastné dáta, žiadne roky pred 2024)

Web stojí len na dátach Sociálnej poisťovne v spracovaní Kancelárie RRZ — report a export
zo Staty, január 2024 – september 2026. Zmazané: verejné zošity SP (`SP_*.xlsx`,
`tools/import_sp.py`, `data/sp_*.csv`), veková štruktúra z Eurostatu, syntetické prežitie
generácií a II. pilier (aktíva, sporitelia) a generátor `tools/gen_vstup.py`.

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Mesačné náklady podľa druhu (vrátane 13. dôchodku a štátnych dávok) | hotové, hárok `Mesacne_naklady_podla_druhu` | *Výdavky* | `data/rrz_davky_mesacne.csv` |
| Náklady ročne a podiely druhov 2024 – 2026 | hotové, súčet mesiacov; import kontroluje zhodu s ročnými nákladmi v hárku statistiky | *Výdavky* | `data/rrz_davky_mesacne.csv` |
| Sezónnosť: mriežka rok × mesiac (namiesto 3D povrchu, ktorý pri troch rokoch nemá čo ukázať) | zmazané v dávke 15 | — | `data/rrz_davky_mesacne.csv` |
| Bubliny druhov: index 01/2024 = 100, mesačné snímky | hotové, počty, priemery (`Priemerne_dochodky_mesacne`) a náklady | *Pohyb v čase* | `data/rrz_davky_mesacne.csv` |
| Miera odchodu zo starobného dôchodku podľa veku a pohlavia, 2024 a 2025 | hotové, export (stav + odchody podľa veku) | *Doba poistenia a poberania* | `data/rrz_vek_druh.csv` |
| Dátový katalóg: náklady ročne, počty, priemery, dôchodcovia podľa počtu dôchodkov | hotové | *Dátový katalóg* | `rrz_naklady_druh`, `rrz_davky_mesacne`, `rrz_sucasne_poberanie` |

Rodičovský dôchodok bol položkou hotovostných výdavkov SP (2023 a 2024); report ho
nemá, náklady obsahujú „štátne dávky" (okolo 0,3 mil. € mesačne). Roky pred 2024 na
webe ostávajú len ako vlastnosť dnešných poberateľov (rok priznania: krátenie za
II. pilier, POMB) a ako história parametrov z hárku `parametre`.

Pri sirotských dôchodkoch je v januári až auguste 2024 počet × priemer o 1 – 4 % vyšší
než náklady v reporte; od 2025 sedia presne (ostatné druhy sedia vždy). Web zobrazuje
čísla tak, ako sú v reporte.

---

## Dávka 15 (zadané 2026-12, II. pilier z ADSS, Sezónnosť preč)

Stránka Sezónnosť je zmazaná. Na stránku II. pilier pribudli klienti podľa investičnej
stratégie (mesačne, január 2024 – október 2026) a majetok fondov (garantované a
negarantované, k 27. 12. 2024, 23. 12. 2025 a 27. 11. 2026) — ručný prepis z prehľadov
ADSS, zdroj na karte je ADSS.

Z dát RRZ sa to dopočítať nedá. Report a export opisujú poberateľov dôchodkov, nie
poistencov, takže aktívnych sporiteľov v nich niet; krátení poberatelia (85 436
v 2026, starobní a predčasní) sú len tí sporitelia, ktorí už poberajú dôchodok. Percento krátenia hovorí,
koľko z I. piliera sporiteľ nedostane za roky účasti v II. pilieri — nie koľko má na
účte; to závisí od odvedených príspevkov, výnosov fondov a poplatkov.

| Graf | Stav | Stránka | Súbor |
|---|---|---|---|
| Koľko ľudí sporí v II. pilieri (v predvolenej stratégii a mimo nej) | hotové, ADSS | *II. pilier* | `data/vstup/pilier2_sporitelia.csv` |
| Majetok sporiteľov v II. pilieri (garantované a negarantované fondy) | hotové, ADSS | *II. pilier* | `data/vstup/pilier2_aktiva.csv` |

Opravené: poznámka pod grafom pracujúcich podľa decilu a pásma príjmu bola rozsypaná na
písmená (počet „len SZČO" prepočítaný na september 2026: 14 186); validácia to už odmietne.
Časová os s dvomi až tromi rokmi má popisy len pri januári a júli.

---

## Dávka 16 (zadané 2026-12, prúdový diagram aj s tými, čo zostali)

Diagram *Kto sa kam presunul* (Pohyb v čase) kreslí aj tých, čo v druhu zostali —
bledý prúd z druhu do toho istého druhu, vypínateľný prepínačom pod posuvníkom.
Dopočet: zostali = stav na konci − prílev (= stav na začiatku − prechody − odchody),
uzly sú potom stavy dávok. Je to spodná hranica (kto prišiel a v tom istom období
odišiel, je v oboch tokoch); keď vyjde záporne — predčasný 2024 a za celé obdobie,
sirotský za celé obdobie —, prúd chýba. Kontrola: starobný 2025 = 1 071 487.

---

## Dávka 17 (dodané 2026-12, presné prechody osôb)

Export zo Staty z 10. 12. 2026 priniesol hárky `Web_prechody` (matica osôb medzi
stavom v prvom a poslednom mesiaci obdobia) a `Web_prechodni` (druh poberaný len
počas obdobia). Diagram *Kto sa kam presunul* už nestojí na dopočte: uzly sú počty
osôb, „zostali“ sú presné aj pri predčasnom a sirotskom, odchody sú z dát. Podnadpis
uvádza za posledný celý rok prechody z predčasného na starobný a tých, čo predčasný
poberali len časť roka. Kontroly: stavy osôb = počty dávok v reporte (vlastné
dôchodky a vdovský presne, sirotský v 01/2024 o 2 431 menej osôb než dávok), príchody
nanajvýš mesačný prílev z `New_*` s toleranciou 0,5 % (12/2025 → 09/2026 je
v matici o 62 starobných a 51 vdovských príchodov viac než v `New_*`).

---

## Dávka 18 (zadané 2026-12, eurá a % mzdy, definície, prestavba sekcií)

| Požiadavka | Stav | Stránka | Súbor |
|---|---|---|---|
| Tlačidlo pri *Tri definície jedného dôchodku* na podstránku s grafmi o definíciách | hotové (`more`) | *Definície dôchodku* (nová, sekcia Prehľad) | — |
| Presun: *Koľko poberateľov zachytí ktorá definícia*, *Poberatelia mimo reálneho vymedzenia*, *Dôchodok zo SP podľa kategórie* | hotové; mimo vymedzenia je 100 % stohovaný pruh podľa druhu, dôchodok podľa kategórie zoskupené stĺpce (priemery sa nesčítavajú) | *Definície dôchodku* | `data/rrz_kategorie.csv` |
| Mesačné náklady podľa druhu → časové rady | hotové: čiary po mesiacoch, prepínač mil. € / index (01/2024 = 100) | *Výdavky* | `data/rrz_davky_mesacne.csv` |
| Priemerná dávka podľa druhu a pohlavia + náhradový pomer v jednom grafe, prepínač € / % mzdy | hotové; samostatný náhradový pomer zmazaný | *Priemerné dôchodky* | `data/rrz_davky_druh_pohlavie.csv` (stĺpec `mzda_eur`) |
| Príjem podľa veku len do 100 rokov | hotové | *Priemerné dôchodky* | — |
| Novopriznaný vs vyplácaný: € / % mzdy | hotové | *Novopriznané* | `data/rrz_novopriznani_priemer.csv` |
| Zmazať *Koľko dôchodkov sa mesačne priznalo* | hotové | — | `rrz_novopriznane.csv` zmazaný |
| Hora rozdelenia v % mzdy | hotové; zvislá os je podiel na 1 % mzdy (pásmo 50 € je každý rok inak široké) | *Rozdelenie dôchodkov* | `data/rrz_rozdelenie_pasma.csv` |
| Rozptyl: prepínač € / % mzdy pre celú stránku | hotové (`page.variant`) | *Rozptyl dôchodkov* | `data/rrz_percentily_*.csv` |
| Boxploty po jednotlivých rokoch veku | **chýbajú dáta** — `Web_percentily` je len po vekových skupinách | *Rozptyl dôchodkov* | — |
| Pyramída po jednotlivých rokoch veku, najmladší dole | hotové | *Demografia* (do 12/2026 *Podľa veku a pohlavia*) | `data/rrz_vek_druh.csv` |
| Mimo vymedzenia a dôchodok podľa kategórie ako stohovaný graf podľa veku | prehodnotené v dávke 19 — vekový rozklad starobného z dnešných dát, nový export netreba | *Definície dôchodku* | — |
| Matice pracujúcich: vysvetliť percentá | hotové: podnadpis, päť poznámok, prepínač podiel zo všetkých / v rámci decilu dôchodku | *Matice pracujúcich* | — |
| Náhrada bublín *Kam sa druhy dôchodku pohli* | hotové: medziročná zmena počtu, priemeru a nákladov podľa druhu | *Pohyb v čase* | `data/rrz_rast_nakladov.csv` |
| Medián a priemer v grafe *Po koľkých rokoch poberania…* | hotové (čiary z histogramu, zhodné s reportom); stĺpce mediánu s prepínačom na priemer | *Doba poistenia a poberania* | — |
| Matica dĺžka poberania × ODP | nahradené v dávke 19 úmrtnostnou tabuľkou podľa ODP (`Web_dozitie`) | — | — |
| Nová sekcia Demografia, presun *V akom veku poberatelia odchádzajú* | hotové | *Demografia a dôchodky* | `data/rrz_vek_druh.csv` |
| POMB | zmazané (survivorship bias) | — | `rrz_pomb_percentily.csv` zmazaný |
| Krátenie za II. pilier od roku priznania 2005 | hotové | *II. pilier* | — |
| Úspora na krátení 2026 za celý rok | hotové; v dávke 19 nahradené profilom roka 2025 | *II. pilier* | `data/rrz_kratenie.csv` |
| Korporátna farebná škála | hotové v dávke 19 | celý web | `lib/theme.js` |

---

## Dávka 19 (zadané 2026-12, korporátne farby, úspora 2026, sólo poberatelia)

| Požiadavka | Stav | Stránka | Súbor |
|---|---|---|---|
| Korporátna farebná škála (manuál RRZ, *Rozšírené farebné prostredie pre potreby grafov*) | hotové: všetky farby grafov sú kroky z manuálu (`MANUAL` v `lib/theme.js`), validácia odmietne inú; svetlý režim má tmavšie kroky kvôli kontrastu 3 : 1 | celý web | `lib/theme.js`, `style.css` |
| Úspora za II. pilier 2026 = I. – IX. × rast medzi IX. a XII. 2025 (1,377) | hotové; koeficient 1,377 je od autorky (z mesačných údajov), v reporte je úspora len ročne; v dávke 20 sa pomer počíta z mesačnej úspory v exporte | *II. pilier* | `tools/import_rrz.py` (`KRATENIE_FAKTOR_CELY_ROK`), `data/rrz_kratenie.csv` |
| *Dôchodok zo SP podľa kategórie* ako *Kto patrí do reálneho vymedzenia* | hotové: priemery sa stohovať nedajú, stohovaná obdoba sú výdavky — každý druh má pruh poberateľov a pruh výdavkov; zoskupené priemery ostávajú pod ním | *Definície dôchodku* | `data/rrz_kategorie.csv` (stĺpce `vydavky_mil_eur`, `podiel_vydavkov_pct`) |
| Sólo poberatelia v týchto grafoch | hotové: reálne vymedzenie rozdelené na sólo a reálnych s ďalším dôchodkom (priemer dopočítaný); graf *Koľko poberateľov zachytí ktorá definícia* zmazaný, je teraz v pruhoch | *Definície dôchodku* | — |
| Kategórie podľa veku (stohovaný graf) | prehodnotené: nový graf *Sólo poberatelia ubúdajú s vekom* z dnešných dát (počty troch definícií podľa vekovej skupiny); jednotlivé veky a pohlavie z `Web_percentily_vek1` | *Definície dôchodku* | `data/rrz_percentily_vek.csv` |
| Doba poberania × ODP v jednom grafe | návrh: obdobová úmrtnostná tabuľka podľa pásma ODP → očakávaná doba poberania vs. roky ODP na jednej osi; **chýbajú dáta** (`Web_dozitie`) | *Demografia* | — |
| Nápady na grafy Demografia × dôchodky | návrhy v zadaní exportu: doba poberania podľa ODP, úmrtnosť podľa výšky dôchodku, odchod do dôchodku voči dôchodkovému veku, vek pri ovdovení | *Demografia* | — |

---

## Dávka 20 (zadané 2026-12, Demografia, decily práce, automatický odhad úspory)

| Požiadavka | Stav | Stránka | Súbor |
|---|---|---|---|
| Decily pracovného príjmu označiť inak než decily dôchodku | hotové: P1 – P10 (decily dôchodku ostávajú D1 – D10) na celom webe; premenúva import | *Pracujúci*, *Matice pracujúcich* | `data/rrz_prac_matice.csv`, `data/rrz_prac_decily.csv` |
| Odhad úspory za neúplný rok automaticky, nie pevným 1,377 | hotové v importe: pomer $U_{t-1}/U_{t-1}^{I.-m}$ z hárku `Web_uspora_pilier2_mesacne`, zvlášť SD a PSD, so zhodou na ročnú úsporu reportu; kým hárok chýba, platí 1,377; tabuľka ukazuje stĺpec *Pomer na celý rok* | *II. pilier* | `tools/import_rrz.py`, `data/rrz_kratenie.csv` |
| Demografia: *Žijú ľudia s vyšším dôchodkom dlhšie?* | **chýbajú dáta** — `Web_dozitie_kvintil` (úmrtnostná tabuľka podľa kvintilu dôchodku, $e_{65}$ a krivka prežívania) | *Demografia* | — |
| Demografia: *Kedy ľudia odchádzajú do dôchodku voči svojmu dôchodkovému veku* | **chýbajú dáta** — `Web_novi_odstup_dv` (rozdelenie odstupu od zákonného veku u novopriznaných) a `Web_odchod_rocnik` (zákonný vs. skutočný vek podľa ročníka) | *Demografia* | — |
| Doba poberania podľa ODP z úmrtnostnej tabuľky (odchody / osobomesiace) | **chýbajú dáta** — `Web_dozitie` | *Demografia* | — |

---

## Dávka 21 (dodané 2026-12-21: časť doplnkového exportu)

| Požiadavka | Stav | Stránka | Súbor |
|---|---|---|---|
| Automatický odhad úspory za II. pilier | hotové: pomer z mesačnej úspory 2025, zvlášť SD (1,378) a PSD (1,28 — krátených predčasných počas roka ubúda); 1,377 už neplatí | *II. pilier* | `data/rrz_kratenie.csv` |
| *Žijú ľudia s vyšším dôchodkom dlhšie?* | hotové z decilov (nie kvintilov): roky poberania od 65, krivka prežívania D1/D5/D10, miera odchodu vek × decil; spolu, muži, ženy | *Demografia* | `data/rrz_dozitie_decil.csv`, `rrz_prezitie_decil.csv`, `rrz_riziko_decil.csv` |
| Doba poberania × ODP | hotové priamo z odchádzajúcich (medián, priemer, matica), s upozornením na efekt ročníka; úmrtnostná tabuľka podľa ODP **chýba** (`Web_dozitie`) | *Doba poistenia a poberania* | `data/rrz_doba_odp.csv`, `rrz_doba_odp_matica.csv` |
| Percentily po rokoch veku | hotové bez pohlavia na stránke *Rozptyl dôchodkov* namiesto vekových skupín pre všetkých deväť hodnôt filtra, v rovnakom vymedzení ako graf mužov a žien (druhy reálne, starobný v troch definíciách). Rozdiel: celkový príjem je po rokoch veku bez výsluhového a cudzinového, podľa pohlavia za všetkých poberateľov SD (stĺpec *Vymedzenie*, poznámka); podľa pohlavia **chýba** | *Rozptyl dôchodkov* | `data/rrz_box_vek.csv` |
| Odchod do dôchodku voči dôchodkovému veku | **chýbajú dáta** (`Web_novi_odstup_dv`, `Web_odchod_rocnik`) | *Demografia* | — |
| Vek pri ovdovení | **chýbajú dáta** (`Web_vdovstvo`) | *Demografia* | — |

---

## Čo treba dodať

**Export zo Staty** podľa [STATA_EXPORT_DOPLNOK.md](STATA_EXPORT_DOPLNOK.md), v poradí priority:

1. `Web_novi_odstup_dv` a `Web_odchod_rocnik` — odchod do dôchodku voči zákonnému veku.
2. `Web_dozitie` — osobomesiace a odchody poberateľov SD podľa veku, pohlavia a pásma ODP.
3. `Web_percentily_vek1` — percentily po rokoch veku v definíciách stránky *Rozptyl* (aj sólo, predčasný, invalidné, vdovský a sirotský v reálnom vymedzení) a podľa pohlavia.
4. `Web_vdovstvo` — novopriznané vdovské a vdovecké dôchodky podľa veku.
5. Do `Web_popis`: definícia decilov (suma, spoločné pre pohlavia?), spojené roky
   v krivke prežívania, definícia odchodu, prečo pásma ODP pokrývajú ~95 % odchádzajúcich.

Voliteľne: mesačné starnutie stavu, poistenci
podľa veku (ak ich RRZ od SP má).

**Ďalej:** grafy z komentára RRZ *Mýty a fakty* (2018, s. 16, 19, 20) — PDF alebo opis;
rrz.sk je z prostredia nedostupný.

Všetky karty stoja na reporte a exporte zo Staty, II. pilier na prehľadoch ADSS
(po novom prehľade prepísať riadky v `data/vstup/pilier2_*.csv`). Po novom reporte stačí
spustiť výťahy a import (`CLAUDE.md`, „Príkazy") a prepočítať podnadpisy a kontrolné
čísla, ktoré `npm run validate` označí. Zadanie exportu je v
[STATA_EXPORT_PRE_WEB.md](STATA_EXPORT_PRE_WEB.md).

---

## Ako to na webe vyzerá dnes

Devätnásť stránok bez prázdnej karty, všetky s dátami RRZ okrem klientov a majetku
II. piliera (ADSS). Syntetické dáta ani
odznak „Syntetické dáta" na webe nie sú.

## Ďalšie dávky

Píš ďalšie ukazovatele; zapracujem ich rovnako — stránka, graf, syntetické dáta
kalibrované na to, čo je zverejnené, a vstupný súbor na prepísanie.

Navigácia je odvtedy usporiadaná: štrnásť stránok je v šiestich sekciách
(`group` pri stránke v manifeste), sekcie sú v prvom riadku a stránky vybranej
sekcie v druhom. Nová stránka teda nepredlžuje jeden pruh — pridá sa do sekcie,
kam patrí. Pod 780 px pruhy ustúpia rozbaľovacej ponuke, ktorá ukáže všetky
sekcie aj ich stránky naraz: dva vodorovné pruhy sa na telefón nezmestili a
posúvali sa nabok bez toho, aby to bolo vidieť — dve sekcie tak na telefóne
neexistovali.

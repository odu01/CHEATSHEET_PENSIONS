# Zadanie pre AI: doplnkový export zo Staty pre web (dávky 19 – 20)

> **Stav (21. 12. 2026):** čiastočne dodané, v tvare autorky (nie podľa hlavičiek nižšie).
> Výťah (`tools/extract_rrz_web.py`, `DODANE`) dodané hárky overí, uplatní dôvernosť
> a prevedie do dlhého tvaru s kódmi (`HARKY_ODVODENE`):
>
> | dodaný hárok | nahrádza | do výťahu ako |
> |---|---|---|
> | `Web_uspora_II.pilier` (SD a PSD vedľa seba) | hárok 1 | `Web_uspora_pilier2_mesacne` |
> | `Prezitie_decil_vek`, `Ocak_dlzka_zivota_decil`, `Riziko_exitu_decil_vekskup` | hárok 3 (decily namiesto kvintilov, bez osobomesiacov) | `Web_prezitie_decil`, `Web_dozitie_decil`, `Web_riziko_decil` |
> | `Dlzka_SD_ODP_suhrn_exit`, `Dlzka_SD_ODP_matica_exit` | voliteľná matica doba × ODP | `Web_doba_odp`, `Web_doba_odp_matica` |
> | `Boxploty_percentily_vek` (bez pohlavia; druhy reálne, celkový príjem bez výsluhového a cudzinového) | hárok 6 čiastočne | `Web_box_vek` |
>
> **Nedodané:** hárok 2 `Web_dozitie` (úmrtnostná tabuľka podľa pásma ODP), hárky 4 a 5
> (odchod do dôchodku voči dôchodkovému veku), hárok 6 podľa pohlavia a hárok 7
> `Web_vdovstvo`. Výťah ich stále pozná (`HARKY_DOPLNOK`) a hárok podľa zadania má
> prednosť pred dodaným tvarom.
>
> **Treba doplniť do `Web_popis`:** z ktorej sumy sú decily (vlastný SD alebo celkový
> príjem) a či sú spoločné pre mužov a ženy; ktoré roky sú v krivke prežívania a v riziku
> odchodu spojené; ako je definovaný odchod (posledné pozorovanie?) a prečo pásma ODP
> pokrývajú len asi 95 % odchádzajúcich z hárku `Poc_pober_podla_dlzky_poberania`.

> **Ako použiť.** Celý tento súbor vlož do AI spolu s do-filom `03_Export_Web.do`
> a s časťou do-filu reportu, ktorá vyrába hárky `Popisne_statistiky`, `New_*`,
> `Pocet_pober_podla_veku_druhu`, `Pocet_poberatelov_SD_podla_ODP` a
> `Uspora_kratenie_II_pilier`.
>
> Ak do-file nemáš po ruke, povedz AI názvy premenných:
> - identifikátor osoby, mesiac výplaty, druh dávky;
> - výška dávky — vyplácaná, pred znížením za II. pilier a pred krátením pri súbehu;
> - dátum narodenia, pohlavie, ODP;
> - dátum priznania (od kedy sa dávka vypláca), dátum dovŕšenia dôchodkového veku
>   alebo počet vychovaných detí;
> - príznaky krátenia, výsluhového a cudzinového dôchodku.

---

## Úloha

Doplň `03_Export_Web.do` tak, aby do toho istého exportu zapísal nové hárky z tohto
zadania. Spoločné pravidlá sú tie isté ako v
[STATA_EXPORT_PRE_WEB.md](STATA_EXPORT_PRE_WEB.md), časť *Úloha*, body 1 – 6:

- Existujúce hárky nemeň.
- Definície preber z reportu, nové filtre nevymýšľaj.
- Obdobie je 2024, 2025 a 2026 po posledný mesiac dát.
- Dôvernosť: priemer len pri ≥ 10 osobách, percentil len pri ≥ 50 osobách; počty
  sa neskrývajú.
- Kód: hlavička z `*` komentárov (opis, vstupy s typom a rozmerom, výstupy, príklad),
  opisné názvy bez diakritiky, na konci sekcie `assert` z časti *Kontroly*,
  obmedzenia metódy v komentári.
- Formát: prvý riadok je hlavička presne podľa tabuliek nižšie, dlhý formát, eurá na
  2 desatinné miesta.

**Navyše:** každé rozhodnutie, ktoré zadanie necháva na dáta, zapíš ako riadok do
existujúceho hárku `Web_popis` (`harok`, `polozka`, `popis`). Napríklad: či sa dôchodkový
vek rátal s deťmi a z ktorej sumy je kvintil.

---

## Hárok 1 (priorita 1): `Web_uspora_pilier2_mesacne`

**Prečo.** Úspora z krátenia za II. pilier za neúplný rok sa odhaduje takto:

$$\hat U_t = U_t^{I.-m} \cdot \frac{U_{t-1}}{U_{t-1}^{I.-m}}$$

V reporte je úspora len za roky, preto je pomer pre september (1,377) dnes zapísaný
v importe natvrdo. S týmto hárkom ho import vypočíta sám pri každom novom reporte,
zvlášť pre starobný a predčasný dôchodok.

**Riadok** = mesiac × druh.

| stĺpec | typ | význam |
|---|---|---|
| `mesiac` | str | `RRRR-MM`, od `2024-01` po posledný mesiac dát |
| `druh` | str | `sd`, `psd` |
| `pocet_znizenych` | int | poberatelia, ktorým sa v mesiaci znižuje dôchodok za obdobie sporenia v II. pilieri |
| `uspora_eur` | float | súčet znížení v mesiaci (dôchodok bez zníženia − vyplácaný dôchodok), € |

- Populácia a výpočet sú rovnaké ako v hárku `Uspora_kratenie_II_pilier`, len bez
  sčítania cez mesiace. Ak ročný hárok zahŕňa aj inú zložku (napr. 13. dôchodok),
  musí byť aj tu: import overí, že súčet mesiacov sa rovná ročnej úspore v reporte
  (± 0,1 %), a pri nezhode skončí.
- Každý celý rok musí mať všetkých 12 mesiacov.

**Čo urobí web.**
- Pomer na celý rok sa vypočíta z dát (stĺpec *Pomer na celý rok* v tabuľke pod grafom).
- Môže pribudnúť graf mesačnej úspory.
- Pevná hodnota v `KRATENIE_FAKTOR_CELY_ROK` ostane len ako záloha, kým hárok chýba.

Obmedzenie: odhad predpokladá, že zvyšok roka prinesie rovnaký podiel úspory ako
v predošlom roku.

---

## Hárok 2 (priorita 1): `Web_dozitie` — koľko rokov sa poberá dôchodok podľa ODP

**Prečo.** Odpovedá na otázku, ako spolu súvisí dĺžka ODP a doba poberania. Priame
pohľady sú skreslené:

- Bodový graf jednotlivcov sa nedá zverejniť.
- Matica „doba poberania × ODP“ pre odchádzajúcich je skreslená prežívaním:
  - kto odišiel v rokoch 2024 – 2026 po $d$ rokoch, dostal dôchodok okolo roku $2025 - d$;
  - dlhá doba preto znamená starší ročník s inými pravidlami ODP aj inou úmrtnosťou;
  - ide o ten istý problém ako pri zmazanom POMB.

Riešenie je **obdobová úmrtnostná tabuľka poberateľov podľa pásma ODP**: odchody
v danom veku sa delia osobomesiacmi poberania v tom veku. Z nej vyjde, koľko rokov sa
pri dnešnej úmrtnosti priemerne poberá dôchodok v každom pásme ODP.

**Riadok** = rok × pohlavie × vek × pásmo ODP.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | 2024, 2025, 2026 (2026 = január – posledný mesiac dát) |
| `pohlavie` | str | `muzi`, `zeny` |
| `vek` | int | vek v celých rokoch v danom mesiaci, 60 – 99; `100` = 100 a viac |
| `odp_pasmo` | str | `spolu`, `do 30`, `30-34`, `35-39`, `40-44`, `45+` (roky ODP ako v `Pocet_poberatelov_SD_podla_ODP`) |
| `expozicia_mesiace` | int | osobomesiace poberania SD v roku v danom veku |
| `odchody` | int | osoby, ktorým sa v roku natrvalo skončila výplata SD; vek v mesiaci poslednej výplaty |
| `pocet_stav` | int | poberatelia v poslednom mesiaci roka |
| `priemer_eur` | float | priemerný SD k stavu (prázdne pri `pocet_stav` < 10) |

**Populácia.** Poberatelia starobného dôchodku bez cudzinového a výsluhového dôchodku,
ako `celkovy` v `Data_decilove_rozdelenie`. Krátení v nej ostávajú. Kto pracoval aj
v cudzine, má krátke slovenské ODP, hoci pracoval dlho, a skreslil by najnižšie pásma.

**Expozícia.** Každý mesiac poberania sa zapíše do veku, ktorý má osoba v tom mesiaci.
Kto počas roka prekročí narodeniny, prispeje do dvoch vekov.

**Odchod.** Posledný mesiac výplaty, po ktorom už v dátach nie je žiadna výplata SD.
- Posledný mesiac dát sa vynechá v expozícii aj v odchodoch, lebo pri ňom sa ešte nedá
  zistiť, či výplata pokračuje.
- Dáta nemajú dátum úmrtia, preto je odchod náhradou úmrtia. Patrí doň aj pozastavenie
  výplaty a vysťahovanie.

Rozsah: 3 × 2 × 41 × 6 = 1 476 riadkov.

**Čo urobí web.** Import vypočíta tabuľku a v hlavičke funkcie uvedie obmedzenia:

$$m_x = \frac{D_x}{E_x/12},\qquad q_x = \frac{m_x}{1 + m_x/2},\qquad l_{x+1} = l_x(1-q_x),$$
$$L_x = \tfrac12(l_x + l_{x+1}),\qquad L_{100+} = \frac{l_{100}}{m_{100+}},\qquad e_x = \frac{1}{l_x}\sum_{t\ge x} L_t .$$

Grafy v sekcii **Demografia**:

1. **Koľko rokov poberajú dôchodok ľudia s rôzne dlhým ODP** (zoskupené stĺpce).
   - Pásmo ODP na osi, muži a ženy vedľa seba, výška stĺpca = $e_x$ pri dôchodkovom veku.
   - Prepínač „roky poberania / roky poberania na rok ODP“. Dve veličiny inej mierky
     teda nie sú na dvoch osiach.
2. **Miera odchodu podľa veku** s presným menovateľom. Nahradí dnešný odhad v grafe
   *V akom veku poberatelia odchádzajú*.

Obmedzenia:
- $e_x$ je obdobový ukazovateľ: hypotetický ročník s dnešnými mierami, nie skutočná
  budúcnosť žiadneho ročníka.
- Odchod nie je to isté ako úmrtie.
- ODP starších ročníkov môže byť evidované inak (náhradné doby).
- Pásmo ODP súvisí aj s vekom pri odchode a s pohlavím. Rozdiely medzi pásmami preto
  nie sú čistý účinok dĺžky kariéry.

---

## Hárok 3 (priorita 1): `Web_dozitie_kvintil` — žijú ľudia s vyšším dôchodkom dlhšie?

**Prečo.** Ak ľudia s vyšším dôchodkom žijú dlhšie, poberajú ho dlhšie. Priebežný
systém s rovnakými pravidlami potom prerozdeľuje k bohatším. Literatúra:

- Chetty et al. (2016), *JAMA* 315(16), 1750 – 1766;
- Whitehouse & Zaidi (2008), OECD Social, Employment and Migration WP 71;
- Ayuso, Bravo & Holzmann (2017), *Journal of Pension Economics and Finance* 16(1).

Slovenské číslo z vlastných dát RRZ nemáme.

**Riadok** = rok × pohlavie × vek × kvintil. Stĺpce sú rovnaké ako v hárku 2, len
namiesto `odp_pasmo` je `kvintil` s hodnotami `1` – `5` a `spolu`.

**Kvintil.**
- Z **vlastného starobného dôchodku pred krátením pri súbehu**. Ak dáta túto sumu
  nemajú, z celkového dôchodkového príjmu (`celkovy`); ktorú sumu si použil, zapíš
  do `Web_popis`.
- Počíta sa v **januári** daného roka v rámci pohlavia a jednotlivého veku. Starší
  ročníky majú nižší dôchodok a kvintil cez všetky veky by meral vek, nie postavenie.
- Osoba si kvintil drží celý rok. Kto začne poberať počas roka, dostane kvintil podľa
  prvého mesiaca poberania.
- Populácia, expozícia a odchody sú ako v hárku 2.

**Čo urobí web.** Grafy v sekcii **Demografia**:

1. **Žijú ľudia s vyšším dôchodkom dlhšie?** Zoskupené stĺpce: kvintil 1 – 5 na osi,
   muži a ženy, výška stĺpca = $e_{65}$ (roky poberania od 65 rokov).
2. Krivka prežívania $l_x$ pre 1. a 5. kvintil: koľko zo 100 poberateľov vo veku 65 sa
   dožije daného veku.

Obmedzenia:
- Dôchodok je len náhradou celoživotného príjmu.
- Celkový príjem zahŕňa vdovský dôchodok. Ovdovenie zvýši príjem a zároveň súvisí
  s úmrtnosťou — preto je prednosť vlastný dôchodok.
- Pri ženách vlastný dôchodok horšie odráža príjem domácnosti.
- Ide o súvislosť, nie o príčinu.

---

## Hárok 4 (priorita 2): `Web_novi_odstup_dv` a `Web_odchod_rocnik` — kedy ľudia odchádzajú do dôchodku voči svojmu dôchodkovému veku

**Prečo.** Porovná zákonný dôchodkový vek každého človeka (podľa ročníka a počtu
vychovaných detí) s vekom, v ktorom skutočne začal poberať starobný alebo predčasný
dôchodok. Ukáže, koľko ľudí ide do predčasného dôchodku, koľko presne v dôchodkovom
veku a koľko odkladá.

**Dôchodkový vek osoby.**
- Ak dáta majú dátum dovŕšenia dôchodkového veku, použi ho.
- Inak ho dopočítaj z dátumu narodenia a počtu vychovaných detí podľa zákona
  č. 461/2003 Z. z. (rovnako ako tabuľka `parametre`).
- Ak počet detí v dátach nie je, ráta sa s nulou. Pri rodičoch sa tým odstup
  nadhodnotí; zapíš to do `Web_popis`.

**Vek pri odchode** = vek k dátumu, od ktorého sa dávka vypláca (vznik nároku na
výplatu), nie k dátumu rozhodnutia.

### 4a `Web_novi_odstup_dv` — rozdelenie odstupu u novopriznaných

**Riadok** = rok × pohlavie × druh × odstup.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | rok priznania (2026 = január – posledný mesiac) |
| `pohlavie` | str | `muzi`, `zeny` |
| `druh` | str | `sd` (z neaktivity, bez prechodu z PSD a INV), `psd` |
| `odstup_mesiace` | int | vek pri odchode − dôchodkový vek osoby, v mesiacoch; orezané na −36 … 36 (−36 = 36 a viac pred, 36 = 36 a viac po) |
| `pocet` | int | počet |

Populácia sú novopriznaní ako v hárkoch `New_SD` a `New_PSD` (Novopriznané).

### 4b `Web_odchod_rocnik` — zákonný a skutočný vek podľa ročníka

**Riadok** = ročník × pohlavie.

| stĺpec | typ | význam |
|---|---|---|
| `rocnik` | int | rok narodenia, 1950 – 1966 |
| `pohlavie` | str | `muzi`, `zeny` |
| `kompletny` | int | 1, ak celý ročník dosiahol dôchodkový vek aspoň 36 mesiacov pred posledným mesiacom dát; inak 0 |
| `pocet` | int | osoby ročníka, ktoré v poslednom mesiaci dát poberajú SD alebo PSD, **bez** tých, ktorých prvý SD vznikol prechodom z invalidného dôchodku |
| `pocet_psd` | int | z nich prvý dôchodok predčasný |
| `pocet_v_dv` | int | prvý dôchodok starobný v odstupe najviac 2 mesiace po dôchodkovom veku, **vrátane záporného odstupu** (pozri nižšie) |
| `pocet_odklad` | int | prvý dôchodok starobný 3 a viac mesiacov po dôchodkovom veku |
| `pocet_z_inv` | int | osoby ročníka, ktorých prvý SD vznikol prechodom z invalidného dôchodku; nie sú v `pocet` ani v priemeroch a percentiloch |
| `priemer_dv_mesiace` | float | priemerný zákonný dôchodkový vek osôb, v mesiacoch |
| `priemer_vek_mesiace` | float | priemerný vek pri prvom priznaní SD alebo PSD, v mesiacoch |
| `p10_odstup` … `p90_odstup` | float | percentily odstupu v mesiacoch (p10, p25, p50, p75, p90; prázdne pri `pocet` < 50) |

„Prvý dôchodok“ je prvé priznanie zo starobných dôchodkov, teda PSD, ak ho osoba
mala, inak SD.

- **Prechod z invalidného dôchodku** sa nepočíta: invalidný dôchodok sa v dôchodkovom
  veku mení na starobný automaticky, takže by mechanicky nafúkol skupinu „presne
  v dôchodkovom veku“. Tieto osoby sú len v `pocet_z_inv`.
- **SD so záporným odstupom** patrí do `pocet_v_dv`. Vzniká, keď je dôchodkový vek
  odhadnutý vyššie, než naozaj bol (chýbajúci počet detí). Ich počet zapíš do
  `Web_popis`; ak je ich veľa, graf by bez počtu detí klamal a treba ich doplniť.

**Čo urobí web.** Grafy v sekcii **Demografia**:

1. **Kedy ľudia odchádzajú do dôchodku voči svojmu dôchodkovému veku.**
   - Stĺpce podľa odstupu v mesiacoch: predčasný naľavo od nuly, starobný napravo.
   - Posuvník po rokoch priznania, muži a ženy zvlášť.
2. **Zákonný a skutočný vek odchodu podľa ročníka.**
   - Dve čiary v rokoch (zákonný vek a medián skutočného veku), muži a ženy.
   - Ročníky s `kompletny = 0` budú označené ako neúplné.

Obmedzenia:
- 4b stojí na dnešných poberateľoch. Zo starších ročníkov chýbajú tí, čo už zomreli;
  ak predčasní dôchodcovia zomierajú skôr, podiel PSD sa podhodnotí.
- Mladšie ročníky ešte neodišli celé — kto odkladá, v dátach ešte nie je.
- Bez počtu detí je dôchodkový vek rodičov nadhodnotený (pozri vyššie).
- Bez prechodov z invalidného dôchodku ukazuje graf len tých, ktorí o odchode
  rozhodovali sami; podiel invalidných k ročníku ukáže `pocet_z_inv`.

---

## Hárok 5 (priorita 2): `Web_percentily_vek1` — po jednotlivých rokoch veku a pohlaví

**Prečo.**
- Boxploty po jednotlivých rokoch veku (zadané v dávke 18).
- Graf *Sólo poberatelia ubúdajú s vekom* po rokoch veku a zvlášť pre mužov a ženy.
  Dnes je len po šiestich skupinách a bez pohlavia.

**Riadok** = rok × dôchodok × pohlavie × vek.

| stĺpec | typ | význam |
|---|---|---|
| `rok`, `stav` | int | ako vo `Web_percentily` |
| `dochodok` | str | `celkovy`, `sd_vsetci`, `sd_realny`, `sd_solo` (číselník z `Web_percentily`) |
| `pohlavie` | str | `spolu`, `muzi`, `zeny` |
| `vek` | int | 60 – 99; `100` = 100 a viac |
| `pocet` | int | počet |
| `priemer` | float | € (prázdne pri `pocet` < 10) |
| `p05`, `p10`, `p25`, `p50`, `p75`, `p90`, `p95` | float | € (prázdne pri `pocet` < 50) |

Rozsah: 3 × 4 × 3 × 41 = 1 476 riadkov.

---

## Hárok 6 (priorita 3): `Web_vdovstvo` — vek pri ovdovení

**Riadok** = rok × pohlavie × veková skupina.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | rok priznania vdovského/vdoveckého dôchodku |
| `pohlavie` | str | `muzi` (vdovci), `zeny` (vdovy) |
| `vek_skupina` | str | `do 40`, `40-44`, …, `80-84`, `85+` |
| `pocet` | int | novopriznané vdovské a vdovecké dôchodky (definícia `New_VD`, Novopriznané) |
| `priemer_eur` | float | priemerná výška pri priznaní (prázdne pri `pocet` < 10) |
| `pocet_s_vlastnym` | int | z nich osoby, ktoré v mesiaci priznania poberajú aj SD, PSD alebo INV |

**Čo urobí web.** Vek pri ovdovení pre vdovcov a vdovy a podiel tých, ktorým sa vdovský
dôchodok hneď kráti. Graf vysvetlí, prečo je 74 % vdovských dôchodkov krátených.

---

## Voliteľné

- **Matica doba poberania × ODP pre odchádzajúcich.** Rok × pohlavie × pásmo ODP ×
  roky poberania (pásma po 5 rokoch, 30+) → `pocet`. Len ako doplnok k hárku 2,
  s výhradou výberu.
- **Mesačné starnutie stavu.** Mesiac × pohlavie → počet poberateľov SD, priemerný
  vek, počet 80+ a 90+.
- **Poistenci podľa veku a pohlavia**, ak ich RRZ má od Sociálnej poisťovne. Dali by
  pomer poberateľov a poistencov. Zo ŠÚ SR ich brať nemožno: web stojí len na dátach SP.

---

## Kontroly (`assert` v do-file)

1. **`Web_uspora_pilier2_mesacne`**
   - Súčet `uspora_eur` cez mesiace roka sa rovná `Uspora_kratenie_II_pilier`
     (± 0,1 %), zvlášť pre SD a PSD.
   - Každý celý rok má 12 mesiacov.
2. **`Web_dozitie`**
   - Súčet cez pásma ODP sa rovná riadku `spolu`, pri expozícii aj odchodoch.
   - `odchody` ≤ `expozicia_mesiace`.
   - `expozicia_mesiace / 12` za rok leží medzi najmenším a najväčším mesačným stavom.
   - Odchody spolu ≤ odchody zo SD v `Pocet_pober_podla_veku_druhu`.
3. **`Web_dozitie_kvintil`**
   - Súčet cez kvintily sa rovná riadku `spolu`.
   - Riadok `spolu` sa rovná riadku `spolu` vo `Web_dozitie`.
   - V každom veku a pohlaví má každý kvintil v januári 20 % ± 1 b. osôb.
4. **`Web_novi_odstup_dv`**
   - Súčet cez odstup sa rovná `New_SD` a `New_PSD` (Novopriznané) za rok.
   - `psd` má odstup < 0.
5. **`Web_odchod_rocnik`**
   - `pocet_psd` + `pocet_v_dv` + `pocet_odklad` = `pocet` (prechody z INV sú mimo).
   - Percentily sú neklesajúce.
6. **`Web_percentily_vek1`**
   - Percentily sú neklesajúce.
   - Muži + ženy = spolu.
   - Súčet cez veky sedí na `Web_percentily` bez osôb pod 60 rokov.
7. **`Web_vdovstvo`**
   - Súčet sa rovná `New_VD` (Novopriznané) za rok.
   - `pocet_s_vlastnym` ≤ `pocet`.

Výťah (`tools/extract_rrz_web.py`) navyše overí hlavičky, dôvernosť, súčty pásiem
a kvintilov a úplnosť mesiacov. Zhodu s reportom overí import.

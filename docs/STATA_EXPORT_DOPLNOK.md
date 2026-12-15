# Zadanie pre AI: doplnkový export zo Staty pre web (dávka 19)

> **Stav (12/2026):** zadané, nedodané. Nadväzuje na `03_Export_Web.do`
> ([STATA_EXPORT_PRE_WEB.md](STATA_EXPORT_PRE_WEB.md)) a na presné prechody
> ([STATA_EXPORT_PRECHODY.md](STATA_EXPORT_PRECHODY.md)). Hárky sú zoradené podľa
> priority; každý sa dá dodať samostatne.

> **Ako použiť.** Celý tento súbor vlož do AI spolu s do-filom `03_Export_Web.do`
> a s časťou do-filu reportu, ktorá vyrába hárky `Popisne_statistiky`, `New_*`,
> `Pocet_pober_podla_veku_druhu`, `Pocet_poberatelov_SD_podla_ODP` a
> `Uspora_kratenie_II_pilier`. Ak do-file nemáš po ruke, povedz AI názvy premenných:
> identifikátor osoby, mesiac výplaty, druh dávky, výška dávky (vyplácaná a pred
> znížením za II. pilier), dátum narodenia, pohlavie, ODP, dátum priznania, počet
> vychovaných detí (ak je), príznaky krátenia, výsluhového a cudzinového dôchodku.

---

## Úloha

Doplň `03_Export_Web.do` tak, aby do toho istého exportu zapísal nové hárky z tohto
zadania. Spoločné pravidlá sú tie isté ako v
[STATA_EXPORT_PRE_WEB.md](STATA_EXPORT_PRE_WEB.md), časť *Úloha*, body 1 – 6:

- **Existujúce hárky nemeň.**
- **Definície preber z reportu.** Nové filtre nevymýšľaj.
- **Obdobie** je 2024, 2025 a 2026 po posledný mesiac v dátach.
- **Dôvernosť** (repozitár je verejný):
  - priemer len pri ≥ 10 osobách;
  - percentil len pri ≥ 50 osobách;
  - počty sa neskrývajú.
- **Kód:**
  - hlavička z `*` komentárov (opis, vstupy s typom a rozmerom, výstupy, príklad);
  - opisné názvy premenných bez diakritiky;
  - na konci sekcie `assert` z časti *Kontroly*;
  - obmedzenia metódy v komentári.
- **Formát hárku:**
  - prvý riadok je hlavička, bez zlúčených buniek;
  - dlhý formát;
  - eurá na 2 desatinné miesta.

---

## Hárok 1 (priorita 1): `Web_uspora_pilier2_mesacne`

**Prečo.** Odhad úspory za celý rok 2026 dnes stojí na koeficiente 1,377 =
$U_{2025} / U_{2025}^{I.-IX.}$. Ten je zapísaný v importe natvrdo, lebo v reporte je
úspora len za roky. S mesačnými údajmi sa koeficient vypočíta z dát a web ukáže aj
mesačný priebeh.

**Riadok** = mesiac × druh.

| stĺpec | typ | význam |
|---|---|---|
| `mesiac` | str | `RRRR-MM`, od `2024-01` po posledný mesiac dát |
| `druh` | str | `sd`, `psd` |
| `pocet_znizenych` | int | poberatelia, ktorým sa v mesiaci znižuje dôchodok za obdobie sporenia v II. pilieri |
| `uspora_eur` | float | súčet znížení v mesiaci (dôchodok bez zníženia − vyplácaný dôchodok), € |

Populácia a výpočet sú tie isté ako v hárku `Uspora_kratenie_II_pilier`, len sa
nesčítajú cez mesiace. Ak ročný hárok obsahuje aj inú zložku (napríklad 13. dôchodok),
daj ju do samostatného stĺpca `uspora_ine_eur`.

**Čo urobí web.** Odhad 2026 bude
$\hat U_{2026} = U_{2026}^{I.-m} \cdot U_{2025} / U_{2025}^{I.-m}$
s pomerom z dát. Pribudne aj graf mesačnej úspory.

Obmedzenie: odhad predpokladá, že sa profil roka 2026 zhoduje s rokom 2025.
Pomer pre SD a PSD bude zvlášť, nie spoločný ako dnes.

---

## Hárok 2 (priorita 1): `Web_dozitie` — expozícia a odchody podľa veku a ODP

**Prečo.** Chceli sme vidieť, ako spolu súvisí doba poberania a ODP. Priamo z dát to
ukázať nejde:

- **Bodový graf jednotlivcov** sa nedá zverejniť (mikrodáta) a pri 1,1 mil. osôb
  by sa body zliali.
- **Matica dĺžka poberania × ODP pre odchádzajúcich** je skreslená. Kto odišiel
  v rokoch 2024 – 2026 po $d$ rokoch poberania, dostal dôchodok približne v roku
  $2025 - d$. Dlhá doba poberania teda znamená starší ročník s inými pravidlami
  ODP aj inou úmrtnosťou. Ide o ten istý problém prežívania ako pri zmazanom POMB.

Správne meradlo je **obdobová úmrtnostná tabuľka poberateľov podľa pásma ODP**.
Odchody v danom veku sa delia osobomesiacmi poberania v tom veku. Výsledok je
očakávaná doba poberania pri dôchodkovom veku $e_x$ pre každé pásmo ODP.

**Riadok** = rok × pohlavie × vek × pásmo ODP.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | 2024, 2025, 2026 (2026 = január – posledný mesiac dát) |
| `pohlavie` | str | `muzi`, `zeny` |
| `vek` | int | vek v celých rokoch v danom mesiaci, 60 – 99; `100` znamená 100 a viac |
| `odp_pasmo` | str | `spolu`, `do 30`, `30-34`, `35-39`, `40-44`, `45+` (roky ODP rovnako ako v `Pocet_poberatelov_SD_podla_ODP`) |
| `expozicia_mesiace` | int | osobomesiace poberania SD v roku v danom veku |
| `odchody` | int | osoby, ktorým sa v roku natrvalo skončila výplata SD; vek v mesiaci poslednej výplaty |
| `pocet_stav` | int | poberatelia v poslednom mesiaci roka (na kontrolu) |
| `priemer_eur` | float | priemerný starobný dôchodok v bunke k stavu (prázdne pri `pocet_stav` < 10) |

**Populácia.** Poberatelia starobného dôchodku bez cudzinového a výsluhového dôchodku,
ako `celkovy` v `Data_decilove_rozdelenie`. Krátení v populácii zostávajú. Kto má časť
kariéry v cudzine, má krátke slovenské ODP, hoci pracoval dlho, a skreslil by
najnižšie pásma.

**Expozícia.** Každý mesiac, v ktorom osoba poberá SD, sa zapíše do veku, ktorý
v tom mesiaci má. Kto prekročí narodeniny, prispeje do dvoch vekov.

**Odchod.** Posledný mesiac výplaty, po ktorom už v dátach nie je žiadna výplata SD.

- Posledný mesiac dát sa vynechá v expozícii aj v odchodoch. Ešte sa nedá zistiť,
  či výplata pokračuje.
- Dáta nemajú dátum úmrtia, preto je odchod náhrada úmrtia. Patrí doň aj pozastavenie
  výplaty a vysťahovanie. Obmedzenie uveď v komentári.

Rozsah: 3 roky × 2 pohlavia × 41 vekov × 6 pásiem = 1 476 riadkov.

**Čo urobí web** (v importe, s hlavičkou a obmedzeniami):

$$m_x = \frac{D_x}{E_x/12},\qquad q_x = \frac{m_x}{1 + m_x/2},\qquad l_{x+1} = l_x(1-q_x),$$
$$L_x = \tfrac12(l_x + l_{x+1}),\qquad L_{100+} = l_{100}/m_{100+},\qquad e_x = \frac{1}{l_x}\sum_{t\ge x} L_t .$$

Grafy, ktoré z toho vzniknú:

1. **Očakávaná doba poberania podľa ODP.** Bodový graf: pásmo ODP na zvislej osi,
   roky na vodorovnej. Pre každé pásmo dva body, muži a ženy. Na tej istej osi
   (roky) aj stred pásma ODP, teda „roky platenia vs. roky poberania“. Os je jedna,
   obe veličiny sú v rokoch.
2. **Pomer rokov poberania k rokom poistenia** podľa pásma ODP. Ukazuje, kde systém
   prerozdeľuje.
3. **Miera odchodu podľa veku** s presným menovateľom (osobomesiace). Nahradí dnešný
   odhad v *V akom veku poberatelia odchádzajú*, ktorý expozíciu nemá.

Obmedzenia:

- $e_x$ je obdobový ukazovateľ. Opisuje hypotetický ročník s dnešnými mierami, nie
  skutočnú budúcnosť žiadneho ročníka.
- Odchod nie je to isté ako úmrtie.
- ODP starších ročníkov môže byť evidované inak (náhradné doby). Pásmo ODP preto nie
  je čistý ukazovateľ kariéry.

---

## Hárok 3 (priorita 2): `Web_dozitie_kvintil` — úmrtnosť podľa výšky dôchodku

**Prečo.** Ak ľudia s vyšším dôchodkom žijú dlhšie, poberajú ho dlhšie. Priebežný
systém s rovnakými pravidlami potom prerozdeľuje k bohatším. Literatúra:

- Chetty et al. (2016), *JAMA* 315(16);
- Whitehouse & Zaidi (2008), OECD SEM WP 71;
- Ayuso, Bravo & Holzmann (2017), *Journal of Pension Economics and Finance*.

Slovenské číslo z vlastných dát RRZ nemáme.

**Riadok** = rok × pohlavie × vek × kvintil. Stĺpce sú ako v hárku 2, len namiesto
`odp_pasmo` je `kvintil` s hodnotami `1` – `5` a `spolu`.

- **Kvintil.** Celkový dôchodkový príjem (`celkovy`) v **januári** daného roka, rátaný
  v rámci pohlavia a jednotlivého veku. V rámci veku preto, lebo starší ročníky majú
  nižší dôchodok a kvintil cez všetky veky by meral vek, nie postavenie. Osoba si
  kvintil drží celý rok.
- **Populácia.** Ako v hárku 2. Prichádzajúci počas roka dostanú kvintil podľa prvého
  mesiaca poberania.

**Čo urobí web.** Grafy:

- $e_{65}$ podľa kvintilu, muži a ženy;
- miera odchodu podľa veku pre 1. a 5. kvintil.

Obmedzenia:

- Celkový príjem zahŕňa vdovský dôchodok. Ovdovenie zvýši príjem a zároveň súvisí
  s úmrtnosťou.
- Pri ženách vlastný dôchodok slabšie odráža celoživotný príjem domácnosti.
- Ak dáta majú vlastný SD pred krátením, pridaj druhú verziu hárku s kvintilom
  podľa neho: `Web_dozitie_kvintil_sd`.

---

## Hárok 4 (priorita 2): `Web_percentily_vek1` — po jednotlivých rokoch veku a pohlaví

**Prečo.** Boxploty po jednotlivých rokoch veku boli zadané v dávke 18. Ten istý
hárok dá aj počet a priemer v troch definíciách podľa veku a pohlavia. Tak sa ukáže,
kde sa definície rozchádzajú (vdovstvo vo vyššom veku) a ako sa s vekom mení rozdiel
medzi mužmi a ženami.

**Riadok** = rok × dôchodok × pohlavie × vek.

| stĺpec | typ | význam |
|---|---|---|
| `rok`, `stav` | int | ako vo `Web_percentily` |
| `dochodok` | str | `celkovy`, `sd_vsetci`, `sd_realny`, `sd_solo` (číselník z `Web_percentily`) |
| `pohlavie` | str | `spolu`, `muzi`, `zeny` |
| `vek` | int | 60 – 99; `100` znamená 100 a viac |
| `pocet` | int | počet |
| `priemer` | float | € (prázdne pri `pocet` < 10) |
| `p05`, `p10`, `p25`, `p50`, `p75`, `p90`, `p95` | float | € (prázdne pri `pocet` < 50) |

Rozsah: 3 × 4 × 3 × 41 = 1 476 riadkov.

**Čo urobí web.**

- *Rozptyl dôchodkov*: boxplot po jednotlivých rokoch veku.
- *Definície dôchodku*: graf *Sólo poberatelia ubúdajú s vekom* po jednotlivých
  rokoch veku a zvlášť pre mužov a ženy. Dnes je len po šiestich vekových skupinách
  a bez pohlavia.
- Priemer v troch definíciách podľa veku ako čiary.

---

## Hárok 5 (priorita 2): `Web_novi_odstup_dv` — kedy ľudia odchádzajú do dôchodku

**Prečo.** Spojí demografiu (dôchodkový vek podľa ročníka a detí, `par_dochodkovy_vek`)
so správaním. Ukáže, koľko ľudí ide do predčasného dôchodku, koľko presne v dôchodkovom
veku a koľko odkladá. Nových predčasných dôchodkov bolo vo februári – decembri 2024
39 tis., v roku 2025 11 tis. a v januári – septembri 2026 5 tis. (hárky `New_*`).
Graf ukáže, či títo ľudia odchádzajú v dôchodkovom veku, alebo neskôr.

**Riadok** = rok × pohlavie × druh × odstup.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | rok priznania (2026 = január – posledný mesiac) |
| `pohlavie` | str | `muzi`, `zeny` |
| `druh` | str | `sd` (z neaktivity, bez prechodu z PSD a INV), `psd` |
| `odstup_mesiace` | int | vek pri priznaní − dôchodkový vek osoby, v mesiacoch; orezané na −36 … 36 (36 = „36 a viac“) |
| `pocet` | int | počet |

**Dôchodkový vek osoby.** Ak je v dátach dátum dovŕšenia dôchodkového veku, použi ho.
Inak ho dopočítaj z dátumu narodenia a počtu vychovaných detí podľa zákona
č. 461/2003 Z. z. (tabuľka `par_dochodkovy_vek`). Ak počet detí v dátach nie je, ráta
sa s nulou. Pri ženách sa potom odstup nadhodnotí; uveď to v komentári a v stĺpci
`deti_v_datach` (`ano`/`nie`).

**Kontrola.** Súčet cez odstup = počet novopriznaných v hárkoch `New_SD` a `New_PSD`
(Novopriznané) za rok.

---

## Hárok 6 (priorita 3): `Web_vdovstvo` — vek pri ovdovení

**Riadok** = rok × pohlavie × veková skupina.

| stĺpec | typ | význam |
|---|---|---|
| `rok` | int | rok priznania vdovského/vdoveckého dôchodku |
| `pohlavie` | str | `muzi` (vdovci), `zeny` (vdovy) |
| `vek_skupina` | str | `do 40`, `40-44`, …, `80-84`, `85+` |
| `pocet` | int | novopriznané vdovské a vdovecké dôchodky (definícia `New_VD`, Novopriznané) |
| `priemer_eur` | float | priemerná výška pri priznaní (prázdne pri < 10) |
| `pocet_s_vlastnym` | int | z nich osoby, ktoré v mesiaci priznania poberajú aj SD, PSD alebo INV |

**Čo urobí web.** Pyramída veku pri ovdovení (vdovci vs. vdovy) a podiel tých, ktorým
sa hneď kráti. Vysvetlí, prečo je 74 % vdovských dôchodkov krátených.

---

## Voliteľné

- `Web_doba_odp_odchadzajuci`: rok × pohlavie × pásmo ODP × roky poberania (pásma po
  5 rokoch, 30+) → `pocet`. Popisná matica, len ako doplnok k hárku 2. Na webe by bola
  s výhradou výberu, ktorý je opísaný vyššie.
- `Web_starnutie_mesacne`: mesiac × pohlavie → počet poberateľov SD, priemerný vek,
  počet 80+ a 90+. Ročne sa to dá spočítať už dnes z `rrz_vek_druh.csv`; mesačné
  údaje by pridali len hladší rad.
- Poistenci podľa veku a pohlavia, ak ich má RRZ od Sociálnej poisťovne. Dali by pomer
  poberateľov a poistencov. Z ŠÚ SR ich brať nemožno: web stojí len na dátach SP.

## Zo zoznamu dávky 18 vypadáva

- **Kategórie poberateľov (reálny, krátený, s výsluhovým, s cudzinovým) podľa veku
  a druhu.**
  - Pri všetkých druhoch okrem starobného a vdovského je mimo reálneho vymedzenia do
    10 % poberateľov a vekový rozklad nič nové neukáže.
  - Pri starobnom je to, čo sa s vekom mení (sólo vs. s ďalším dôchodkom), už vidno
    z dnešných dát.
  - Zvyšok pokryje hárok 4.
- **Matica dĺžka poberania × ODP.** Nahrádza ju hárok 2 (dôvody sú tam).

---

## Kontroly (`assert` v do-file)

1. `Web_uspora_pilier2_mesacne`:
   - súčet `uspora_eur` cez mesiace roka = `Uspora_kratenie_II_pilier` (± 1 €),
     za 2024, 2025 a 2026 (I. – posledný mesiac);
   - zvlášť pre SD a PSD.
2. `Web_dozitie`:
   - súčet cez pásma ODP = riadok `spolu`, pri expozícii aj odchodoch;
   - súčet `pocet_stav` (spolu, cez veky ≥ 60) ≤ `pocet` pre `celkovy` vo `Web_percentily`;
   - `expozicia_mesiace / 12` za rok leží medzi najmenším a najväčším mesačným stavom;
   - odchody spolu ≤ odchody zo SD v `Pocet_pober_podla_veku_druhu`.
3. `Web_dozitie_kvintil`: súčet cez kvintily = riadok `spolu` = riadok `spolu`
   v `Web_dozitie`.
4. `Web_percentily_vek1`:
   - percentily sú neklesajúce;
   - muži + ženy = spolu;
   - súčet cez veky zodpovedá `Web_percentily` (veková skupina `spolu`) bez osôb
     pod 60 rokov.
5. `Web_novi_odstup_dv`: súčet = `New_SD` + `New_PSD` (Novopriznané) za rok.
6. `Web_vdovstvo`: súčet = `New_VD` (Novopriznané) za rok.

# Zadanie pre AI: presné prechody medzi druhmi dôchodku (hárok `Web_prechody`)

> **Stav (12/2026):** dodané (export z 10. 12. 2026) a zapojené — hárky
> `Web_prechody` a `Web_prechodni` sú vo výťahu `data/zdroj/RRZ_web_agregaty.xlsx`,
> import z nich vyrába `data/rrz_prechody.csv` a `data/rrz_prechodni.csv`. Dáta nemajú
> dátum úmrtia, preto zostal stav `odchod`. Kontroly 1, 2 a 4 (horná hranica) sedia;
> pri kontrole 3 má obdobie 12/2025 → 09/2026 o 62 starobných a 51 vdovských príchodov
> viac než súčet `New_*` a sirotský sa líši (osoby vs. dávky), import to vypisuje.

> **Ako použiť.** Celý tento súbor vlož do AI spolu s do-filom `03_Export_Web.do`
> a s časťou do-filu reportu, ktorá vyrába hárky `New_*` a
> `Poc_davok_podla_druhu_doch_mes`. Tam je určené, kto v mesiaci poberá ktorý druh
> dôchodku, a tam je aj identifikátor osoby. Ak do-file nemáš po ruke, povedz AI
> názvy svojich premenných: identifikátor osoby, mesiac výplaty, druh dávky a
> dátum úmrtia, ak ho dáta majú.

---

## Prečo to treba

Prúdový diagram *Kto sa kam presunul* na webe dnes stojí na mesačných agregátoch
reportu. Prílev je súčet hárkov `New_*`, odchody sú dopočítané zo zmeny stavu a tí,
čo zostali, sú zvyšok:

$$\text{zostali} = S_{\text{koniec}} - \sum_m \text{prílev}_m$$

Z agregátov sa nedá zistiť, koľko z tých, čo počas obdobia prišli, v tom istom
období aj odišli (napr. predčasný v marci → starobný v novembri). Taký človek je
v príleve aj v odchodoch, takže zvyšok je len **spodná hranica**. Pri predčasnom
dôchodku v roku 2024 vychádza −252, za celé obdobie −31 414 a pri sirotskom za celé
obdobie −582, preto tam diagram prúd „zostali“ nemá.

Presne sa to dá zistiť len z individuálnych dát: **porovnať stav každej osoby
v prvom a v poslednom mesiaci obdobia**.

---

## Úloha

Doplň môj do-file `03_Export_Web.do` tak, aby do exportu pre web zapísal nový hárok
**`Web_prechody`**: maticu prechodov osôb medzi stavom v mesiaci $t_0$ a stavom
v mesiaci $t_1$ pre štyri obdobia. Ak to pôjde, pridaj aj voliteľný hárok
**`Web_prechodni`**.

Pravidlá:

1. **Existujúce hárky nemeň** (názvy, hlavičky, rozloženie). Platí zoznam
   v `docs/STATA_EXPORT_PRE_WEB.md`, časť *Hárky, ktoré sa nesmú zmeniť*.
2. **Rovnaké definície ako report.** „Osoba poberá druh v mesiaci“ určuj presne
   tak ako blok, ktorý vyrába `Poc_davok_podla_druhu_doch_mes` a `New_*` (noví =
   v mesiaci poberá, v predošlom mesiaci nepoberal). Rovnaká populácia — všetci
   poberatelia, nie reálne vymedzenie. Rovnaký identifikátor osoby. Nevymýšľaj
   nové filtre.
3. **Jednotka je osoba × druh**: osoba buď druh v mesiaci poberá, alebo nie. Kto
   poberá dva sirotské dôchodky (po oboch rodičoch), je v sirotskom raz.
4. **Dôvernosť.** Ide len o počty osôb a neskrývajú sa, rovnako ako v hárkoch
   `New_*`. Nič iné (sumy, veky) sa do hárku nedáva.
5. **Požiadavky na kód.**
   - Každý nový `program` aj ucelená sekcia má hlavičku z `*` komentárov: opis,
     vstupy (premenné, typ, rozmer), výstupy a príklad.
   - Názvy premenných opisné (`stav_od`, nie `x1`), bez diakritiky.
   - Na koniec sekcie kontrolné `assert` z časti *Kontroly*. Pri zlyhaní má
     do-file skončiť, nie ticho zapísať zlé čísla.
   - V komentári uveď obmedzenia metódy (časť *Obmedzenia*).
6. **Formát.** Prvý riadok hárku je hlavička s presnými názvami stĺpcov nižšie,
   bez nadpisu a zlúčených buniek. Dlhý formát, riadky zoradené podľa poradia
   stĺpcov.

---

## Obdobia

| `obdobie` | `mesiac_od` ($t_0$) | `mesiac_do` ($t_1$) |
|---|---|---|
| `2024` | 202401 | 202412 |
| `2025` | 202412 | 202512 |
| `2026` | 202512 | posledný mesiac v dátach (dnes 202609) |
| `spolu` | 202401 | posledný mesiac v dátach |

Posledný rok a mesiac ber z tých istých lokálov, ktoré do-file zapisuje do hárku
`stata_udaje` („Posledný rok dát“, „Posledný mesiac dát“). Keď posledný mesiac
bude december, obdobie sa stále volá podľa roka (`2026`).

---

## Skupiny a stavy

Vdovský a sirotský dôchodok sa poberá **popri** vlastnom dôchodku, nie namiesto
neho. Osoba sa preto zaraďuje v troch skupinách nezávisle:

| `skupina` | stavy v $t_0$ (`stav_od`) | stavy v $t_1$ (`stav_do`) |
|---|---|---|
| `vlastny` | `bez`, `sd`, `psd`, `inv_do70`, `inv_nad70` | `sd`, `psd`, `inv_do70`, `inv_nad70`, `odchod` |
| `vd` | `bez`, `vd` | `vd`, `odchod` |
| `sir` | `bez`, `sir` | `sir`, `odchod` |

- `sd` starobný, `psd` predčasný starobný, `inv_do70` / `inv_nad70` invalidný do /
  nad 70 %, `vd` vdovský/vdovecký, `sir` sirotský.
- **`bez`** = v $t_0$ osoba v tejto skupine nič nepoberala (pri `vd` a `sir` môže
  mať vlastný dôchodok).
- **`odchod`** = v $t_1$ osoba v tejto skupine nič nepoberá (úmrtie, zánik nároku,
  prerušenie výplaty práve v mesiaci $t_1$).
- **Ak dáta majú dátum úmrtia**, namiesto `odchod` rozlíš **`umrtie`** (zomrel
  v mesiaci $t_0 + 1$ až $t_1$) a **`zanik`** (ostatné). Ak ho nemajú, nechaj
  `odchod` a do komentára napíš, že rozlíšenie chýba.
- Riadky `bez` → `odchod` (`umrtie`, `zanik`) sa nezapisujú: taká osoba nebola
  v stave ani na začiatku, ani na konci (patrí do `Web_prechodni`).
- Vlastné dôchodky sa navzájom vylučujú. Ak má osoba v jednom mesiaci dva
  (napr. `sd` aj `inv_do70`), do-file vypíše ich počet a zaradí osobu podľa
  poradia `sd` > `psd` > `inv_nad70` > `inv_do70`.

**Ktoré prechody sú možné.** Podľa hárkov `New_*`: `psd` → `sd`, `inv_*` → `sd`,
`inv_*` → `psd` a `inv_do70` ↔ `inv_nad70`. Prechody `sd` → iný vlastný druh a
`psd` → `inv_*` by mali byť nulové. Ak sa objavia, **nezahadzuj ich**: zapíš ich
do hárku a vypíš ich počet do logu.

---

## Hárok `Web_prechody`

**Riadok** = obdobie × skupina × stav na začiatku × stav na konci. Zapisujú sa len
kombinácie s `pocet` > 0.

| stĺpec | typ | význam |
|---|---|---|
| `obdobie` | str | `2024`, `2025`, `2026`, `spolu` |
| `mesiac_od` | int | RRRRMM mesiaca $t_0$ |
| `mesiac_do` | int | RRRRMM mesiaca $t_1$ |
| `skupina` | str | `vlastny`, `vd`, `sir` |
| `stav_od` | str | stav v $t_0$ podľa tabuľky vyššie |
| `stav_do` | str | stav v $t_1$ podľa tabuľky vyššie |
| `pocet` | int | počet osôb |

Spolu asi 25 – 31 riadkov na obdobie, 100 – 125 riadkov celkom.

**Príklad riadkov** (čísla sú vymyslené):

```
obdobie,mesiac_od,mesiac_do,skupina,stav_od,stav_do,pocet
2025,202412,202512,vlastny,bez,psd,9100
2025,202412,202512,vlastny,psd,psd,21500
2025,202412,202512,vlastny,psd,sd,17200
2025,202412,202512,vlastny,sd,sd,1071500
2025,202412,202512,vlastny,sd,umrtie,42200
2025,202412,202512,vd,vd,vd,323300
```

---

## Voliteľný hárok `Web_prechodni`

Kto druh poberal **len medzi** $t_0$ a $t_1$: aspoň v jednom mesiaci $m$,
$t_0 < m < t_1$, ale ani v $t_0$, ani v $t_1$. V matici nie je, ale web ho uvedie
v poznámke („za rok 2024 prešlo predčasným len počas roka X ľudí“).

| stĺpec | typ | význam |
|---|---|---|
| `obdobie`, `mesiac_od`, `mesiac_do` | | ako vyššie |
| `druh` | str | `sd`, `psd`, `inv_do70`, `inv_nad70`, `vd`, `sir` |
| `pocet` | int | počet osôb |

---

## Nápoveda pre Statu

Potrebný je panel osoba × mesiac. Ak ho do-file v tomto tvare nemá, postav ho
z rovnakých údajov, z ktorých vznikajú `New_*` (tam sa už porovnáva mesiac
s predošlým). Názvy premenných nižšie sú zástupné, prispôsob ich.

```stata
* ---------------------------------------------------------------------------
* prechody_obdobie
* Opis:     Matica prechodov osob medzi stavom v mesiaci t0 a v mesiaci t1.
*           Osoba sa zaradi nezavisle v skupine vlastny (sd/psd/inv_do70/
*           inv_nad70), vd a sir.
* Vstupy:   v pamati panel osoba x mesiac, N riadkov (riadok = osoba, ktora
*           v mesiaci pobera aspon jednu davku):
*             id_osoby       long  pseudonym osoby
*             mesiac         int   %tm, mesiac vyplaty
*             vlastny_druh   str   "sd" / "psd" / "inv_do70" / "inv_nad70" / ""
*             pobera_vd      byte  1 = v mesiaci poberal vdovsky/vdovecky
*             pobera_sir     byte  1 = v mesiaci poberal sirotsky
*             zomrel_mesiac  int   %tm, mesiac umrtia (missing = nezomrel);
*                                  nepovinne, konstantne v ramci osoby
*           volby: t0, t1 (int, %tm), obdobie (str), subor (cesta k tempfile)
* Vystupy:  subor s premennymi obdobie mesiac_od mesiac_do skupina stav_od
*           stav_do pocet (riadok = kombinacia s pocet > 0)
* Priklad:  tempfile p2025
*           prechody_obdobie, t0(`=tm(2024m12)') t1(`=tm(2025m12)') ///
*               obdobie("2025") subor("`p2025'")
* Obmedzenie: porovnava len dva mesiace. Kto prisiel aj odisiel medzi nimi,
*           v matici nie je (Web_prechodni); viacnasobny prechod
*           (bez -> psd -> sd) sa zapise ako bez -> sd.
* ---------------------------------------------------------------------------
capture program drop prechody_obdobie
program define prechody_obdobie
    syntax, t0(integer) t1(integer) obdobie(string) subor(string)
    preserve
    keep if inlist(mesiac, `t0', `t1')
    gen byte na_konci = (mesiac == `t1')
    capture confirm variable zomrel_mesiac
    local ma_umrtie = (_rc == 0)
    local premenne id_osoby na_konci vlastny_druh pobera_vd pobera_sir
    if `ma_umrtie' local premenne `premenne' zomrel_mesiac
    keep `premenne'
    reshape wide vlastny_druh pobera_vd pobera_sir, i(id_osoby) j(na_konci)
    foreach v of varlist pobera_vd0 pobera_vd1 pobera_sir0 pobera_sir1 {
        replace `v' = 0 if missing(`v')
    }
    * stav na zaciatku a na konci v kazdej skupine
    gen str9 od_vlastny = cond(vlastny_druh0 == "", "bez", vlastny_druh0)
    gen str9 do_vlastny = cond(vlastny_druh1 == "", "odchod", vlastny_druh1)
    foreach druh in vd sir {
        gen str9 od_`druh' = cond(pobera_`druh'0 == 1, "`druh'", "bez")
        gen str9 do_`druh' = cond(pobera_`druh'1 == 1, "`druh'", "odchod")
    }
    if `ma_umrtie' {
        foreach skupina in vlastny vd sir {
            replace do_`skupina' = cond(inrange(zomrel_mesiac, `t0' + 1, `t1'), ///
                "umrtie", "zanik") if do_`skupina' == "odchod"
        }
    }
    * dlhy tvar osoba x skupina a pocty
    keep id_osoby od_* do_*
    reshape long od_ do_, i(id_osoby) j(skupina) string
    rename (od_ do_) (stav_od stav_do)
    drop if stav_od == "bez" & inlist(stav_do, "odchod", "umrtie", "zanik")
    contract skupina stav_od stav_do, freq(pocet)
    gen str5 obdobie = "`obdobie'"
    gen long mesiac_od = year(dofm(`t0')) * 100 + month(dofm(`t0'))
    gen long mesiac_do = year(dofm(`t1')) * 100 + month(dofm(`t1'))
    order obdobie mesiac_od mesiac_do skupina stav_od stav_do pocet
    save "`subor'", replace
    restore
end
```

Volanie pre štyri obdobia a zápis (`posledny` = posledný mesiac dát ako `%tm`):

```stata
tempfile p2024 p2025 p2026 pspolu
prechody_obdobie, t0(`=tm(2024m1)')  t1(`=tm(2024m12)') obdobie("2024")  subor("`p2024'")
prechody_obdobie, t0(`=tm(2024m12)') t1(`=tm(2025m12)') obdobie("2025")  subor("`p2025'")
prechody_obdobie, t0(`=tm(2025m12)') t1(`posledny')     obdobie("2026")  subor("`p2026'")
prechody_obdobie, t0(`=tm(2024m1)')  t1(`posledny')     obdobie("spolu") subor("`pspolu'")
preserve
use "`p2024'", clear
append using "`p2025'" "`p2026'" "`pspolu'"
sort obdobie skupina stav_od stav_do
export excel using "`export'", sheet("Web_prechody", replace) firstrow(variables)
restore
```

Pri `Web_prechodni`: pre každú osobu a druh `collapse (max)` troch indikátorov —
poberal v $t_0$, poberal v $t_1$, poberal v niektorom mesiaci medzi nimi — a
spočítaj osoby s 0, 0, 1.

---

## Kontroly (`assert` v do-file)

Pre každé obdobie a každý druh $d$ (pri `vlastny` sd, psd, inv_do70, inv_nad70; pri
`vd` a `sir` ten jeden druh):

1. **Stav na začiatku.** $\sum_{\text{stav\_do}} \text{pocet}(d \to \cdot) = S_d(t_0)$,
   kde $S_d$ je počet osôb poberajúcich $d$ v mesiaci. Porovnaj s hárkom
   `Poc_davok_podla_druhu_doch_mes` v mesiaci $t_0$: pri vlastných dôchodkoch a
   vdovskom presne, pri sirotskom môže byť počet osôb nižší (dva sirotské) — rozdiel
   vypíš.
2. **Stav na konci.** $\sum_{\text{stav\_od}} \text{pocet}(\cdot \to d) = S_d(t_1)$,
   porovnanie rovnako ako v bode 1.
3. **Prílev nanajvýš mesačný súčet.** Kto je v $d$ v $t_1$ a nebol v $t_0$, musel
   v niektorom mesiaci prísť:
   $\sum_{\text{stav\_od} \ne d} \text{pocet}(\cdot \to d) \le \sum_{m=t_0+1}^{t_1} \text{prílev}_{d,m}$
   (prílev = súčet hárku `New_*` daného druhu).
4. **Zostali v hraniciach.**
   $S_d(t_1) - \sum_m \text{prílev}_{d,m} \;\le\; \text{pocet}(d \to d) \;\le\; \min\big(S_d(t_0),\, S_d(t_1)\big)$.
5. **Úmrtia starobných** (ak je `umrtie`): pocet(`sd` → `umrtie`) $\le$ súčet hárku
   `Pocet_exitov_SD_mesacne` za mesiace $t_0 + 1$ až $t_1$.
6. **Nemožné prechody** (`sd` → iný vlastný druh, `psd` → `inv_*`): nie `assert`,
   ale výpis počtu do logu.

## Referenčné čísla z dnešného reportu (k 09/2026)

Na kontrolu bodov 1, 2 a 4. Prílev a odchody sú mesačné súčty z hárkov `New_*` a
`Poc_davok_podla_druhu_doch_mes`. Presný počet tých, čo zostali, musí ležať medzi
dolnou a hornou hranicou.

| druh | obdobie | $S(t_0)$ | $S(t_1)$ | prílev | odchody | zostali ≥ | zostali ≤ |
|---|---|---|---|---|---|---|---|
| sd | 2024 | 1 095 951 | 1 113 714 | 58 867 | 41 104 | 1 054 847 | 1 095 951 |
| sd | 2025 | 1 113 714 | 1 124 170 | 52 683 | 42 227 | 1 071 487 | 1 113 714 |
| sd | 2026 | 1 124 170 | 1 127 540 | 38 609 | 35 239 | 1 088 931 | 1 124 170 |
| sd | spolu | 1 095 951 | 1 127 540 | 150 159 | 118 570 | 977 381 | 1 095 951 |
| psd | 2024 | 16 667 | 39 055 | 39 307 | 16 919 | 0 | 16 667 |
| psd | 2025 | 39 055 | 30 619 | 11 376 | 19 812 | 19 243 | 30 619 |
| psd | 2026 | 30 619 | 24 415 | 5 146 | 11 350 | 19 269 | 24 415 |
| psd | spolu | 16 667 | 24 415 | 55 829 | 48 081 | 0 | 16 667 |
| inv_do70 | 2024 | 153 320 | 150 366 | 16 009 | 18 963 | 134 357 | 150 366 |
| inv_do70 | 2025 | 150 366 | 152 296 | 14 190 | 12 260 | 138 106 | 150 366 |
| inv_do70 | 2026 | 152 296 | 154 107 | 10 843 | 9 032 | 143 264 | 152 296 |
| inv_do70 | spolu | 153 320 | 154 107 | 41 042 | 40 255 | 113 065 | 153 320 |
| inv_nad70 | 2024 | 111 349 | 111 914 | 10 744 | 10 179 | 101 170 | 111 349 |
| inv_nad70 | 2025 | 111 914 | 111 441 | 8 450 | 8 923 | 102 991 | 111 441 |
| inv_nad70 | 2026 | 111 441 | 110 358 | 5 891 | 6 974 | 104 467 | 110 358 |
| inv_nad70 | spolu | 111 349 | 110 358 | 25 085 | 26 076 | 85 273 | 110 358 |
| vd | 2024 | 341 408 | 343 352 | 21 689 | 19 745 | 321 663 | 341 408 |
| vd | 2025 | 343 352 | 343 512 | 20 265 | 20 105 | 323 247 | 343 352 |
| vd | 2026 | 343 512 | 341 703 | 15 237 | 17 046 | 326 466 | 341 703 |
| vd | spolu | 341 408 | 341 703 | 57 191 | 56 896 | 284 512 | 341 408 |
| sir | 2024 | 19 563 | 20 017 | 12 844 | 12 390 | 7 173 | 19 563 |
| sir | 2025 | 20 017 | 20 246 | 3 405 | 3 176 | 16 841 | 20 017 |
| sir | 2026 | 20 246 | 17 581 | 1 914 | 4 579 | 15 667 | 17 581 |
| sir | spolu | 19 563 | 17 581 | 18 163 | 20 145 | 0 | 17 581 |

$S$ v tabuľke je počet **dávok** z hárku `Poc_davok_podla_druhu_doch_mes`; pri
sirotskom môže byť počet osôb o niečo nižší (bod 1).

**Na čo si dať pozor pri sirotskom v roku 2024:** report uvádza 12 844 nových
sirotských dôchodkov oproti 3 405 v roku 2025. Ak je príčinou prerušenie a obnovenie
výplaty (napr. pri doklade o štúdiu), v matici sa to prejaví ako vysoký počet
`sir` → `sir` blízko hornej hranice. Do komentára napíš, čo si zistila.

---

## Obmedzenia (uviesť v komentári do-filu)

- Porovnávajú sa len dva mesiace. Kto prišiel aj odišiel medzi nimi, v matici nie
  je; zachytí ho `Web_prechodni`.
- Viac prechodov za obdobie sa zlúči do jedného: `bez` → `psd` → `sd` je `bez` →
  `sd`, `inv_do70` → `inv_nad70` → `sd` je `inv_do70` → `sd`.
- Prerušenie výplaty práve v mesiaci $t_1$ (alebo $t_0$) sa ráta ako odchod (príchod),
  hoci nárok trvá. Je to rovnaká definícia „poberá v mesiaci“ ako v reporte.
- Bez dátumu úmrtia sa úmrtie a zánik nároku nedajú oddeliť.

---

## Čo urobí web s novým hárkom

1. `tools/extract_rrz_web.py` pridá hárok `Web_prechody` (a `Web_prechodni`) do
   výťahu `data/zdroj/RRZ_web_agregaty.xlsx`.
2. `tools/import_rrz.py` z neho vyrobí `data/rrz_prechody.csv` namiesto dnešného
   dopočtu z mesačných súčtov. Prúd „zostali“ bude presný vo všetkých obdobiach,
   aj pri predčasnom a sirotskom, a odchody už nebudú dopočítané.
3. Import skontroluje súčty riadkov proti `Poc_davok_podla_druhu_doch_mes` (body 1
   a 2) a hranice z tabuľky vyššie (bod 4).
4. Poznámka pod diagramom stratí vetu o spodnej hranici; pribudne počet tých, čo
   prešli druhom len počas obdobia.

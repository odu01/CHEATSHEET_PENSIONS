# Ako pridať dáta a graf

Pridanie grafu nevyžaduje zmenu kódu. Vložíš CSV do `data/` a jeden blok do
`data/manifest.json`.

Ako sú dáta rozdelené a prečo (granularita, kódovníky, kontrolné súčty):
**[DATOVA_ARCHITEKTURA.md](DATOVA_ARCHITEKTURA.md)**.

Dve miesta, kde CSV žijú, a nemiešajú sa:

- **`data/*.csv`** — generované z výťahov v `data/zdroj/`: `npm run data:rrz`
  (manažérsky prehľad RRZ a export zo Staty).
  Ručne sa needitujú, najbližší import ich prepíše.
- **`data/vstup/*.csv`** — ručný vstup. Sem sa dopĺňajú čísla, ktoré v zošitoch
  nie sú. Súbory tam už dáta majú (syntetické, viditeľne označené), takže
  „doplniť" znamená prepísať hodnoty. Postup:
  [../data/vstup/README.md](../data/vstup/README.md).

## Rýchly postup

```bash
# 1. CSV do data/ (alebo prepíš hodnoty v data/vstup/)
cp ~/moje_data.csv data/vydavky_2027.csv

# 2. dopíš dataset + view do data/manifest.json  (nižšie sú vzory)

# 3. skontroluj
npm run validate          # manifest + vstupné súbory + odkazy + paleta
npm run vstup             # čo je v data/vstup a čo v ňom chýba
npm run serve             # http://localhost:8080
```

Ak validácia prejde a stránka sa vykreslí, je to hotové. Commit ide priamo do
`main`, GitHub Pages nasadí koreň repozitára bez build stepu.

### Keď príde nová verzia manažérskeho prehľadu RRZ

```bash
npm run data:rrz:extract -- ~/Summary_Report.xlsx   # vyberie hárky statistiky + parametre
npm run data:rrz                                    # prepíše data/rrz_*.csv a par_*.csv
npm run validate
```

Prvý krok nie je formalita. Plný report má okolo sedemdesiat hárkov; publikujú sa
dva, a repozitár je zároveň zverejnený web — do `data/zdroj/` preto ide výťah
presne z toho, čo je na stránkach.

Vývoj podľa druhu dôchodku (12/2024, 12/2025, 06/2026 a mesačné počty) a rozklad
zmeny nákladov na starobné dôchodky sú v iných hárkoch reportu a majú vlastný výťah:

```bash
npm run data:rrz:detail -- ~/Summary_Report.xlsx    # -> data/zdroj/RRZ_detail_druhy.xlsx
npm run data:rrz                                    # dopíše rrz_davky_druh_vyvoj.csv, rrz_davky_mesacne.csv,
                                                    #        rrz_rozklad_naklady_sd.csv
```

Z hárku `Popisne_statistiky` ide len počet, priemer a medián v troch definíciách
(všetci, nekrátené bez INÝCH, sólo); rozptyl, extrémy a bloky s výsluhovým či
cudzinovým dôchodkom zostávajú v reporte. Ďalej idú hárky o pracujúcich
dôchodcoch (`Prac_*`, bez vekovej skupiny 55 – 59), mediány decilov
(`Data_decilove_rozdelenie`) a histogram reálneho SD po 50 € (`Distribucia_SD_50`). Z hárku `Rocne_naklady_podla_druhu_doch`
ide len rozklad zmeny (rok, zmena spolu, 12 príspevkov) a z `Mesacne_naklady_podla_druhu`
len počet mesiacov v každom roku — podľa neho import napíše k neúplnému roku rozsah
(„2025 → 2026 (I.–IX.)“). Čísla v podnadpisoch, ktoré sú šablóna (časť 3,
*Čísla v podnadpise*), sa po novom reporte dosadia samy; slovné tvrdenia a
podnadpisy bez šablóny si prečítaj nad vykresleným grafom.

Import hľadá každú tabuľku **podľa jej nadpisu**, nie podľa čísla riadku, takže
pridaný riadok v reporte ho nerozsype. Hneď potom overuje, že hlavička sedí; keď
nie, spadne s menom tabuľky. Ticho načítané zlé stĺpce sú horšie než spadnutý
import.

---

## 1. Tvar CSV

Dlhý („tidy") formát: **jeden riadok = jedno pozorovanie**, stĺpce sú premenné.

```csv
rok,druh,podiel_hdp
2024,Starobné,6.12
2024,Invalidné,1.08
2025,Starobné,6.19
2025,Invalidné,1.08
```

Toto je tvar, ktorý živí čiarové, plošné, stĺpcové aj skladané grafy bez ďalšej
práce.

Ak dostaneš tabuľku v širokom formáte (jeden stĺpec na kategóriu), nemusíš ju
prepisovať — nechaj to na transformáciu `unpivot`:

```csv
rok,starobne,invalidne,pozostalostne
2024,6.12,1.08,0.74
```

Parser zvládne: `,` `;` aj tab; hodnoty v úvodzovkách; `1234.5` aj slovenské
`1 234,5`; BOM z Excelu. Prázdna hodnota, `.`, `..`, `-`, `NA` sa čítajú ako
**chýbajúca** — v grafe vznikne medzera, nie pád na nulu.

## 2. Zápis datasetu

Štyri kľúče, ktoré stoja za to poznať hneď (podrobne v
[DATOVA_ARCHITEKTURA.md](DATOVA_ARCHITEKTURA.md)):

| kľúč | na čo |
|---|---|
| `columns[].codelist` | odkaz do `dimensions` — dáta nesú kód, manifest názov; slovník je uzavretý |
| `checks` | čo sa musí rovnať (aj krížom na iný súbor); beží v `npm run vstup` a v CI |
| `shape` | súbor prichádza naširoko (roky v hlavičke), prevedie sa pri načítaní |
| `columns[].measure` | odlíši meranú hodnotu od rozmeru (vek aj počet sú „int") |


```json
"vydavky_2027": {
  "file": "data/vydavky_2027.csv",
  "label": "Výdavky na dôchodky",
  "unit": "% HDP",
  "source": "Sociálna poisťovňa, vlastný prepočet RRZ",
  "vintage": "2027-03",
  "illustrative": false,
  "columns": {
    "rok": { "type": "year" },
    "druh": { "type": "string" },
    "podiel_hdp": { "type": "number" }
  }
}
```

Tri veci, ktoré sa dajú ľahko pokaziť:

- **`source` je povinný**, ak dataset nie je `"illustrative": true`. Validácia inak
  neprejde. Je to zámerné: publikovaný štatistický prehľad nemá mať čísla bez
  zdroja.
- **`unit` má význam pre formátovanie.** `"tis. osôb"` znamená, že čísla **už sú**
  v tisícoch — web ich neprepočíta znova. Ak sú v CSV surové osoby, napíš
  `"osôb"` alebo `"dôchodkov"`: v tabuľke sa zobrazí presne (`1 134 690`), na osi
  skrátene (`1,13 mil.`).
- **`"type": "year"`** pri letopočtoch. Bez toho sa `2024` zobrazí ako `2 024,0`.
- **`"type": "month"`** pri mesačných radách v tvare `2024-01`. Načíta sa ako
  dátum, takže os použije časovú škálu namiesto 200 kategórií.

## 3. Zápis view

```json
"vydavky_2027_trend": {
  "type": "line",
  "title": "Výdavky na dôchodky",
  "subtitle": "Podiel na HDP podľa druhu dôchodku.",
  "dataset": "vydavky_2027",
  "x": "rok",
  "y": "podiel_hdp",
  "series": "druh",
  "unit": "% HDP",
  "xTickFormat": "year",
  "yLabel": "% HDP",
  "size": "m",
  "labels": { "rok": "Rok", "druh": "Druh", "podiel_hdp": "Výdavky" }
}
```

A pridaj id do niektorej stránky:

```json
{ "id": "vydavky", "label": "Výdavky", "views": ["vydavky_2027_trend", "..."] }
```

### Čísla v podnadpise zo šablóny

Podnadpis s číslom napísaným rukou zostarne s ďalším reportom. Preto môže mať
zástupné znaky `{kluc}` a view v `values` povie, odkiaľ číslo vziať. Počíta sa
v prehliadači nad tými istými riadkami ako graf a `npm run validate` každú
šablónu vyhodnotí tiež — keď sa číslo nedá spočítať, zlyhá s menom view.

```json
"subtitle": "U starobného dôchodku stúpla {s0} v roku 2024 na {s1}.",
"values": {
  "s0": { "where": { "druh": "Starobný dôchodok", "obdobie": "2024" },
          "column": "suma_eur", "fmt": "eur", "decimals": 2, "prep": "z" },
  "s1": { "where": { "druh": "Starobný dôchodok", "obdobie": "2025–2028" },
          "column": "suma_eur", "fmt": "eur", "decimals": 2 }
}
```

| kľúč | význam |
|---|---|
| `dataset` | iný dataset než view (inak dataset view) |
| `transform` | transformácie ako vo view, pred filtrom |
| `where` | filter; `"first"`, `"last"` = prvá a posledná hodnota stĺpca (mesiac, rok) — veta drží krok s reportom; `"lastFull"` = posledná číselná hodnota, teda posledný celý rok v stĺpci z transformácie `year` s `partial: true` (neúplný rok je tam text) |
| `column`, `agg` | stĺpec a agregácia: `sum`, `mean`, `min`, `max`, `count`, `first`, `last`, `growth` (rast v %), `change`, `argmax`/`argmin` s `of` (ktorý riadok má najviac) |
| `by` + `then` | najprv agregovať po skupinách, potom cez skupiny |
| `expr` | výraz nad skôr spočítanými kľúčmi: `"(kon / zac - 1) * 100"` |
| `fmt` | `num`, `int`, `pct`, `pp`, `eur`, `month`, `monthName`, `date`, `year`, `text` |
| `decimals`, `divide`, `scale` | desatinné miesta, delenie, `tis`/`mil`/`mld` |
| `case` | pád mesiaca: `nom`, `gen`, `dat`, `loc` („v septembri") |
| `prep` | predložka `z`/`v` pred číslom — zvolí „zo"/„vo" podľa výslovnosti (len SK) |
| `abs`, `hidden` | absolútna hodnota; pomocný kľúč, ktorý sa nevypisuje |

Šablóna nevie slovné tvrdenia („takmer štvrtina", „vrchol pri 36 rokoch") — tie
ostávajú textom a po novom reporte ich treba prečítať. Zástupné znaky smú byť len
v `subtitle`, nie v `title` ani `note`.

### Nápis v pozadí grafu (`watermark`)

`"watermark": "Doplnenie dát"` napíše text veľkým priesvitným písmom do stredu plochy
grafu, pod krivky (rovnakou farbou ako nápis pri syntetických dátach). Hodí sa na
kartu, ktorej dáta sa ešte dopĺňajú. Preklad patrí do `manifest.en.json` ako každý
text karty; keď dáta prídu, kľúč sa zmaže. Vzor: *Mesačné náklady podľa druhu dôchodku*.

### Prepínač zobrazenia na karte (`variants`)

Jedna karta, dve zobrazenia tých istých dát — napr. eurá a percentá priemernej
mzdy. Prvý variant je predvolený; ostatné prepíšu len to, čo uvedú:

```json
"variants": [
  { "id": "eur",  "label": "€ mesačne" },
  { "id": "mzda", "label": "% priemernej mzdy",
    "pre": [{ "kind": "derive", "into": "priemer_mzda_pct", "expr": "p / w * 100",
              "vars": { "p": "priemer_eur", "w": "mzda_eur" } }],
    "y": "priemer_mzda_pct", "unit": "%", "decimals": 1, "yLabel": "% priemernej mzdy",
    "labels": { "priemer_mzda_pct": "Dávka v % priemernej mzdy" },
    "notePlus": ["Priemerná mzda — …"] }
]
```

- `pre` sa vloží **pred** `transform` view (dopočíta stĺpec, ktorý potom transform
  použije); celé nové `transform` prepíše pôvodný.
- `labels`, `columnFormats` a `values` sa **zlúčia** so základom; `notePlus` vety
  pridá za poznámku, `note` ju nahradí. Ostatné kľúče (`y`, `unit`, `subtitle` …)
  nahradia základ.
- `type`, `dataset`, `span`, `frame` a `variants` variant meniť nesmie — validácia
  to odmietne. Každý variant sa validuje ako samostatná karta (šablóny, preklady).
- Pri **viac ako troch** variantoch je prepínač rozbaľovací výber namiesto tlačidiel
  (rad tlačidiel by sa na mobile zalomil); jeho popis je `variantLabel` (preklad
  v `manifest.en.json`). Tak sa robí aj filter, ktorý má platiť **len pre jednu kartu**:
  variant s `pre: [{"kind": "filter", "where": {"druh": "…"}}]`. Filter stránky by
  zasiahol každú kartu nad tým istým datasetom. Vzor: pyramída na stránke *Demografia*.
- Prepnutie zachová polohu posuvníka. Stĺpec mzdy (`mzda_eur`) dáva import do
  každého datasetu, ktorý ho potrebuje — percentá sa nepočítajú v CSV, ale v `pre`.

**Prepínač pre celú stránku** je `variant` pri stránke; pridá do riadku filtrov
výber a zamkne ním všetky karty, ktoré majú variant s rovnakým `id`:

```json
"variant": { "label": "Jednotka", "default": "eur",
             "options": [{ "id": "eur", "label": "€ mesačne" }, { "id": "mzda", "label": "% priemernej mzdy" }] }
```

Vzor: stránka *Rozptyl dôchodkov*. Anglický preklad variantov je pole rovnakej
dĺžky s čiastočnými objektmi (`[{"label": "€ per month"}, {"label": "% of average wage", …}]`).

### Odkaz na podstránku (`more`)

`"more": { "page": "definicie", "label": "Definície do hĺbky →" }` pridá do hlavičky
karty tlačidlo na inú stránku. Vzor: *Tri definície jedného dôchodku* na Prehľade.

### Medián a priemer v horskom grafe (`markers`)

`"markers": ["median", "mean"]` pri `mountain` nakreslí pri každej sérii zvislú
čiaru mediánu (prerušovaná) a priemeru (bodkovaná) s popisom. Počítajú sa
z vykreslených riadkov, vážené hodnotou y (počtom) — pri histograme po celých
rokoch sú presné; pri pásmach by medián bol len hranica pásma. Vzor: *Po koľkých
rokoch poberania starobný dôchodok zanikol*.

## 4. Typy grafov

| `type` | Na čo | Povinné kľúče |
|---|---|---|
| `line` | vývoj v čase | `x`, `y` |
| `area` | jedna rada v čase, objem | `x`, `y` |
| `area-stacked` | skladba celku v čase | `x`, `y`, `series` |
| `column` | porovnanie kategórií (vertikálne) | `x`, `y` |
| `bar` | porovnanie mnohých kategórií (vodorovne) | `x`, `y` |
| `bar-stacked` | skladba v rámci kategórie | `x`, `y`, `series` |
| `bar-grouped` | kategórie × séria vedľa seba | `x`, `y`, `series` |
| `scatter` | vzťah dvoch veličín | `x`, `y` |
| `heatmap` | matica dvoch dimenzií | `x`, `y`, `value` |
| `pyramid` | veková štruktúra podľa pohlavia; číselný `y` (vek v rokoch) sa kreslí najmladší dole, pri > 30 pásmach popis každých 10 rokov | `y`, `value`, `series` |
| `bubbles` | štyri veličiny naraz (x, y, veľkosť, farba) | `x`, `y` |
| `barrank` | poradie, ktoré sa v čase mení | `x`, `y`, `frame` |
| `mountain` | rozdelenie ako plocha nad spojitou osou | `x`, `y` |
| `sankey` | prechody medzi stavmi (prúdový diagram) | `source`, `target`, `value`, `layers` |
| `waterfall` | rozklad zmeny na faktory | `x`, `y` (+ `totalFlag`, `period`) |
| `boxplot` | rozpätie z hotových percentilov (krabica, medián, fúzy) | `x`, `low`, `q1`, `median`, `q3`, `high` |
| `surface3d` | odozva na dva parametre | `x`, `y`, `z` |
| `scatter3d` | tri merané dimenzie | `x`, `y`, `z` |
| `tiles` | kľúčové čísla | `tiles` |
| `table` | len tabuľka | `dataset` |

### Ako si vybrať

- **Dve veličiny v rovnakých jednotkách** (mzda a dôchodok v EUR) → jeden `line`
  s `series`.
- **Dve veličiny v rôznych jednotkách** → **nikdy nie druhá os.** Buď dva grafy,
  alebo `index` transformácia na spoločný základ = 100.
- **Nominálne kategórie** (druhy dôchodkov, krajiny) → jedna farba pre všetky
  stĺpce. Dĺžka stĺpca už nesie hodnotu; farbiť ju podľa veľkosti je dvojité
  kódovanie.
- **3D** len pri odozve na dva parametre, kde ide o tvar. Pre časovú radu s
  kategóriou je lepšia teplotná mapa alebo malé násobky.
- **Bodový graf** znesie najviac **3 barevné série** (limit je zmeraný, nie
  odhadnutý — pozri `docs/ZHODNOTENIE_PRISTUPU.md` §5). Viac sérií sa zlúči a
  identitu nesie tabuľka.
- **Viac než 6 kategórií v skladanom grafe** → nezlučuj ich mechanicky do
  „Ostatné": sivá prejde limitom susednosti len vedľa červenej. Zlúč ich vecne.
  Vzor: vdovský + vdovecký + sirotský = „Vdovský, vdovecký a sirotský", čím z 8 druhov dôchodku
  vzniknú presne 4 zmysluplné kategórie plus rodičovský a 13. dôchodok.

## 5. Transformácie

`"transform": [...]` sa aplikuje v poradí. Nechávajú CSV surové a úpravu robia na
strane view, takže jedno CSV môže živiť viacero grafov.

| `kind` | Čo robí | Príklad |
|---|---|---|
| `filter` | vyberie riadky | `{"kind":"filter","where":{"rok":{"gte":2020}}}` |
| `aggregate` | zoskupí a spočíta | `{"kind":"aggregate","by":["rok"],"value":"podiel_hdp","as":"sum"}` |
| `aggregate` (viac mier) | zoskupí a spočíta niekoľko stĺpcov | `{"kind":"aggregate","by":["vek"],"values":{"pocet":"sum","objem":"sum"}}` |
| `unpivot` | široký → dlhý | `{"kind":"unpivot","keep":["rok"],"into":"druh","value":"hodnota"}` |
| `pivot` | dlhý → široký | `{"kind":"pivot","key":"druh","value":"hodnota","by":["rok"]}` |
| `rename` | premenuje HODNOTY v stĺpci | `{"kind":"rename","column":"druh","map":{"Vdovský":"Vdovský, vdovecký a sirotský"}}` |
| `latest` | ponechá len riadky s najvyššou hodnotou stĺpca (graf „vždy k poslednému roku“ bez posuvníka; funguje aj s mesiacom — dlaždica „k poslednému mesiacu“) | `{"kind":"latest","column":"rok"}` |
| `concat` | spojí hodnoty stĺpcov do jedného popisu (dva pruhy jedného druhu pod sebou) | `{"kind":"concat","into":"riadok","columns":["druh","miera"],"sep":" · "}` |
| `expand` | jeden riadok → riadok za každú vlastnosť | `{"kind":"expand","column":"kategoria","into":"znak","map":{"SP + II. pilier + cudzina":["Sporiteľ","Cudzina"]}}` |
| `pageFilter` | miesto, kde zaberie filter stránky | `{"kind":"pageFilter"}` |
| `derive` | vypočíta nový stĺpec | `{"kind":"derive","into":"pomer","expr":"a / b * 100","vars":{"a":"dochodok","b":"mzda"}}` |
| `year` | rok z mesačného dátumu; s `partial` dostane neúplný rok rozsah mesiacov („2026 (I.–IV.)“) | `{"kind":"year","from":"mesiac","into":"rok","partial":true}` |
| `share` | podiel riadku na súčte skupiny v % | `{"kind":"share","value":"vydavky","by":["rok"],"into":"podiel_pct"}` |
| `index` | prepočíta na základ = 100 | `{"kind":"index","value":"hodnota","by":["druh"],"on":"rok","at":2020}` |
| `sort` | zoradí (`dir` môže byť pole podľa `by`) | `{"kind":"sort","by":["rok","mesiac"],"dir":["desc","asc"]}` |
| `bin` | zoskupí čísla do pásiem | `{"kind":"bin","column":"vek","into":"vekova_skupina","width":5,"max":95,"maxLabel":"95+"}` |
| `cumsum` | bežiaci súčet a podiel | `{"kind":"cumsum","columns":["pocet","vydavky"],"by":["rok"],"share":true,"origin":true}` |
| `quantiles` | decily (kvantily) z tabuľky pásiem | `{"kind":"quantiles","n":10,"by":["rok"],"lower":"od_eur","count":"pocet","mean":"priemer_eur","into":"decil"}` |
| `topN` | ponechá N, zvyšok do „Ostatné" | `{"kind":"topN","n":6,"by":"hodnota","group":"krajina"}` |
| `limit` | prvých N riadkov | `{"kind":"limit","n":20}` |

`bin` píše názov pásma do `into` a jeho číselný začiatok do `<into>_od` — podľa
toho sa dá pásma zoradiť numericky. Vďaka tomu stačí v CSV vek po jednotlivých
rokoch a ten istý súbor uživí aj graf po rokoch veku, aj pyramídu po pásmach.

`cumsum` sčítava **v poradí riadkov**, tak pred neho patrí `sort`. So `share`
pridá aj `<stlpec>_kum_pct`, teda bežiaci podiel na súčte skupiny; dva takéto
podiely proti sebe na osiach sú kumulatívna distribúcia (Lorenzova krivka).
`origin` predradí nulový bod, bez ktorého by krivka nezačínala v (0, 0) — taký
riadok v dátach neexistuje, tabuľka pásiem začína až na hornej hranici prvého
pásma. Celá krivka „koľko % výdavkov ide na koľko % dôchodcov" je potom:

```json
[{ "kind": "sort", "by": "od_eur" },
 { "kind": "derive", "into": "vydavky_eur", "expr": "n * p", "vars": { "n": "pocet", "p": "priemer_eur" } },
 { "kind": "cumsum", "columns": ["pocet", "vydavky_eur"], "by": ["rok"], "share": true, "origin": true },
 { "kind": "derive", "into": "rovnomerne", "expr": "v", "vars": { "v": "pocet_kum_pct" } },
 { "kind": "unpivot", "keep": ["pocet_kum_pct"], "only": ["vydavky_eur_kum_pct", "rovnomerne"],
   "into": "kategoria", "value": "hodnota" },
 { "kind": "rename", "column": "kategoria",
   "map": { "vydavky_eur_kum_pct": "Výdavky na dôchodky", "rovnomerne": "Rovnomerné rozdelenie" } }]
```

Posledné dva kroky pridajú do grafu diagonálu rovnomerného rozdelenia — bez nej
sa krivka nedá s ničím porovnať.

### Decily z tabuľky pásiem

`quantiles` z tej istej tabuľky pásiem vyrobí na každú skupinu `n` riadkov:
`decil` (D1 … D10), `decil_poradie`, hranice `decil_od` a `decil_do`, počet a
priemer v decile (do stĺpcov `count` a `mean`) a `decil_podiel_pct` — podiel
decilu na výdavkoch. V pásme sa predpokladá lineárna hustota so stredom v
priemere pásma, takže hranice aj priemery idú z jedného rozdelenia a objem sa
sčíta presne na celok. Dolná hranica D1 a horná hranica D10 sú minimum a
maximum a z pásiem sa určiť nedajú — zostanú prázdne. Čím hrubšie pásma, tým
viac je hranica decilu vecou predpokladu o tvare v pásme.

Stĺpce, ktoré vyrobí transformácia, dataset nedeklaruje, takže tabuľka nevie ich
jednotku. Dodá ju view: `"columnFormats": { "decil_od": { "unit": "EUR",
"decimals": 0 }, "decil_podiel_pct": { "unit": "%", "decimals": 1 } }`. Vzor:
`dochodky_tabulka` na stránke *Rozdelenie dôchodkov*.

### Vážený priemer

Priemer priemerov nie je priemer. Priemerný dôchodok za vekovú skupinu sa nedá
spočítať ako `aggregate … "as": "mean"` nad priemermi kategórií — kategória s
tromi ľuďmi by mala tú istú váhu ako kategória s dvadsiatimi tisícmi. Správne to
sú tri kroky: objem, dva súčty, podiel.

```json
[{ "kind": "derive", "into": "objem", "expr": "n * p", "vars": { "n": "pocet", "p": "priemer_eur" } },
 { "kind": "aggregate", "by": ["vek"], "values": { "pocet": "sum", "objem": "sum" } },
 { "kind": "derive", "into": "priemer_eur", "expr": "o / n", "vars": { "o": "objem", "n": "pocet" } }]
```

### Skupiny, ktoré sa prekrývajú

Niektoré skupiny nie sú rozdelenie celku: dôchodca môže byť sporiteľ v II.
pilieri **a** mať dôchodok z cudziny. Také dáta sa nesmú uložiť ako
prekrývajúce sa kategórie — nič by sa nedalo sčítať a celok by vyšiel vyšší než
realita. Vstupný súbor preto nesie **nepretínajúce sa kombinácie** (`Iba SP`,
`SP + II. pilier`, …, `SP + všetky tri`), ktoré sa sčítajú presne na 100 %, a
prekrývajúce sa čítanie („všetci sporitelia") si vyrobí `expand`:

```json
[{ "kind": "expand", "column": "kategoria", "into": "znak", "keepUnmapped": false,
   "map": { "SP + II. pilier": ["Sporiteľ"],
            "SP + II. pilier + cudzina": ["Sporiteľ", "Cudzina"] } },
 { "kind": "pageFilter" },
 { "kind": "aggregate", "by": ["vek", "pohlavie"], "value": "pocet", "as": "sum" }]
```

Kto má dve vlastnosti, je v súbore raz a po `expand` sa objaví v oboch
skupinách. Súčty za jednu vlastnosť sú tým správne — ale súčet **cez** vlastnosti
je vyšší než celok, o prekryv. Takú sériu preto nikdy neskladaj (`*-stacked`) a
nesčítaj do totálu.

`pageFilter` je značka, kde do reťazca vstúpi filter stránky. Filter nad stĺpcom,
ktorý v CSV je, sa aplikuje na dataset ešte pred transformáciami; filter nad
stĺpcom, ktorý až **vyrobí** transformácia (`znak` vyššie), musí zabrať v strede
— po `expand`, ktorý stĺpec vytvorí, a pred `aggregate`, ktorý ho zahodí. Taký
filter musí mať v definícii `values` (v dátach ten stĺpec nie je, takže hodnoty
sa nedajú prečítať) a validácia vypíše chybu, ak na stránke nie je view so
značkou `pageFilter`.

Rozdiel, ktorý mätie: **`labels` premenúva NÁZVY STĹPCOV** (pre tabuľku a export),
**`rename` premenúva HODNOTY** v stĺpci (pre legendu a tooltip). Po `unpivot`
budeš takmer vždy chcieť `rename`, inak sa v legende objaví `priemerna_mzda_eur`.

### Vodopád s obdobím príspevku (t−1, t)

Keď má každý faktor dva príspevky — z predošlého a z bežného roka —, vodopád ich
nakreslí ako susednú dvojicu. Stĺpec s obdobím je `period`, `periodTicks` mapuje
jeho hodnoty na krátky popis pod stĺpcom a poradie kľúčov určuje tón (prvé
obdobie sýtejšie, ďalšie svetlejšie; páry `periodPoles` v `lib/theme.js` meria
`npm run validate:palette`):

```json
"type": "waterfall", "x": "faktor", "y": "zmena_mil_eur", "totalFlag": "je_spolu",
"period": "obdobie",
"periodTicks": { "z predošlého roka (t−1)": "t−1", "z bežného roka (t)": "t" },
"minWidth": 560
```

Kľúče `periodTicks` sú hodnoty tak, ako ich vidí graf — po preklade cez `codes`
pri stĺpci datasetu. Názov faktora sa kreslí raz pod celou dvojicou a zalamuje sa
do šírky, ktorú skupina má; poradie krokov je poradie riadkov v CSV a tabuľka pod
grafom ho drží. Vzor: `rozklad_naklady_sd` na stránke *Výdavky*.

Viac porovnaní rokov v jednom vodopáde: riadky všetkých rokov pod sebou v jednom
CSV a `"frame"` nad stĺpcom, ktorý porovnanie pomenúva (`"porovnanie"`: „2024 →
2025“). Bežiaci súčet sa počíta v každej snímke zvlášť a os y je pevná pre všetky —
polročná zmena vedľa celoročnej vyzerá menšia, lebo menšia je. Dlhý popis snímky
by ako veľký priesvitný nápis prekryl stĺpce, preto ho `"frameMark": false` vypne;
snímku potom hlási posuvník a tabuľka pod grafom má stĺpec s porovnaním.

Roky, ktoré zdroj nepočíta, môžu prísť z iného datasetu: `"append":
["iny_dataset"]` pridá riadky ďalšieho datasetu s **rovnakými
stĺpcami** k hlavnému ešte pred transformáciami (validácia rozdiel v stĺpcoch
odmietne). Každý dataset si nesie vlastný zdroj; syntetický pridá pod kartu
odznak a pri snímke, ktorá je celá z neho (alebo bez posuvníka, keď filter nechá
len jeho riadky), napíše graf do plochy „Syntetické dáta". Popis snímky to má mať aj v dátach („2022 → 2023 (syntetické)“), aby to
nieslo aj tabuľku a CSV export. Rozloženie `"layout": "side"` dá legendu a
poznámky vpravo od grafu.

### Hranice v čiarovom grafe

`"ruleSeries": ["50 % priemernej mzdy", …]` pri `line` nakreslí riadky týchto sérií
ako zvislé prerušované čiary (x z riadku) s bodom a hodnotou v y — napr. hranice
priemernej mzdy pri kumulatívnej distribúcii. Do bubliny ani do koncových štítkov
nejdú, v legende sú. `"xTickFormat": "number"` dá číselnej osi x slovenské tisíce
(„1 000“). Vzor: kumulatívna distribúcia na stránke *Rozdelenie dôchodkov*.

### Krabicový graf z percentilov

Údaje jednotlivcov na webe nie sú, takže `boxplot` krabicu nepočíta — kreslí
percentily, ktoré dodá dataset, jeden riadok = jedna krabica:

```json
"type": "boxplot", "dataset": "rrz_percentily", "x": "miera",
"low": "p05", "q1": "p25", "median": "p50", "q3": "p75", "high": "p95", "frame": "rok"
```

Keď je `series` iná než `x`, krabice sérií stoja v pásme kategórie vedľa seba
(napr. dve miery pri každom roku priznania).
Pri viac než 12 kategóriách sa štítok mediánu nekreslí a popisy osi sa riedia.

Fúzy sú teda percentily, ktoré view pomenuje, nie Tukeyho 1,5 × IQR s odľahlými
bodmi — poznámka pod grafom to musí povedať. `series` zafarbí krabice podľa entity
(muži/ženy), bez nej sú všetky v jednej farbe. Bublina vypíše všetkých päť hodnôt
s názvami z `labels`. Os je pri posuvníku pevná pre všetky snímky.

Kde vziať percentily bez mikrodát: medián k-teho decilu je (10k − 5). percentil
celého rozdelenia, takže z tabuľky mediánov decilov sú 5., 25., 75. a 95. percentil
presné; z histogramu sa dajú dopočítať lineárnou interpoláciou v pásme
lineárnou interpoláciou. Dnes web berie percentily priamo z exportu Staty
(`Web_percentily` v `data/zdroj/RRZ_web_agregaty.xlsx`), takže nič nedopočítava.

Pri bublinách `"radiusNote": false` vypne automatickú vetu „Veľkosť bubliny: …“ —
keď veľkosť vysvetľuje už poznámka „Ako čítať“.

Keď filter stránky nechá kartu bez riadkov (výber, ku ktorému údaje nie sú), karta
napíše „Pre tento výber nie sú údaje.“; vlastné znenie dá `"emptyText"` pri view.
Vzor: rozpätie mužov a žien pri sólo poberateľoch na stránke *Rozptyl dôchodkov*.

### Pevné farby entít a hrúbka stĺpca

Farba sa prideľuje podľa poradia sérií v grafe, takže tá istá entita by v dvoch
grafoch mohla mať inú farbu. Entity, ktoré musia byť všade rovnaké, sú v manifeste
na najvyššej úrovni:

```json
"colors": { "Starobný dôchodok": "blue", "Reálne": "blue", "Muži": "navy", "Ženy": "red",
            "Predčasný dôchodok": "red", "Invalidný dôchodok do 70 %": "green",
            "Vdovský/vdovecký dôchodok": "navy", "13. dôchodok": "purple",
            "Štátne dávky": "other" }
```

Hodnota je slot palety (`blue`, `red`, `green`, `navy`, `gold`, `purple`) alebo
`other` — recesívna sivá mimo palety pre položku, ktorá nie je druhom dôchodku.
Entita s pevnou farbou ho dostane v každom grafe, ostatné série berú voľné sloty
v poradí.

Druhy dôchodku majú farbu **rodiny**, nie jednotlivého druhu: starobný modrý,
predčasný červený, invalidný (do aj nad 70 %) zelený, vdovský/
vdovecký a sirotský tmavomodré, rodičovský zlatý, 13. dôchodok fialový. Druhov je
v reporte RRZ osem a slotov šesť, takže inak to nejde — a rodina čítaná farbou je
aj to, čo grafy výdavkov SP zlučujú. Dve entity s rovnakým slotom v jednom grafe
sú prípustné len takto, v rodine, a len tam, kde názov stojí pri stĺpci (`bar`,
`barrank`); v čiarovom grafe s legendou nie. Preto SP názvy „Vdovský" a „Vdovecký"
v registri nie sú — v mesačných čiarových grafoch sú dve rôzne čiary.

Muži/ženy a druhy dôchodku zdieľajú červenú a tmavomodrú. V jednom grafe sa
nestretnú; pri šiestich slotoch sa tomu vyhnúť nedá.

`"series"` rovné `x` pri `bar` zafarbí každý stĺpec podľa jeho entity;
`"legend": false` potom vypne legendu, ktorá by len zopakovala popisy na osi.

`"barMax": 56` pri view zvýši strop hrúbky stĺpca (inak 24 px) — pre dva-tri
stĺpce na veľkej ploche, kde by inak zostali tenké čiary.

### Hlavná karta stránky

`"emphasis": "lead"` pri view z karty urobí dominantný prvok stránky: odlíšený
podklad, pruh v akcentovej farbe, väčší nadpis a zdroje zbalené do jedného riadku
s menami inštitúcií (plný zoznam po rozbalení). Dlaždica s `"tier": "primary"` má
výrazne väčšie číslo — pre horný riadok kľúčových ukazovateľov. Vzor: „Systém
v číslach“ na stránke *Prehľad*.

### Legenda a poznámky vedľa grafu

Karta na celú šírku s dlhým vysvetlením (napr. definície) by s textom pod grafom
bola vysoký stĺpec. `"layout": "side"` dá legendu a poznámky vpravo od grafu
(graf tri pätiny šírky, text dve); pod 960 px sa zložia pod graf. Vzor:
„Tri definície jedného dôchodku“ na stránke *Prehľad*.

## 6. Prechody medzi stavmi

Prúdový (alluviálny) diagram odpovedá na to, na čo stav neodpovie: nie koľko ich
v ktorom stave bolo, ale **kto sa kam presunul**. Dva roky s rovnakým počtom
starobných dôchodcov môžu vzniknúť tak, že nikto nikam nešiel, alebo tak, že
desaťtisíce odišli a desaťtisíce prišli.

```json
"prechody_sankey": {
  "type": "sankey", "dataset": "rrz_prechody",
  "source": "stav_od", "target": "stav_do", "value": "pocet",
  "layers": ["vrstva_od", "vrstva_do"],
  "layerLabels": ["Odkiaľ", "Kam"],
  "frame": "obdobie", "frameMark": false,
  "nodeOrder": ["Bez dôchodku", "Predčasný", "…", "Zomretí"],
  "groups": { "Starobný": "Starobný dôchodok", "Zomretí": "Odchody" },
  "mutedGroups": ["Odchody"],
  "size": "xxl", "span": 12
}
```

Uzol je **(vrstva, stav)**, nie stav: „Starobný 2024" a „Starobný 2025" sú dva
uzly, takže „zostal v tom istom stave" je viditeľný prúd a nie skrytý zvyšok.
Vrstvu určuje `layers` — dva stĺpce s časom. Reťazenie na tri a viac stĺpcov
funguje samo: stačí do súboru pridať riadky za ďalší rok.

Diagram na stránke *Pohyb v čase* obdobia prepína posuvníkom (`frame`). Stojí na
presnej matici osôb z exportu Staty (`Web_prechody`, zadanie
`docs/STATA_EXPORT_PRECHODY.md`): čo každá osoba poberala v prvom a v poslednom
mesiaci obdobia. Import (`tools/import_rrz.py`, `prechody`) ju overí proti stavom
dávok a mesačnému prílevu z reportu. Kto druh poberal len medzi tými dvoma mesiacmi,
v matici nie je — je v `data/rrz_prechodni.csv` a v podnadpise diagramu. Súčet za
celé obdobie („Spolu …“) je v súbore, posuvník ho filtrom vynecháva.

Kto v druhu **zostal**, je prúd z druhu do toho istého druhu. Je desaťkrát širší
než všetok pohyb, preto je bledší (`"stayOpacity": 0.16`) a dá sa vypnúť prepínačom:

```json
"toggle": { "column": "tok", "value": "Zostali v druhu",
            "label": "Ukázať aj tých, čo v druhu zostali", "default": true }
```

`toggle` funguje pri každom grafe: vypnuté riadky sa vyhodia z dát (ako skrytá
séria), takže mierka sa prepočíta len zo zvyšku. Hodnota musí sedieť na text, ktorý
píše import (`ZOSTALI` v `tools/import_rrz.py`).

Na čo si dať pozor v dátach:

- **Matica musí byť vyrovnaná.** Súčet odchodov z uzla sa musí rovnať jeho
  prítokom, inak diagram tvrdí, že ľudia niekde zmizli. Absorpčný stav (úmrtie)
  patrí len do cieľovej vrstvy, vstup do populácie len do zdrojovej.
- **Stavový priestor je rovnaký na oboch stranách** (plus absorpčné stavy). Keď
  v cieľovom roku chýba „pracujúci", diagram hovorí, že každý, kto pracoval, je
  o rok neskôr dôchodca.
- **Prechody, ktoré neexistujú, do súboru nedávaj.** Prázdny riadok je lepší než
  nula: čo v dátach nie je, to sa nenakreslí, a diagram tým hovorí aj to, čo
  nie je možné.

Farba drží **rodinu** stavu (`groups`), nie jednotlivý stav: stavov je zvyčajne
viac než šesť farebných slotov a prekryté priesvitné stužky sú na rozlišovanie
ešte náchylnejšie než plochy. Identitu nesie štítok pri každom uzle — v prúdovom
diagrame je aj tak povinný. `mutedGroups` dá rodine recesívnu sivú namiesto
farebného slotu; absorpčný stav nie je séria.

## 7. Čas ako posuvník

Graf, ktorý dostane `"frame": "mesiac"` (alebo `"rok"`), nekreslí celý rad naraz:
kreslí jednu snímku a čas sa posúva posuvníkom, krokovaním alebo prehrávaním.

```json
"bublina_druhy": {
  "type": "bubbles", "dataset": "druhy_mesacne",
  "x": "priemer_eur", "y": "pocet", "radius": "vydavky_tis_eur",
  "series": "druh", "label": "druh",
  "frame": "mesiac", "trail": true, "yScale": "log"
}
```

Tri pravidlá, ktoré to drží poctivé — a sú v kóde, nie v dobrej vôli:

- **Škály sú pevné pre celý rad.** Osi, veľkosť bubliny aj priradenie farieb sa
  počítajú zo všetkých snímok (`opts.allRows`), nie z tej zobrazenej. Bez toho by
  sa graf pri prehrávaní nafukoval a rast, ktorý čitateľ vidí, by bol rast osi.
- **Nič sa nespustí samo** a pri `prefers-reduced-motion` sa prehrávanie ani
  neponúkne — posuvník zostane, je to ovládanie, nie efekt. Karta bez interakcie
  ukazuje najnovšiu snímku; to je aj to, čo skončí na screenshote a v tlači.
- **Hodnota snímky je v grafe napísaná** veľkým priesvitným písmom. Pri
  prehrávaní je to jediné, čo hovorí, ktorý okamih je na obrazovke. Výnimka je
  `"frameMark": false` pri dlhých popisoch snímky (vodopád s porovnaním rokov) —
  hodnotu vtedy hlási posuvník a `npm run shots` to berie ako zámer, nie chybu.

Snímka môže byť aj stĺpec, ktorý vyrobí transformácia — napr. rok z mesačného
radu: `"frame": "rok"` s `{"kind":"year","from":"mesiac","into":"rok","partial":true}`.
Kroky po posledný, ktorý stĺpec snímky vyrába, prebehnú cez všetky riadky naraz
(preto tam patria len kroky po riadkoch: `year`, `filter`, `rename`), zvyšok pre
každú snímku zvlášť. Neúplný rok („2026 (I.–IV.)“) sa zaradí za 2025. Vzor: „Z čoho
sa skladá euro na dôchodky“ na stránke *Výdavky*.

`"frameAfterTransform": true` posunie delenie na snímky **za celý reťazec**
transformácií. Treba to, keď sa hodnota snímky počíta naprieč snímkami — index
k roku 2012 potrebuje vidieť rok 2012 aj pri snímke 2026. Vzor: „Kam sa druhy
dôchodku pohli za 14 rokov“ (`year` → `aggregate` → `index`, potom snímky).

Doplnky: `trail` (bubbles) dokreslí cestu, po ktorej sa bublina dostala tam, kde
je; `ghost` (mountain) nechá za sebou bledé obrysy predošlých snímok, takže na
konci prehrávania je celá cesta naraz na obrazovke. Pri ročných snímkach patrí
k `trail` aj `"trailCurve": "linear"` a `"trailDots": true` — vyhladená čiara cez
pár bodov robí slučky, ktoré v dátach nie sú, a bodka ukáže krok jedného roka.
`curve` (mountain) mení vyhladenie hory; pri schodovitých dátach `"monotone-x"`,
ktoré neprestrelí. Pri histograme (počty po celých rokoch) `"curve": "step-after"`; dve série
(muži a ženy) sa prekrývajú priesvitne, nestohujú sa — vzor „Po koľkých rokoch
poberania starobný dôchodok zanikol“. `"legend": true` (mountain) ukáže legendu aj pri jednej sérii —
keď jej názov mení filter stránky, inak by nebolo vidno, čo graf práve kreslí.

Kedy `frame` a kedy filter stránky: filter je pre rozmer, ktorý si čitateľ
**vyberá** (kategória, pohlavie) a platí pre celú stránku. `frame` je pre rozmer,
ktorým **prechádza** — je to os toho jedného grafu, tak ovládanie patrí ku karte.
Dva ovládače toho istého rozmeru na jednej stránke si lezú do cesty; keď graf
dostane `frame` nad rokom, filter roku sa zo stránky odoberá.

Pozor na `size`: to je výška karty (`"s"`, `"m"`, `"l"`, `"xl"`). Stĺpec pre
veľkosť bubliny je `radius` — rovnaká pasca už raz zabila bodový graf, kde sa
reťazec `"l"` poslal ako polomer a Plot nenakreslil nič.

### `minWidth`: graf, ktorý sa pod nejakou šírkou už nedá nakresliť

Väčšina grafov sa prispôsobí akejkoľvek šírke. Niektorý nie: prúdový diagram
dvanástich stavov nesie názvy po oboch stranách a na telefóne (366 px vnútri
karty) sa nezmestia ani pri najlepšej vôli — pri zmenšovaní by sa buď odrezali,
alebo by z diagramu zostal pás bez identity.

```json
{ "type": "sankey", "minWidth": 660, … }
```

Čo to urobí: karta graf nakreslí v tejto šírke a **plocha grafu sa posúva nabok
v rámci karty** (vlastný posuvník, s vetou pod grafom — posúvanie musí byť
povedané, nie objavené). Stránka sa nabok neposúva, čo `npm run shots` overuje.
Nad `minWidth` sa nedeje nič, takže na monitore je to bez účinku.

Kedy áno a kedy nie:

- **áno** — diagram, ktorého šírku určujú štítky (prúdový diagram, poradie s
  dlhými názvami kategórií);
- **nie** — čiarový, plošný či stĺpcový graf. Tie sa zmenšujú bez straty; posun
  nabok by len sťažil čítanie niečoho, čo sa prečítať dalo.

Poistka, ktorá platí vždy: keď sa štítok do žľabu nezmestí, skráti sa výpustkou
(`Predčasný + vdo…`) a celý názov drží bublina aj `aria-label`. Odrezaný text za
okrajom karty je chyba, ktorú `npm run shots` zastaví.

## 8. Filtre nad stránkou

Jeden riadok filtrov nad všetkými kartami; filtruje všetky naraz, takže čísla si
navzájom odpovedajú.

```json
"filters": [
  { "dataset": "vydavky", "column": "druh", "label": "Druh dôchodku", "allLabel": "Všetky druhy" }
]
```

Filter sa aplikuje len na datasety, ktoré daný stĺpec majú — karty z iných datasetov
zostanú nedotknuté. Ponuka sa berie z dát; keď má filter `"values"`, platí ten zoznam
a jeho poradie — tak sa do ponuky dostanú aj hodnoty z datasetu pripojeného cez
`append` (vzor: filter „Dôchodok“ na stránke *Rozptyl dôchodkov*).

Dve veci, na ktoré si dať pozor:

- **`"required": true`** vypne možnosť „Všetko". Použi ju, keď view predpokladá
  jednu hodnotu naraz. Vzor: graf „novopriznaný vs vyplácaný" má sériu
  `kategoria` (dve hodnoty); keby v dátach zostalo päť druhov dôchodku, Plot by
  nakreslil jednu čiaru cikcakom cez všetky.
- **Žiadny pevný filter na stĺpec, ktorý filtruje stránka.** Dlaždica s
  `{"kind":"filter","where":{"rok":2024}}` pod filtrom Rok ukáže pri roku 2023
  nulu — vyzerá to ako číslo, nie ako chyba. `npm run validate` to odmietne.
- **Karta, na ktorú sa filter zámerne nevzťahuje**, ho uvedie v `"ignoreFilters":
  ["znak"]` — validácia potom neupozorňuje a poznámka pod kartou má čitateľovi
  povedať prečo. Vzor: kategórie na stránke *Podľa veku, pohlavia a kategórie*.
- **Náhradná karta (`"fallback": "<id view>"`)**, keď dáta karty pokrývajú len
  časť hodnôt filtra. Ak filter stránky nenechá karte žiadny riadok, nakreslí sa
  namiesto nej iná karta z manifestu (s vlastným datasetom, textami aj variantmi).
  Vzor: *Výška dôchodku v každom roku veku* (`box_vek1`) na stránke *Rozptyl
  dôchodkov* — po rokoch veku sú len tri miery starobného dôchodku; pri sólo,
  predčasnom, invalidných, vdovskom a sirotskom sa ukáže `box_vek` po vekových
  skupinách. Náhradná karta musí mať rovnaký `span`, nesmie byť zároveň na stránke
  a nemá vlastný `fallback` — `npm run validate` to stráži. Poznámka oboch kariet má
  čitateľovi povedať, prečo sa graf pri prepnutí zmení.
- **Filter platí pre celú stránku.** Graf, ktorý má zmysel len bez filtra (napr.
  „podľa druhu" so všetkými sériami), preto nedávaj na tú istú stránku — filter ho
  zredukuje na jednu sériu. Rozdeľ stránky; presne preto sú „Priemerné dôchodky"
  a „Novopriznané" dve.

## 9. Ukazovateľ, ku ktorému ešte nemáme reálne čísla

Prázdna karta s nápisom „čaká na dáta" nič nehovorí — nedá sa na nej posúdiť, či
je zvolený tvar grafu ten správny. Preto taký ukazovateľ dostane **syntetické
dáta**: rad z modelu kalibrovaného na zverejnené čísla, jasne označený, a
uložený v `data/vstup/` — teda presne v tom súbore, ktorý sa neskôr prepíše
reálnymi hodnotami.

```json
"pilier2": {
  "file": "data/vstup/pilier2.csv",
  "label": "II. pilier — aktíva a sporitelia",
  "unit": "rôzna",
  "source": "Syntetické dáta — kotvené na zverejnené koncoročné stavy",
  "vintage": "modelované",
  "illustrative": true,
  "badge": "Syntetické dáta",
  "columns": {
    "mesiac":           { "type": "month",  "label": "Mesiac" },
    "aktiva_mil_eur":   { "type": "number", "label": "Aktíva (mil. €)", "measure": true },
    "pocet_sporitelov": { "type": "int",    "label": "Sporitelia", "measure": true }
  }
}
```

Tri veci, ktoré to nastavuje:

- **`illustrative: true`** — karta dostane výstražný odznak a validácia neprosí o
  zdroj. (Generátor `tools/gen_vstup.py`, ktorý sa riadil týmto príznakom, bol
  v decembri 2026 zmazaný — web dnes syntetické dáta nemá; príklad je historický.)
- **`badge` / `badgeNote`** — čo za číslo to je. „Syntetické dáta" (rad z modelu
  na zverejnených kotvách) je iné tvrdenie než „Ilustračné dáta" (vymyslená
  ukážka) a čitateľ to má vidieť bez čítania zdroja.
- **`columns` s `label`** — kontrakt. `unit` a `decimals` platia pre ten stĺpec
  v tabuľke (dataset môže mať počty vedľa eur), `measure: true` označí stĺpec ako
  hodnotu, nie rozmer — podľa toho `npm run vstup` kontroluje duplicitné kľúče.

Postup dopĺňania
reálnych čísel je v [../data/vstup/README.md](../data/vstup/README.md), kontrola
súboru je `npm run vstup`.

Ak dáta naozaj nemajú byť zobrazené vôbec (nie sú a ani model by nemal zmysel),
existuje ešte `"planned": true`: karta zobrazí odznak „Čaká na dáta" a tvar
súboru, ktorý sa má dodať. Vtedy súbor **nesmie existovať** a dataset musí mať
`note` a `columns` s `label`. Filtre na takej stránke nemajú z čoho vziať
hodnoty, tak sa vypíšu rovno:

```json
"filters": [
  { "dataset": "rrz_vek_druh", "column": "druh", "label": "Druh dôchodku",
    "values": ["Starobný", "Predčasný", "Invalidný do 70 %", "…"],
    "default": "Starobný", "required": true }
]
```

`values` zároveň dokumentuje presné znenie, ktoré má dodaný súbor obsahovať.

Prehľad toho, čo je zadané a na čo sa čaká, je v
[POZADOVANE_UKAZOVATELE.md](POZADOVANE_UKAZOVATELE.md).

## 10. Čo dostaneš zadarmo ku každému grafu

- tabuľku pod grafom so radením podľa stĺpca a exportom do CSV (UTF-8 s BOM, takže
  Excel otvorí diakritiku správne)
- tooltip, ktorý pri čiarových grafoch vypíše **všetky série** na danom X
- ovládanie klávesnicou (Tab na graf, ←/→ po hodnotách, Esc zatvorí)
- legendu s prepínaním sérií, ktorá pri skrytí série **neprefarbí** ostatné
- svetlý aj tmavý režim s vlastnými, zmeranými odtieňmi
- tlač: skryjú sa ovládacie prvky a rozbalia sa tabuľky
- odznak „Ilustračné dáta", kým dataset nemá reálny zdroj

## 11. Keď niečo nefunguje

```bash
npm run validate:manifest   # chýbajúci súbor, zlý stĺpec, neznámy typ, rozbitý odkaz
npm run validate:palette    # farba mimo prístupnostných limitov
npm run shots               # vykreslí všetky stránky do screenshots/ a nájde chyby v konzole
```

Časté hlásenia:

| Hlásenie | Príčina |
|---|---|
| `y="..." nie je stĺpec datasetu` | typo v názve stĺpca, alebo stĺpec vyrába transformácia, ktorú validátor nepozná |
| `chýba "source"` | doplň zdroj, alebo označ `"illustrative": true` |
| `súbor ... neexistuje` | cesta v `file` je od koreňa repozitára, nie od `data/` |
| `riadok N má iný počet stĺpcov` | v CSV je čiarka v texte bez úvodzoviek |
| rok sa zobrazuje `2 024,0` | chýba `"type": "year"` |
| na osi je 200 popiskov mesiacov | mesiac je string; nastav `"type": "month"` a `"xTickFormat": "month"` |
| os počtov opakuje `1,7 mil.` | rozsah je úzky — už sa rieši automaticky podľa rozpätia osi |
| v legende je `nazov_stlpca` | po `unpivot` chýba `rename` |
| filter je prázdny a nedá sa klikať | dataset je `planned` — dopíš do filtra `values` |
| filter nič nefiltruje | filtruje sa podľa vyrobeného stĺpca a view nemá krok `pageFilter` |
| pri prehrávaní sa graf „nafukuje" | factory si počíta domény z `rows`, nie z `opts.allRows` |
| bubliny sa nekreslia | veľkosť je v `size` (to je výška karty), má byť v `radius` |
| priemer za skupinu je čudný | priemer priemerov; použi vážený priemer (vyššie) |
| na osi je 55 rokov natlačených na sebe a v grafe je ⚠ | stĺpec rokov nemá `"type": "year"`, tak z neho je text a os je ordinálna |
| počet osôb sa vypíše ako „23 281,0" | stĺpec nemá `"type": "int"` |
| graf ukazuje len jedno pohlavie a filter na stránke nie je | starý stav filtra z inej stránky; `openPage` ho pri zmene stránky maže |
| „dataset je označený planned, ale súbor už existuje" | pridal si dáta, zruš príznak `planned` |
| hodnoty sú 1000× menšie | `unit` hovorí „tis.", ale dáta sú surové (alebo naopak) |

## 12. Anglická verzia

Prepínač **EN / SK** je v hlavičke vedľa svetlého a tmavého režimu; adresa
`?lang=en` otvorí anglickú verziu priamo a voľba sa pamätá v prehliadači.

Slovenský `data/manifest.json` je jediný zdroj štruktúry. Preklad je v
`data/manifest.en.json` s **rovnakými kľúčmi** (views, datasets, pages podľa id) —
obsahuje len texty (`title`, `subtitle`, `note`, popisy osí, `label` stĺpcov,
zdroje) a k tomu dva slovníky:

- `values` — hodnoty kategórií z dát (`"Starobný dôchodok": "Old-age pension"`).
  Prekladajú sa naraz v riadkoch pri načítaní aj vo všetkých reťazcoch views
  (filtre, farby, poradia uzlov), takže filter `{ "druh": "Starobný dôchodok" }`
  nájde riadok aj po anglicky.
- `units` — jednotky (`"osôb": "persons"`, `"p. b.": "pp"`).

Texty rozhrania (tlačidlá, chybové hlásenia, popisy pre čítačky) sú v
`lib/i18n.js`. Šablóna podnadpisu sa v preklade píše s tými istými `{kluc}`;
`values` šablóny sa do prekladu nepíšu (hodnoty vo `where` prejdú slovníkom samy)
a čísla sa formátujú po anglicky („€893 million", „3.5%").

Po pridaní karty alebo novej hodnoty v dátach treba doplniť preklad.
`npm run validate` to stráži:

| hlásenie | čo s tým |
|---|---|
| `"views.X.title" chýba preklad` | dopíš text do `manifest.en.json` pod tým istým kľúčom |
| `hodnota „…" (dataset.stĺpec) nemá preklad vo "values"` | pridaj ju do slovníka `values` |
| `„A" a „B" … sa obe prekladajú ako „…"` | dve kategórie by v grafe splynuli — rozlíš preklady |
| `"values" prekladá „rok", čo je aj meno stĺpca` | slovník by premenoval stĺpec vo view; hodnotu v dátach alebo stĺpec premenuj |
| `"views.X.y" v slovenskom manifeste nie je` | view bolo premenované alebo zmazané — preklad uprac |
| `jednotka „…" → „…" mení formát` | anglická jednotka musí byť rovnakého druhu (počet, €, %, už škálované) |

`npm run shots -- --check` prechádza aj anglickú verziu (`en`, `mobile-en`) a
hlási každý slovenský znak vo vykreslenej stránke, v tabuľkách aj v `aria-label`.


// i18n.js — slovenská a anglická verzia webu.
//
// Slovenský manifest je jediný zdroj štruktúry. Anglický preklad je v
// data/manifest.en.json s rovnakými kľúčmi ako manifest (views, datasets,
// pages podľa id) a k nemu tri slovníky:
//   values — hodnoty kategórií z dát („Starobný dôchodok" -> „Old-age pension"),
//   units  — jednotky („osôb" -> „persons"),
//   texty rozhrania sú v UI nižšie.
//
// Hodnoty kategórií sa prekladajú naraz v riadkoch dát (pri načítaní) aj vo
// všetkých reťazcoch views (filtre, premenovania, farby, poradia uzlov), takže
// filter { druh: "Starobný dôchodok" } nájde riadok „Old-age pension" — obe
// strany prešli tým istým slovníkom. Validácia stráži, aby sa slovník
// nezrazil s menom stĺpca a aby bol v rámci stĺpca jednoznačný.

let LANG = 'sk';

/**
 * Jazyk z adresy (?lang=en), potom z prehliadača (posledná voľba), inak slovenčina.
 * Vstup:  nič (číta location a localStorage)
 * Výstup: 'sk' | 'en'
 * Príklad: ...?lang=en#prehlad -> 'en'
 */
export function detectLang() {
  try {
    const q = new URLSearchParams(location.search).get('lang');
    if (q === 'sk' || q === 'en') { localStorage.setItem('rrz-lang', q); return q; }
    const saved = localStorage.getItem('rrz-lang');
    if (saved === 'sk' || saved === 'en') return saved;
  } catch { /* súkromné okno bez localStorage */ }
  return 'sk';
}

export function setUiLang(lang) { LANG = lang === 'en' ? 'en' : 'sk'; }
export function uiLang() { return LANG; }

// Texty rozhrania: kľúč -> [slovensky, anglicky]. {x} sa nahradí premennou.
const UI = {
  siteTitle:        ['Prehľad dôchodkového systému', 'Slovak pension system at a glance'],
  metaDescription:  ['Dynamické grafy a tabuľky k dôchodkovému (PAYGO) systému — dátovo riadený prehľad.',
                     'Interactive charts and tables on the Slovak pay-as-you-go pension system.'],
  skip:             ['Preskočiť na obsah', 'Skip to content'],
  loading:          ['Načítavam…', 'Loading…'],
  navSections:      ['Sekcie', 'Sections'],
  menuOpen:         ['Otvoriť ponuku stránok', 'Open the page menu'],
  menuClose:        ['Zavrieť ponuku stránok', 'Close the page menu'],
  reloadTitle:      ['Znova načítať dátové súbory bez obnovenia stránky', 'Reload the data files without refreshing the page'],
  reloadAria:       ['Znova načítať dátové súbory', 'Reload the data files'],
  reloadText:       ['Načítať dáta', 'Reload data'],
  themeLight:       ['Svetlý režim', 'Light mode'],
  themeDark:        ['Tmavý režim', 'Dark mode'],
  toLight:          ['Prepnúť na svetlý režim', 'Switch to light mode'],
  toDark:           ['Prepnúť na tmavý režim', 'Switch to dark mode'],
  langButton:       ['EN', 'SK'],
  langAria:         ['Switch to English', 'Prepnúť do slovenčiny'],
  footer:           ['Údaje: Sociálna poisťovňa; klienti a majetok II. piliera: Asociácia dôchodkových správcovských spoločností (ADSS). Spracovanie a vizualizácia: Kancelária Rady pre rozpočtovú zodpovednosť.',
                     'Data: Social Insurance Agency; second-pillar clients and assets: Association of Pension Fund Management Companies (ADSS). Processing and visualisation: Office of the Council for Budget Responsibility.'],
  loadFailed:       ['Nepodarilo sa načítať {x}', 'Could not load {x}'],
  noPages:          ['Manifest neobsahuje žiadne stránky.', 'The manifest has no pages.'],
  noPage:           ['Stránka "{x}" nie je v manifeste.', 'Page "{x}" is not in the manifest.'],
  missingView:      ['Chýbajúci view "{x}"', 'Missing view "{x}"'],
  missingDataset:   ['Dataset "{x}" chýba.', 'Dataset "{x}" is missing.'],
  filterAll:        ['Všetko', 'All'],
  filterPending:    ['Dáta pre tento filter ešte nie sú dodané.', 'Data for this filter has not been delivered yet.'],
  filterReset:      ['Zrušiť filtre', 'Reset filters'],
  illustrative:     ['Ilustračné dáta', 'Illustrative data'],
  illustrativeNote: ['Vygenerované ukážkové čísla — nie oficiálna štatistika. Nahraď súbor reálnymi dátami.',
                     'Generated sample figures — not official statistics.'],
  source:           ['Zdroj', 'Source'],
  sources:          ['Zdroje', 'Sources'],
  period:           ['Obdobie', 'Period'],
  unit:             ['Jednotka', 'Unit'],
  aboutData:        ['O dátach', 'About the data'],
  pendingBadge:     ['Čaká na dáta', 'Awaiting data'],
  plannedKind:      ['plánovaný graf: {x}', 'planned chart: {x}'],
  plannedFile:      ['Súbor: {x}', 'File: {x}'],
  plannedRef:       ['Tvar súboru je uvedený pri prvej karte tejto stránky.', 'The file layout is given with the first card on this page.'],
  colColumn:        ['Stĺpec', 'Column'],
  colType:          ['Typ', 'Type'],
  colMeaning:       ['Význam', 'Meaning'],
  legendAria:       ['Legenda — podržaním zvýrazníte sériu, kliknutím ju skryjete', 'Legend — hover to highlight a series, click to hide it'],
  tileMissing:      ['Dlaždica „{x}": dataset nie je načítaný.', 'Tile “{x}”: dataset not loaded.'],
  transformError:   ['Chyba transformácie: {x}', 'Transform error: {x}'],
  empty:            ['Pre tento výber nie sú údaje.', 'No data for this selection.'],
  panHint:          ['Graf je širší než obrazovka — posúva sa nabok.', 'The chart is wider than the screen — scroll sideways.'],
  frameTime:        ['Čas', 'Time'],
  variantGroup:     ['Zobrazenie grafu', 'Chart view'],
  more:             ['Viac →', 'More →'],
  markerMedian:     ['medián', 'median'],
  markerMean:       ['priemer', 'mean'],
  variantLabel:     ['Jednotka', 'Unit'],
  framePrev:        ['Predchádzajúca snímka', 'Previous frame'],
  frameNext:        ['Nasledujúca snímka', 'Next frame'],
  framePlay:        ['Prehrať', 'Play'],
  frameStop:        ['Zastaviť', 'Stop'],
  chart3dFailed:    ['3D graf sa nepodarilo zobraziť: {x}', 'The 3D chart could not be displayed: {x}'],
  unknownType:      ['Neznámy typ grafu "{x}"', 'Unknown chart type "{x}"'],
  chartFailed:      ['Graf sa nepodarilo zobraziť: {x}', 'The chart could not be displayed: {x}'],
  synthetic:        ['Syntetické dáta', 'Synthetic data'],
  yoy:              ['r/r', 'y/y'],
  tableExport:      ['Tabuľka a export', 'Table and export'],
  downloadCsv:      ['Stiahnuť CSV', 'Download CSV'],
  other:            ['Ostatné', 'Other'],
  level:            ['Úroveň', 'Level'],
  stayed:           ['zostali', 'stayed'],
  change:           ['Zmena', 'Change'],
  factorTotal:      ['spolu za faktor', 'factor total'],
  stayedNode:       ['zostalo', 'stayed'],
  cameIn:           ['prišlo', 'came in'],
  wentOut:          ['odišlo', 'left'],
  bubbleSize:       ['Veľkosť bubliny: {x}', 'Bubble size: {x}'],
  axisX:            ['vodorovná', 'horizontal'],
  axisY:            ['zvislá', 'vertical'],
  and:              [' a ', ' and '],
  logAxis:          ['Pozor na os: {x} os je logaritmická — rovnaká vzdialenosť znamená rovnaký násobok, nie rovnaký rozdiel. Bez toho by sa menšie bubliny zlepili pri dne.',
                     'Mind the axis: the {x} axis is logarithmic — equal distances mean equal ratios, not equal differences. Otherwise the smaller bubbles would bunch up at the bottom.'],
  bubbleColors:     ['Farba by pri {x} sériách nebola rozlíšiteľná, identitu nesú štítky.', 'With {x} series colour would not be distinguishable; labels carry the identity.'],
  scatterOne:       ['Zobrazené ako jedna séria: v bodovom grafe môžu byť susedmi ktorékoľvek dva body, a taký test (all-pairs CVD) bezpečne prejdú najviac 3 farby. Sériu nájdeš v tabuľke pod grafom.',
                     'Shown as one series: in a scatter plot any two points can be neighbours, and at most 3 colours pass that test (all-pairs CVD) safely. The series is in the table below the chart.'],
  surface3d:        ['Povrch {x} bodov, rozsah {y}.', 'Surface of {x} points, range {y}.'],
  points3d:         ['{x} bodov v 3 dimenziách.', '{x} points in 3 dimensions.'],
};

/**
 * Text rozhrania v aktuálnom jazyku.
 * Vstup:  key (string) — kľúč z UI; vars (object, nepovinné) — {x: …, y: …}
 * Výstup: string (pri neznámom kľúči kľúč sám, aby chyba bola vidno)
 * Príklad: t('source') -> "Zdroj" / "Source"; t('transformError', {x: 'zlý stĺpec'})
 */
export function t(key, vars) {
  const pair = UI[key];
  let s = pair ? pair[LANG === 'en' ? 1 : 0] : key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
  return s;
}

export const UI_KEYS = Object.keys(UI);

const isObj = o => o && typeof o === 'object' && !Array.isArray(o);

/**
 * Zlúči preklad do manifestu: objekty po kľúčoch, zoznamy objektov po prvkoch
 * (dlaždice, filtre), zoznamy textov (poznámka) sa nahradia celé.
 */
function merge(base, over) {
  if (over === undefined || over === null) return base;
  if (Array.isArray(base) && Array.isArray(over)) {
    if (base.length === over.length && base.every(isObj)) return base.map((b, i) => merge(b, over[i]));
    return over;
  }
  if (isObj(base) && isObj(over)) {
    const out = { ...base };
    for (const [k, v] of Object.entries(over)) out[k] = merge(base[k], v);
    return out;
  }
  return over;
}

// Polia view, ktoré sú text na čítanie: prekladá ich preklad (manifest.en.json),
// nie slovník hodnôt.
const TEXT_KEYS = new Set(['title', 'subtitle', 'note', 'xLabel', 'yLabel', 'radiusLabel',
  'frameLabel', 'emptyText', 'sizeLabel', 'legendTitle', 'layerLabels', 'deltaNote', 'unit',
  'xUnit', 'yUnit', 'deltaUnit', 'variantLabel', 'watermark']);

/** Rekurzívne preloží reťazce a kľúče objektov, ktoré sú hodnotami kategórií. */
function translateDeep(o, tr, parentKey) {
  if (typeof o === 'string') return tr(o);
  if (Array.isArray(o)) return o.map(x => translateDeep(x, tr, parentKey));
  if (!isObj(o)) return o;
  const out = {};
  for (const [k, v] of Object.entries(o)) {
    // labels: kľúč je stĺpec (aj stĺpec z pivotu pomenovaný hodnotou), hodnota text
    if (parentKey === 'labels') { out[tr(k)] = v; continue; }
    // `label` pri prepínači, variante a odkaze je text na čítanie, nie hodnota kategórie.
    if (TEXT_KEYS.has(k) || k === 'label' && ['toggle', 'variants', 'more'].includes(parentKey)) {
      out[k] = v; continue;
    }
    out[tr(k)] = translateDeep(v, tr, k);
  }
  return out;
}

/**
 * Prekladač jednej hodnoty zo slovníka.
 * Vstup:  dict (object) — {slovensky: anglicky}
 * Výstup: function(string) -> string (neznámy reťazec vráti nezmenený)
 */
export function valueTranslator(dict) {
  const map = new Map(Object.entries(dict || {}));
  return s => (typeof s === 'string' && map.has(s) ? map.get(s) : s);
}

/**
 * Anglický manifest zo slovenského a prekladu.
 *
 * Vstup:  m (object) — data/manifest.json; en (object) — data/manifest.en.json
 * Výstup: object — manifest s anglickými textami a hodnotami kategórií
 * Príklad: localizeManifest(m, en).views.kpi_prehlad.title -> "The system in numbers"
 *
 * Funkcia je čistá (bez DOM), aby ju validácia mohla spustiť v Node.
 */
export function localizeManifest(m, en) {
  const tr = valueTranslator(en.values);
  const unit = u => (u != null && Object.hasOwn(en.units || {}, u) ? en.units[u] : u);
  const out = { ...m };
  if (en.title) out.title = en.title;
  if (en.subtitle) out.subtitle = en.subtitle;

  // datasety: texty z prekladu, jednotky zo slovníka jednotiek
  out.datasets = {};
  for (const [id, d] of Object.entries(m.datasets || {})) {
    const x = merge(d, en.datasets?.[id]);
    x.unit = unit(x.unit);
    if (x.columns) {
      x.columns = Object.fromEntries(Object.entries(x.columns).map(([c, cd]) =>
        [c, cd.unit != null ? { ...cd, unit: unit(cd.unit) } : cd]));
    }
    out.datasets[id] = x;
  }

  out.views = {};
  for (const [id, v] of Object.entries(m.views || {})) {
    let x = merge(v, en.views?.[id]);
    for (const k of ['unit', 'xUnit', 'yUnit']) if (x[k] != null) x[k] = unit(x[k]);
    if (Array.isArray(x.variants)) {
      x.variants = x.variants.map(vr => {
        const y = { ...vr };
        for (const k of ['unit', 'xUnit', 'yUnit']) if (y[k] != null) y[k] = unit(y[k]);
        if (y.columnFormats) {
          y.columnFormats = Object.fromEntries(Object.entries(y.columnFormats).map(([c, f]) =>
            [c, f.unit != null ? { ...f, unit: unit(f.unit) } : f]));
        }
        return y;
      });
    }
    if (x.tiles) x.tiles = x.tiles.map(tl => ({ ...tl, unit: unit(tl.unit), deltaUnit: unit(tl.deltaUnit) }));
    if (x.columnFormats) {
      x.columnFormats = Object.fromEntries(Object.entries(x.columnFormats).map(([c, f]) =>
        [c, f.unit != null ? { ...f, unit: unit(f.unit) } : f]));
    }
    out.views[id] = translateDeep(x, tr, null);
  }

  out.pages = (m.pages || []).map(p => {
    const x = merge(p, en.pages?.[p.id]);
    if (x.filters) {
      x.filters = x.filters.map(f => ({
        ...f,
        ...(f.values ? { values: f.values.map(tr) } : {}),
        ...(f.default != null ? { default: tr(f.default) } : {}),
      }));
    }
    return x;
  });

  if (m.colors) out.colors = Object.fromEntries(Object.entries(m.colors).map(([k, c]) => [tr(k), c]));
  return out;
}

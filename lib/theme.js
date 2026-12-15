// theme.js — RRZ design tokens for charts.
//
// Farby grafov sú VÝLUČNE z korporátneho manuálu RRZ (Manuál jednotného
// vizuálneho štýlu, 03.04 „Rozšírené farebné prostredie pre potreby grafov“,
// tabuľka `MANUAL` nižšie). `npm run validate:palette` odmietne hex, ktorý
// v manuáli nie je — farba sa nevymýšľa ani „neposúva“, len sa vyberá odtieň.
//
// Výber odtieňa podľa podkladu (tmavý režim je vybraný, nie prevrátený):
//   svetlý režim — kde základná farba nemá na bielom 3 : 1 (WCAG 1.4.11, grafické
//     objekty), berie sa tmavší odtieň tej istej rodiny: korporátna modrá #13B5EA
//     má na bielom 2,4 : 1, preto #2C8DB7; zelená #37B268 2,7 : 1 → #2C8E53;
//     zlatá #DCB47B 1,9 : 1 → #86714F. Červená je #AD2124 namiesto #D82727, lebo
//     s ňou drží pár červená–zelená pri deuteranopii ΔE 8,5 (so #D82727 len 6,3).
//   tmavý režim — základná modrá a zlatá, ostatné svetlé odtiene (na tmavom
//     podklade majú základná červená, tmavomodrá a fialová pod 3 : 1).
//
// Overené (OKLab ΔE ×100, Machado-Oliveira-Fernandes 2009, závažnosť 1,0):
//   svetlý, susedné, 6 slotov : CVD ΔE 8,5 · normálne ΔE 18,4 · všetky ≥ 3 : 1
//   tmavý,  susedné, 6 slotov : CVD ΔE 10,1 · normálne ΔE 23,8 · všetky ≥ 3 : 1
//   prvé 3 sloty, všetky páry: CVD 8,5 / 10,1 · normálne 15,3 / 16,0
// Výnimky (WARN, nie chyba — korporátne odtiene sa nedajú posunúť): zlatá má
// nízku chromu (vyzerá „hnedšie“) a v tmavom režime sú modrá, zelená a zlatá
// svetlejšie než odporúčané pásmo. Identitu série preto vždy nesie aj štítok
// a tabuľka. Hnedá a sivá rodina nie sú sériové sloty (sivá = „Ostatné“).
//
// Po KAŽDEJ zmene: npm run validate:palette

export const SLOT_NAMES = ['blue', 'red', 'green', 'navy', 'gold', 'purple'];

// Korporátna škála z manuálu: rodina → [tmavý 1, tmavý 2, tmavý 3, ZÁKLAD,
// svetlý 1, svetlý 2, svetlý 3]. HEX presne podľa manuálu (kde sa tlačený HEX
// a RGB nepatrne líšia, platí HEX).
export const MANUAL = {
  blue:   ['#18475C', '#246A8A', '#2C8DB7', '#13B5EA', '#61C0EA', '#88CFEE', '#B0DEF4'],
  gold:   ['#5A4C35', '#86714F', '#B39767', '#DCB47B', '#E7CB9B', '#ECD7B4', '#F2E5CD'],
  gray:   ['#242424', '#353537', '#484749', '#58595B', '#7A7A7C', '#9B9B9D', '#BDBDBD'],
  navy:   ['#152343', '#203564', '#2A4687', '#3657A7', '#5F79B9', '#869AC9', '#AFBCDB'],
  brown:  ['#3D2E2A', '#5D463E', '#7B5E53', '#997468', '#AD9086', '#C2ACA4', '#D6C7C3'],
  purple: ['#3E1C3E', '#5E2B5D', '#7D397C', '#9C479B', '#B06CAF', '#C491C3', '#D7B5D7'],
  red:    ['#561010', '#821717', '#AD2124', '#D82727', '#E05252', '#E87D7D', '#EFA9A9'],
  green:  ['#16472A', '#216B3E', '#2C8E53', '#37B268', '#5FC186', '#87D1A4', '#AFE0C3'],
};

// Základná škála (kotvy značky) — pre dokumentáciu a logo.
export const BRAND = Object.fromEntries(Object.entries(MANUAL).map(([k, v]) => [k, v[3]]));

export const PALETTE = {
  light: {
    surface:   '#ffffff',
    plane:     '#f4f6fa',
    inkPrimary:   '#0f1a33',
    inkSecondary: '#44536e',
    inkMuted:     '#6b7890',
    grid:      '#e6eaf1',
    axis:      '#c3cbd9',
    border:    'rgba(15,26,51,0.10)',
    // categorical, fixed order — assigned in sequence, never cycled
    series: ['#2C8DB7', '#AD2124', '#2C8E53', '#3657A7', '#86714F', '#9C479B'],
    other:  '#7A7A7C',
    // sequential: modrá rodina manuálu, svetlá -> tmavá (heatmapa berie 2. a predposledný)
    sequential: ['#B0DEF4', '#88CFEE', '#61C0EA', '#13B5EA', '#2C8DB7', '#246A8A', '#18475C'],
    // ordinal: kroky s rozlíšiteľnou svetlosťou, svetlý koniec >= 2 : 1
    ordinal: ['#61C0EA', '#2C8DB7', '#246A8A', '#18475C'],
    // diverging: tmavomodrá / červená a neutrálny stred
    diverging: { low: '#3657A7', mid: '#eef0f4', high: '#AD2124' },
    // vodopád s obdobím (t−1, t): pri každom póle [skoršie, neskoršie] — dva
    // odtiene tej istej rodiny z manuálu; na bielom tmavne skoršie obdobie.
    periodPoles: { high: ['#AD2124', '#D82727'], low: ['#203564', '#3657A7'] },
    deltaGood: '#216B3E',
    deltaBad:  '#AD2124',
  },
  dark: {
    surface:   '#1a2949',
    plane:     '#101c36',
    inkPrimary:   '#f2f5fa',
    inkSecondary: '#c2ccdd',
    inkMuted:     '#8f9db6',
    grid:      '#28385c',
    axis:      '#3b4c72',
    border:    'rgba(242,245,250,0.12)',
    series: ['#13B5EA', '#E05252', '#5FC186', '#5F79B9', '#DCB47B', '#B06CAF'],
    other:  '#9B9B9D',
    sequential: ['#18475C', '#246A8A', '#2C8DB7', '#13B5EA', '#61C0EA', '#88CFEE', '#B0DEF4'],
    ordinal: ['#88CFEE', '#13B5EA', '#2C8DB7', '#246A8A'],
    diverging: { low: '#5F79B9', mid: '#2b3b5e', high: '#E05252' },
    // Vybrané, nie prevrátené: na tmavom podklade by tmavší pól klesol pod 3 : 1,
    // preto skoršie obdobie drží pól a neskoršie svetlie.
    periodPoles: { high: ['#E05252', '#E87D7D'], low: ['#5F79B9', '#869AC9'] },
    deltaGood: '#5FC186',
    deltaBad:  '#E87D7D',
  },
};

// Status is fixed and never themed: reserved meaning, always shipped with an
// icon + label so the colour never carries the meaning on its own.
export const STATUS = {
  good:     '#0ca30c',
  warning:  '#fab219',
  serious:  '#ec835a',
  critical: '#d03b3b',
};

export const MARKS = {
  barMaxThickness: 24,   // never fill the band — the leftover is air
  barRadius: 4,          // rounded data-end, square at the baseline
  lineWidth: 2,
  markerRadius: 4.5,     // >= 8px diameter
  areaOpacity: 0.10,     // a wash, never a saturated block
  surfaceGap: 2,         // white does the separating, not a stroke
  hairline: 1,
};

export const FONT_STACK =
  "'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";

let current = null;

/** Resolve the active mode from the document, honouring the toggle then the OS. */
export function activeMode() {
  const stamped = document.documentElement.dataset.theme;
  if (stamped === 'light' || stamped === 'dark') return stamped;
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

/** Token set for the active mode. */
export function tokens() {
  const mode = activeMode();
  if (!current || current.mode !== mode) current = { mode, ...PALETTE[mode] };
  return current;
}

/** Invalidate the cached token set (call on theme change). */
export function resetTokens() { current = null; }

/**
 * Colour for series index i. Past the last slot everything folds into "Other" —
 * hues are never cycled or generated, because a 7th generated hue is
 * indistinguishable from an existing slot under CVD.
 */
export function seriesColor(i) {
  const t = tokens();
  return i < t.series.length ? t.series[i] : t.other;
}

// Pevné farby entít naprieč celým webom: manifest `colors` = { názov: slot }.
let entityColors = {};

/**
 * Nastaví pevné priradenie farieb entitám z manifestu.
 *
 * Vstup:  map (object) — { "Reálne": "blue", "Starobný dôchodok": "blue", … };
 *         hodnota je meno slotu zo SLOT_NAMES
 * Výstup: žiadny; platí pre každý ďalší colorMap()
 * Príklad: setEntityColors(manifest.colors)
 */
export function setEntityColors(map) { entityColors = map || {}; }

/**
 * Stable colour map for a list of series keys. Colour follows the *entity*, so
 * filtering a series out never repaints the survivors: the map is built once
 * from the full key list and reused.
 *
 * Entita s pevnou farbou (manifest `colors`) dostane svoj slot v každom grafe,
 * aj keď v ňom nie je prvá — starobný dôchodok je tak modrý všade. Ostatné
 * kľúče berú voľné sloty v poradí a obsadené preskočia. Slot `other` je sivá
 * mimo palety; slot nezaberá.
 *
 * Vstup:  keys (array) — kľúče sérií v poradí, v akom ich graf vidí
 * Výstup: Map kľúč → hex farba
 * Príklad: colorMap(['Všetci poberatelia', 'Reálne', 'Sólo poberatelia'])
 *          → červená, modrá, zelená (pri colors z manifestu)
 */
export function colorMap(keys) {
  const t = tokens();
  const map = new Map();
  const used = new Set();
  for (const k of keys) {
    const slot = entityColors[String(k)];
    // „other" = recesívna sivá ako pri zloženom „Ostatné": položka, ktorá nie je
    // druhom dôchodku (štátne dávky), nemá zaberať farebný slot.
    if (slot === 'other') { map.set(k, t.other); continue; }
    const i = SLOT_NAMES.indexOf(slot);
    if (i >= 0) { map.set(k, t.series[i]); used.add(i); }
  }
  let next = 0;
  for (const k of keys) {
    if (map.has(k)) continue;
    while (used.has(next)) next++;
    map.set(k, seriesColor(next));
    used.add(next++);
  }
  return map;
}

/** Observable Plot `style` block for the active mode. */
export function plotStyle() {
  const t = tokens();
  return {
    background: 'transparent',
    color: t.inkMuted,
    fontFamily: FONT_STACK,
    fontSize: '12px',
    overflow: 'visible',
  };
}

/** Recessive hairline grid + axis options shared by every 2D chart. */
export function axisDefaults() {
  const t = tokens();
  return {
    grid: t.grid,
    stroke: t.axis,
    tickColor: t.inkMuted,
    labelColor: t.inkSecondary,
  };
}

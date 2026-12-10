// template.js — čísla v podnadpisoch sa dosadzujú z dát.
//
// Podnadpis s číslami napísanými rukou zostarne s každým novým reportom: graf
// sa prekreslí, veta pod nadpisom tvrdí staré čísla. Preto podnadpis môže mať
// zástupné znaky {kluc} a view k nim v `values` povie, odkiaľ číslo vziať:
//
//   "subtitle": "Náklady stúpli z {zac} v {m0} na {kon} v {m1}.",
//   "values": {
//     "zac": { "where": {"mesiac": "first"}, "column": "naklady", "agg": "sum",
//              "fmt": "eur", "scale": "mil" },
//     "m0":  { "column": "mesiac", "agg": "first", "fmt": "month", "case": "loc" },
//     "rast": { "expr": "(kon / zac - 1) * 100", "fmt": "pct" }
//   }
//
// Rovnaký modul beží v prehliadači aj vo validácii (Node), takže
// `npm run validate` vyhodnotí každú šablónu nad tými istými riadkami a zlyhá,
// keď sa niektoré číslo nedá spočítať.
//
// Čo šablóna nevie: slovné tvrdenia („takmer štvrtina", „vrchol pri 36 rokoch",
// „zdvojnásobil sa") ostávajú textom a po novom reporte ich treba prečítať.

import { applyTransforms, compile } from './transform.js';
import { num, int, pctSuffix, monthCase, getLang } from './format.js';

const REDUCERS = {
  sum:   vs => vs.reduce((a, b) => a + b, 0),
  mean:  vs => vs.reduce((a, b) => a + b, 0) / vs.length,
  min:   vs => Math.min(...vs),
  max:   vs => Math.max(...vs),
  count: vs => vs.length,
  first: vs => vs[0],
  last:  vs => vs[vs.length - 1],
  // rast v percentách a zmena medzi prvou a poslednou hodnotou (poradie riadkov)
  growth: vs => (vs[vs.length - 1] / vs[0] - 1) * 100,
  change: vs => vs[vs.length - 1] - vs[0],
};

const key = v => (v instanceof Date ? v.getTime() : v);

/**
 * Hodnoty 'first' a 'last' vo `where` znamenajú prvú a poslednú hodnotu stĺpca
 * v dátach (napr. prvý a posledný mesiac) — veta potom drží krok s novým
 * reportom bez zásahu. 'lastFull' je posledná ČÍSELNÁ hodnota (rok, dátum) —
 * v ročnom stĺpci z transformácie `year` s `partial: true` je neúplný rok text
 * („2026 (I.–IX.)"), takže 'lastFull' je posledný celý rok. V obyčajnom stĺpci
 * s rokom je to isté ako 'last'.
 */
const RELATIVE = new Set(['first', 'last', 'lastFull']);

// Poradie hodnôt stĺpca: čísla a dátumy vzostupne, texty za nimi. Pri ročnom
// stĺpci z transformácie `year` s `partial: true` sú celé roky čísla a neúplný
// rok text („2026 (I.–IX.)"), takže 'last' je neúplný rok a 'lastFull' celý.
function ordered(rows, col) {
  const vals = [...new Map(rows.map(r => [key(r[col]), r[col]])).values()].filter(v => v != null);
  const isNum = v => typeof v === 'number' || v instanceof Date;
  return vals.sort((a, b) => (isNum(a) && isNum(b)) ? key(a) - key(b)
    : isNum(a) ? -1 : isNum(b) ? 1 : String(a).localeCompare(String(b)));
}

/**
 * Filter riadkov. Pevné podmienky sa uplatnia prvé, potom relatívne ('first',
 * 'last', 'lastFull') v poradí zápisu — „posledný december" je preto
 * { "mesiac_roka": 12, "mesiac": "last" }.
 */
function filterRows(rows, where) {
  const entries = Object.entries(where || {});
  const plain = Object.fromEntries(entries.filter(([, c]) => !RELATIVE.has(c)));
  let out = Object.keys(plain).length ? applyTransforms(rows, [{ kind: 'filter', where: plain }]) : rows;
  for (const [col, cond] of entries.filter(([, c]) => RELATIVE.has(c))) {
    const vals = ordered(out, col);
    const v = cond === 'first' ? vals[0]
      : cond === 'last' ? vals[vals.length - 1]
      : vals.filter(x => typeof x === 'number' || x instanceof Date).pop();
    if (v == null) return [];
    out = out.filter(r => key(r[col]) === key(v));
  }
  return out;
}

/** Hodnota jedného kľúča bez formátovania (číslo, dátum alebo text). */
function rawValue(def, ctx, done) {
  if (def.expr != null) {
    const scope = {};
    for (const [k, v] of Object.entries(done)) if (typeof v === 'number') scope[k] = v;
    const v = compile(def.expr)(scope);
    if (!Number.isFinite(v)) throw new Error(`výraz "${def.expr}" nedal číslo`);
    return v;
  }
  const dsId = def.dataset || ctx.dataset;
  const bundle = ctx.bundles?.[dsId];
  if (!bundle || bundle.error || !bundle.rows) throw new Error(`dataset "${dsId}" nie je načítaný`);
  let rows = bundle.rows;
  // Transformácia ide pred filtrom, aby sa dalo filtrovať aj podľa stĺpca, ktorý
  // vyrobí (napr. miera z derive). Filter s 'first'/'last' sa ráta z riadkov po nej.
  if (def.transform) rows = applyTransforms(rows, def.transform);
  rows = filterRows(rows, def.where);
  if (!rows.length) throw new Error('filter nenechal žiadny riadok');

  const agg = def.agg || 'last';
  const col = def.column;
  if (!col) throw new Error('chýba "column"');

  if (agg === 'argmax' || agg === 'argmin') {
    const of = def.of;
    let best = null;
    for (const r of rows) {
      const v = r[of];
      if (v == null || Number.isNaN(v)) continue;
      if (!best || (agg === 'argmax' ? v > best[of] : v < best[of])) best = r;
    }
    if (!best) throw new Error(`stĺpec "${of}" nemá čísla`);
    return best[col];
  }
  const reduce = REDUCERS[agg];
  if (!reduce) throw new Error(`neznáme agg "${agg}"`);

  const values = list => list.map(r => r[col]).filter(v => v != null && !(typeof v === 'number' && Number.isNaN(v)));
  if (def.by) {
    const by = [].concat(def.by);
    const groups = new Map();
    for (const r of rows) {
      const k = by.map(b => key(r[b])).join('\u0000');
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(r);
    }
    const per = [...groups.values()].map(g => reduce(values(g)));
    const then = REDUCERS[def.then || 'max'];
    if (!then) throw new Error(`neznáme then "${def.then}"`);
    return then(per);
  }
  const vs = values(rows);
  if (!vs.length) throw new Error(`stĺpec "${col}" je po filtri prázdny`);
  if (agg === 'first' || agg === 'last') return reduce(vs);
  if (vs.some(v => typeof v !== 'number')) throw new Error(`stĺpec "${col}" nie je číselný`);
  return reduce(vs);
}

// Slová mierky v súvislom texte: „893 mil. €" / „€893 million".
const SCALE_WORD = {
  sk: { tis: 'tis.', mil: 'mil.', mld: 'mld.' },
  en: { tis: 'thousand', mil: 'million', mld: 'billion' },
};
const NB = '\u00a0';

/**
 * Slovenská predložka pred číslom: „z" alebo „zo" podľa toho, ako sa číslo
 * vysloví („zo sedemnástich", „z dvanástich"). Rozhoduje prvé vyslovené slovo:
 * štyri, šesť, sedem, štrnásť, šestnásť, sedemnásť, štyridsať, šesťdesiat,
 * sedemdesiat, sto, štyristo, šesťsto, sedemsto.
 *
 * Vstup:  n (number) — číslo tak, ako je vo vete (po delení mierkou)
 * Výstup: boolean — true = „zo"
 * Príklad: needsZo(17.1) -> true; needsZo(12.3) -> false; needsZo(7192) -> true
 */
export function needsZo(n) {
  const x = Math.floor(Math.abs(n));
  // Milióny a tisíce: rozhoduje počet miliónov/tisícov, okrem samotného
  // „milión"/„tisíc" (z milióna, z tisíc).
  for (const unit of [1e6, 1e3]) {
    if (x >= unit) { const k = Math.floor(x / unit); return k === 1 ? false : needsZo(k); }
  }
  if (x >= 100) return [1, 4, 6, 7].includes(Math.floor(x / 100));
  if (x >= 20) return [4, 6, 7].includes(Math.floor(x / 10));
  if (x >= 10) return [14, 16, 17].includes(x);
  return [4, 6, 7].includes(x);
}

/** Predložka pred hodnotou (len po slovensky): z/zo pred číslom, v/vo pred mesiacom. */
function withPrep(text, x, prep) {
  if (!prep || getLang() === 'en') return text;
  if (prep === 'z') return (needsZo(x) ? 'zo' : 'z') + NB + text;
  if (prep === 'v') return (/^[vfVF]/.test(text) ? 'vo' : 'v') + NB + text;
  throw new Error(`neznáma predložka "${prep}"`);
}

/**
 * Hodnota -> text vo vete, podľa jazyka.
 *
 * Vstup:  v (number | Date | string); def (object) — fmt, decimals, divide, scale,
 *         case (pád mesiaca), abs, prep ('z' | 'v', predložka len po slovensky)
 * Výstup: string
 * Príklad: formatValue(893, {fmt:'eur', scale:'mil'}) -> "893 mil. €" / "€893 million"
 *          formatValue(new Date('2026-09-01'), {fmt:'month', case:'loc'}) -> "septembri 2026"
 */
export function formatValue(v, def = {}) {
  const text = formatBare(v, def);
  const x = typeof v === 'number' ? Math.abs(v / (def.divide || 1)) : 0;
  return withPrep(text, x, def.prep);
}

function formatBare(v, def) {
  const lang = getLang();
  const fmt = def.fmt || 'num';
  if (fmt === 'text') return String(v);
  if (fmt === 'month' || fmt === 'monthName' || fmt === 'date') {
    if (!(v instanceof Date)) throw new Error(`fmt "${fmt}" potrebuje dátum`);
    const m = monthCase(v.getUTCMonth(), def.case || 'nom');
    if (fmt === 'monthName') return m;
    if (fmt === 'month') return `${m} ${v.getUTCFullYear()}`;
    return lang === 'en'
      ? `${v.getUTCDate()} ${monthCase(v.getUTCMonth())} ${v.getUTCFullYear()}`
      : `${v.getUTCDate()}.${NB}${v.getUTCMonth() + 1}.${NB}${v.getUTCFullYear()}`;
  }
  if (fmt === 'year') {
    const y = v instanceof Date ? v.getUTCFullYear() : Number(v);
    return String(Math.round(y));
  }
  if (typeof v !== 'number' || !Number.isFinite(v)) throw new Error(`hodnota "${v}" nie je číslo`);
  let x = v / (def.divide || 1);
  if (def.abs) x = Math.abs(x);
  const d = def.decimals ?? (fmt === 'int' ? 0 : 1);
  const n = fmt === 'int' ? int(x) : num(x, d);
  const sw = def.scale ? SCALE_WORD[lang][def.scale] : null;
  if (def.scale && !sw) throw new Error(`neznáma mierka "${def.scale}"`);
  switch (fmt) {
    case 'pct': return n + pctSuffix();
    case 'pp':  return n + (lang === 'en' ? NB + 'pp' : NB + 'p.' + NB + 'b.');
    case 'eur':
      if (lang === 'en') return '€' + n + (sw ? NB + sw : '');
      return n + (sw ? NB + sw : '') + NB + '€';
    case 'num':
    case 'int':
      return n + (sw ? NB + sw : '');
    default:
      throw new Error(`neznámy fmt "${fmt}"`);
  }
}

/**
 * Spočíta a naformátuje všetky hodnoty view.
 *
 * Vstup:  values (object) — `values` z view: {kluc: definícia};
 *         ctx (object) — { bundles: {id: {rows}}, dataset: predvolený dataset }
 * Výstup: { texts: {kluc: string}, raw: {kluc: number|Date|string}, errors: string[] }
 * Príklad: resolveValues({n: {column:'pocet', agg:'sum', fmt:'int'}}, {bundles, dataset:'x'})
 *          -> { texts: {n: "1 234"}, raw: {n: 1234}, errors: [] }
 *
 * Kľúče sa rátajú v poradí zápisu, takže `expr` môže použiť len kľúče nad sebou.
 */
export function resolveValues(values, ctx) {
  const raw = {}, texts = {}, errors = [];
  for (const [k, def] of Object.entries(values || {})) {
    try {
      raw[k] = rawValue(def, ctx, raw);
      if (def.hidden) continue;
      texts[k] = formatValue(raw[k], def);
    } catch (e) {
      errors.push(`{${k}}: ${e.message}`);
    }
  }
  return { texts, raw, errors };
}

/** Zástupné znaky v texte: {kluc}. */
export function placeholders(text) {
  return [...String(text || '').matchAll(/\{([A-Za-z_][\w]*)\}/g)].map(m => m[1]);
}

/**
 * Text so zástupnými znakmi -> hotová veta.
 *
 * Vstup:  text (string); values (object) — `values` z view; ctx (object) ako pri resolveValues
 * Výstup: { text: string, errors: string[] } — nevyhodnotený kľúč sa nahradí „…"
 * Príklad: fillTemplate('Stav k {m}.', {m: {column:'mesiac', fmt:'month', case:'dat'}}, ctx)
 *          -> { text: "Stav k septembru 2026.", errors: [] }
 */
export function fillTemplate(text, values, ctx) {
  if (!text || !/\{[A-Za-z_]/.test(text)) return { text, errors: [] };
  const { texts, errors } = resolveValues(values, ctx);
  const out = String(text).replace(/\{([A-Za-z_][\w]*)\}/g, (m, k, at, all) => {
    // „2,13 mil." na konci vety: bodka skratky je aj bodkou vety, nie „mil.."
    if (k in texts) return all[at + m.length] === '.' ? texts[k].replace(/\.$/, '') : texts[k];
    if (!(values && k in values)) errors.push(`{${k}}: nie je vo "values"`);
    return '…';
  });
  return { text: out, errors };
}

/** Datasety, ktoré hodnoty view potrebujú (okrem jeho vlastného). */
export function valueDatasets(values) {
  return Object.values(values || {}).map(d => d.dataset).filter(Boolean);
}

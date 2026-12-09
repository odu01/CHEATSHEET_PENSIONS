// format.js — formátovanie čísel, percent a mien po slovensky alebo po anglicky.
// Slovensky: nezlomiteľná medzera v tisícoch, desatinná čiarka, „1 234,5 %".
// Anglicky (en-GB): čiarka v tisícoch, desatinná bodka, „1,234.5%", „€1,234".
// Jazyk sa nastaví raz pri štarte (setLang) — všetky funkcie nižšie ho čítajú.

const cache = new Map();
let LANG = 'sk';
let LOCALE = 'sk-SK';

/**
 * Prepne jazyk formátovania.
 * Vstup:  lang (string) — 'sk' alebo 'en'; čokoľvek iné = 'sk'
 * Výstup: nič (mení stav modulu)
 * Príklad: setLang('en'); num(1234.5) -> "1,234.5"
 */
export function setLang(lang) {
  LANG = lang === 'en' ? 'en' : 'sk';
  LOCALE = LANG === 'en' ? 'en-GB' : 'sk-SK';
  cache.clear();
}

/** Aktuálny jazyk formátovania ('sk' | 'en'). */
export function getLang() { return LANG; }

function nf(opts) {
  const key = JSON.stringify(opts);
  let f = cache.get(key);
  if (!f) { f = new Intl.NumberFormat(LOCALE, opts); cache.set(key, f); }
  return f;
}

/** Prípona percent: „ %" po slovensky, „%" po anglicky. */
export function pctSuffix() { return LANG === 'en' ? '%' : '\u00a0%'; }

/** Fixed-decimal number, e.g. 1 234,5 */
export function num(v, decimals = 1) {
  if (v == null || Number.isNaN(v)) return '—';
  return nf({ minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(v);
}

/** Integer with thousands separators. */
export function int(v) {
  if (v == null || Number.isNaN(v)) return '—';
  return nf({ maximumFractionDigits: 0 }).format(Math.round(v));
}

/** Percent, value already in percent units (2.7 -> "2,7 %"). */
export function pct(v, decimals = 1) {
  if (v == null || Number.isNaN(v)) return '—';
  return num(v, decimals) + pctSuffix();
}

/** Percent from a share (0.027 -> "2,7 %"). */
export function share(v, decimals = 1) {
  return pct(v == null ? v : v * 100, decimals);
}

/** Euro amount. */
export function eur(v, decimals = 0) {
  if (v == null || Number.isNaN(v)) return '—';
  return nf({ style: 'currency', currency: 'EUR', minimumFractionDigits: decimals,
              maximumFractionDigits: decimals }).format(v);
}

/** Krátke slová mierky pre dlaždice a osi: tis./mil./mld. alebo k/m/bn. */
const SCALE_SHORT = {
  sk: { 1e3: '\u00a0tis.', 1e6: '\u00a0mil.', 1e9: '\u00a0mld.' },
  en: { 1e3: 'k', 1e6: 'm', 1e9: 'bn' },
};
export function scaleShort(scale) { return SCALE_SHORT[LANG][scale]; }

/**
 * Compact form for stat tiles and axis ticks: 1 284 / 12,9 tis. / 4,2 mld.
 * Slovak scale words, because "12.9K" reads as English on a Slovak page; the
 * English page gets "12.9k" / "4.2bn".
 */
export function compact(v, decimals = 1) {
  if (v == null || Number.isNaN(v)) return '—';
  const a = Math.abs(v);
  if (a >= 1e9) return num(v / 1e9, decimals) + scaleShort(1e9);
  if (a >= 1e6) return num(v / 1e6, decimals) + scaleShort(1e6);
  if (a >= 1e4) return num(v / 1e3, decimals) + scaleShort(1e3);
  return int(v);
}

/** Signed delta for stat tiles, e.g. "+2,4 p. b." */
export function delta(v, unit = '', decimals = 1) {
  if (v == null || Number.isNaN(v)) return '—';
  const s = v > 0 ? '+' : v < 0 ? '−' : '';
  const n = num(Math.abs(v), decimals);
  // po anglicky euro pred číslom a percento bez medzery: „+€30.25", „+0.2%"
  if (getLang() === 'en' && (unit === '€' || unit === 'EUR')) return s + '€' + n;
  if (getLang() === 'en' && unit === '%') return s + n + '%';
  return s + n + (unit ? ' ' + unit : '');
}

/**
 * True when the unit string already states the scale ("tis. osôb", "mil. EUR").
 * Such values must NOT be rescaled again: a column of thousands under the label
 * "tis. osôb" holds 2300 meaning 2,300 thousand, and compacting it to "2 tis."
 * would both lose two digits and re-apply a scale the label already carries.
 */
function unitPreScaled(u) {
  return /\b(tis|mil|mld)\.?\s/.test(u) || /^(tis|mil|mld)\.?$/.test(u.trim())
    || /\b(thousand|million|billion|bn)\b/.test(u);
}

/**
 * Units that count things: whole numbers, no decimals ever. Covers the Slovak
 * words this project actually uses in manifests.
 */
function unitIsCount(u) {
  return /(osôb|osoby|počet|pocet|dôchodk|dochodk|dávk|dávok|davk|davok|poberateľ|poberatel|platiteľ|platitel|prípad|pripad)/.test(u)
    || /\b(persons?|people|pensions?|benefits?|recipients?|beneficiaries|cases?|clients?|count)\b/.test(u);
}

/**
 * Druh jednotky, podľa ktorého sa vyberá formát. Validácia ním overuje, že
 * slovenská jednotka a jej preklad dávajú rovnaký formát.
 *
 * Vstup:  unit (string) — jednotka z manifestu, napr. "mil. EUR", "persons"
 * Výstup: 'pct' | 'prescaled' | 'eur' | 'index' | 'count' | 'num'
 * Príklad: unitKind('mil. EUR') -> 'prescaled'; unitKind('EUR million') -> 'prescaled'
 */
export function unitKind(unit) {
  const u = (unit || '').toLowerCase();
  if (u.includes('%') || u.includes('p. b.') || u.includes('p.b.') || /\bpp\b/.test(u)) return 'pct';
  // Mierka pred menou: „mil. EUR" sú milióny, nie eurá — formát eur by z 893
  // urobil „893 €".
  if (unitPreScaled(u)) return 'prescaled';
  if (u.startsWith('eur') || u.includes('€')) return 'eur';
  if (u.includes('index')) return 'index';
  if (unitIsCount(u)) return 'count';
  return 'num';
}

/**
 * Formatter resolved from a unit string declared in the manifest. Keeps the
 * manifest declarative — a view says `"unit": "% HDP"` and the right formatter
 * follows, so no view needs to carry a format function.
 *
 * This is the FULL-precision formatter: direct labels, tooltips and table cells.
 * For axis ticks use tickFormatter().
 */
export function formatterFor(unit, decimals) {
  switch (unitKind(unit)) {
    case 'pct': return v => num(v, decimals ?? 1) + pctSuffix();
    case 'eur': return v => eur(v, decimals ?? 0);
    // Counts read as whole numbers at full precision here — this formatter feeds
    // table cells, tooltips and direct labels, where "1 134 690" is the useful
    // answer and "1,1 mil." throws away five digits. Axis ticks compact instead;
    // that is tickFormatter's job.
    case 'count': return v => int(v);
    default: return v => num(v, decimals ?? 1);
  }
}

/**
 * Axis-tick formatter: shorter than the label formatter, and never repeats the
 * unit (the axis label carries it). Ticks land on round numbers, so integers
 * print without a decimal tail.
 */
export function tickFormatter(unit, domain) {
  const u = (unit || '').toLowerCase();
  if (!unitPreScaled(u) && unitIsCount(u)) {
    // Raw counts get compacted, but the number of decimals has to come from the
    // SPAN, not the magnitude. A count axis running 1,46–1,73 million rounded to
    // one decimal printed "1,7 mil." on five consecutive ticks.
    const span = Array.isArray(domain) ? Math.abs(domain[1] - domain[0]) : null;
    const decFor = scale => {
      if (span == null) return 1;
      const steps = span / scale;          // how much of the unit the axis covers
      if (steps >= 5) return 0;
      if (steps >= 0.5) return 1;
      return 2;
    };
    return v => {
      const a = Math.abs(v);
      if (a >= 1e6) return num(v / 1e6, decFor(1e6)) + scaleShort(1e6);
      if (a >= 1e4) return num(v / 1e3, decFor(1e3)) + scaleShort(1e3);
      return int(v);
    };
  }
  // Úzky rozsah (POMB 0,8 – 1,1): pri jednom desatinnom mieste vyšlo päť
  // značiek „1,1“ za sebou. Pod pol jednotky rozsahu idú dve desatinné miesta.
  const span = Array.isArray(domain) ? Math.abs(domain[1] - domain[0]) : null;
  const dec = span != null && span < 0.5 ? 2 : 1;
  return v => Number.isInteger(v) ? int(v) : num(v, dec);
}

/** Year range label, e.g. "2024–2070". */
export function yearRange(a, b) { return `${a}–${b}`; }

/**
 * A year is an ordinal label that happens to be a number: no thousands separator
 * and no decimals. Without this a year column renders as "2 010,0".
 */
export function year(v) {
  return v == null || Number.isNaN(v) ? '—' : String(Math.round(v));
}

/** True when a column holds years, by declared type or by its name. */
export function isYearColumn(name, type) {
  return type === 'year' || /^(rok|year|rok_?od|rok_?do)$/i.test(String(name));
}

const MONTHS_SK = ['január', 'február', 'marec', 'apríl', 'máj', 'jún',
                   'júl', 'august', 'september', 'október', 'november', 'december'];
const MONTHS_EN = ['January', 'February', 'March', 'April', 'May', 'June',
                   'July', 'August', 'September', 'October', 'November', 'December'];
// Pády pre vety v podnadpisoch: „do septembra", „k septembru", „v septembri".
const MONTHS_SK_CASE = {
  nom: MONTHS_SK,
  gen: ['januára', 'februára', 'marca', 'apríla', 'mája', 'júna',
        'júla', 'augusta', 'septembra', 'októbra', 'novembra', 'decembra'],
  dat: ['januáru', 'februáru', 'marcu', 'aprílu', 'máju', 'júnu',
        'júlu', 'augustu', 'septembru', 'októbru', 'novembru', 'decembru'],
  loc: ['januári', 'februári', 'marci', 'apríli', 'máji', 'júni',
        'júli', 'auguste', 'septembri', 'októbri', 'novembri', 'decembri'],
};
const months = () => (LANG === 'en' ? MONTHS_EN : MONTHS_SK);

/**
 * Názov mesiaca v páde (slovensky) alebo v jedinom tvare (anglicky).
 * Vstup:  index (int, 0–11); pad (string) — 'nom' | 'gen' | 'dat' | 'loc'
 * Výstup: string
 * Príklad: monthCase(8, 'loc') -> "septembri" (sk) / "September" (en)
 */
export function monthCase(index, pad = 'nom') {
  if (LANG === 'en') return MONTHS_EN[index];
  return (MONTHS_SK_CASE[pad] || MONTHS_SK)[index];
}

/** Month as "12/2024" — compact, unambiguous, and sorts the same as it reads. */
export function monthLabel(v) {
  if (!(v instanceof Date)) return v == null ? '—' : String(v);
  return `${v.getUTCMonth() + 1}/${v.getUTCFullYear()}`;
}

/** Month spelled out, for tooltips where there is room: "december 2024". */
export function monthLong(v) {
  if (!(v instanceof Date)) return v == null ? '—' : String(v);
  return `${months()[v.getUTCMonth()]} ${v.getUTCFullYear()}`;
}

/** Month number 1–12 as a Slovak name; used for heatmap axes. */
export function monthName(n) {
  return months()[Number(n) - 1] || String(n);
}

/** Short month name, for a crowded categorical axis. */
export function monthShort(n) {
  const s = months()[Number(n) - 1];
  return s ? s.slice(0, 3) : String(n);
}

/**
 * Axis tick formatter for a time scale. Over a long span only the year is worth
 * printing; Plot's default would fall back to English month abbreviations.
 */
export function monthTickFormatter(spanMonths) {
  // Len rok: popis dostane iba januárová značka. Pri rade na štyri roky dá Plot
  // značky po štvrťrokoch a os by čítala „2021 2021 2021 2021 2022 …“.
  if (spanMonths > 36) {
    return d => (d instanceof Date ? (d.getUTCMonth() === 0 ? String(d.getUTCFullYear()) : '') : String(d));
  }
  // Rad na dva až tri roky: Plot dá značky po štvrťrokoch a na karte s polovičnou
  // šírkou sa „10/2024 1/2025" zlejú do jedného reťazca. Popis len pri januári a júli.
  if (spanMonths > 18) {
    return d => (d instanceof Date ? (d.getUTCMonth() % 6 === 0 ? monthLabel(d) : '') : String(d));
  }
  return monthLabel;
}

/** ISO "YYYY-MM" — what a Date must look like in a CSV export. */
export function monthISO(v) {
  if (!(v instanceof Date)) return v == null ? '' : String(v);
  return `${v.getUTCFullYear()}-${String(v.getUTCMonth() + 1).padStart(2, '0')}`;
}

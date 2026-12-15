#!/usr/bin/env node
// check-palette.mjs — re-run the accessibility gates on the palette in lib/theme.js.
//
// Farby grafov sú výlučne z korporátneho manuálu RRZ (tabuľka MANUAL v theme.js).
// Kontrola v CI drží dve veci naraz: (1) žiadny hex mimo manuálu, (2) vybrané
// odtiene sú čitateľné — kontrast, farboslepí, odlíšenie bežným zrakom. Farbu
// „opravenú od oka“ by na obrazovke nebolo vidno; tu z nej je červený build.
//
// Gates (OKLab ΔE ×100; Machado-Oliveira-Fernandes 2009 CVD sim at severity 1.0):
//   farba z manuálu · adjacent CVD ΔE >= 8 · normal-vision ΔE >= 15
//   · contrast >= 3:1 vs the mode's own surface
//   (lightness band a chroma floor sú pri odtieňoch z manuálu len WARN)
// Plus: the ordinal ramp is checked as a ramp, and the all-pairs cap is asserted,
// because a scatter/bubble form can put any two slots side by side.
//
// Usage: node tools/check-palette.mjs

import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validate, validateOrdinal, contrast } from './validate_palette.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const src = readFileSync(join(ROOT, 'lib', 'theme.js'), 'utf8');

/** Pull an array of hexes out of theme.js by key, per mode block. */
function grab(mode, key) {
  const block = src.split(`  ${mode}: {`)[1];
  if (!block) throw new Error(`theme.js: nenašiel sa blok "${mode}"`);
  const m = block.match(new RegExp(`${key}:\\s*\\[([^\\]]+)\\]`));
  if (!m) throw new Error(`theme.js: v bloku "${mode}" chýba "${key}"`);
  return m[1].match(/#[0-9a-fA-F]{6}/g) || [];
}
function grabScalar(mode, key) {
  const block = src.split(`  ${mode}: {`)[1];
  const m = block.match(new RegExp(`${key}:\\s*'(#[0-9a-fA-F]{6})'`));
  return m ? m[1] : null;
}

// The all-pairs cap: how many leading slots may appear in a scatter/bubble/map.
const ALL_PAIRS_CAP = 3;

let failed = false;
const capCouldRise = [];

// House rule, stricter than the generic gate. In the generic method a sub-3:1 fill
// is a WARN that merely obligates a relief channel (visible labels or a table
// view). Here it is a hard failure, because this palette was snapped so that every
// slot clears 3:1 against its own surface — so a slot dropping below it can only
// mean someone re-picked a colour by eye. Without this, pasting the raw brand blue
// #13B5EA into the light series (2.4:1 on white) would pass silently.
const STRICT_CONTRAST = true;

// Korporátna výnimka: svetlosť a chroma sú vlastnosti odtieňa z manuálu RRZ,
// ktorý sa nesmie posunúť. Pri farbách z manuálu sú preto WARN (identitu nesie
// aj štítok a tabuľka); kontrast, CVD a odlíšenie bežným zrakom ostávajú tvrdé.
const BRAND_EXEMPT = ['Lightness band', 'Chroma floor'];

const report = (label, r) => {
  console.log(`\n${label}`);
  let bad = 0;
  for (const [check, st, detail] of r.report) {
    const exempt = BRAND_EXEMPT.includes(check) && (st === false || st === 'fail');
    const isFail = !exempt && (st === false || st === 'fail'
      || (STRICT_CONTRAST && st === 'relief' && String(check).startsWith('Contrast')));
    const tag = isFail ? 'FAIL'
      : (st === true || st === 'pass') ? 'PASS' : 'WARN';
    console.log(`  [${tag}] ${String(check).padEnd(22)} ${detail}` +
      (isFail && st === 'relief' ? '  ← domáce pravidlo: v tomto projekte je < 3:1 chyba' : '') +
      (exempt ? '  ← korporátny odtieň z manuálu, povolené' : ''));
    if (isFail) bad++;
  }
  if (bad) failed = true;
};

// ── Brána: každá farba grafu je z korporátneho manuálu ────────────────────────
// Tabuľka MANUAL v theme.js je prepis manuálu jednotného vizuálneho štýlu RRZ.
// Hex mimo nej je chyba — aj keby prešiel všetkými kontrolami čitateľnosti.
{
  const manualBlock = src.split('export const MANUAL = {')[1].split('};')[0];
  const manual = new Set((manualBlock.match(/#[0-9a-fA-F]{6}/g) || []).map(h => h.toUpperCase()));
  const paletteBlock = src.split('export const PALETTE = {')[1].split('\n};')[0];
  // UI neutrály (podklad, písmo, mriežka) nie sú farby dát — kontrolujú sa len dátové kľúče.
  const DATA_KEYS = /^\s*(series|other|sequential|ordinal|diverging|periodPoles|deltaGood|deltaBad):/;
  const off = [];
  for (const line of paletteBlock.split('\n')) {
    if (!DATA_KEYS.test(line) && !/^\s*'#/.test(line)) continue;
    for (const h of line.match(/#[0-9a-fA-F]{6}/g) || []) {
      // stred divergentnej škály je neutrálny podklad, nie farba entity
      if (/mid:\s*'/.test(line) && line.includes(`mid: '${h}'`)) continue;
      if (!manual.has(h.toUpperCase())) off.push(h);
    }
  }
  console.log(`\nkorporátny manuál (${manual.size} farieb)`);
  if (off.length) {
    console.log(`  [FAIL] Farba z manuálu        mimo manuálu: ${[...new Set(off)].join(', ')}`);
    failed = true;
  } else {
    console.log('  [PASS] Farba z manuálu        všetky dátové farby sú z manuálu RRZ');
  }
}

for (const mode of ['light', 'dark']) {
  const surface = grabScalar(mode, 'surface');
  const series = grab(mode, 'series');
  const ordinal = grab(mode, 'ordinal');

  console.log(`\n${'='.repeat(70)}\n${mode.toUpperCase()} — surface ${surface}, ${series.length} kategorických slotov`);

  // adjacent pairlist: stacks, bars, lines
  report(`categorical, adjacent (${series.length} slotov)`,
    validate(series, { mode, surface }));

  // all-pairs: scatter/bubble/small multiples — assert the documented cap holds…
  const capped = validate(series.slice(0, ALL_PAIRS_CAP), { mode, surface, pairs: 'all' });
  report(`categorical, all-pairs (prvé ${ALL_PAIRS_CAP} sloty — limit pre bodové grafy)`, capped);

  // …and note whether it is understated. The cap may only rise if the extra slot
  // passes in BOTH modes — reporting it per mode would invite raising the cap on
  // the strength of the looser one.
  if (series.length > ALL_PAIRS_CAP) {
    const next = validate(series.slice(0, ALL_PAIRS_CAP + 1), { mode, surface, pairs: 'all' });
    if (next.ok) capCouldRise.push(mode);
  }

  report('ordinal ramp', validateOrdinal(ordinal, { mode, surface }));

  // Páry tónov pre vodopád s obdobím (t−1, t). Každý pár je malá ordinálna
  // rampa jedného hue — skoršie a neskoršie obdobie musia byť rozlíšiteľné
  // svetlosťou — a oba tóny sú výplň, takže platí domáce pravidlo 3:1.
  for (const pole of ['high', 'low']) {
    const block = src.split(`  ${mode}: {`)[1];
    const m = block.match(new RegExp(`periodPoles:[^}]*${pole}:\\s*\\[([^\\]]+)\\]`));
    if (!m) { console.error(`theme.js: v bloku "${mode}" chýba periodPoles.${pole}`); failed = true; continue; }
    const pair = m[1].match(/#[0-9a-fA-F]{6}/g) || [];
    const r = validateOrdinal(pair, { mode, surface });
    for (const c of pair) {
      const cr = contrast(c, surface);
      r.report.push(['Contrast vs surface', cr >= 3, `${c} at ${cr.toFixed(2)}:1`]);
    }
    report(`periodPoles.${pole} (vodopád t−1 / t)`, r);
  }
}

console.log(`\n${'='.repeat(70)}`);
if (failed) {
  console.error('PALETA NEPREŠLA — oprav označené kontroly v lib/theme.js.');
  console.error('Postup: vyber iný odtieň tej istej rodiny z MANUAL v lib/theme.js (nevymýšľaj nový hex).');
  process.exit(1);
}
console.log('Paleta prešla všetkými kontrolami v oboch režimoch.');
console.log('WARN = povolené len so sekundárnym kódovaním (priame štítky, medzery, tabuľka).');

if (capCouldRise.length === 2) {
  console.log(`\nNOTE  ${ALL_PAIRS_CAP + 1}. slot prejde all-pairs v oboch režimoch —` +
    ` limit sa dá zvýšiť (scatter v charts2d.js, scatter3d v charts3d.js).`);
} else if (capCouldRise.length === 1) {
  console.log(`\nNOTE  ${ALL_PAIRS_CAP + 1}. slot prejde all-pairs len v režime "${capCouldRise[0]}",` +
    ` v druhom nie — limit ${ALL_PAIRS_CAP} zostáva správny (platí prísnejší režim).`);
}

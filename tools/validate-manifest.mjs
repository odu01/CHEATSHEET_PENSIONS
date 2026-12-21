#!/usr/bin/env node
// validate-manifest.mjs — fail the build before a broken page reaches the web.
//
// This exists because of a concrete failure: the published DYNAMIC_PYRAMID_WEB
// repository does not run. Its filenames and contents are shuffled (plot.js holds
// the model, worker.js holds the CSS, index.html holds the JSON data), worker.js
// is missing entirely, and index.html fetches data/anchors.json — a path that is
// not in the repository. Nothing caught it, because nothing checked that the
// files a page loads actually exist.
//
// So this script asserts:
//   1. every referenced file exists on disk
//   2. every <script>/<link>/import path in the HTML and JS resolves
//   3. every dataset a view names is declared, and every column it uses is in the CSV
//   4. every view a page lists exists, and no view is orphaned
//   5. required keys per chart type are present
//   6. every dataset declares provenance (source or an explicit illustrative flag)
//
// Usage: node tools/validate-manifest.mjs

import { readFileSync, existsSync, readdirSync } from 'node:fs';
import { join, dirname, resolve as resolvePath } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseCsv } from './lib/csv.mjs';
import { parseDatasetText, setValueTranslator } from '../lib/data.js';
import { fillTemplate, placeholders } from '../lib/template.js';
import { setLang, unitKind } from '../lib/format.js';
import { localizeManifest, valueTranslator } from '../lib/i18n.js';
import { expandVariants } from '../lib/variant.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const errors = [];
const warnings = [];
const err = m => errors.push(m);
const warn = m => warnings.push(m);

// ── required keys per view type ──────────────────────────────────────────────
const REQUIRED = {
  line:            ['dataset', 'x', 'y'],
  area:            ['dataset', 'x', 'y'],
  'area-stacked':  ['dataset', 'x', 'y', 'series'],
  column:          ['dataset', 'x', 'y'],
  bar:             ['dataset', 'x', 'y'],
  'bar-stacked':   ['dataset', 'x', 'y', 'series'],
  'bar-stacked-h': ['dataset', 'x', 'y', 'series'],
  'bar-grouped':   ['dataset', 'x', 'y', 'series'],
  scatter:         ['dataset', 'x', 'y'],
  heatmap:         ['dataset', 'x', 'y', 'value'],
  pyramid:         ['dataset', 'y', 'value', 'series'],
  bubbles:         ['dataset', 'x', 'y'],
  barrank:         ['dataset', 'x', 'y', 'frame'],
  mountain:        ['dataset', 'x', 'y'],
  sankey:          ['dataset', 'source', 'target', 'value', 'layers'],
  waterfall:       ['dataset', 'x', 'y'],
  boxplot:         ['dataset', 'x', 'low', 'q1', 'median', 'q3', 'high'],
  surface3d:       ['dataset', 'x', 'y', 'z'],
  scatter3d:       ['dataset', 'x', 'y', 'z'],
  tiles:           ['tiles'],
  table:           ['dataset'],
};

// Keys holding an ARRAY of column names (sankey's two layer columns).
const COLUMN_LIST_KEYS = ['layers'];

// Keys whose value must name a real column in the view's dataset.
// `size` is deliberately NOT here: in this manifest `size` is the card height
// ("s"/"m"/"l"/"xl"). The bubble radius column is `radius`.
const COLUMN_KEYS = ['x', 'y', 'z', 'value', 'series', 'label', 'totalFlag', 'period',
                     'radius', 'frame', 'source', 'target', 'low', 'q1', 'median', 'q3', 'high'];

/**
 * Columns a transform pipeline creates. They are legal targets even though they
 * are not in the CSV header — `derive` and `aggregate` invent them.
 */
function producedBy(pipeline) {
  const produced = new Set();
  for (const t of pipeline || []) {
    if (t.into) produced.add(t.into);
    if (t.monthInto) produced.add(t.monthInto);      // year: kalendárny mesiac
    if (t.kind === 'unpivot') { produced.add(t.into || 'kategoria'); produced.add(t.value || 'hodnota'); }
    if (t.kind === 'aggregate') {
      if (t.values) for (const c of Object.keys(t.values)) produced.add(c);
      else produced.add(t.into || t.value);
    }
    if (t.kind === 'expand') produced.add(t.into || t.column);
    if (t.kind === 'index') produced.add(t.into || t.value);
    if (t.kind === 'pivot' && t.key) produced.add('*');   // pivot column names are data-dependent
    if (t.kind === 'bin') {
      const into = t.into || ((t.column || '') + '_pasmo');
      produced.add(into);
      produced.add(into + '_od');                        // numeric band start
    }
    if (t.kind === 'quantiles') {
      const into = t.into || 'kvantil';
      for (const sfx of ['', '_poradie', '_od', '_do', '_podiel_pct']) produced.add(into + sfx);
    }
    if (t.kind === 'cumsum') {
      const suffix = t.suffix || '_kum';
      for (const c of (t.columns || [t.column])) {
        produced.add(c + suffix);
        if (t.share) produced.add(c + suffix + '_pct');
      }
    }
  }
  return produced;
}

// ── 1. manifest parses ──────────────────────────────────────────────────────
const manifestPath = join(ROOT, 'data', 'manifest.json');
if (!existsSync(manifestPath)) {
  console.error('FATAL: data/manifest.json chýba');
  process.exit(1);
}
let manifest;
try {
  manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
} catch (e) {
  console.error(`FATAL: data/manifest.json nie je platný JSON — ${e.message}`);
  process.exit(1);
}

// ── 2. datasets: file exists, header matches declared columns ───────────────
const headers = {};      // datasetId -> Set(column names)
// Hodnoty stĺpcov CSV (dataset → stĺpec → množina hodnôt) — pre kontrolu `toggle`.
const csvValues = {};

for (const [id, def] of Object.entries(manifest.datasets || {})) {
  if (!def.file) { err(`dataset "${id}": chýba "file"`); continue; }

  // A planned dataset declares the shape data will arrive in, so the page and its
  // contract can be reviewed before the file exists. In exchange it must be
  // fully specified: without columns there would be nothing to check later, and
  // without a note nobody knows what to go and fetch.
  if (def.planned) {
    if (existsSync(join(ROOT, def.file)))
      err(`dataset "${id}": je označený "planned", ale ${def.file} už existuje — zruš príznak`);
    if (!def.columns || !Object.keys(def.columns).length)
      err(`dataset "${id}": "planned" dataset musí deklarovať "columns" (kontrakt pre dodávateľa dát)`);
    if (!def.note)
      err(`dataset "${id}": "planned" dataset musí mať "note" s tým, čo presne sa má dodať`);
    for (const [name, c] of Object.entries(def.columns || {})) {
      if (!c.label) warn(`dataset "${id}": stĺpec "${name}" bez "label" — kontrakt je bez neho menej jasný`);
    }
    headers[id] = new Set(Object.keys(def.columns || {}));
    continue;
  }

  const p = join(ROOT, def.file);
  if (!existsSync(p)) { err(`dataset "${id}": súbor ${def.file} neexistuje`); continue; }

  const text = readFileSync(p, 'utf8').replace(/^﻿/, '');
  if (!text.trim()) { err(`dataset "${id}": ${def.file} je prázdny`); continue; }

  let cols;
  if (def.file.endsWith('.json')) {
    try {
      const json = JSON.parse(text);
      const rows = Array.isArray(json) ? json : json.rows;
      if (!Array.isArray(rows) || !rows.length) throw new Error('žiadne riadky');
      cols = Object.keys(rows[0]);
    } catch (e) { err(`dataset "${id}": ${def.file} — ${e.message}`); continue; }
  } else {
    // Skutočný parser, nie split(','): text v úvodzovkách smie obsahovať
    // čiarku a predtým taký riadok vyzeral ako riadok navyše so stĺpcom.
    const grid = parseCsv(text);
    cols = (grid[0] || []).map(s => s.trim());
    const bad = grid.findIndex((r, i) => i > 0 && r.length !== cols.length);
    if (bad > 0) err(`dataset "${id}": ${def.file} riadok ${bad + 1} má iný počet stĺpcov než hlavička`);
    csvValues[id] = col => {
      const j = cols.indexOf(col);
      return new Set(grid.slice(1).map(r => (r[j] ?? '').trim()));
    };
  }
  headers[id] = new Set(cols);

  for (const name of Object.keys(def.columns || {})) {
    if (!headers[id].has(name))
      err(`dataset "${id}": manifest deklaruje stĺpec "${name}", v ${def.file} nie je (má: ${[...headers[id]].join(', ')})`);
  }
  // A codelist reference that does not resolve means the column silently keeps
  // its raw codes on screen — "PCV" in a legend instead of a category name.
  for (const [name, c] of Object.entries(def.columns || {})) {
    if (c.codelist && !manifest.dimensions?.[c.codelist])
      err(`dataset "${id}": stĺpec "${name}" odkazuje na codelist "${c.codelist}", ` +
          `ktorý v manifeste v "dimensions" nie je`);
  }
  // provenance is not optional for a public statistics page
  if (!def.source && def.illustrative !== true && def.planned !== true)
    err(`dataset "${id}": chýba "source" — alebo ho označ "illustrative": true`);
  // Jednotka má zmysel len tam, kde je čo formátovať: tabuľka samých textov
  // (podmienky nároku, pravidlá) žiadne číslo nekreslí a jednotku nepotrebuje.
  const hasNumbers = Object.values(def.columns || {})
    .some(c => c.measure || ['number', 'int'].includes(c.type));
  if (!def.unit && hasNumbers)
    warn(`dataset "${id}": chýba "unit", formátovanie čísel padne na predvolené`);
}

// ── 2b. integrity checks (second pass: every header is known by now) ────────
// A check that points at a missing dataset or column never runs, and a check
// that never runs is worse than no check at all: it makes the data look verified.
// This has to be a separate pass — in the loop above `headers` is only half
// filled, so a check aimed at a dataset declared further down would skip.
for (const [id, def] of Object.entries(manifest.datasets || {})) {
  for (const chk of def.checks || []) {
    if (chk.kind !== 'sum') { err(`dataset "${id}": neznámy druh kontroly "${chk.kind}"`); continue; }
    if (!headers[id]) continue;                     // súbor sám už bol nahlásený
    if (chk.column && !headers[id].has(chk.column))
      err(`dataset "${id}": kontrola počíta stĺpec "${chk.column}", ktorý v súbore nie je`);
    for (const k of Object.keys(chk.where || {}))
      if (!headers[id].has(k))
        err(`dataset "${id}": kontrola filtruje podľa "${k}", ktorý v súbore nie je`);
    const ed = chk.equalsDataset;
    if (ed) {
      if (!manifest.datasets?.[ed.dataset])
        err(`dataset "${id}": kontrola odkazuje na neexistujúci dataset "${ed.dataset}"`);
      else if (!headers[ed.dataset])
        err(`dataset "${id}": kontrola číta z "${ed.dataset}", ktorý sa nedá prečítať`);
      else if (!headers[ed.dataset].has(ed.column))
        err(`dataset "${id}": kontrola číta "${ed.column}" z "${ed.dataset}", tam taký stĺpec nie je`);
      for (const k of Object.keys(ed.where || {}))
        if (headers[ed.dataset] && !headers[ed.dataset].has(k))
          err(`dataset "${id}": kontrola filtruje "${ed.dataset}" podľa "${k}", ktorý tam nie je`);
    }
    if (chk.equals == null && !ed)
      err(`dataset "${id}": kontrola nemá "equals" ani "equalsDataset" — nie je s čím porovnávať`);
  }
}

// ── 2c. pevné farby entít: len sloty, ktoré paleta pozná ─────────────────────
const SLOTS = ['blue', 'red', 'green', 'navy', 'gold', 'purple'];
for (const [name, slot] of Object.entries(manifest.colors || {})) {
  if (slot === 'other') continue;   // recesívna sivá mimo palety
  if (!SLOTS.includes(slot))
    err(`colors: „${name}“ má slot „${slot}“, paleta pozná ${SLOTS.join(', ')}`);
}

// ── 3. views: required keys, real dataset, real columns ─────────────────────
const views = manifest.views || {};
// Variant karty (eurá / % mzdy …) je samostatná podoba view: každý sa kontroluje
// ako celé view — stĺpce, transformácie, šablóna podnadpisu.
for (const [id, v] of Object.entries(views)) {
  if (v.variants == null) continue;
  const vs = v.variants;
  if (!Array.isArray(vs) || vs.length < 2) { err(`view "${id}": "variants" má byť zoznam aspoň dvoch variantov`); continue; }
  const ids = vs.map(x => x?.id);
  if (ids.some(x => typeof x !== 'string' || !x)) err(`view "${id}": každý variant potrebuje "id"`);
  if (new Set(ids).size !== ids.length) err(`view "${id}": dva varianty s rovnakým "id"`);
  for (const x of vs) {
    if (!x?.label) err(`view "${id}": variant "${x?.id}" nemá "label" (text tlačidla)`);
    for (const k of ['type', 'dataset', 'span', 'frame', 'variants'])
      if (x && k in x) err(`view "${id}": variant "${x.id}" nesmie meniť "${k}" — karta by pri prepnutí skákala`);
  }
}
const checkedViews = expandVariants(views);
for (const [id, v] of Object.entries(checkedViews)) {
  if (!v.type) { err(`view "${id}": chýba "type"`); continue; }
  const req = REQUIRED[v.type];
  if (!req) { err(`view "${id}": neznámy typ "${v.type}" (známe: ${Object.keys(REQUIRED).join(', ')})`); continue; }
  for (const key of req) if (v[key] == null) err(`view "${id}" (${v.type}): chýba povinný kľúč "${key}"`);

  if (!v.title) warn(`view "${id}": chýba "title"`);
  // Prepínač, ktorého hodnota v dátach nie je, by nerobil nič a tváril sa, že funguje.
  if (v.toggle) {
    const tg = v.toggle;
    if (!tg.column || tg.value == null || !tg.label)
      err(`view "${id}": "toggle" potrebuje column, value a label`);
    else if (headers[v.dataset] && !headers[v.dataset].has(tg.column))
      err(`view "${id}": "toggle" filtruje stĺpec "${tg.column}", ktorý v datasete nie je`);
    else if (csvValues[v.dataset] && !csvValues[v.dataset](tg.column).has(String(tg.value)))
      err(`view "${id}": hodnota "${tg.value}" z "toggle" v stĺpci "${tg.column}" nie je — prepínač by nič neskryl`);
  }
  // Poznámka je zoznam viet. Reťazec rozsypaný na písmená (list("…") v skripte)
  // vykreslí pod grafom stĺpec po jednom znaku a kartu natiahne na tisíce pixelov.
  if (v.note != null) {
    const notes = Array.isArray(v.note) ? v.note : [v.note];
    if (notes.some(n => typeof n !== 'string'))
      err(`view "${id}": "note" má byť text alebo zoznam textov`);
    else if (notes.length > 1 && notes.filter(n => n.trim().length <= 1).length >= 3)
      err(`view "${id}": "note" je rozsypaný na jednotlivé znaky (${notes.length} položiek) — má byť zoznam viet`);
  }
  // Dolná hranica šírky prepína plochu do posúvateľného režimu, takže preklep
  // („minWidth": "660") by graf ticho nechal na šírke okna.
  if (v.minWidth != null && (typeof v.minWidth !== 'number' || v.minWidth < 280))
    err(`view "${id}": "minWidth" má byť číslo aspoň 280 (je ${JSON.stringify(v.minWidth)})`);
  if (!v.dataset) continue;
  if (!manifest.datasets?.[v.dataset]) { err(`view "${id}": dataset "${v.dataset}" nie je v manifeste`); continue; }
  const cols = headers[v.dataset];
  if (!cols) continue;
  // `append` zlepí riadky ďalších datasetov pod hlavný — musia mať tie isté stĺpce,
  // inak by v ich riadkoch chýbali hodnoty a graf by ich ticho vynechal.
  for (const extra of v.append || []) {
    if (!manifest.datasets?.[extra]) { err(`view "${id}": append "${extra}" nie je v manifeste`); continue; }
    const ec = headers[extra];
    if (!ec) continue;
    const diff = [...new Set([...cols].filter(c => !ec.has(c)).concat([...ec].filter(c => !cols.has(c))))];
    if (diff.length)
      err(`view "${id}": append "${extra}" má iné stĺpce než "${v.dataset}" (rozdiel: ${diff.join(', ')})`);
  }

  const produced = producedBy(v.transform);
  const known = c => cols.has(c) || produced.has(c) || produced.has('*');

  for (const key of COLUMN_KEYS) {
    const c = v[key];
    if (typeof c === 'string' && !known(c))
      err(`view "${id}": ${key}="${c}" nie je stĺpec datasetu "${v.dataset}" (má: ${[...cols].join(', ')})`);
  }
  for (const key of COLUMN_LIST_KEYS) {
    for (const c of (Array.isArray(v[key]) ? v[key] : [])) {
      if (!known(c))
        err(`view "${id}": ${key} obsahuje "${c}", ktorý v datasete "${v.dataset}" nie je`);
    }
  }
  for (const c of v.tableColumns || []) {
    if (!known(c)) err(`view "${id}": tableColumns obsahuje "${c}", ktorý v datasete "${v.dataset}" nie je`);
  }
  for (const t of v.transform || []) {
    for (const c of Object.keys(t.where || {})) {
      if (!known(c)) err(`view "${id}": transform filtruje podľa "${c}", ktorý v datasete "${v.dataset}" nie je`);
    }
  }
  // A tile may name its own dataset and carry its own transform pipeline, so it
  // is resolved against that, not against the view's dataset.
  for (const tile of v.tiles || []) {
    if (!tile.label) err(`view "${id}": tile bez "label"`);
    const ds = tile.dataset || v.dataset;
    if (tile.dataset && !manifest.datasets?.[tile.dataset]) {
      err(`view "${id}": tile "${tile.label}" odkazuje na neexistujúci dataset "${tile.dataset}"`);
      continue;
    }
    const tileCols = headers[ds];
    if (!tileCols) continue;
    const tileProduced = producedBy(tile.transform);
    const tileKnown = c => tileCols.has(c) || tileProduced.has(c) || tileProduced.has('*');
    if (tile.value && !tileKnown(tile.value))
      err(`view "${id}": tile "${tile.label}" používa "${tile.value}", ktorý v datasete "${ds}" nie je`);
    for (const t of tile.transform || []) {
      for (const c of Object.keys(t.where || {})) {
        if (!tileKnown(c)) err(`view "${id}": tile "${tile.label}" filtruje podľa "${c}", ktorý v datasete "${ds}" nie je`);
      }
    }
  }
}

// ── 4. pages reference real views; no orphans ──────────────────────────────
const used = new Set();
for (const page of manifest.pages || []) {
  if (!page.id) err('page bez "id"');
  if (!page.label) warn(`page "${page.id}": chýba "label"`);
  if (!page.views?.length) err(`page "${page.id}": žiadne views`);
  // Variant celej stránky musí mať aspoň jednu kartu, ktorá ho pozná.
  if (page.variant) {
    const opts = page.variant.options || [];
    if (opts.length < 2 || opts.some(o => !o.id || !o.label))
      err(`page "${page.id}": "variant" potrebuje aspoň dve možnosti s "id" a "label"`);
    const knows = (page.views || []).filter(vid => views[vid]?.variants?.some(x => opts.some(o => o.id === x.id)));
    if (!knows.length) err(`page "${page.id}": "variant" nepozná žiadna karta stránky`);
  }
  for (const vid of page.views || []) {
    if (!views[vid]) err(`page "${page.id}": view "${vid}" nie je v manifeste`);
    used.add(vid);
    // Náhradná karta stojí na tom istom mieste mriežky a pod tým istým filtrom.
    const fb = views[vid]?.fallback;
    if (fb != null) {
      if (!views[fb]) err(`view "${vid}": "fallback" odkazuje na neexistujúci view "${fb}"`);
      else {
        used.add(fb);
        if (views[fb].fallback) err(`view "${vid}": náhradná karta "${fb}" nesmie mať vlastný "fallback"`);
        if ((views[fb].span ?? 12) !== (views[vid].span ?? 12))
          err(`view "${vid}": náhradná karta "${fb}" má iný "span" — mriežka by sa pri prepnutí rozsypala`);
        if ((page.views || []).includes(fb))
          err(`page "${page.id}": "${fb}" je náhradná karta pre "${vid}" aj samostatná karta stránky`);
      }
    }
  }
  // A filter may also target a column that a transform on this page produces
  // (`expand` inventing a property column, say). That only works where the view
  // says where the filter lands, so require a `pageFilter` marker as well — a
  // filter with nowhere to go would silently do nothing.
  const derivedHere = new Set();
  const marked = new Set();
  for (const vid of page.views || []) {
    const v = views[vid];
    if (!v) continue;
    for (const c of producedBy(v.transform)) derivedHere.add(c);
    if (v.transform?.some(t => t.kind === 'pageFilter')) marked.add(vid);
  }
  // Mriežka má dvanásť stĺpcov a každý riadok stránky má dať presne dvanásť.
  // Nedopočítaný riadok nechá vedľa karty dieru, prepočítaný ju pretlačí na
  // ďalší riadok — oboje vyzerá ako náhoda a oboje sa dá spočítať dopredu.
  let row = 0;
  const rows = [];
  for (const vid of page.views || []) {
    const span = views[vid]?.span ?? 12;
    if (row + span > 12) { rows.push(row); row = span; } else row += span;
  }
  rows.push(row);
  const short = rows.filter(r => r !== 12).length;
  if (short)
    err(`page "${page.id}": ${short} z ${rows.length} riadkov mriežky nedáva 12 ` +
        `(je ${rows.join(' + ')} | spany: ${(page.views || []).map(v => views[v]?.span ?? 12).join(', ')})`);

  for (const f of page.filters || []) {
    if (!f.column) err(`page "${page.id}": filter bez "column"`);
    if (f.dataset && !manifest.datasets?.[f.dataset])
      err(`page "${page.id}": filter odkazuje na neexistujúci dataset "${f.dataset}"`);
    const inData = f.dataset && headers[f.dataset] && f.column && headers[f.dataset].has(f.column);
    if (f.dataset && headers[f.dataset] && f.column && !inData) {
      if (!derivedHere.has(f.column))
        err(`page "${page.id}": filter podľa "${f.column}", ktorý v datasete "${f.dataset}" nie je ` +
            `a ani ho žiadna transformácia na stránke nevyrába`);
      else if (!marked.size)
        err(`page "${page.id}": filter podľa "${f.column}" vyrába transformácia, ale žiadny view ` +
            `na stránke nemá krok { "kind": "pageFilter" } — filter by nemal kam pôsobiť`);
      else if (!f.values?.length)
        err(`page "${page.id}": filter podľa vyrobeného stĺpca "${f.column}" musí mať "values" ` +
            `— v dátach ten stĺpec nie je, takže sa hodnoty nedajú prečítať`);
      else
        for (const vid of page.views || [])
          if (views[vid] && !marked.has(vid) && !(views[vid].ignoreFilters || []).includes(f.column))
            warn(`page "${page.id}": view "${vid}" nemá krok "pageFilter", filter "${f.column}" ` +
                 `sa naň nevzťahuje`);
    }
  }

  // Filter stránky a pevný filter v karte na ten istý stĺpec sa vylučujú: pri
  // inej hodnote, než má karta natvrdo, ostane karta prázdna — a dlaždica so
  // "agg": "sum" ukáže nulu, ktorá sa tvári ako číslo. (Tak sa to stalo na
  // stránke „Podľa kategórie": rok 2024 v dlaždiciach, filter Rok nad nimi.)
  const pageCols = new Set((page.filters || []).map(f => f.column).filter(Boolean));
  for (const vid of page.views || []) {
    const v = views[vid];
    if (!v) continue;
    const pipelines = [['', v.transform], ...(v.tiles || []).map(t => [` (dlaždica „${t.label}")`, t.transform])];
    for (const [where, pipeline] of pipelines) {
      for (const t of pipeline || []) {
        if (t.kind !== 'filter') continue;
        for (const c of Object.keys(t.where || {})) {
          if (pageCols.has(c))
            err(`page "${page.id}": view "${vid}"${where} má pevný filter na "${c}", ` +
                `ktorý už filtruje stránka — pri inej hodnote filtra bude karta prázdna`);
        }
      }
    }
  }
}
for (const id of Object.keys(views)) if (!used.has(id)) warn(`view "${id}" nie je na žiadnej stránke`);
// Odkaz z karty na podstránku (`more`) musí viesť na existujúcu stránku.
for (const [id, v] of Object.entries(views)) {
  if (v.more == null) continue;
  if (!v.more.page || !v.more.label) err(`view "${id}": "more" potrebuje "page" a "label"`);
  else if (!(manifest.pages || []).some(p => p.id === v.more.page))
    err(`view "${id}": "more" vedie na stránku "${v.more.page}", ktorá nie je v manifeste`);
}

const ids = (manifest.pages || []).map(p => p.id);
const dupes = ids.filter((v, i) => ids.indexOf(v) !== i);
if (dupes.length) err(`duplicitné page id: ${[...new Set(dupes)].join(', ')}`);

// ── 5. every asset the HTML and the modules load actually exists ────────────
// This is the check that would have caught the shuffled-filenames failure.
function checkAssetRefs(file, patterns) {
  if (!existsSync(join(ROOT, file))) { err(`${file} neexistuje`); return; }
  const text = readFileSync(join(ROOT, file), 'utf8');
  for (const re of patterns) {
    for (const m of text.matchAll(re)) {
      const ref = m[1].split('?')[0];     // „style.css?v=…" → style.css
      if (/^(https?:)?\/\//.test(ref) || ref.startsWith('data:') || ref.startsWith('#')) continue;
      const target = ref.startsWith('.')
        ? resolvePath(join(ROOT, dirname(file)), ref)
        : join(ROOT, ref);
      if (!existsSync(target)) err(`${file}: odkazuje na "${ref}", ktorý neexistuje`);
    }
  }
}

checkAssetRefs('index.html', [
  /<script[^>]+src="([^"]+)"/g,
  /<link[^>]+href="([^"]+)"/g,
]);

const IMPORT_RE = [
  /(?:^|\s)import\s[^'"]*from\s*['"]([^'"]+)['"]/gm,
  /import\s*\(\s*['"]([^'"]+)['"]\s*\)/g,
];
for (const f of ['app.js', ...readdirSync(join(ROOT, 'lib')).filter(f => f.endsWith('.js')).map(f => 'lib/' + f)]) {
  checkAssetRefs(f, IMPORT_RE);
}

// The lazily-loaded 3D bundle is a string, not an import — check it by name.
{
  const src = readFileSync(join(ROOT, 'lib', 'charts3d.js'), 'utf8');
  const m = src.match(/const SRC\s*=\s*['"]([^'"]+)['"]/);
  if (!m) err('lib/charts3d.js: nenašiel sa SRC pre Plotly bundle');
  else if (!existsSync(join(ROOT, m[1]))) err(`lib/charts3d.js: SRC "${m[1]}" neexistuje`);
}

// ── 6. šablóny podnadpisov: každé {cislo} sa dá spočítať z dát ──────────────
// Rovnaký kód ako v prehliadači (lib/template.js nad lib/data.js), takže čo
// prejde tu, vykreslí sa aj na webe. Po novom reporte to zachytí hodnotu, ktorej
// filter už nič nenájde (napr. obdobie „2025–2028" v parametroch zmizlo).
const VALUE_KEYS = new Set(['dataset', 'where', 'transform', 'column', 'agg', 'of', 'by', 'then',
  'expr', 'fmt', 'decimals', 'divide', 'scale', 'case', 'abs', 'prep', 'hidden']);
// Datasety sa parsujú lenivo a raz na jazyk: v EN prejdú riadky slovníkom hodnôt.
function makeBundles(m) {
  const cache = {};
  return new Proxy({}, {
    get(_, id) {
      if (typeof id !== 'string') return undefined;
      if (id in cache) return cache[id];
      const def = m.datasets?.[id];
      let b;
      try {
        b = def ? parseDatasetText(readFileSync(join(ROOT, def.file), 'utf8'), def.file,
          { ...def, __codelists: m.dimensions }) : undefined;
      } catch (e) { b = { error: e.message }; }
      return (cache[id] = b);
    },
  });
}
const bundleProxy = makeBundles(manifest);
let templated = 0;
function checkTemplates(lang, vs, bundles) {
  setLang(lang);
  for (const [vid, v] of Object.entries(vs)) {
    for (const field of ['title', 'note']) {
      if ([].concat(v[field] || []).some(t => placeholders(t).length))
        err(`view "${vid}" (${lang}): zástupné znaky {…} sú len v "subtitle", nie v "${field}"`);
    }
    const sub = v.subtitle;
    if (!placeholders(sub).length) continue;
    if (lang === 'sk') templated++;
    const { text, errors: es } = fillTemplate(sub, v.values, { bundles, dataset: v.dataset });
    for (const e of es) err(`view "${vid}" (${lang}): podnadpis ${e}`);
    if (lang === 'en' && SK_LETTERS.test(text))
      err(`view "${vid}" (en): dosadený podnadpis obsahuje slovenský text — „${text.slice(0, 120)}"`);
  }
  setLang('sk');
}
const SK_LETTERS = /[áäčďéíĺľňóôŕšťúýžÁÄČĎÉÍĹĽŇÓÔŔŠŤÚÝŽ]/;
for (const [vid, v] of Object.entries(checkedViews)) {
  for (const [k, def] of Object.entries(v.values || {})) {
    for (const key of Object.keys(def)) {
      if (!VALUE_KEYS.has(key)) err(`view "${vid}": values.${k} má neznámy kľúč "${key}"`);
    }
    if (def.dataset && !manifest.datasets?.[def.dataset])
      err(`view "${vid}": values.${k} odkazuje na dataset "${def.dataset}", ktorý nie je v manifeste`);
  }
  if (v.values && !placeholders(v.subtitle).length)
    warn(`view "${vid}": má "values", ale podnadpis nemá žiadne {…}`);
}
checkTemplates('sk', checkedViews, bundleProxy);

// ── 7. anglická verzia (data/manifest.en.json) ──────────────────────────────
// Preklad má rovnaké kľúče ako manifest. Zlyhania, ktoré odtiaľto hrozia, sú
// tiché: premenované view nechá mŕtvy preklad a karta ostane po slovensky;
// slovník hodnôt, ktorý sa zhoduje s menom stĺpca, premenuje stĺpec vo view a
// graf ostane prázdny; dve slovenské hodnoty s rovnakým prekladom splynú.
const enPath = join(ROOT, 'data', 'manifest.en.json');
let en = null;
try { en = JSON.parse(readFileSync(enPath, 'utf8')); }
catch (e) { err(`data/manifest.en.json: ${e.message}`); }

if (en) {
  // 7a. každá cesta prekladu existuje v slovenskom manifeste
  const walk = (over, base, path) => {
    if (base === undefined) { err(`manifest.en.json: "${path}" v slovenskom manifeste nie je`); return; }
    if (Array.isArray(over)) {
      if (!Array.isArray(base)) return;
      if (base.length !== over.length && over.some(o => o && typeof o === 'object'))
        err(`manifest.en.json: "${path}" má ${over.length} prvkov, slovenský manifest ${base.length}`);
      over.forEach((o, i) => { if (o && typeof o === 'object' && base[i] !== undefined) walk(o, base[i], `${path}[${i}]`); });
      return;
    }
    if (over && typeof over === 'object') {
      for (const [k, v] of Object.entries(over)) walk(v, base?.[k], `${path}.${k}`);
    }
  };
  for (const part of ['views', 'datasets']) for (const [id, o] of Object.entries(en[part] || {})) walk(o, manifest[part]?.[id], `${part}.${id}`);
  const pageById = Object.fromEntries((manifest.pages || []).map(p => [p.id, p]));
  for (const [id, o] of Object.entries(en.pages || {})) walk(o, pageById[id], `pages.${id}`);

  // 7b. jednotky: anglická jednotka sa formátuje rovnako ako slovenská
  for (const [sk, e] of Object.entries(en.units || {})) {
    if (unitKind(sk) !== unitKind(e))
      err(`manifest.en.json: jednotka „${sk}" → „${e}" mení formát (${unitKind(sk)} → ${unitKind(e)})`);
  }

  // 7c. slovník hodnôt: hodnoty z dát, nie mená stĺpcov; v stĺpci jednoznačný
  setValueTranslator(null);
  const dict = en.values || {};
  const allColumns = new Set(Object.values(headers).flatMap(h => [...h]));
  const dataValues = new Set();
  for (const id of Object.keys(manifest.datasets || {})) {
    const b = bundleProxy[id];
    if (!b?.rows) continue;
    for (const [c, type] of Object.entries(b.columns)) {
      if (type !== 'string') continue;
      allColumns.add(c);
      const vals = new Set(b.rows.map(r => r[c]).filter(v => typeof v === 'string' && v));
      const back = new Map();
      for (const v of vals) {
        dataValues.add(v);
        // hodnota s písmenami musí mať preklad (kódy ako „D10" či „55 – 59" nie)
        if (/[a-záäčďéíĺľňóôŕšťúýž]{2}/i.test(v) && !/^[A-Z]{1,4}\d*$/.test(v) && !Object.hasOwn(dict, v))
          err(`manifest.en.json: hodnota „${v}" (${id}.${c}) nemá preklad vo "values"`);
        const t = Object.hasOwn(dict, v) ? dict[v] : v;
        if (back.has(t) && back.get(t) !== v)
          err(`manifest.en.json: „${back.get(t)}" a „${v}" (${id}.${c}) sa obe prekladajú ako „${t}"`);
        back.set(t, v);
      }
    }
  }
  for (const k of Object.keys(dict)) {
    if (allColumns.has(k)) err(`manifest.en.json: "values" prekladá „${k}", čo je aj meno stĺpca`);
    if (manifest.datasets?.[k]) err(`manifest.en.json: "values" prekladá „${k}", čo je aj id datasetu`);
  }

  // 7d. lokalizovaný manifest: žiadny slovenský text, šablóny prejdú aj v EN
  const lm = localizeManifest(manifest, en);
  const TEXT = new Set(['title', 'subtitle', 'note', 'notes', 'intro', 'source', 'xLabel', 'yLabel',
    'radiusLabel', 'frameLabel', 'emptyText', 'sizeLabel', 'legendTitle', 'layerLabels', 'deltaNote',
    'label', 'labels', 'unit', 'xUnit', 'yUnit', 'deltaUnit', 'badge', 'description', 'variantLabel', 'watermark']);
  const scan = (o, path, inText) => {
    if (typeof o === 'string') {
      if (inText && SK_LETTERS.test(o)) err(`manifest.en.json: "${path}" chýba preklad — „${o.slice(0, 90)}"`);
      return;
    }
    if (Array.isArray(o)) { o.forEach((x, i) => scan(x, `${path}[${i}]`, inText)); return; }
    // checks sú kontroly importu (vidí ich len validácia), nie text webu
    if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) {
      if (k !== 'checks') scan(v, `${path}.${k}`, inText || TEXT.has(k));
    }
  };
  for (const [id, v] of Object.entries(lm.views)) {
    const { values: _skipValues, ...rest } = v;
    scan(rest, `views.${id}`, false);
  }
  for (const [id, d] of Object.entries(lm.datasets)) scan(d, `datasets.${id}`, false);
  lm.pages.forEach(p => scan(p, `pages.${p.id}`, false));
  scan({ title: lm.title, subtitle: lm.subtitle }, '', false);

  setValueTranslator(valueTranslator(dict));
  checkTemplates('en', expandVariants(lm.views), makeBundles(lm));
  setValueTranslator(null);
}

// ── report ─────────────────────────────────────────────────────────────────
const datasetCount = Object.keys(manifest.datasets || {}).length;
const viewCount = Object.keys(views).length;
const pageCount = (manifest.pages || []).length;

for (const w of warnings) console.warn(`  WARN  ${w}`);
for (const e of errors) console.error(`  FAIL  ${e}`);

console.log(`\nmanifest: ${pageCount} stránok, ${viewCount} views, ${datasetCount} datasetov, ` +
  `${templated} podnadpisov zo šablóny — ${errors.length} chýb, ${warnings.length} upozornení`);

process.exit(errors.length ? 1 : 0);

// view.js — renders one manifest view as a card.
//
// A card is: title · subtitle · chart · legend · notes · [table twin] · source line.
// The legend is HTML rather than a Plot legend so it can toggle series, and the
// toggle keeps each entity's colour — filtering a series out never repaints the
// survivors.

import { render2D, is2D } from './charts2d.js';
import { render3D, is3D } from './charts3d.js';
import { attachHover } from './hover.js';
import { buildTable, columnsFor, downloadCSV, buildTile } from './table.js';
import { applyTransforms } from './transform.js';
import { tokens, colorMap } from './theme.js';
import { formatterFor, compact, num, int, delta as fmtDelta } from './format.js';
import { distinct, extent } from './data.js';
import { frameValues, frameRows, frameWatermark, buildFrameControl } from './frame.js';
import { fillTemplate } from './template.js';
import { applyVariant } from './variant.js';
import { t as tx } from './i18n.js';

/** Chart heights per view size; the container also has to fit the axis band. */
// xxl is for the flow diagram: twelve nodes with room for their labels.
const HEIGHTS = { s: 260, m: 340, l: 440, xl: 540, xxl: 720 };

/**
 * Grid span as a class. The grid is twelve columns and a view declares how many
 * it takes, so every row on a page adds up to twelve and no card is left with a
 * hole beside it. The old values are still understood: "full" was the whole row,
 * "2" was two of three columns.
 */
function spanClass(span) {
  if (span == null) return ' span-12';
  if (span === 'full') return ' span-12';
  if (span === '2' || span === 2) return ' span-8';
  const n = Math.max(3, Math.min(12, Number(span)));
  return Number.isFinite(n) ? ' span-' + n : ' span-12';
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

/**
 * Odseky poznámky pod kartou.
 *
 * Vstup:  note (string | string[]) — `note` z view v manifeste
 * Výstup: HTMLParagraphElement[] — jeden <p class="viz-note"> na odsek
 * Príklad: ["Reálne — nekrátené dôchodky …", "Sólo — …"] → dva odseky, pojem
 *          pred pomlčkou tučne
 *
 * Pri poli odsekov (aj jednoprvkovom) je konvencia „Pojem — vysvetlenie": pojem
 * sa vysadí tučne, aby sa definície dali prečítať očami — napr. riadok
 * „Definícia — …" pri každej karte s výškou starobného dôchodku. Jeden reťazec
 * sa nemení — v bežnej poznámke pomlčka nič neoznačuje.
 */
function noteParagraphs(note) {
  const list = [].concat(note || []);
  return list.map(text => {
    const m = Array.isArray(note) ? /^(.{1,90}?) — ([\s\S]*)$/.exec(text) : null;
    if (!m) return el('p', 'viz-note', text);
    const p = el('p', 'viz-note');
    p.append(el('strong', null, m[1]), document.createTextNode(' — ' + m[2]));
    return p;
  });
}

/**
 * Provenance chip: what the numbers are, where they came from, how old they are.
 * The unit shown is the VIEW's when it declares one — a dataset can hold columns
 * in different units (EUR alongside %), and the card should state the unit of
 * what it actually plotted.
 */
function sourceLine(dataset, spec, extraMetas) {
  const box = el('div', 'viz-source');

  // A KPI row pulls from several datasets, so every one of them gets credited.
  // Showing only the view's own dataset would attribute all four tiles to one
  // source and one vintage.
  const metas = [dataset, ...(extraMetas || [])]
    .filter(Boolean)
    .filter((m, i, a) => a.findIndex(x => x.file === m.file) === i);

  // Anything not measured is flagged, every card, no exception. `badge` lets a
  // dataset name what kind of not-measured it is — a modelled series calibrated
  // on published anchors is a different claim than a made-up sample, and the
  // reader has to be able to tell them apart at a glance.
  const fake = metas.find(m => m.illustrative);
  if (fake) {
    const badge = el('span', 'viz-badge viz-badge-warn');
    badge.append(el('span', 'viz-badge-icon', '⚠'),
      document.createTextNode(' ' + (fake.badge || tx('illustrative'))));
    badge.title = fake.badgeNote
      || tx('illustrativeNote');
    box.appendChild(badge);
  }

  if (metas.length === 1) {
    const m = metas[0];
    const unit = spec?.unit || m.unit;
    const parts = [];
    if (m.source) parts.push(tx('source') + ': ' + m.source);
    if (m.vintage) parts.push(tx('period') + ': ' + m.vintage);
    if (unit) parts.push(tx('unit') + ': ' + unit);
    if (parts.length) box.appendChild(el('span', 'viz-source-text', parts.join(' · ')));
    // The badge and the source stay visible — provenance is not a disclosure.
    // The long methodological note folds away: on a page with four cards over one
    // dataset it was the same paragraph four times, and it pushed the charts apart.
    if (m.note) {
      const d = el('details', 'viz-source-more');
      d.appendChild(el('summary', 'viz-source-more-sum', tx('aboutData')));
      d.appendChild(el('p', 'viz-source-note', m.note));
      box.appendChild(d);
    }
    return box;
  }

  // Several datasets: one line each, so a reader can tell which number came
  // from where. Identical source strings collapse into one entry.
  const seen = new Set();
  const list = el('div', 'viz-source-list');
  for (const m of metas) {
    const key = (m.source || '') + '|' + (m.vintage || '');
    if (seen.has(key)) continue;
    seen.add(key);
    const bits = [];
    if (m.label) bits.push(m.label);
    if (m.vintage) bits.push(m.vintage);
    const row = el('div', 'viz-source-row');
    row.textContent = (m.source ? m.source + ' — ' : '') + bits.join(', ');
    list.appendChild(row);
  }
  // Hlavná karta stránky (`emphasis: "lead"`) má byť o číslach, nie o štyroch
  // riadkoch zdrojov. Kto čísla vydal, ostáva na očiach; plný zoznam s
  // datasetmi a obdobiami je o klik ďalej.
  if (spec?.emphasis === 'lead') {
    const orgs = [...new Set(metas.map(m => (m.source || '').split(' — ')[0]).filter(Boolean))];
    const d = el('details', 'viz-source-more viz-source-lead');
    d.appendChild(el('summary', 'viz-source-more-sum', tx('sources') + ': ' + orgs.join('; ')));
    d.appendChild(list);
    box.appendChild(d);
    return box;
  }
  box.appendChild(el('span', 'viz-source-text', tx('sources') + ':'));
  box.appendChild(list);
  return box;
}

/** "Waiting for data" card: the required CSV shape, spelled out. */
function plannedNotice(meta, spec, shownNotes) {
  const box = el('div', 'viz-planned');
  // The note describes the DATASET, so on a page with three cards over the same
  // planned file it would print three times. Show it on the first card only.
  const repeat = shownNotes?.has(meta.file);
  shownNotes?.add(meta.file);

  const head = el('div', 'viz-planned-head');
  head.append(el('span', 'viz-badge viz-badge-info', tx('pendingBadge')),
              el('span', 'viz-planned-kind', tx('plannedKind', { x: spec.type || '?' })));
  box.appendChild(head);

  if (meta.note && !repeat) box.appendChild(el('p', 'viz-planned-note', meta.note));

  box.appendChild(el('p', 'viz-planned-file', tx('plannedFile', { x: meta.file || '—' })));

  // On a page with several cards over the same planned file the contract is
  // identical, so print it once and point later cards at it.
  if (repeat) {
    box.appendChild(el('p', 'viz-planned-ref', tx('plannedRef')));
    return box;
  }

  const cols = Object.entries(meta.columns || {});
  if (cols.length) {
    const table = document.createElement('table');
    table.className = 'viz-planned-cols';
    const head2 = document.createElement('tr');
    for (const h of [tx('colColumn'), tx('colType'), tx('colMeaning')]) {
      const th = document.createElement('th');
      th.textContent = h;
      head2.appendChild(th);
    }
    table.appendChild(head2);
    for (const [name, c] of cols) {
      const tr = document.createElement('tr');
      for (const v of [name, c.type || 'string', c.label || '']) {
        const td = document.createElement('td');
        td.textContent = v;
        tr.appendChild(td);
      }
      table.appendChild(tr);
    }
    box.appendChild(table);
  }
  return box;
}

/** HTML legend. `mark` mirrors the chart mark: rect for fills, line for lines. */
function buildLegend(items, onToggle, hidden, onEmphasis) {
  const box = el('div', 'viz-legend');
  box.setAttribute('role', 'group');
  box.setAttribute('aria-label', tx('legendAria'));
  for (const it of items) {
    const btn = el('button', 'viz-legend-item');
    btn.type = 'button';
    btn.setAttribute('aria-pressed', String(!hidden.has(it.label)));
    if (hidden.has(it.label)) btn.classList.add('is-off');
    const swatch = el('span', 'viz-legend-swatch viz-legend-' + (it.mark || 'rect'));
    swatch.style.background = it.color;
    btn.append(swatch, el('span', 'viz-legend-label', it.label));
    btn.addEventListener('click', () => onToggle(it.label));

    // Bringing one series forward: on hover AND on keyboard focus, because a
    // reader who tabs through the legend needs the same answer as one who points
    // at it. Nothing is hidden — the rest just recede.
    if (onEmphasis && !hidden.has(it.label)) {
      const on = () => { btn.classList.add('is-emph'); onEmphasis(it.label); };
      const off = () => { btn.classList.remove('is-emph'); onEmphasis(null); };
      btn.addEventListener('pointerenter', on);
      btn.addEventListener('pointerleave', off);
      btn.addEventListener('focus', on);
      btn.addEventListener('blur', off);
    }
    box.appendChild(btn);
  }
  return box;
}

/** Continuous scale legend for heatmaps — colour alone never carries a value. */
function buildScaleLegend(sl, unit) {
  const t = tokens();
  const box = el('div', 'viz-scale-legend');
  const bar = el('span', 'viz-scale-bar');
  const stops = sl.diverging
    ? [t.diverging.low, t.diverging.mid, t.diverging.high]
    : [t.sequential[1], t.sequential[t.sequential.length - 2]];
  bar.style.background = `linear-gradient(90deg, ${stops.join(', ')})`;
  const fmt = formatterFor(unit);
  box.append(el('span', 'viz-scale-end', fmt(sl.lo)), bar, el('span', 'viz-scale-end', fmt(sl.hi)));
  if (unit) box.appendChild(el('span', 'viz-scale-unit', unit));
  return box;
}

/**
 * Stat-tile row / hero figure view.
 *
 * A tile may name its own `dataset`: an overview KPI row pulls its numbers from
 * several files (expenditure from one, counts from another), and splitting that
 * into one card per dataset would break the row into three.
 */
function renderTiles(card, spec, rows, bundles) {
  const grid = el('div', 'viz-tiles' + (spec.hero ? ' viz-tiles-hero' : ''));
  // Strop stĺpcov: deväť dlaždíc s jednou širokou sa pri voľnom zalamovaní
  // rozpadlo na 7 + 2 a druhý riadok bol skoro prázdny. S `tileColumns: 5` idú
  // 5 + 5; na užšej obrazovke platí ďalej minimálna šírka dlaždice.
  if (spec.tileColumns) grid.style.setProperty('--tile-cols', spec.tileColumns);
  for (const tileSpec of spec.tiles || []) {
    const source = tileSpec.dataset ? bundles?.[tileSpec.dataset]?.rows : rows;
    if (!source) {
      grid.appendChild(el('div', 'viz-error',
        tx('tileMissing', { x: tileSpec.label })));
      continue;
    }
    const sub = applyTransforms(source, tileSpec.transform);
    const series = tileSpec.value ? sub.map(r => r[tileSpec.value]).filter(v => v != null) : [];
    const latest = series[series.length - 1];
    const prev = series.length > 1 ? series[series.length - 2] : null;
    const fmt = formatterFor(tileSpec.unit ?? spec.unit, tileSpec.decimals);

    let value = tileSpec.text;
    if (value == null) {
      value = tileSpec.agg === 'sum' ? fmt(series.reduce((a, b) => a + b, 0))
        : tileSpec.agg === 'mean' ? fmt(series.reduce((a, b) => a + b, 0) / series.length)
        : tileSpec.agg === 'max' ? fmt(Math.max(...series))
        : tileSpec.agg === 'min' ? fmt(Math.min(...series))
        : fmt(latest);
    }
    const deltaRaw = (prev != null && latest != null && tileSpec.delta !== false) ? latest - prev : null;

    grid.appendChild(buildTile({
      label: tileSpec.label,
      value,
      note: tileSpec.note,
      hero: !!tileSpec.hero,
      primary: tileSpec.tier === 'primary',
      deltaRaw,
      delta: deltaRaw == null ? null : fmtDelta(deltaRaw, tileSpec.deltaUnit ?? '', tileSpec.decimals ?? 1),
      deltaNote: deltaRaw == null ? null : (tileSpec.deltaNote ?? tx('yoy')),
      higherIsBetter: tileSpec.higherIsBetter,
      spark: tileSpec.spark === false ? null : series,
    }));
  }
  card.appendChild(grid);
}

/**
 * Prepínač variantov karty — skupina tlačidiel, stlačené je aktívne. Pri viac
 * ako troch variantoch (napr. osem druhov dôchodku) je to rozbaľovací výber:
 * rad tlačidiel by sa na mobile zalomil do niekoľkých riadkov.
 *
 * Vstup:  spec (object) — view po applyVariant (má `variants` a `variant`;
 *         nepovinne `variantLabel` — popis výberu)
 *         onPick (function(id)) — volá sa pri výbere iného variantu
 * Výstup: HTMLElement — <div role="group"> s tlačidlami alebo <label> s <select>
 * Príklad: buildVariantSwitch({ variants: [{ id: 'eur', label: '€' }, …], variant: 'eur' }, id => …)
 */
function buildVariantSwitch(spec, onPick) {
  if (spec.variants.length > 3) {
    const wrap = el('label', 'viz-variant-pick');
    wrap.appendChild(el('span', 'filter-label', spec.variantLabel || tx('variantGroup')));
    const sel = el('select', 'filter-select viz-variant-select');
    for (const v of spec.variants) {
      const o = el('option', null, v.label || v.id);
      o.value = v.id;
      sel.appendChild(o);
    }
    sel.value = spec.variant;
    sel.addEventListener('change', () => onPick(sel.value));
    wrap.appendChild(sel);
    return wrap;
  }
  const box = el('div', 'viz-variants');
  box.setAttribute('role', 'group');
  box.setAttribute('aria-label', tx('variantGroup'));
  for (const v of spec.variants) {
    const b = el('button', 'viz-variant', v.label || v.id);
    b.type = 'button';
    const on = v.id === spec.variant;
    b.setAttribute('aria-pressed', String(on));
    if (!on) b.addEventListener('click', () => onPick(v.id));
    box.appendChild(b);
  }
  return box;
}

/**
 * Render a view into a fresh card element.
 * `resolve(datasetId)` returns { rows, columns, meta } already loaded.
 */
export async function renderView(specIn, bundle, opts = {}) {
  // Variant (napr. eurá / % priemernej mzdy) prepíše kľúče view ešte pred
  // podnadpisom: šablóna aj graf počítajú z toho istého.
  const spec = applyVariant(specIn, opts.variant);
  const card = el('section', 'viz-card' + spanClass(spec.span)
    + (spec.emphasis === 'lead' ? ' viz-card-lead' : ''));
  card.id = 'view-' + spec.id;

  const head = el('header', 'viz-card-head');
  head.appendChild(el('h3', 'viz-card-title', spec.title));
  if (spec.subtitle) {
    // Čísla v podnadpise sa dosadzujú z celého datasetu (nie z výberu filtra):
    // veta opisuje graf v jeho východzom stave.
    const { text, errors } = fillTemplate(spec.subtitle, spec.values,
      { bundles: opts.bundles, dataset: spec.dataset });
    if (errors.length) console.warn(`[${spec.id}] podnadpis:`, errors.join('; '));
    head.appendChild(el('p', 'viz-card-sub', text));
  }
  // Prepínač variantov priamo pri karte. Keď variant volí filter stránky
  // (`variantLocked`), karta vlastný prepínač nemá — dva ovládače tej istej
  // veci by sa mohli rozísť.
  if (Array.isArray(spec.variants) && spec.variants.length > 1 && !opts.variantLocked) {
    head.appendChild(buildVariantSwitch(spec, id => opts.onVariant?.(id, card._frameValue?.())));
  }
  // Odkaz na podstránku s výkladom do hĺbky (`more: { page, label }`).
  if (spec.more?.page) {
    const a = el('a', 'viz-more', spec.more.label || tx('more'));
    a.href = '#' + encodeURIComponent(spec.more.page);
    head.appendChild(a);
  }
  card.appendChild(head);

  const { rows: rawRows, columns, meta } = bundle;

  // Declared but not yet delivered: show what the card will be and exactly what
  // the file has to contain. Better than an empty chart, and it means the page
  // structure can be reviewed before the data exists.
  if (bundle.planned) {
    card.appendChild(plannedNotice(meta, spec, opts.shownNotes));
    return card;
  }
  // A frame slices the dataset BEFORE the view's transforms and the pipeline runs
  // once per frame. It cannot be a filter applied afterwards: the pyramid's
  // pipeline ends in `aggregate by [vekova_skupina, pohlavie]`, which drops the
  // year column — filtering after that found no year, drew no control, and
  // silently summed ten years into one pyramid.
  //
  // Running the pipeline per frame is also what makes the fixed scales honest:
  // the domain comes from the union of the per-frame results, not from one pass
  // over all rows (which for an aggregating pipeline would be ten years summed).
  const frameKey = v => (v instanceof Date ? v.getTime() : v);
  // Snímka môže byť aj stĺpec, ktorý vyrobí transformácia (rok z mesiaca cez
  // `year`). Kroky po ten posledný, ktorý ho vyrába, idú cez všetky riadky naraz
  // (sú po riadkoch — `year`, `filter`, `rename`), zvyšok potom pre každú snímku.
  const pipeline = spec.transform || [];
  // `frameAfterTransform: true` pustí celú transformáciu naraz a snímky reže až
  // z výsledku — pre `index` k základnému roku, ktorý musí vidieť všetky roky.
  const framePrep = spec.frame && spec.frameAfterTransform ? pipeline.length
    : spec.frame && rawRows.length && !(spec.frame in rawRows[0])
      ? pipeline.map(t => t.into).lastIndexOf(spec.frame) + 1 : 0;
  let frameBase = rawRows;
  try {
    if (framePrep) frameBase = applyTransforms(rawRows, pipeline.slice(0, framePrep));
  } catch (err) {
    card.appendChild(el('div', 'viz-error', tx('transformError', { x: err.message })));
    return card;
  }
  const framePipeline = pipeline.slice(framePrep);
  const frames = spec.frame ? frameValues(frameBase, spec.frame) : [];
  const framed = frames.length > 1;
  // Snímky celé zo syntetického datasetu pridaného cez `append` — pri nich graf
  // napíše „Syntetické dáta" priamo do plochy, nielen do odznaku pod kartou.
  const syntheticFrames = new Set(framed ? frames.filter(v => {
    const rs = frameRows(frameBase, spec.frame, v);
    return rs.length && rs.every(r => r.__synthetic);
  }).map(frameKey) : []);

  let rows;
  const perFrame = new Map();
  try {
    if (framed) {
      // Každý riadok si nesie svoju snímku (__frame): agregácia v transformácii môže
      // stĺpec roka zahodiť a výška osi stohu by sa potom rátala cez všetky roky naraz.
      for (const v of frames) {
        perFrame.set(frameKey(v),
          applyTransforms(frameRows(frameBase, spec.frame, v), framePipeline)
            .map(r => ({ ...r, __frame: frameKey(v) })));
      }
      rows = [...perFrame.values()].flat();
    } else {
      rows = applyTransforms(rawRows, spec.transform);
    }
  } catch (err) {
    card.appendChild(el('div', 'viz-error', tx('transformError', { x: err.message })));
    return card;
  }

  // ── tiles / table-only views take a short path ───────────────────────────
  if (spec.type === 'tiles') {
    // A KPI row does not stretch: matched to a 600px chart beside it, the card
    // would be mostly void. Short and compact beats tall and empty.
    card.classList.add('viz-card-compact');
    renderTiles(card, spec, rows, opts.bundles);
    const tileMetas = (spec.tiles || [])
      .map(t => t.dataset && opts.bundles?.[t.dataset]?.meta)
      .filter(Boolean);
    card.appendChild(sourceLine(meta, spec, tileMetas));
    return card;
  }
  if (spec.type === 'table') {
    const cols = columnsFor(spec, columns, rows, meta?.columns);
    card.appendChild(buildTable(rows, cols, { sortKey: spec.sortKey, sortDir: spec.sortDir }));
    card.appendChild(tableTools(spec, rows, cols));
    // Poznámka k metóde patrí aj k tabuľke, nielen ku grafu.
    card.append(...noteParagraphs(spec.note));
    card.appendChild(sourceLine(meta, spec, opts.extraMetas));
    return card;
  }

  // ── chart views ──────────────────────────────────────────────────────────
  // Filter stránky môže nechať graf bez riadkov (výber, ku ktorému report čísla
  // nemá). Prázdna plocha bez posuvníka vyzerala ako chyba načítania — karta to
  // povie slovami; `emptyText` pri view to môže spresniť.
  if (!rows.length) {
    card.appendChild(el('p', 'viz-empty', spec.emptyText || tx('empty')));
    card.append(...noteParagraphs(spec.note));
    card.appendChild(sourceLine(meta, spec, opts.extraMetas));
    return card;
  }

  // `layout: "side"` dá legendu a poznámky vpravo od grafu namiesto pod neho —
  // pre kartu na celú šírku s dlhým vysvetlením, ktorá by inak bola vysoká
  // stĺpec textu. Na úzkej obrazovke sa stĺpce zložia pod seba (style.css).
  const side = spec.layout === 'side';
  const chartCol = side ? el('div', 'viz-side-main') : card;

  const stage = el('div', 'viz-stage');
  stage.style.minHeight = (HEIGHTS[spec.size || 'm']) + 'px';
  chartCol.appendChild(stage);

  // Posúvanie musí byť povedané, nie objavené: na dotykovej ploche nie je
  // posuvník vidieť, kým sa jej niekto nedotkne.
  const panHint = spec.minWidth
    ? el('p', 'viz-pan-hint', tx('panHint')) : null;
  if (panHint) { panHint.hidden = true; chartCol.appendChild(panHint); }

  // The frame control sits between the chart and the legend: it belongs to this
  // chart (it is an encoding channel, like the crosshair), not to the page — page
  // filters stay in the one filter row above everything.
  const frameHost = el('div', 'viz-frame-host');
  chartCol.appendChild(frameHost);
  // Prepínač jednej skupiny riadkov (`toggle`) sedí hneď pod posuvníkom.
  const toggleHost = el('div', 'viz-toggle-host');
  chartCol.appendChild(toggleHost);

  const legendHost = el('div', 'viz-legend-host' + (side ? ' viz-side-aside' : ''));
  if (side) {
    const body = el('div', 'viz-side');
    body.append(chartCol, legendHost);
    card.appendChild(body);
  } else {
    card.appendChild(legendHost);
  }

  const hidden = new Set(spec.hidden || []);
  let emphasised = null;
  let disposer = null;

  // ── frame: time as a slider ──────────────────────────────────────────────
  let frameCtl = null;
  if (framed) {
    frameCtl = buildFrameControl(frames, () => draw(),
      { label: spec.frameLabel || tx('frameTime'), initial: opts.initialFrame });
    // Pri prepnutí variantu sa karta kreslí nanovo — posuvník ostane na snímke.
    card._frameValue = () => frameCtl.value();
    frameHost.appendChild(frameCtl.node);
    // Bez nápisu v grafe snímku hlási len posuvník — kontrola screenshotov to
    // musí vedieť odlíšiť od nápisu, ktorý sa stratil omylom.
    if (spec.frameMark === false) frameHost.dataset.frameMark = 'off';
  }

  // ── toggle: skupina riadkov, ktorú si čitateľ zapne alebo vypne ──────────
  // `toggle: { column, value, label, default }`. Napr. prúd „zostali" v prúdovom
  // diagrame je desaťkrát širší než všetok pohyb; keď sa vypne, mierka sa
  // prepočíta len z prechodov a tie vyniknú. Riadky sa vyhodia z DÁT (ako pri
  // skrytej sérii), takže mierka nikdy nekreslí niečo, čo nie je vidieť.
  const tg = spec.toggle;
  let toggleOn = !tg || tg.default !== false;
  if (tg) {
    const lab = el('label', 'viz-toggle');
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = toggleOn;
    box.addEventListener('change', () => { toggleOn = box.checked; draw(); });
    lab.append(box, el('span', '', tg.label));
    toggleHost.appendChild(lab);
  }
  const toggledOff = r => !!tg && !toggleOn && String(r[tg.column]) === String(tg.value);

  async function draw() {
    if (disposer) { disposer(); disposer = null; }
    const avail = Math.max(280, stage.clientWidth || card.clientWidth - 32 || 640);
    // Niektorý graf má dolnú hranicu, pod ktorou už nie je grafom: prúdový
    // diagram s dvanástimi stavmi nesie názvy po oboch stranách a na telefóne
    // sa do 366 px nezmestia ani pri najlepšej vôli. Namiesto zmenšovania na
    // nečitateľné sa nakreslí v minimálnej šírke a posúva sa v rámci karty —
    // vlastný posuvník, takže stránka sama nabok neuteká.
    const width = Math.max(avail, spec.minWidth || 0);
    const pan = width > avail + 1;
    stage.classList.toggle('viz-stage-pan', pan);
    if (panHint) panHint.hidden = !pan;
    const height = HEIGHTS[spec.size || 'm'];

    // Hidden series are filtered from the DATA, but the colour map was built from
    // the full key list, so the survivors keep their hue.
    const seriesKey = spec.series;
    const shown = r => !(seriesKey && hidden.has(String(r[seriesKey]))) && !toggledOff(r);
    const keep = list => ((seriesKey && hidden.size) || tg ? list.filter(shown) : list);
    let visible = keep(rows);

    // One frame at a time, but the SCALES come from every frame — see frame.js.
    // The chart factory reads opts.allRows for its domains, so playing the
    // animation moves the marks and never the axes.
    let frameOpts = {};
    if (frameCtl) {
      const at = frameCtl.index();
      frameOpts = { allRows: visible };
      // Trails and ghosts come from the per-frame results, not from filtering the
      // frame column: after an aggregate that column may not exist any more.
      if (spec.trail) {
        frameOpts.trailRows = frames.slice(0, at + 1)
          .flatMap(v => keep(perFrame.get(frameKey(v)) || []));
      }
      if (spec.ghost) {
        // Every earlier frame as a faint outline, oldest faintest — at the end
        // of the animation the whole path is on screen at once.
        frameOpts.ghostFrames = frames.slice(0, at).map((v, i) => ({
          rows: keep(perFrame.get(frameKey(v)) || []),
          opacity: 0.10 + 0.30 * ((i + 1) / Math.max(1, at)),
        }));
      }
      visible = keep(perFrame.get(frameKey(frames[at])) || []);
    }

    if (is3D(spec.type)) {
      const host = el('div', 'viz-3d');
      stage.replaceChildren(host);
      try {
        const res = await render3D(host, spec, visible, { width, height, ...frameOpts });
        disposer = res.dispose;
        renderLegendAndNotes(res);
      } catch (err) {
        stage.replaceChildren(el('div', 'viz-error', tx('chart3dFailed', { x: err.message })));
      }
      return;
    }

    if (!is2D(spec.type)) {
      stage.replaceChildren(el('div', 'viz-error', tx('unknownType', { x: spec.type })));
      return;
    }

    let res;
    try {
      res = render2D(stage, spec, visible, { width, height, emphasis: emphasised, ...frameOpts });
    } catch (err) {
      stage.replaceChildren(el('div', 'viz-error', tx('chartFailed', { x: err.message })));
      return;
    }
    stage.replaceChildren(res.node);
    // Vo posúvateľnej ploche by `max-width: 100%` graf stiahol späť na šírku
    // okna a celé to vyšlo naprázdno.
    if (pan) { res.node.style.maxWidth = 'none'; res.node.style.width = width + 'px'; }
    // The big translucent frame value: while the animation plays it is the only
    // thing saying which moment is on screen, and it is what a screenshot keeps.
    // `frameMark: false` ho vypne tam, kde by dlhý popis snímky („2024 → 2025")
    // prekryl stĺpce — snímku vtedy hlási posuvník a graf sám (napr. súčet vodopádu).
    if (frameCtl && spec.frameMark !== false)
      stage.appendChild(frameWatermark(frameCtl.value(), spec.frameCorner || 'right'));
    const synthNow = frameCtl ? syntheticFrames.has(frameKey(frameCtl.value()))
      : rawRows.length > 0 && rawRows.every(r => r.__synthetic);
    if (synthNow) {
      const w = el('div', 'viz-frame-mark viz-frame-mark-synt', tx('synthetic'));
      w.setAttribute('aria-hidden', 'true');   // hlási to popis snímky v posuvníku
      stage.appendChild(w);
    } else if (spec.watermark) {
      // Ručný nápis v pozadí grafu z manifestu (`watermark`, napr. „Doplnenie dát"):
      // farbou ako pri syntetických dátach, ale v strede plochy a POD krivkami —
      // v rohu by sa krížil s čiarou, ktorá tam práve vedie.
      stage.prepend(el('div', 'viz-watermark', spec.watermark));
    }
    attachHover(stage, res.node, res.hover, spec);
    // Prekryvná vrstva sa inak roztiahne len na viditeľné okno plochy, takže v
    // odsunutej časti by kurzor nič nenašiel.
    if (pan) stage.querySelector('.viz-overlay')?.style.setProperty('width', width + 'px');
    renderLegendAndNotes(res);
  }

  function renderLegendAndNotes(res) {
    const parts = [];
    // A legend is always present for two or more series; one series has none —
    // the card title already names what is plotted.
    // Skrývať sa dá len séria (`spec.series`) — podľa nej sa filtrujú riadky.
    // Legenda bez série (prúdový diagram: farba = rodina stavu) je len popis;
    // tlačidlo, ktoré sa prepne a graf nezmení, by klamalo.
    const togglable = !!spec.series && !res.legendStatic;
    if (res.legend?.length > 1 && togglable) {
      parts.push(buildLegend(res.legend, label => {
        hidden.has(label) ? hidden.delete(label) : hidden.add(label);
        emphasised = null;
        draw();
      }, hidden, is3D(spec.type) ? null : label => {
        // 3D scenes rebuild their whole scene graph; re-rendering one on every
        // pointer move over the legend is not worth the emphasis.
        if (emphasised === label) return;
        emphasised = label;
        draw();
      }));
    }
    // `legend: true` pri jednej sérii: len popis (nie tlačidlo — skryť jedinú
    // sériu nemá zmysel). Keď názov série mení filter, inde by nebol vidno.
    else if (res.legend?.length > 1 || (res.legend?.length === 1 && spec.legend === true)) {
      const box = el('div', 'viz-legend viz-legend-static');
      for (const item of res.legend) {
        const it = el('span', 'viz-legend-item');
        const swatch = el('span', 'viz-legend-swatch viz-legend-' + (item.mark || 'rect'));
        swatch.style.background = item.color;
        it.append(swatch, el('span', 'viz-legend-label', item.label));
        box.appendChild(it);
      }
      parts.push(box);
    }
    if (res.scaleLegend) parts.push(buildScaleLegend(res.scaleLegend, spec.unit));
    if (res.note) parts.push(el('p', 'viz-note', res.note));
    if (res.summary) parts.push(el('p', 'viz-note', res.summary));
    // Poznámka môže byť pole odsekov — napr. vysvetlenie troch definícií,
    // ktoré by v jednom odseku splynulo.
    parts.push(...noteParagraphs(spec.note));
    legendHost.replaceChildren(...parts);
  }

  await draw();

  // ── table twin ───────────────────────────────────────────────────────────
  if (spec.table !== false) {
    const cols = columnsFor(spec, columns, rows, meta?.columns);
    const details = el('details', 'viz-table-details');
    const summary = el('summary', 'viz-table-summary', tx('tableExport'));
    details.appendChild(summary);
    let built = false;
    details.addEventListener('toggle', () => {
      if (details.open && !built) {
        built = true;
        // Vo vodopáde je poradie riadkov význam (kroky idú za sebou a končia
        // súčtom), takže tabuľka ho drží; radiť sa dá stále kliknutím na hlavičku.
        details.appendChild(buildTable(rows, cols,
          { sortKey: spec.type === 'waterfall' ? null : spec.x }));
        details.appendChild(tableTools(spec, rows, cols));
      }
    });
    card.appendChild(details);
  }

  card.appendChild(sourceLine(meta, spec, opts.extraMetas));

  // Re-render on resize so the chart always fits its card.
  const ro = new ResizeObserver(debounce(() => draw(), 150));
  ro.observe(stage);
  card._dispose = () => { ro.disconnect(); frameCtl?.dispose(); if (disposer) disposer(); };

  return card;
}

function tableTools(spec, rows, cols) {
  const tools = el('div', 'viz-table-tools');
  const btn = el('button', 'viz-btn', tx('downloadCsv'));
  btn.type = 'button';
  btn.addEventListener('click', () => downloadCSV(`${spec.id}.csv`, rows, cols));
  const count = el('span', 'viz-table-count', `${rows.length} riadkov`);
  tools.append(btn, count);
  return tools;
}

function debounce(fn, ms) {
  let t = null;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

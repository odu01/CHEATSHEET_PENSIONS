// charts2d.js — 2D chart factories over Observable Plot.
//
// Every factory returns { node, legend, hits } where `legend` drives the HTML
// legend built by view.js and `hits` are pixel-space hover targets consumed by
// attachHover(). Plot's own legend and tip are deliberately not used: the legend
// needs to live in HTML so it can be a real toggle, and the tooltip has to list
// every series at a position rather than only the mark under the pointer.
//
// Mark specs are fixed here, not per chart: 2px lines, bars capped at 24px with a
// 4px rounded data-end, a 2px surface gap between touching fills, a 2px surface
// ring on dots, hairline solid gridlines. See MARKS in theme.js.

import { t as tx } from './i18n.js';
import { tokens, MARKS, colorMap, FONT_STACK } from './theme.js';
import { tickFormatter, formatterFor, int, num, monthTickFormatter, monthShort } from './format.js';
import { distinct, extent } from './data.js';
import { sankeyLayout, ribbonPath } from './sankey.js';

const P = () => window.Plot;

/** Primitive key for grouping by a value that may be a Date. */
const groupKey = v => (v instanceof Date ? v.getTime() : v);

/**
 * Kľúč jedného stĺpca stohu pri počítaní výšky osi.
 *
 * S posuvníkom sú v opts.allRows riadky všetkých snímok naraz; bez snímky v kľúči
 * by sa stĺpce troch rokov zrátali do jedného a os by bola trojnásobne vysoká.
 *
 * Vstup:  r (object) — riadok, spec (object) — view (x, frame), opts — opts.allRows
 * Výstup: string — „snímka␟kategória" alebo len kategória
 * Príklad: stackKey({rok: 2026, decil: 'D10'}, {x: 'decil', frame: 'rok'}, {allRows}) → '2026␟D10'
 */
function stackKey(r, spec, opts) {
  const cat = groupKey(r[spec.x]);
  if (!spec.frame || !opts.allRows) return String(cat);
  return groupKey(r.__frame ?? r[spec.frame]) + '\u241f' + cat;
}

/** Approximate pixel width of a tick label, for margin sizing. */
const textWidth = s => String(s).length * 6.6 + 4;

/**
 * Zalomí popis do riadkov, ktoré sa zmestia do danej šírky (odhad cez textWidth).
 * Láme sa na medzerách a za lomkou („Vdovský/vdovecký“).
 * Vstup:  s (string) — popis; maxW (number) — šírka v px
 * Výstup: string[] — riadky; slovo širšie než maxW zostane na riadku samo
 * Príklad: zalomPopis('Invalidný nad 70 %', 80) → ['Invalidný', 'nad 70 %']
 */
function zalomPopis(s, maxW) {
  // „70 %“ sa nesmie rozdeliť — znak percenta sám na riadku nič nehovorí.
  const words = String(s).replace(/ %/g, '\u00a0%').replace(/\//g, '/ ').split(' ').filter(Boolean);
  const lines = [];
  let cur = '';
  for (const w of words) {
    const cand = !cur ? w : cur.endsWith('/') ? cur + w : cur + ' ' + w;
    if (!cur || popisW(cand) <= maxW) cur = cand;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  return lines;
}

// Šírka popisu osi pri 12 px Inter — textWidth je zámerne štedrý (okraje), tu by
// lámal aj popisy, ktoré sa zmestia.
const popisW = s => String(s).length * 6.1;

/**
 * Inset that caps a band-scale mark at MARKS.barMaxThickness.
 *
 * The padding has to be in the formula. d3's band scale gives
 *   step = inner / (n - paddingInner + 2 * paddingOuter)
 *   bandwidth = step * (1 - paddingInner)
 * and Plot's `padding` option sets both paddings to the same value. Sizing the
 * inset off the raw step instead over-insets badly when there are few, wide
 * bands: with 7 categories across 1600px it subtracted more than the bandwidth
 * and every bar collapsed to zero width — the chart drew its labels and no bars.
 */
function bandInset(plotSize, categories, margins, padding = 0.22,
                  maxThickness = MARKS.barMaxThickness) {
  const inner = Math.max(1, plotSize - margins);
  const n = Math.max(1, categories);
  const step = inner / (n - padding + 2 * padding);
  const bandwidth = step * (1 - padding);
  return Math.max(0, (bandwidth - maxThickness) / 2);
}

/**
 * Strop hrúbky stĺpca. V samostatnom grafe má každý stĺpec celé pásmo a 24 px
 * je správne — zvyšok má byť vzduch. V zoskupenom grafe sa pásmo delí medzi
 * série a vzduch patrí MEDZI skupiny, nie medzi stĺpce v jednej skupine: pri
 * troch sériách zostali z plnohodnotnej skupiny tri ceruzky s medzerou širšou
 * než ony samy. Strop preto rastie so skupinou.
 */
function barMax(grouped, seriesCount) {
  return grouped
    ? MARKS.barMaxThickness * Math.min(2.2, Math.max(1, seriesCount))
    : MARKS.barMaxThickness;
}

/**
 * Shared plot frame: hairline solid grid, recessive axes, no chart-drawn legend.
 * `xType` lets a caller force a band scale for categorical bars.
 */
function frame({ width, height, t, xLabel, yLabel, xTickFormat, yTickFormat,
                 xType, yType, xDomain, yDomain, xInterval,
                 marginLeft, marginBottom, marginTop, marginRight }) {
  return {
    width, height,
    marginLeft: marginLeft ?? 52,
    marginRight: marginRight ?? 16,
    marginTop: marginTop ?? 12,
    marginBottom: marginBottom ?? 34,
    style: {
      background: 'transparent',
      color: t.inkMuted,
      fontFamily: "'Inter', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
      fontSize: '12px',
      overflow: 'visible',
    },
    x: {
      label: xLabel ?? null, labelArrow: 'none', labelAnchor: 'center',
      tickFormat: xTickFormat, type: xType, domain: xDomain,
      ...(xInterval ? { interval: xInterval } : {}),
      tickSize: 0, tickPadding: 8,
    },
    y: {
      label: yLabel ?? null, labelArrow: 'none', labelAnchor: 'top',
      tickFormat: yTickFormat, type: yType, domain: yDomain,
      grid: true, tickSize: 0, tickPadding: 6,
    },
    color: { legend: false },
  };
}

/**
 * Hairline grid, in the mode's recessive gray. Solid, one step off the surface.
 *
 * Deliberately does NOT add an explicit axis mark. Adding Plot.axisY() here
 * suppresses the implicit axis and replaces it with one that carries none of the
 * scale's options — which silently threw away tickFormat and labelArrow, so every
 * y axis printed d3's English default ("2,300", "7.5") instead of Slovak, and the
 * label grew an arrow that was explicitly turned off.
 */
function chrome(t, { yZero = false } = {}) {
  const marks = [
    P().gridY({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeOpacity: 1, strokeDasharray: null }),
  ];
  if (yZero) marks.push(P().ruleY([0], { stroke: t.axis, strokeWidth: MARKS.hairline }));
  return marks;
}

/**
 * x-axis tick format. `xTickFormat: "year"` stops a year being printed with a
 * thousands separator; `"month"` switches a time scale to year-only labels over
 * a long span, instead of Plot's English month abbreviations.
 */
/**
 * Krok osi x. Rok je celé číslo: pri piatich ročníkoch (1964 – 1968) si Plot
 * sám zvolil polročné značky a na osi stálo „1964.5" — ročník, ktorý neexistuje.
 */
function xStep(spec) {
  return spec.xTickFormat === 'year' ? 1 : undefined;
}

function xTicks(spec, rows) {
  if (spec.xTickFormat === 'year') return d => String(d);
  // Číselná os x (príjem v €) po slovensky: „1 000", nie „1,000".
  if (spec.xTickFormat === 'number') return d => int(d);
  if (spec.xTickFormat === 'month') {
    const xs = rows.map(r => r[spec.x]).filter(d => d instanceof Date);
    const span = xs.length ? (Math.max(...xs) - Math.min(...xs)) / (1000 * 3600 * 24 * 30.44) : 0;
    return monthTickFormatter(span);
  }
  return undefined;
}

/**
 * Opacity accessor for "one series forward, the rest back".
 *
 * Emphasis is not hiding: the recessive series stay on screen at ~1/5 ink, so
 * the reader keeps the context they were comparing against. Returns a constant
 * when nothing is emphasised, so Plot sees no function and does no extra work.
 */
function emphasis(spec, opts, base = 1) {
  const on = opts?.emphasis;
  if (!on || !spec.series) return base;
  return d => (String(d[spec.series]) === on ? base : base * 0.18);
}

/** Series keys in stable first-seen order, plus their fixed colours. */
function seriesOf(rows, spec) {
  const keys = spec.series ? distinct(rows, spec.series) : [spec.yLabel || spec.y];
  return { keys, colors: colorMap(keys) };
}

function legendFor(keys, colors, markKind) {
  return keys.map(k => ({ label: String(k), color: colors.get(k), mark: markKind }));
}

// ─── line ────────────────────────────────────────────────────────────────────

function line(container, spec, rows, opts) {
  const t = tokens();
  const { keys, colors } = seriesOf(opts.allRows || rows, spec);
  const clean = rows.filter(r => r[spec.y] != null);
  // Domains from every frame, not just the one on screen: an axis that grows
  // while the animation plays turns the reader's attention into a lie.
  const [lo, hi] = extent(opts.allRows ? opts.allRows.filter(r => r[spec.y] != null) : clean, spec.y);
  const yFmt = tickFormatter(spec.unit, [lo, hi]);           // axis ticks: short
  const labelFmt = formatterFor(spec.unit, spec.decimals);   // end labels: exact

  const marginLeft = Math.max(44, textWidth(yFmt(hi)) + 18);
  const single = keys.length === 1;

  // `ruleSeries`: série, ktoré nie sú krivka, ale zvislá hranica (napr. 50 % priemernej
  // mzdy pri kumulatívnej distribúcii) — riadok = prerušovaná čiara v x, bod v y a jeho
  // hodnota. Do bubliny ani do koncových štítkov nejdú.
  const ruleSet = new Set(spec.ruleSeries || []);
  const isRule = r => !!spec.series && ruleSet.has(r[spec.series]);
  const ruleRows = clean.filter(isRule);
  const lineRows = clean.filter(r => !isRule(r));
  const lineKeys = keys.filter(k => !ruleSet.has(k));

  const marks = [
    ...chrome(t, { yZero: lo < 0 }),
    P().line(lineRows, {
      x: spec.x, y: spec.y,
      z: spec.series, stroke: spec.series ? spec.series : () => colors.get(keys[0]),
      strokeWidth: MARKS.lineWidth, strokeLinejoin: 'round', strokeLinecap: 'round',
      strokeOpacity: emphasis(spec, opts),
      curve: spec.curve || 'linear',
    }),
  ];

  // End-dot + selective direct label. Only up to 4 series get labels, and only
  // when their end values are far enough apart that the labels won't collide —
  // past that the legend and tooltip carry identity instead.
  const ends = lineKeys.map(k => {
    const s = spec.series ? lineRows.filter(r => r[spec.series] === k) : lineRows;
    return s.length ? s[s.length - 1] : null;
  }).filter(Boolean);

  marks.push(P().dot(ends, {
    x: spec.x, y: spec.y,
    fill: spec.series ? spec.series : () => colors.get(keys[0]),
    r: MARKS.markerRadius, stroke: t.surface, strokeWidth: MARKS.surfaceGap,
  }));

  const yVals = ends.map(r => r[spec.y]).sort((a, b) => a - b);
  const span = (hi - lo) || 1;
  const crowded = yVals.some((v, i) => i > 0 && (v - yVals[i - 1]) / span < 0.07);
  if (lineKeys.length <= 4 && !crowded && spec.directLabels !== false) {
    marks.push(P().text(ends, {
      x: spec.x, y: spec.y, text: d => labelFmt(d[spec.y]),
      dx: 10, textAnchor: 'start', fill: t.inkPrimary, fontWeight: 600, fontSize: 11,
    }));
  }
  if (ruleRows.length) {
    marks.push(
      P().ruleX(ruleRows, { x: spec.x, stroke: spec.series, strokeWidth: 1.5, strokeDasharray: '6,4' }),
      P().dot(ruleRows, { x: spec.x, y: spec.y, fill: spec.series, r: MARKS.markerRadius,
                          stroke: t.surface, strokeWidth: MARKS.surfaceGap }),
      P().text(ruleRows, { x: spec.x, y: spec.y, text: d => labelFmt(d[spec.y]),
                           dx: -8, dy: -8, textAnchor: 'end', fill: t.inkPrimary,
                           fontWeight: 600, fontSize: 11 }),
    );
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel, yLabel: spec.yLabel ?? spec.unit,
      xTickFormat: xTicks(spec, clean), xInterval: xStep(spec),
      yTickFormat: yFmt, marginLeft, marginTop: 26,
      marginRight: lineKeys.length <= 4 && !crowded ? 72 : 20,
    }),
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  return {
    node: plot,
    legend: single ? [] : legendFor(keys, colors, 'line'),
    hover: { kind: 'crosshair', rows: lineRows, spec, keys: lineKeys, colors },
  };
}

// ─── area / stacked area ─────────────────────────────────────────────────────

function area(container, spec, rows, opts) {
  const t = tokens();
  const stacked = spec.type === 'area-stacked';
  const { keys, colors } = seriesOf(opts.allRows || rows, spec);
  const clean = rows.filter(r => r[spec.y] != null);
  // With a frame animating, the axis spans every frame — see the note in `line`.
  const domainRows = opts.allRows ? opts.allRows.filter(r => r[spec.y] != null) : clean;

  // For a stack the axis must span the total, not the largest single series.
  let hi;
  if (stacked) {
    const totals = new Map();
    for (const r of domainRows) {
      const k = stackKey(r, spec, opts);
      totals.set(k, (totals.get(k) || 0) + r[spec.y]);
    }
    hi = Math.max(...totals.values());
  } else {
    hi = extent(domainRows, spec.y)[1];
  }
  // Desatinné miesta z rozsahu osi (0 – hi): bez neho mala os počtov „800,0 tis.“
  // vedľa „2,2 mil.“ — formátovač nevedel, že os ide od nuly.
  const yFmt = tickFormatter(spec.unit, [0, hi]);
  const marginLeft = Math.max(44, textWidth(yFmt(hi)) + 18);

  const marks = [...chrome(t)];

  if (stacked) {
    // The surface-coloured stroke between bands *is* the 2px surface gap: with
    // stacked areas there is no free space to leave, so the separator is drawn
    // in the surface colour rather than as an outline in the series colour.
    marks.push(P().areaY(clean, P().stackY({
      x: spec.x, y: spec.y, z: spec.series, fill: spec.series,
      fillOpacity: emphasis(spec, opts),
      stroke: t.surface, strokeWidth: MARKS.surfaceGap, curve: spec.curve || 'linear',
    })));
  } else {
    marks.push(P().areaY(clean, {
      x: spec.x, y: spec.y, z: spec.series,
      fill: spec.series ? spec.series : () => colors.get(keys[0]),
      fillOpacity: emphasis(spec, opts, MARKS.areaOpacity), curve: spec.curve || 'linear',
    }));
    marks.push(P().line(clean, {
      x: spec.x, y: spec.y, z: spec.series,
      stroke: spec.series ? spec.series : () => colors.get(keys[0]),
      strokeWidth: MARKS.lineWidth, strokeLinejoin: 'round', strokeLinecap: 'round',
      strokeOpacity: emphasis(spec, opts), curve: spec.curve || 'linear',
    }));
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel, yLabel: spec.yLabel ?? spec.unit,
      xTickFormat: xTicks(spec, clean), xInterval: xStep(spec),
      yTickFormat: yFmt, marginLeft, marginTop: 26,
      yDomain: stacked ? [0, hi * 1.04] : undefined }),
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  return {
    node: plot,
    legend: keys.length > 1 ? legendFor(keys, colors, 'rect') : [],
    hover: { kind: 'crosshair', rows: clean, spec, keys, colors, stacked },
  };
}

// ─── column / bar / stacked / grouped ────────────────────────────────────────

function bars(container, spec, rows, opts) {
  const t = tokens();
  const horizontal = spec.type === 'bar' || spec.type === 'bar-stacked-h';
  const stacked = spec.type === 'bar-stacked' || spec.type === 'bar-stacked-h';
  const grouped = spec.type === 'bar-grouped';
  const { keys, colors } = seriesOf(opts.allRows || rows, spec);
  const valueFmt = formatterFor(spec.unit, spec.decimals);
  const clean = rows.filter(r => r[spec.y] != null);
  // Categories and the value axis come from every frame — the bars must not
  // reorder or rescale just because one month is on screen.
  const domainRows = opts.allRows ? opts.allRows.filter(r => r[spec.y] != null) : clean;
  const cats = distinct(domainRows, spec.x);
  // The tick formatter needs the axis span, not just the unit: without it a
  // count axis reaching 200 000 prints "20,0 tis." on every tick.
  const vFmt = tickFormatter(spec.unit, extent(domainRows, spec.y));
  // Kategórie na pásmovej škále: keď sú to čísla, Plot ich formátuje ako
  // veličinu a rok 2024 vypíše „2,024". Rok je meno, nie množstvo.
  const catFmt = xTicks(spec, clean)
    ?? (typeof cats[0] === 'number' ? (d => String(d)) : undefined);

  // Totals decide the value-axis domain for a stack.
  let hi;
  if (stacked) {
    const totals = new Map();
    for (const r of domainRows) {
      const k = stackKey(r, spec, opts);
      totals.set(k, (totals.get(k) || 0) + r[spec.y]);
    }
    hi = Math.max(...totals.values());
  } else hi = extent(domainRows, spec.y)[1];
  const lo = Math.min(0, extent(domainRows, spec.y)[0]);
  const allPositive = lo >= 0;

  // One-sided rounding only makes sense when every bar grows from one baseline;
  // with negative values present the data-end is not always the same side.
  const round = allPositive ? MARKS.barRadius : 0;

  const shared = {
    fill: spec.series ? spec.series : () => colors.get(keys[0]),
    fillOpacity: emphasis(spec, opts),
  };

  let marks, plotOpts;

  // Band padding lives here so the inset calculation and the scale agree.
  const PAD_H = 0.28, PAD_V = 0.22;

  if (horizontal) {
    // Popisy pruhov na úzkej ploche: „Invalidný nad 70 % · výdavky“ zabral na mobile
    // takmer celú šírku a pruhom ostalo 70 px. Nad 38 % šírky sa popis zalomí do riadkov.
    let marginLeft = Math.max(60, Math.max(...cats.map(c => textWidth(c))) + 14);
    let yFmt = catFmt;
    const maxLabel = Math.max(100, opts.width * 0.38);
    if (marginLeft > maxLabel && !catFmt && typeof cats[0] === 'string') {
      const wrapped = new Map(cats.map(c => [c, zalomPopis(c, maxLabel - 14)]));
      yFmt = d => wrapped.get(d)?.join('\n') ?? d;
      marginLeft = Math.max(60, Math.max(...[...wrapped.values()].flat().map(c => textWidth(c))) + 14);
    }
    const inset = bandInset(opts.height, cats.length * (grouped ? keys.length : 1), 46, PAD_H,
                            spec.barMax ?? barMax(grouped, keys.length));
    const barOpts = {
      x: spec.y, y: spec.x, ...shared,
      insetTop: stacked ? 0 : inset, insetBottom: stacked ? 0 : inset,
      rx2: round,
      ...(stacked ? { insetLeft: MARKS.surfaceGap / 2, insetRight: MARKS.surfaceGap / 2 } : {}),
    };
    marks = [
      P().gridX({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
      stacked ? P().barX(clean, P().stackX(barOpts)) : P().barX(clean, barOpts),
      P().ruleX([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
    ];
    if (!stacked && !grouped && spec.directLabels !== false) {
      marks.push(P().text(clean, {
        x: spec.y, y: spec.x, text: d => valueFmt(d[spec.y]),
        dx: 8, textAnchor: 'start', fill: t.inkPrimary, fontWeight: 600, fontSize: 11,
      }));
    }
    plotOpts = frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.yLabel ?? spec.unit, yLabel: null,
      xTickFormat: vFmt, marginLeft,
      marginRight: (!stacked && !grouped) ? 68 : 20,
      yType: 'band', xDomain: [lo, hi * 1.04] });
    plotOpts.y = { ...plotOpts.y, grid: false, domain: cats, padding: PAD_H,
                   tickFormat: yFmt };
  } else {
    const marginLeft = Math.max(44, textWidth(vFmt(hi)) + 18);
    // Popisy skupín v zoskupenom grafe: na úzkej ploche sa „Invalidný nad 70 %“
    // a susedné názvy zliali do jednej šmuhy. Najprv zalomenie do riadkov podľa
    // šírky skupiny; keď sa nezmestí ani jedno slovo, popis sa šikmo natočí.
    let fxFormat = catFmt, fxRotate, marginBottom;
    if (grouped && cats.length && typeof cats[0] === 'string') {
      const band = (opts.width - marginLeft - 16) / cats.length - 8;
      if (Math.max(...cats.map(popisW)) > band) {
        const wrapped = new Map(cats.map(c => [c, zalomPopis(c, band)]));
        const lines = Math.max(...[...wrapped.values()].map(l => l.length));
        const widest = Math.max(...[...wrapped.values()].flat().map(popisW));
        if (widest <= band) {
          fxFormat = d => wrapped.get(d).join('\n');
          marginBottom = 34 + (lines - 1) * 14;
        } else {
          fxRotate = -35;
          marginBottom = Math.ceil(Math.max(...cats.map(popisW)) * 0.58) + 22;
        }
      }
    }
    const inset = bandInset(opts.width, cats.length * (grouped ? keys.length : 1),
                            marginLeft + 20, PAD_V, spec.barMax ?? barMax(grouped, keys.length));
    const barOpts = {
      x: spec.x, y: spec.y, ...shared,
      insetLeft: stacked ? MARKS.surfaceGap / 2 : inset,
      insetRight: stacked ? MARKS.surfaceGap / 2 : inset,
      ry2: round,
      ...(stacked ? { insetTop: MARKS.surfaceGap / 2, insetBottom: MARKS.surfaceGap / 2 } : {}),
      ...(grouped ? { fx: spec.x, x: spec.series } : {}),
    };
    marks = [
      ...chrome(t, { yZero: !allPositive }),
      stacked ? P().barY(clean, P().stackY(barOpts)) : P().barY(clean, barOpts),
      P().ruleY([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
    ];
    if (!stacked && !grouped && cats.length <= 14 && spec.directLabels !== false) {
      marks.push(P().text(clean, {
        x: spec.x, y: spec.y, text: d => valueFmt(d[spec.y]),
        dy: -9, fill: t.inkPrimary, fontWeight: 600, fontSize: 11,
      }));
    }
    plotOpts = frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel, yLabel: spec.yLabel ?? spec.unit,
      yTickFormat: vFmt, marginLeft, marginTop: 24, marginBottom,
      xType: 'band', yDomain: [lo, hi * (allPositive ? 1.08 : 1.04)] });
    // V zoskupenom grafe nesie vnútorná os názvy sérií — a tie sú pod každou
    // skupinou tie isté. Pri troch sériách so slovenskými názvami sa vykreslili
    // cez seba a z osi bola šmuha. Identitu nesie legenda, takže vnútorná os
    // ide preč a pod skupinou zostane jej vlastný popis (fx).
    plotOpts.x = { ...plotOpts.x, domain: grouped ? keys : cats,
                   padding: grouped ? 0.06 : PAD_V,
                   ...(grouped ? { axis: null } : { tickFormat: catFmt }) };
    if (grouped) plotOpts.fx = { domain: cats, label: spec.xLabel ?? null, padding: 0.18,
                                 tickSize: 0, tickFormat: fxFormat,
                                 ...(fxRotate ? { tickRotate: fxRotate } : {}) };
  }

  const plot = P().plot({
    ...plotOpts,
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  return {
    node: plot,
    // `legend: false` pri stĺpcoch, kde séria = kategória: názov je pri stĺpci na
    // osi, legenda by ho len zopakovala.
    legend: keys.length > 1 && spec.legend !== false ? legendFor(keys, colors, 'rect') : [],
    hover: { kind: 'band', rows: clean, spec, keys, colors, cats, horizontal, stacked },
  };
}

// ─── scatter ─────────────────────────────────────────────────────────────────

function scatter(container, spec, rows, opts) {
  const t = tokens();
  const { keys, colors } = seriesOf(opts.allRows || rows, spec);
  // All-pairs CVD caps a scatter at 3 slots; past that the reader cannot
  // separate the marks, so the extra series are folded rather than coloured.
  const capped = keys.length > 3;
  const xFmt = tickFormatter(spec.xUnit), yFmt = tickFormatter(spec.unit);
  const clean = rows.filter(r => r[spec.x] != null && r[spec.y] != null);

  const marginLeft = Math.max(44, textWidth(yFmt(extent(clean, spec.y)[1])) + 18);

  const marks = [
    P().gridX({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
    ...chrome(t),
    P().dot(clean, {
      x: spec.x, y: spec.y,
      fill: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
      // NOT spec.size — that is the card height ("s"/"m"/"l"), and passing the
      // string "l" as a radius made Plot draw no dots at all.
      r: spec.dotRadius ?? MARKS.markerRadius,
      stroke: t.surface, strokeWidth: MARKS.surfaceGap,
    }),
  ];

  // Selective direct labels: label the points named in `highlight`, not all of
  // them. A name beside every dot in a 24-point cloud is unreadable, but a reader
  // looking at a country comparison still has to be able to find their own.
  const highlight = [].concat(spec.highlight || []);
  if (highlight.length && spec.label) {
    const picked = clean.filter(r => highlight.includes(r[spec.label]));
    marks.push(
      P().dot(picked, {
        x: spec.x, y: spec.y, r: (spec.dotRadius ?? MARKS.markerRadius) + 3,
        fill: 'none', stroke: t.inkPrimary, strokeWidth: 1.5,
      }),
      P().text(picked, {
        x: spec.x, y: spec.y, text: spec.label,
        dy: -14, fill: t.inkPrimary, fontWeight: 700, fontSize: 11,
      }),
    );
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel ?? spec.xUnit, yLabel: spec.yLabel ?? spec.unit,
      xTickFormat: xFmt, yTickFormat: yFmt, marginLeft, marginTop: 26 }),
    // inset pads the range, not the domain, so extreme points and their 2px
    // surface rings never sit flush against the frame edge
    x: { label: spec.xLabel ?? spec.xUnit, labelArrow: 'none', tickFormat: xFmt,
         tickSize: 0, tickPadding: 8, inset: 14 },
    y: { label: spec.yLabel ?? spec.unit, labelArrow: 'none', labelAnchor: 'top',
         tickFormat: yFmt, grid: true, tickSize: 0, tickPadding: 6, inset: 14 },
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  return {
    node: plot,
    legend: keys.length > 1 && !capped ? legendFor(keys, colors, 'dot') : [],
    note: capped
      ? tx('scatterOne')
      : null,
    hover: { kind: 'nearest', rows: clean, spec, keys, colors },
  };
}

// ─── heatmap ─────────────────────────────────────────────────────────────────

function heatmap(container, spec, rows, opts) {
  const t = tokens();
  const clean = rows.filter(r => r[spec.value] != null);
  const xs = distinct(clean, spec.x), ys = distinct(clean, spec.y);
  // S posuvníkom farebná škála zo všetkých snímok — inak by tá istá farba v
  // dvoch rokoch znamenala iné číslo.
  const [lo, hi] = extent(opts.allRows ? opts.allRows.filter(r => r[spec.value] != null) : clean, spec.value);
  const valueFmt = formatterFor(spec.unit, spec.decimals);
  const diverging = spec.scale === 'diverging';

  // +18 for the rotated y label sitting outside the tick column
  const marginLeft = Math.max(56, Math.max(...ys.map(v => textWidth(v))) + 12) + (spec.yLabel ? 18 : 0);
  const cellW = (opts.width - marginLeft - 20) / xs.length;
  const cellH = (opts.height - 52) / ys.length;
  const fits = cellW > 44 && cellH > 22;

  const colorScale = diverging
    ? { type: 'diverging', pivot: spec.pivot ?? 0, scheme: undefined,
        range: [t.diverging.low, t.diverging.mid, t.diverging.high], legend: false }
    : { type: 'linear', domain: [lo, hi], range: [t.sequential[1], t.sequential[t.sequential.length - 2]], legend: false };

  const marks = [
    P().cell(clean, {
      x: spec.x, y: spec.y, fill: spec.value,
      inset: MARKS.surfaceGap / 2, rx: 2,
    }),
  ];
  // A value in every cell is only legible when the cells are big enough; the
  // table twin carries them otherwise.
  if (fits) {
    const inkFor = cellInkPicker(colorScale.range, lo, hi, t, diverging, spec.pivot ?? 0);
    marks.push(P().text(clean, {
      x: spec.x, y: spec.y, text: d => valueFmt(d[spec.value]),
      fill: d => inkFor(d[spec.value]),
      fontSize: 11, fontWeight: 600,
    }));
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      // The x label is anchored left rather than centred: on a top axis a centred
      // label lands on top of the middle tick values.
      xLabel: spec.xLabel, yLabel: null, marginLeft, marginTop: 44 }),
    x: { label: spec.xLabel ?? null, labelArrow: 'none', labelAnchor: 'left',
         domain: xs, tickSize: 0, tickPadding: 6, axis: 'top',
         tickFormat: spec.xTickFormat === 'monthName' ? monthShort : undefined },
    // 'center' rotates the y label along the axis. Left at the default 'top' it
    // shares the top-left corner with a left-anchored x label and the two
    // overlap into one unreadable string.
    // Riadok je kategória (rok, kód) — číslo sa píše bez oddeľovača tisícov, nie „2,024".
    y: { label: spec.yLabel ?? null, labelArrow: 'none', labelAnchor: 'center',
         domain: ys, tickSize: 0, tickPadding: 6, grid: false,
         tickFormat: d => (typeof d === 'number' ? String(d) : d) },
    color: colorScale,
    marks,
  });

  return {
    node: plot,
    legend: [],
    scaleLegend: { lo, hi, unit: spec.unit, diverging, pivot: spec.pivot ?? 0 },
    hover: { kind: 'cell', rows: clean, spec, xs, ys },
  };
}

/**
 * White or ink for a label sitting inside a filled cell — the one place a label
 * may wear a colour other than a text token, because it has to clear the fill
 * beneath it.
 *
 * Which end of the ramp is dark is NOT assumed: in dark mode the sequential ramp
 * is reversed, so "high value" means a light fill there and a dark one in light
 * mode. The decision is made from the measured luminance of the interpolated
 * fill, which is right in both modes and for a diverging scale too.
 */
function cellInkPicker(range, lo, hi, t, diverging, pivot) {
  const lum = hex => {
    const c = String(hex).replace('#', '');
    const [r, g, b] = [0, 2, 4].map(i => parseInt(c.slice(i, i + 2), 16) / 255)
      .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const interp = window.d3?.interpolateRgb;

  return v => {
    let fill;
    if (diverging) {
      const arm = v >= pivot ? [range[1], range[2]] : [range[1], range[0]];
      const span = v >= pivot ? (hi - pivot) || 1 : (lo - pivot) || -1;
      const f = Math.min(1, Math.abs((v - pivot) / span));
      fill = interp ? interp(arm[0], arm[1])(f) : arm[1];
    } else {
      const f = Math.min(1, Math.max(0, (v - lo) / ((hi - lo) || 1)));
      fill = interp ? interp(range[0], range[range.length - 1])(f) : range[range.length - 1];
    }
    // relative luminance of the fill decides; 0.4 sits between the two inks
    const L = fill.startsWith('#') ? lum(fill) : lumFromRgbString(fill);
    return L < 0.4 ? '#ffffff' : t.inkPrimary;
  };
}

/** d3.interpolateRgb returns "rgb(r, g, b)" — measure that form too. */
function lumFromRgbString(s) {
  const m = s.match(/(\d+(?:\.\d+)?)/g);
  if (!m) return 1;
  const [r, g, b] = m.slice(0, 3).map(v => Number(v) / 255)
    .map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// ─── population pyramid ──────────────────────────────────────────────────────

function pyramid(container, spec, rows, opts) {
  const t = tokens();
  const clean = rows.filter(r => r[spec.value] != null);
  // Vek v celých rokoch: najstarší hore, najmladší dole — ako každá populačná
  // pyramída. Pri sto a viac pruhoch nesie popis len každý desiaty rok.
  let bands = distinct(clean, spec.y);
  const numeric = bands.length > 0 && bands.every(b => typeof b === 'number');
  if (numeric) bands = [...bands].sort((a, b) => b - a);
  const many = bands.length > 30;
  const sexes = distinct(clean, spec.series);
  const colors = colorMap(sexes);
  const vFmt = tickFormatter(spec.unit, extent(clean, spec.value));

  const left = sexes[0];
  // Mirror the first group onto the negative side; the axis shows magnitudes.
  const mirrored = clean.map(r => ({
    ...r, __v: r[spec.series] === left ? -r[spec.value] : r[spec.value],
  }));
  const hi = Math.max(...mirrored.map(r => Math.abs(r.__v)));

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel ?? spec.unit, marginLeft: 54, marginTop: 22 }),
    x: { label: spec.xLabel ?? spec.unit, labelArrow: 'none',
         domain: [-hi * 1.05, hi * 1.05], tickFormat: d => vFmt(Math.abs(d)),
         tickSize: 0, tickPadding: 6, grid: true },
    y: { domain: bands, label: spec.yLabel ?? null, labelArrow: 'none', tickSize: 0, tickPadding: 6,
         padding: many ? 0.06 : 0.16,
         ...(many && numeric ? { ticks: bands.filter(b => b % 10 === 0) } : {}) },
    color: { domain: sexes, range: sexes.map(s => colors.get(s)), legend: false },
    marks: [
      P().gridX({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
      P().barX(mirrored, {
        x: '__v', y: spec.y, fill: spec.series,
        insetTop: many ? 0 : 1, insetBottom: many ? 0 : 1,
      }),
      P().ruleX([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
      P().text([{ l: sexes[0] }], { frameAnchor: 'top-left', dx: 6, dy: -14,
        text: 'l', fill: t.inkSecondary, fontWeight: 700, fontSize: 11 }),
      P().text([{ l: sexes[1] }], { frameAnchor: 'top-right', dx: -6, dy: -14,
        text: 'l', fill: t.inkSecondary, fontWeight: 700, fontSize: 11 }),
    ],
  });

  return {
    node: plot,
    legend: legendFor(sexes, colors, 'rect'),
    hover: { kind: 'band', rows: mirrored, spec: { ...spec, x: spec.y, y: spec.value },
             keys: sexes, colors, cats: bands, horizontal: true, stacked: false, pyramid: true },
  };
}

// ─── waterfall ───────────────────────────────────────────────────────────────

/**
 * Popis kategórie zalomený do riadkov, ktoré sa zmestia do šírky `maxW` (px).
 * Slovo dlhšie než celý riadok sa skráti výpustkou — celý názov drží <title>,
 * bublina aj aria-label. Riadkov je najviac `maxLines`; zvyšok sa zloží do
 * posledného a skráti.
 *
 * Vstup:  text (string), maxW (number, px), maxLines (int), charW (number, px
 *         na znak pri 11 px písme)
 * Výstup: string[] — riadky v poradí zhora nadol
 * Príklad: wrapLabel('Paušálna valorizácia', 80) → ['Paušálna', 'valorizácia']
 */
function wrapLabel(text, maxW, maxLines = 3, charW = 6.1) {
  const fits = s => s.length * charW + 2 <= maxW;
  const cut = s => { let o = s; while (o.length > 1 && !fits(o + '…')) o = o.slice(0, -1); return o + '…'; };
  const lines = [];
  let cur = '';
  for (const w of String(text).split(/\s+/).filter(Boolean)) {
    const next = cur ? cur + ' ' + w : w;
    if (!cur || fits(next)) cur = next;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines) lines.splice(maxLines - 1, Infinity, lines.slice(maxLines - 1).join(' '));
  return lines.map(l => (fits(l) ? l : cut(l)));
}

/**
 * Rozsah osi y jedného vodopádu — najnižší a najvyšší bod bežiaceho súčtu.
 *
 * Vstup:  rows (object[n]) — kroky vodopádu v poradí, s hodnotou v spec.y;
 *         spec (object) — view, číta sa `y` a `totalFlag`
 * Výstup: [lo, hi] (number[2]) — lo ≤ 0, hi ≥ 0
 * Príklad: hodnoty [+219,5; −116,0], súčet 103,5 → [0, 219,5]
 */
function waterfallRange(rows, spec) {
  let cum = 0, lo = 0, hi = 0;
  for (const r of rows) {
    const v = r[spec.y];
    if (v == null) continue;
    const isTotal = spec.totalFlag ? !!r[spec.totalFlag] : false;
    const from = isTotal ? 0 : cum;
    cum = isTotal ? v : cum + v;
    lo = Math.min(lo, from, cum);
    hi = Math.max(hi, from, cum);
  }
  return [lo, hi];
}

/**
 * Vodopád: rozklad zmeny na príspevky, ktoré sa sčítajú na celok.
 *
 * Rast a pokles nesú polaritu, preto berú divergentné póly, nie kategorické
 * sloty; súčet (`totalFlag`) je neutrálny. S `period` sa každý faktor rozdelí na
 * susedné stĺpce podľa obdobia, z ktorého príspevok pochádza (napr. t−1 a t):
 * `periodTicks` mapuje hodnotu obdobia na krátky popis pod stĺpcom a jeho
 * poradie určuje tón — prvé obdobie je sýtejšie, ďalšie svetlejšie (zmerané
 * páry `periodPoles` v theme.js).
 *
 * Os x nekreslí Plot. Desať dlhých slovenských názvov vedľa seba sa na
 * polovičnú kartu nezmestí a Plot ich nezalamuje — kreslili sa cez seba. Popis
 * faktora je preto raz pod celou skupinou, zalomený do šírky, ktorú skupina
 * naozaj má, a medzi skupinami je prázdne pásmo, aby dvojica čítala ako celok.
 */
function waterfall(container, spec, rows, opts) {
  const t = tokens();
  const clean = rows.filter(r => r[spec.y] != null);
  const valueFmt = formatterFor(spec.unit, spec.decimals);
  const vFmt = tickFormatter(spec.unit);
  const period = spec.period || null;
  const ticks = spec.periodTicks || {};
  const periodOrder = Object.keys(ticks);
  const SEP = '␟';   // oddeľovač zloženého kľúča pásma; v názvoch nebude

  let cum = 0;
  const steps = clean.map((r, i) => {
    const isTotal = spec.totalFlag ? !!r[spec.totalFlag] : false;
    const v = r[spec.y];
    const from = isTotal ? 0 : cum;
    const to = isTotal ? v : cum + v;
    cum = to;
    const group = String(r[spec.x]);
    const per = period && !isTotal && r[period] != null ? String(r[period]) : null;
    return { ...r, __from: Math.min(from, to), __to: Math.max(from, to), __end: to,
             __v: v, __total: isTotal, __group: group, __period: per,
             __tone: per != null ? periodOrder.indexOf(per) : -1,
             __cat: period ? group + SEP + (per ?? '') + SEP + i : group,
             __kind: isTotal ? 'total' : v >= 0 ? 'rast' : 'pokles' };
  });

  // Skupiny = súvislé behy toho istého faktora. Medzi ne ide prázdne pásmo.
  const groups = [];
  for (const s of steps) {
    const last = groups[groups.length - 1];
    if (period && last && last.name === s.__group) last.steps.push(s);
    else groups.push({ name: s.__group, steps: [s] });
    s.__gi = groups.length - 1;
  }
  const domain = [];
  groups.forEach((g, gi) => {
    if (period && gi > 0) domain.push(SEP + 'medzera' + gi);
    for (const s of g.steps) domain.push(s.__cat);
  });
  const cats = steps.map(s => s.__cat);
  const byCat = new Map(steps.map(s => [s.__cat, s]));

  // S posuvníkom (frame) je os pevná pre všetky snímky: rozsah sa počíta pre
  // každú snímku zvlášť (bežiaci súčet nesmie pretiecť z jedného roka do
  // druhého) a berie sa najširší. Polročná zmena tak vedľa celoročnej vyzerá
  // menšia, lebo menšia je — os sa pod ňou nezmršťuje.
  const ranges = [waterfallRange(clean, spec)];
  if (spec.frame && opts.allRows) {
    const byFrame = new Map();
    for (const r of opts.allRows) {
      if (r[spec.y] == null) continue;
      const k = r[spec.frame] instanceof Date ? r[spec.frame].getTime() : r[spec.frame];
      if (!byFrame.has(k)) byFrame.set(k, []);
      byFrame.get(k).push(r);
    }
    for (const list of byFrame.values()) ranges.push(waterfallRange(list, spec));
  }
  const hi = Math.max(...ranges.map(x => x[1]));
  const lo = Math.min(0, ...ranges.map(x => x[0]));
  const marginLeft = Math.max(44, textWidth(vFmt(hi)) + 18);
  const marginRight = 16;
  const PAD = period ? 0.14 : 0.24;
  // Rovnaký vzorec ako d3 band (viď bandInset): šírku skupiny treba poznať
  // ešte pred kreslením, lebo od počtu riadkov popisu závisí spodný okraj.
  const inner = Math.max(1, opts.width - marginLeft - marginRight);
  const step = inner / (domain.length - PAD + 2 * PAD);
  const labelLines = groups.map(g =>
    wrapLabel(g.name, (g.steps.length + (period ? 1 : 0)) * step - 6));
  const LINE = 13;
  const tickRow = period ? 16 : 0;
  const marginBottom = 12 + tickRow + Math.max(1, ...labelLines.map(l => l.length)) * LINE;
  const inset = bandInset(opts.width, domain.length, marginLeft + marginRight, PAD);

  const poles = t.periodPoles;
  const colorOf = s => {
    if (s.__kind === 'total') return t.other;
    if (s.__tone >= 0 && poles) {
      const pair = s.__kind === 'rast' ? poles.high : poles.low;
      return pair[Math.min(s.__tone, pair.length - 1)];
    }
    return s.__kind === 'rast' ? t.diverging.high : t.diverging.low;
  };

  // Legenda: len druhy, ktoré v grafe naozaj sú — „Pokles" bez poklesu ukazuje
  // na nič. Súčty s jedným spoločným názvom („Zmena spolu") nesú ten názov.
  const totalNames = distinct(steps.filter(s => s.__total), '__group');
  const legendLabel = s => {
    if (s.__kind === 'total') return totalNames.length === 1 ? totalNames[0] : tx('level');
    const word = s.__kind === 'rast' ? 'Rast' : 'Pokles';
    return s.__tone >= 0 ? `${word} ${periodOrder[s.__tone]}` : word;
  };
  const legend = [];
  const tones = period ? periodOrder.map((_, i) => i) : [-1];
  for (const tone of tones) {
    for (const kind of ['rast', 'pokles']) {
      const s = steps.find(x => x.__kind === kind && (period ? x.__tone === tone : true));
      if (s) legend.push({ label: legendLabel(s), color: colorOf(s), mark: 'rect' });
    }
  }
  const anyTotal = steps.find(s => s.__total);
  if (anyTotal) legend.push({ label: legendLabel(anyTotal), color: colorOf(anyTotal), mark: 'rect' });

  // Spojnica ide z bežiacej úrovne PO kroku: pri poklese je to spodok stĺpca,
  // nie jeho vrch (__to je horný okraj, __end je kam krok dorazil).
  const links = steps.slice(0, -1).map((s, i) => ({
    from: s.__cat, to: steps[i + 1].__cat, level: s.__end,
  }));

  const signed = s => (s.__total ? '' : s.__v > 0 ? '+' : s.__v < 0 ? '−' : '')
    + valueFmt(s.__total ? s.__v : Math.abs(s.__v));

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: null, yLabel: spec.yLabel ?? spec.unit,
      yTickFormat: vFmt, marginLeft, marginRight, marginTop: 26, marginBottom }),
    x: { domain, axis: null, padding: PAD },
    y: { domain: [lo, hi * 1.1], label: spec.yLabel ?? spec.unit, labelArrow: 'none',
         tickFormat: vFmt, grid: true, tickSize: 0, tickPadding: 6 },
    marks: [
      P().gridY({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
      // connectors first, so the bars sit on top of them
      P().link(links, {
        x1: 'from', x2: 'to', y1: 'level', y2: 'level',
        stroke: t.axis, strokeWidth: MARKS.hairline,
      }),
      P().barY(steps, {
        x: '__cat', y1: '__from', y2: '__to',
        fill: colorOf,
        fillOpacity: opts.emphasis ? (d => (legendLabel(d) === opts.emphasis ? 1 : 0.18)) : 1,
        insetLeft: inset, insetRight: inset, ry2: MARKS.barRadius,
      }),
      P().ruleY([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
    ],
  });

  // ── popisy osi a hodnôt, nakreslené nad hotovými škálami ──────────────────
  const SVG = 'http://www.w3.org/2000/svg';
  const sx = plot.scale('x'), sy = plot.scale('y');
  const bw = sx.bandwidth;
  const baseY = opts.height - marginBottom;
  const layer = document.createElementNS(SVG, 'g');
  layer.setAttribute('font-size', '11');
  layer.setAttribute('text-anchor', 'middle');
  const text = (x, y, content, attrs = {}) => {
    const node = document.createElementNS(SVG, 'text');
    node.setAttribute('x', x);
    node.setAttribute('y', y);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (content) node.textContent = content;
    layer.appendChild(node);
    return node;
  };
  const centre = s => sx.apply(s.__cat) + bw / 2;

  // obdobie pod každým stĺpcom: identitu nenesie len tón farby
  if (period) {
    for (const s of steps) {
      if (s.__tone >= 0) text(centre(s), baseY + 14, ticks[s.__period], { fill: t.inkMuted });
    }
  }
  // názov faktora raz pod celou skupinou
  groups.forEach((g, gi) => {
    const xs = g.steps.map(centre);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const node = text(cx, baseY + tickRow + 14, '', { fill: t.inkSecondary });
    labelLines[gi].forEach((ln, li) => {
      const span = document.createElementNS(SVG, 'tspan');
      span.setAttribute('x', cx);
      if (li) span.setAttribute('dy', LINE);
      span.textContent = ln;
      node.appendChild(span);
    });
    const title = document.createElementNS(SVG, 'title');
    title.textContent = g.name;
    node.appendChild(title);
  });

  // Hodnota pri konci kroku: rast nad stĺpcom, pokles pod ním. Susedné štítky
  // v rovnakej výške (+31,8 a +5,2) by sa prekryli, tak sa ďalší odsunie od
  // svojho stĺpca o riadok — nikdy nie do neho.
  // Pri dvojiciach stojí sused bližšie (medzera v páre je ~8 px), preto o bod
  // menšie písmo — „+219,5" pri 11 px siahal do vedľajšieho stĺpca.
  const LBL_SIZE = period ? 10 : 11;
  const LBL_H = LBL_SIZE + 1;
  let prev = null;
  for (const s of steps) {
    const content = signed(s);
    const cx = centre(s);
    const below = !s.__total && s.__v < 0;
    let y = below ? sy.apply(s.__from) + LBL_SIZE + 4 : sy.apply(s.__to) - 7;
    const w = content.length * LBL_SIZE * 0.58 + 2;
    if (prev && Math.abs(prev.cx - cx) < (prev.w + w) / 2 + 2 && Math.abs(prev.y - y) < LBL_H) {
      y = below ? prev.y + LBL_H : prev.y - LBL_H;
    }
    text(cx, y, content, { fill: t.inkPrimary, 'font-weight': 600, 'font-size': LBL_SIZE });
    prev = { cx, y, w };
  }
  plot.appendChild(layer);

  return {
    node: plot,
    legend,
    hover: {
      kind: 'band', rows: steps, spec: { ...spec, x: '__cat', y: '__v' }, keys: ['__v'],
      colors: new Map([['__v', t.inkSecondary]]), cats, horizontal: false, stacked: false,
      catLabel: cat => {
        const s = byCat.get(cat);
        return s.__tone >= 0 ? `${s.__group} (${ticks[s.__period]})` : s.__group;
      },
      // Bublina vypíše hodnotu so znamienkom — pokles bez mínusu by čítal ako rast.
      describe: cat => {
        const s = byCat.get(cat);
        const out = [{ label: s.__tone >= 0 ? s.__period : (spec.yLabel || spec.unit || tx('change')),
                       value: signed(s), color: colorOf(s) }];
        const g = groups[s.__gi];
        if (period && g.steps.length > 1) {
          const sum = g.steps.reduce((a, x) => a + x.__v, 0);
          out.push({ label: tx('factorTotal'), value: signed({ __v: sum }), total: true });
        }
        return out;
      },
    },
  };
}

// ─── bubbles ─────────────────────────────────────────────────────────────────

/**
 * Bublinový graf: x, y, veľkosť a farba — štyri veličiny naraz, a s `frame`
 * ešte piata, čas. Gapminderov tvar, ktorý má zmysel presne vtedy, keď sa
 * entity v čase HÝBU: druhy dôchodku sa posúvajú doprava (rastie priemer),
 * nahor (rastie počet) a nafukujú sa (rastú výdavky).
 *
 * Farba je all-pairs úloha, takže platí strop tri slotry; nad ním sa farba
 * prestane používať a identitu nesie priamy štítok pri každej bubline. Bublín
 * je v jednej snímke málo, takže štítok pri každej je čitateľný — na rozdiel od
 * bodového grafu s dvadsiatimi bodmi.
 *
 * `trail: true` s `frame` dokreslí cestu, po ktorej sa entita dostala tam, kde
 * je. Bez nej animácia zabudne, čo bolo — a práve cesta je to zaujímavé.
 */
function bubbles(container, spec, rows, opts) {
  const t = tokens();
  const all = opts.allRows || rows;
  const { keys, colors } = seriesOf(all, spec);
  const capped = keys.length > 3;
  const clean = rows.filter(r => r[spec.x] != null && r[spec.y] != null);
  const label = spec.label || spec.series;

  const xFmt = tickFormatter(spec.xUnit, extent(all, spec.x));
  const yFmt = tickFormatter(spec.unit, extent(all, spec.y));
  const marginLeft = Math.max(48, textWidth(yFmt(extent(all, spec.y)[1])) + 18);

  // Škály z celého radu, nie zo snímky — inak sa graf pri prehrávaní nafukuje
  // a rast, ktorý čitateľ vidí, je rast osi.
  const [x0, x1] = extent(all, spec.x);
  const [y0, y1] = extent(all, spec.y);
  // NIE spec.size — to je výška karty ("m"/"l"). Rovnaká pasca už raz zabila
  // bodový graf: reťazec "l" ako polomer a Plot nenakreslil nič.
  const rMax = spec.radius ? extent(all, spec.radius)[1] : null;

  const colorOf = d => (capped ? colors.get(keys[0]) : colors.get(d[spec.series]));
  const marks = [
    P().gridX({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
    ...chrome(t),
  ];

  // Cesta entity v čase: tenká čiara pod bublinami, z riadkov až po túto snímku.
  if (spec.trail && spec.frame && opts.trailRows?.length) {
    marks.push(P().line(opts.trailRows, {
      x: spec.x, y: spec.y, z: spec.series || label,
      stroke: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
      strokeWidth: MARKS.hairline, strokeOpacity: 0.55, curve: spec.trailCurve || 'catmull-rom',
    }));
    // `trailDots: true` — bodka za každú snímku (napr. rok), aby bolo vidno krok;
    // pri ročných snímkach sa hodí s `trailCurve: "linear"` (vyhladenie robí slučky).
    if (spec.trailDots) {
      marks.push(P().dot(opts.trailRows, {
        x: spec.x, y: spec.y, r: 1.8,
        fill: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
        fillOpacity: 0.7,
      }));
    }
  }

  marks.push(P().dot(clean, {
    x: spec.x, y: spec.y,
    r: spec.radius || (spec.dotRadius ?? MARKS.markerRadius),
    fill: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
    fillOpacity: emphasis(spec, opts, 0.72),
    stroke: t.surface, strokeWidth: MARKS.surfaceGap,
  }));

  // Štítok pri každej bubline: identita nikdy nie je len farba, a pri troch
  // až šiestich bublinách sa to zmestí.
  if (label && clean.length <= 10) {
    marks.push(P().text(clean, {
      x: spec.x, y: spec.y, text: label,
      dy: -4, lineAnchor: 'bottom', fill: t.inkPrimary, fontWeight: 600, fontSize: 11,
    }));
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel ?? spec.xUnit, yLabel: spec.yLabel ?? spec.unit,
      xTickFormat: xFmt, yTickFormat: yFmt, marginLeft, marginTop: 28 }),
    x: { label: spec.xLabel ?? spec.xUnit, labelArrow: 'none', tickFormat: xFmt,
         type: spec.xScale, domain: [x0, x1], tickSize: 0, tickPadding: 8, inset: 26 },
    y: { label: spec.yLabel ?? spec.unit, labelArrow: 'none', labelAnchor: 'top',
         tickFormat: yFmt, type: spec.yScale, domain: [y0, y1],
         grid: true, tickSize: 0, tickPadding: 6, inset: 26 },
    r: rMax ? { domain: [0, rMax], range: [3, spec.maxRadius ?? 34] } : undefined,
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  const logNote = [spec.xScale === 'log' && tx('axisX'), spec.yScale === 'log' && tx('axisY')]
    .filter(Boolean).join(tx('and'));

  return {
    node: plot,
    legend: capped ? [] : legendFor(keys, colors, 'dot'),
    summary: logNote
      ? tx('logAxis', { x: logNote })
      : null,
    note: capped
      ? tx('bubbleColors', { x: keys.length })
      // `radiusNote: false` — veľkosť bubliny vysvetľuje už poznámka „Ako čítať“.
      : (spec.radius && spec.radiusNote !== false
        ? tx('bubbleSize', { x: spec.radiusLabel || spec.radius }) : null),
    hover: { kind: 'nearest', rows: clean, spec, keys, colors, extra: spec.radius ? [spec.radius] : [] },
  };
}

// ─── barrank ─────────────────────────────────────────────────────────────────

/**
 * Poradie v čase: vodorovné stĺpce zoradené podľa hodnoty, a pri prehrávaní si
 * poradie vymieňajú. Odpovedá na otázku, ktorú čiarový graf skryje: KTO je
 * najväčší a kedy sa to zmenilo.
 *
 * Farba drží entitu, nie poradie — to je celý zmysel. Keby sa farba priraďovala
 * podľa pozície, pri každej výmene poradia by sa stĺpce prebarvili a nedalo by
 * sa nič sledovať.
 */
function barrank(container, spec, rows, opts) {
  const t = tokens();
  const all = opts.allRows || rows;
  // Rovnaký kontrakt ako `bar`: x je kategória, y je hodnota. Farby sa priradia
  // z VŠETKÝCH kategórií radu, nie zo snímky — entita si tak drží farbu aj keď
  // sa poradie vymení, a to je celý zmysel tohto grafu.
  const cat = spec.x;
  const valueKey = spec.y;
  const catsAll = distinct(all, cat);
  const colors = colorMap(catsAll);
  const clean = rows.filter(r => r[valueKey] != null);

  const ranked = [...clean].sort((a, b) => (b[valueKey] || 0) - (a[valueKey] || 0));
  const hi = extent(all, valueKey)[1] || 1;
  const vFmt = tickFormatter(spec.unit, [0, hi]);
  const valueFmt = formatterFor(spec.unit, spec.decimals);
  const marginLeft = Math.max(...catsAll.map(c => textWidth(String(c)))) + 22;

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel ?? spec.unit, yLabel: null, xTickFormat: vFmt,
      marginLeft, marginRight: 76, yType: 'band', xDomain: [0, hi * 1.04] }),
    y: { label: null, domain: ranked.map(r => r[cat]), padding: 0.22, grid: false,
         tickSize: 0, tickPadding: 6 },
    color: { domain: catsAll, range: catsAll.map(k => colors.get(k)), legend: false },
    marks: [
      P().gridX({ stroke: t.grid, strokeWidth: MARKS.hairline, strokeDasharray: null }),
      P().barX(ranked, {
        x: valueKey, y: cat, fill: cat,
        ry2: MARKS.barRadius, insetTop: MARKS.surfaceGap / 2, insetBottom: MARKS.surfaceGap / 2,
      }),
      P().text(ranked, {
        x: valueKey, y: cat, text: d => valueFmt(d[valueKey]),
        dx: 8, textAnchor: 'start', fill: t.inkPrimary, fontWeight: 600, fontSize: 11,
      }),
      P().ruleX([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
    ],
  });

  return {
    node: plot,
    legend: [],       // každý stĺpec má vlastný štítok na osi, legenda by ho zdvojila
    hover: { kind: 'band', rows: ranked, spec,
             keys: [valueKey], colors: new Map([[valueKey, t.inkSecondary]]),
             cats: ranked.map(r => r[cat]), horizontal: true, stacked: false },
  };
}

// ─── mountain ────────────────────────────────────────────────────────────────

/**
 * „Hora": rozdelenie ako plocha nad spojitou osou. Gapminder tak kreslí
 * príjmové rozdelenie sveta; tu je to rozdelenie dôchodkov podľa výšky.
 *
 * Prečo nie histogram: histogram je o pásmach, hora je o tvare. Keď sa cez
 * `frame` prehráva desať rokov, je vidieť presne to, čo je na tom podstatné —
 * celá hora sa sťahuje doprava, ako rástli dôchodky.
 *
 * `ghost: true` nechá za sebou bledé obrysy predchádzajúcich snímok, takže
 * animácia nezabúda: v poslednej snímke vidno celú desaťročnú cestu.
 */
function mountain(container, spec, rows, opts) {
  const t = tokens();
  const all = opts.allRows || rows;
  const { keys, colors } = seriesOf(all, spec);
  const capped = keys.length > 3;      // prekryté priesvitné plochy sa nad 3 zlejú
  const clean = rows.filter(r => r[spec.y] != null)
    .sort((a, b) => (a[spec.x] > b[spec.x] ? 1 : a[spec.x] < b[spec.x] ? -1 : 0));

  const [x0, x1] = extent(all, spec.x);
  const hi = extent(all, spec.y)[1] || 1;
  const xFmt = tickFormatter(spec.xUnit, [x0, x1]);
  const yFmt = tickFormatter(spec.unit, [0, hi]);
  const marginLeft = Math.max(48, textWidth(yFmt(hi)) + 18);
  const curve = spec.curve || 'catmull-rom';

  const marks = [...chrome(t)];

  // Ghosty: predchádzajúce snímky ako tenké obrysy. Kreslia sa prvé, aby
  // zostali pod aktuálnou horou.
  for (const g of (spec.ghost && opts.ghostFrames) || []) {
    marks.push(P().line(g.rows, {
      x: spec.x, y: spec.y, z: spec.series,
      stroke: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
      strokeOpacity: g.opacity, strokeWidth: MARKS.hairline, curve,
    }));
  }

  marks.push(
    // y1/y2 namiesto y: Plot by plochy viacerých sérií inak stohoval a plocha
    // žien by stála na ploche mužov, kým čiara ostáva pri skutočnej hodnote.
    P().areaY(clean, {
      x: spec.x, y1: 0, y2: spec.y, z: spec.series,
      fill: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
      fillOpacity: emphasis(spec, opts, keys.length > 1 ? 0.42 : 0.2), curve,
    }),
    P().line(clean, {
      x: spec.x, y: spec.y, z: spec.series,
      stroke: spec.series && !capped ? spec.series : () => colors.get(keys[0]),
      strokeWidth: MARKS.lineWidth, curve,
    }),
    P().ruleY([0], { stroke: t.axis, strokeWidth: MARKS.hairline }),
  );

  // `markers: ["median", "mean"]` — zvislá čiara pri mediáne a priemere každej
  // série, vážené výškou v bode x (počtom). Pri histograme po celých rokoch je
  // medián presný a priemer sa zhoduje s reportom; pri pásmach by bol približný.
  const markerRows = mountainMarkers(clean, spec, keys);
  if (markerRows.length) {
    const label = d => `${tx(d.kind === 'mean' ? 'markerMean' : 'markerMedian')} ${num(d.x, d.kind === 'mean' ? 1 : 0)}`;
    const color = d => (spec.series && !capped ? colors.get(d.key) : colors.get(keys[0]));
    // Prerušovaný medián a bodkovaný priemer; strokeDasharray Plot berie len ako
    // konštantu, preto jedna značka na druh čiary.
    for (const kind of ['median', 'mean']) {
      const rs = markerRows.filter(d => d.kind === kind);
      if (rs.length) marks.push(P().ruleX(rs, { x: 'x', stroke: color, strokeWidth: 1.5,
        strokeDasharray: kind === 'mean' ? '2,3' : '6,4' }));
    }
    // Popisy pod sebou; menšia z dvojice (medián/priemer) má popis vľavo od čiary,
    // aby text neprekrížil druhú čiaru. dy a textAnchor sú v Plote konštanty, nie
    // kanály — jedna značka na každú kombináciu riadku a strany.
    for (const slot of new Set(markerRows.map(d => d.slot))) {
      for (const left of [false, true]) {
        const rs = markerRows.filter(d => d.slot === slot && !!d.left === left);
        if (!rs.length) continue;
        marks.push(P().text(rs, { x: 'x', y: () => hi * 1.04, text: label, fill: color,
          textAnchor: left ? 'end' : 'start', dx: left ? -4 : 4, dy: slot * 13, fontSize: 10.5,
          fontWeight: 600, stroke: t.surface, strokeWidth: 3, paintOrder: 'stroke' }));
      }
    }
  }

  const plot = P().plot({
    ...frame({ width: opts.width, height: opts.height, t,
      xLabel: spec.xLabel ?? spec.xUnit, yLabel: spec.yLabel ?? spec.unit,
      xTickFormat: xFmt, yTickFormat: yFmt, marginLeft, marginTop: 26,
      xDomain: [x0, x1], yDomain: [0, hi * 1.06] }),
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  return {
    node: plot,
    // legend: true — aj pri jednej sérii, keď jej názov mení filter nad stránkou
    // (inak by čitateľ nevedel, ktorý dôchodok práve vidí).
    legend: (keys.length > 1 || spec.legend === true) && !capped ? legendFor(keys, colors, 'rect') : [],
    hover: { kind: 'crosshair', rows: clean, spec, keys, colors },
  };
}

/**
 * Medián a priemer každej série horského grafu, vážené hodnotou y v bode x.
 *
 * Vstup:  rows (object[n]) — riadky jednej snímky zoradené podľa x;
 *         spec (object) — view s `markers` (["median", "mean"]), x, y, series;
 *         keys (string[k]) — poradie sérií
 * Výstup: object[≤ 2k] — { key, kind: "median"|"mean", x, slot, left? } ; slot je riadok
 *         popisu nad grafom, aby sa popisy sérií neprekryli; left = popis vľavo od čiary
 *         (menšia z dvoch hodnôt série)
 * Príklad: histogram 0..40 rokov s počtami → [{ key: 'Muži', kind: 'median', x: 16, slot: 0 }, …]
 */
function mountainMarkers(rows, spec, keys) {
  const kinds = [].concat(spec.markers || []).filter(k => k === 'median' || k === 'mean');
  if (!kinds.length) return [];
  const out = [];
  let slot = 0;
  for (const key of spec.series ? keys : [null]) {
    const rs = rows.filter(r => !spec.series || r[spec.series] === key)
      .filter(r => r[spec.x] != null && r[spec.y] != null && r[spec.y] > 0);
    const total = rs.reduce((a, r) => a + r[spec.y], 0);
    if (!total) continue;
    for (const kind of kinds) {
      let x;
      if (kind === 'mean') x = rs.reduce((a, r) => a + r[spec.x] * r[spec.y], 0) / total;
      else {
        let cum = 0;
        x = rs.find(r => (cum += r[spec.y]) >= total / 2)[spec.x];
      }
      out.push({ key, kind, x, slot: slot++ });
    }
    // Pri dvojici čiar jednej série dostane menšia hodnota popis vľavo.
    const mine = out.filter(d => d.key === key);
    if (mine.length === 2) {
      const [a, b] = mine;
      if (a.x !== b.x) (a.x < b.x ? a : b).left = true;
    }
  }
  return out;
}

// ─── sankey ──────────────────────────────────────────────────────────────────

/**
 * Prúdový (alluviálny) diagram prechodov medzi stavmi.
 *
 * Odpovedá na otázku, na ktorú stĺpcový ani čiarový graf odpovedať nedokáže: nie
 * „koľko ich bolo v ktorom stave", ale **kto sa kam presunul**. Dva stavy s
 * rovnakým počtom môžu vzniknúť úplne inak — jeden tak, že nikto nikam nešiel,
 * druhý tak, že sa vymenila polovica ľudí.
 *
 * Kontrakt view: `source`, `target`, `value` a `layers` (dva stĺpce, ktoré
 * hovoria, do ktorej vrstvy stav patrí — typicky rok_od a rok_do). Uzol je teda
 * (vrstva, stav), takže „Starobný 2024" a „Starobný 2025" sú dva uzly a diagonála
 * „zostal v tom istom stave" je viditeľný prúd, nie skrytý zvyšok.
 *
 * Farba drží **rodinu zdrojového stavu**, nie jednotlivý stav: stavov je dvanásť,
 * paleta má šesť slotov a prekryté stužky sú na rozlišovanie ešte náchylnejšie
 * než plochy. Identitu preto nesie štítok pri každom uzle — v prúdovom diagrame
 * je aj tak povinný — a farba len ukazuje, odkiaľ prúd tečie.
 */
function sankey(container, spec, rows, opts) {
  const t = tokens();
  const all = opts.allRows || rows;
  const srcKey = spec.source, tgtKey = spec.target, valKey = spec.value;
  const [fromLayer, toLayer] = spec.layers || [];
  const clean = rows.filter(r => r[srcKey] != null && r[tgtKey] != null && r[valKey] > 0);
  if (!clean.length) throw new Error('sankey: žiadne prúdy s hodnotou > 0');

  const layerVal = v => (v instanceof Date ? v.getTime() : Number(v));
  const layerIdx = new Map(
    [...new Set(all.flatMap(r => [layerVal(r[fromLayer]), layerVal(r[toLayer])]))]
      .sort((a, b) => a - b).map((v, i) => [v, i]));

  // Rodina stavu pre farbu: skupina deklarovaná v `groups`, inak stav sám.
  const groupOf = name => (spec.groups && spec.groups[name]) || name;
  // Skupiny sa berú z OBOCH strán prúdu: „Zomretí" sú len cieľ, ale uzol musí
  // mať farbu, a naopak „Nový vstup" je len zdroj.
  const groupKeys = [...new Set(all.flatMap(r => [groupOf(r[srcKey]), groupOf(r[tgtKey])]))];
  // Skupina, ktorá nemá byť sériou (absorpčný stav ako úmrtie), dostane
  // recesívnu sivú z palety — nie ďalší farebný slot.
  const muted = new Set(spec.mutedGroups || []);
  const ordered = spec.groupOrder
    ? [...spec.groupOrder.filter(g => groupKeys.includes(g)),
       ...groupKeys.filter(g => !spec.groupOrder.includes(g))]
    : groupKeys;
  const colors = colorMap(ordered.filter(g => !muted.has(g)));
  for (const g of ordered) if (muted.has(g)) colors.set(g, t.other);

  const valueFmt = formatterFor(spec.unit, spec.decimals);

  // Miesto na štítky: prvý stĺpec vľavo, posledný vpravo. Merané, nie hádané —
  // „Predčasný starobný + vdovský" je dlhý názov a odrezaný štítok je chyba.
  const names = [...new Set(all.flatMap(r => [String(r[srcKey]), String(r[tgtKey])]))];
  // Do žľabu sa musí zmestiť názov AJ hodnota: pri nízkom uzle idú na jeden
  // riadok a bez tejto rezervy sa číslo odrezalo o okraj karty. Súčet uzla sa
  // dá spočítať dopredu — predtým tu bola rezerva „dvadsaťkrát najväčší prúd",
  // ktorá je o 20 px na stranu širšia než skutočnosť a nič nezaručuje.
  const nodeTotals = new Map();
  for (const r of clean) {
    for (const k of [`o${r[srcKey]}`, `i${r[tgtKey]}`])
      nodeTotals.set(k, (nodeTotals.get(k) || 0) + r[valKey]);
  }
  const widestValue = textWidth(valueFmt(Math.max(...nodeTotals.values())));
  const labelW = Math.min(opts.width * 0.30,
    Math.max(...names.map(textWidth)) + widestValue + 14);
  // Nadpisy stĺpcov (Odkiaľ / Kam) potrebujú vlastný riadok, inak do nich
  // vbehne štítok horného uzla.
  const padL = labelW, padR = labelW, padT = spec.layerLabels ? 24 : 10, padB = 10;
  const innerW = Math.max(80, opts.width - padL - padR);
  const innerH = Math.max(120, opts.height - padT - padB);

  const flows = clean.map(r => ({
    from: { layer: layerIdx.get(layerVal(r[fromLayer])), name: String(r[srcKey]) },
    to: { layer: layerIdx.get(layerVal(r[toLayer])), name: String(r[tgtKey]) },
    value: r[valKey],
    row: r,
  }));
  const lay = sankeyLayout(flows, {
    width: innerW, height: innerH,
    nodeWidth: spec.nodeWidth ?? 13, nodePad: spec.nodePad ?? 9,
    order: spec.nodeOrder ? { default: spec.nodeOrder } : {},
  });

  const SVG = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('width', opts.width);
  svg.setAttribute('height', opts.height);
  svg.setAttribute('viewBox', `0 0 ${opts.width} ${opts.height}`);
  svg.setAttribute('font-family', FONT_STACK);
  svg.setAttribute('font-size', '11');
  svg.style.maxWidth = '100%';
  svg.style.height = 'auto';

  const g = document.createElementNS(SVG, 'g');
  g.setAttribute('transform', `translate(${padL},${padT})`);
  svg.appendChild(g);

  const lastLayer = Math.max(...lay.nodes.map(n => n.layer));

  // Posledná záchrana proti odrezanému štítku: keď je plocha taká úzka, že sa
  // žľab zastropoval, názov sa skráti s výpustkou. Radšej „Predčasný + vdo…"
  // než polovica slova zmiznutá za okrajom karty — celý názov aj tak drží
  // aria-label a bublina. Kde sa vojde (a s `minWidth` sa vojde), nerobí nič.
  const shorten = (name, room) => {
    if (textWidth(name) <= room) return name;
    const n = Math.max(3, Math.floor((room - 10) / 6.6));
    return name.length > n ? name.slice(0, n).trimEnd() + '\u2026' : name;
  };

  // Stužky prvé, uzly nad nimi: uzol je pevný bod, o ktorý sa oko oprie.
  const hoverRows = [];
  // Prúd zo stavu do toho istého stavu („zostali") je pri dôchodkoch desaťkrát
  // širší než všetok pohyb spolu. Kreslí sa bledšie (`stayOpacity`), aby oko
  // ostalo na prechodoch a „zostali" boli pozadie, nie hlavná správa.
  const isStay = k => k.source.name === k.target.name;
  for (const k of lay.links) {
    const path = document.createElementNS(SVG, 'path');
    path.setAttribute('d', ribbonPath(k, spec.curvature));
    path.setAttribute('fill', colors.get(groupOf(k.source.name)) || t.other);
    path.setAttribute('fill-opacity', String(isStay(k)
      ? (spec.stayOpacity ?? spec.flowOpacity ?? 0.42) : (spec.flowOpacity ?? 0.42)));
    // Priehľadný obrys len zväčšuje cieľ pre kurzor: tenký prúd sa inak nedá
    // trafiť a hit target má mať okolo 24 px.
    path.setAttribute('stroke', 'transparent');
    path.setAttribute('stroke-width', '12');
    path.setAttribute('class', 'viz-flow');
    path.setAttribute('data-flow', String(hoverRows.length));
    path.setAttribute('tabindex', '0');
    path.setAttribute('role', 'img');
    const head = isStay(k) ? `${k.source.name}: ${tx('stayed')}` : `${k.source.name} → ${k.target.name}`;
    path.setAttribute('aria-label', `${head}: ${valueFmt(k.value)}`);
    hoverRows.push({ head,
                     rows: [[valueFmt(k.value), spec.unit || '', colors.get(groupOf(k.source.name))]] });
    g.appendChild(path);
  }

  for (const n of lay.nodes) {
    const rect = document.createElementNS(SVG, 'rect');
    rect.setAttribute('x', n.x);
    rect.setAttribute('y', n.y);
    rect.setAttribute('width', n.w);
    rect.setAttribute('height', n.h);
    rect.setAttribute('rx', '2');
    rect.setAttribute('fill', colors.get(groupOf(n.name)) || t.other);
    rect.setAttribute('class', 'viz-flow-node');
    rect.setAttribute('data-flow', String(hoverRows.length));
    rect.setAttribute('tabindex', '0');
    rect.setAttribute('role', 'img');
    // „Zostali" nie je ani príchod, ani odchod — v bubline má vlastný riadok.
    let stayed = 0;
    for (const k of n.links) if (isStay(k)) stayed += k.value;
    const cameIn = n.in - (n.layer > 0 ? stayed : 0);
    const wentOut = n.out - (n.layer > 0 ? 0 : stayed);
    const inOut = [];
    if (stayed > 0) inOut.push([valueFmt(stayed), tx('stayedNode'), t.inkSecondary]);
    if (cameIn > 0) inOut.push([valueFmt(cameIn), tx('cameIn'), t.inkSecondary]);
    if (wentOut > 0) inOut.push([valueFmt(wentOut), tx('wentOut'), t.inkSecondary]);
    rect.setAttribute('aria-label', `${n.name}: ${valueFmt(n.value)}`);
    hoverRows.push({ head: n.name, rows: [[valueFmt(n.value), spec.unit || '',
      colors.get(groupOf(n.name)) || t.other], ...inOut] });
    g.appendChild(rect);

    const label = document.createElementNS(SVG, 'text');
    const right = n.layer === lastLayer;
    label.setAttribute('x', right ? n.x + n.w + 6 : n.x - 6);
    label.setAttribute('y', n.y + n.h / 2);
    label.setAttribute('text-anchor', right ? 'start' : 'end');
    label.setAttribute('dominant-baseline', 'middle');
    label.setAttribute('fill', t.inkPrimary);
    label.setAttribute('font-weight', '600');
    // Vysoký uzol má hodnotu na druhom riadku, takže názov má celý žľab; nízky
    // ju nesie za sebou na tom istom riadku a musí sa o žľab podeliť.
    label.textContent = shorten(n.name, labelW - 14 - (n.h >= 26 ? 0 : widestValue));

    // Súčet uzla je v prúdovom diagrame hlavné číslo a z výšky obdĺžnika ho
    // nikto lúštiť nebude. Pri vyššom uzle ide na druhý riadok, pri nízkom sa
    // pripojí za názov — inak by tenké stavy zostali bez čísla.
    const valueText = valueFmt(n.value);
    if (n.h >= 26) {
      const val = document.createElementNS(SVG, 'text');
      val.setAttribute('x', right ? n.x + n.w + 6 : n.x - 6);
      val.setAttribute('y', n.y + n.h / 2 + 12);
      val.setAttribute('text-anchor', right ? 'start' : 'end');
      val.setAttribute('dominant-baseline', 'middle');
      val.setAttribute('fill', t.inkMuted);
      val.setAttribute('font-size', '10');
      val.textContent = valueText;
      g.appendChild(val);
    } else {
      const tail = document.createElementNS(SVG, 'tspan');
      tail.setAttribute('fill', t.inkMuted);
      tail.setAttribute('font-weight', '400');
      // Medzera cez dx, nie cez znak: v SVG texte sa opakované medzery zlievajú
      // a vyšlo „24 002PN (nemocenské)".
      tail.textContent = valueText;
      if (right) {
        tail.setAttribute('dx', '5');
        label.appendChild(tail);
      } else {
        // Vľavo ide hodnota pred názov; dx patrí názvu, inak sa posunie celý
        // riadok a medzi číslom a názvom medzera nevznikne („17 152Sirotský").
        const name = document.createElementNS(SVG, 'tspan');
        name.setAttribute('dx', '5');
        name.textContent = label.textContent;
        label.textContent = '';
        label.append(tail, name);
      }
    }
    g.appendChild(label);
  }

  // Nadpisy stĺpcov (roky) — bez nich nie je jasné, čo je vľavo a čo vpravo.
  if (spec.layerLabels) {
    for (const [i, text] of spec.layerLabels.entries()) {
      const col = lay.nodes.filter(n => n.layer === i);
      if (!col.length) continue;
      const x = col[0].x + col[0].w / 2;
      const head = document.createElementNS(SVG, 'text');
      head.setAttribute('x', x);
      head.setAttribute('y', -12);
      head.setAttribute('text-anchor', 'middle');
      head.setAttribute('fill', t.inkSecondary);
      head.setAttribute('font-weight', '700');
      head.textContent = text;
      g.appendChild(head);
    }
  }

  return {
    node: svg,
    legend: groupKeys.length > 1
      ? [...colors.keys()].filter(k => groupKeys.includes(k))
          .map(k => ({ label: k, color: colors.get(k), mark: 'rect' }))
      : [],
    hover: { kind: 'flow', flows: hoverRows },
  };
}

// ─── boxplot ─────────────────────────────────────────────────────────────────

/**
 * Krabicový graf z hotových percentilov: jeden riadok dát = jedna krabica.
 *
 * Surové dáta jednotlivcov na webe nie sú (a byť nemajú), takže Plot si krabicu
 * nepočíta sám — zdroj dodá percentily a graf ich len nakreslí. Fúzy preto nie sú
 * Tukeyho 1,5 × IQR s odľahlými bodmi, ale percentily, ktoré view pomenuje
 * (`low`/`high`, typicky 5. a 95.). Popis pod grafom to musí povedať.
 *
 * Vstup:  spec — x (kategória), low, q1, median, q3, high (stĺpce s percentilmi),
 *         series (voliteľne: farba podľa entity, inak jedna farba), unit, decimals,
 *         labels (názvy stĺpcov do bubliny), barMax (šírka krabice, predvolene 56 px);
 *         rows (object[n]) — jeden riadok na krabicu; opts.allRows pri posuvníku
 * Výstup: { node, legend, hover } ako ostatné 2D grafy
 * Príklad: x = "miera", low/q1/median/q3/high = p05/p25/p50/p75/p95 → tri krabice
 */
function boxplot(container, spec, rows, opts) {
  const t = tokens();
  const K = { lo: spec.low, q1: spec.q1, md: spec.median, q3: spec.q3, hi: spec.high };
  const ok = r => [K.lo, K.q1, K.md, K.q3, K.hi].every(c => r[c] != null);
  const clean = rows.filter(ok);
  // Kategórie aj os zo všetkých snímok — krabica sa pri posúvaní hýbe, os nie.
  const domainRows = (opts.allRows || rows).filter(ok);
  const cats = distinct(domainRows, spec.x);
  const { keys, colors } = seriesOf(opts.allRows || rows, spec);
  const colorOf = r => colors.get(spec.series ? r[spec.series] : keys[0]);
  // Zoskupené krabice: séria iná než kategória (POMB pred a po solidarizácii pri
  // každom roku priznania) — krabice sérií stoja vedľa seba v pásme kategórie.
  const grouped = !!spec.series && spec.series !== spec.x && keys.length > 1;
  const valueFmt = formatterFor(spec.unit, spec.decimals);
  const lo = Math.min(...domainRows.map(r => r[K.lo]));
  const hi = Math.max(...domainRows.map(r => r[K.hi]));
  const vFmt = tickFormatter(spec.unit, [lo, hi]);
  let catFmt = xTicks(spec, clean) ?? (typeof cats[0] === 'number' ? (d => String(d)) : undefined);

  const marginLeft = Math.max(44, textWidth(vFmt(hi)) + 18);
  const marginRight = 20;
  const PAD = grouped ? 0.18 : 0.3;
  const boxMax = spec.barMax ?? (grouped ? 28 : 56);
  const nBox = cats.length * (grouped ? keys.length : 1);
  const inset = bandInset(opts.width, nBox, marginLeft + marginRight, PAD, boxMax);
  // Šírka pásma — rovnaký vzorec ako bandInset; podľa nej sa odsadí štítok mediánu.
  const step = Math.max(1, opts.width - marginLeft - marginRight) / (nBox - PAD + 2 * PAD);
  const half = (step * (1 - PAD)) / 2 - inset;
  const capInset = inset + half * 0.45;

  // Pri mnohých kategóriách (23 rokov priznania) by sa popisy osi zliali — ukáže sa
  // každý n-tý.
  const catStep = Math.max(1, opts.width - marginLeft - marginRight) / Math.max(1, cats.length);
  const widest = Math.max(...cats.map(c => popisW(catFmt ? catFmt(c) : c)));
  const every = Math.ceil((widest + 8) / catStep);
  if (every > 1) {
    const base = catFmt || (d => String(d));
    catFmt = d => (cats.indexOf(d) % every === 0 ? base(d) : '');
  }

  const label = col => spec.labels?.[col] || col;
  const span = hi - lo;
  const pos = grouped ? { fx: spec.x, x: spec.series } : { x: spec.x };

  const marks = [
    ...chrome(t),
    // fúz: zvislá čiara od dolného po horný percentil, s krátkymi zarážkami
    P().ruleX(clean, { ...pos, y1: K.lo, y2: K.hi, stroke: t.axis, strokeWidth: 1.5 }),
    P().tickY(clean, { ...pos, y: K.lo, stroke: t.axis, strokeWidth: 1.5,
                       insetLeft: capInset, insetRight: capInset }),
    P().tickY(clean, { ...pos, y: K.hi, stroke: t.axis, strokeWidth: 1.5,
                       insetLeft: capInset, insetRight: capInset }),
    // krabica: medzikvartilové rozpätie
    P().barY(clean, { ...pos, y1: K.q1, y2: K.q3, fill: colorOf,
                      insetLeft: inset, insetRight: inset, rx: grouped ? 2 : 3 }),
    // medián: čiara cez celú krabicu vo farbe plochy karty, aby ju bolo vidieť na každej výplni
    P().tickY(clean, { ...pos, y: K.md, stroke: t.surface, strokeWidth: 2.5,
                       insetLeft: inset, insetRight: inset }),
  ];
  // Štítok mediánu len pri pár krabiciach — pri desiatkach by bol šum; čísla nesie
  // bublina a tabuľka.
  if (!grouped && cats.length <= 12) {
    marks.push(P().text(clean, { x: spec.x, y: K.md, text: d => valueFmt(d[K.md]),
                                 dx: half + 6, textAnchor: 'start', fill: t.inkPrimary,
                                 fontWeight: 600, fontSize: 11 }));
  }

  const base = frame({ width: opts.width, height: opts.height, t,
    xLabel: spec.xLabel, yLabel: spec.yLabel ?? spec.unit,
    yTickFormat: vFmt, marginLeft, marginRight, marginTop: 24,
    xType: 'band', yDomain: [Math.max(0, lo - span * 0.06), hi + span * 0.06] });
  const plotOpts = grouped
    ? { ...base,
        x: { ...base.x, domain: keys, axis: null, padding: 0.12 },
        fx: { domain: cats, label: spec.xLabel ?? null, padding: PAD, tickSize: 0,
              tickFormat: catFmt } }
    : { ...base,
        x: { ...base.x, label: spec.xLabel ?? null, domain: cats, padding: PAD, tickFormat: catFmt } };

  const plot = P().plot({
    ...plotOpts,
    color: { domain: keys, range: keys.map(k => colors.get(k)), legend: false },
    marks,
  });

  const rowsOf = cat => clean.filter(r => r[spec.x] === cat);
  return {
    node: plot,
    legend: spec.series && keys.length > 1 && spec.legend !== false ? legendFor(keys, colors, 'rect') : [],
    hover: {
      kind: 'band', rows: clean, spec, keys, colors, cats, horizontal: false, stacked: false,
      describe: cat => {
        const rs = rowsOf(cat);
        if (!rs.length) return [];
        if (!grouped) {
          const r = rs[0];
          return [K.hi, K.q3, K.md, K.q1, K.lo].map(c => ({
            label: label(c), value: valueFmt(r[c]), color: c === K.md ? colorOf(r) : null }));
        }
        // Pri dvoch sériách po troch riadkoch: medián, krabica, fúzy.
        return rs.flatMap(r => [
          { label: `${r[spec.series]} — ${label(K.md).toLowerCase()}`, value: valueFmt(r[K.md]), color: colorOf(r) },
          { label: `${label(K.q1)} – ${label(K.q3)}`, value: `${valueFmt(r[K.q1])} – ${valueFmt(r[K.q3])}` },
          { label: `${label(K.lo)} – ${label(K.hi)}`, value: `${valueFmt(r[K.lo])} – ${valueFmt(r[K.hi])}` },
        ]);
      },
    },
  };
}

export const CHART_TYPES = {
  line, area, 'area-stacked': area,
  column: bars, bar: bars, 'bar-stacked': bars, 'bar-stacked-h': bars, 'bar-grouped': bars,
  scatter, heatmap, pyramid, waterfall, boxplot,
  bubbles, barrank, mountain, sankey,
};

export function is2D(type) { return Object.hasOwn(CHART_TYPES, type); }

/** Render a 2D chart into `container`. */
export function render2D(container, spec, rows, opts) {
  const factory = CHART_TYPES[spec.type];
  if (!factory) throw new Error(`unknown 2D chart type "${spec.type}"`);
  return factory(container, spec, rows, opts);
}

// variant.js — jedna karta, viac pohľadov na tie isté dáta.
//
// View môže mať `variants`: zoznam [{ id, label, pre?, notePlus?, ...prepisy }]. Prvý
// variant je východzí a zvyčajne nič neprepisuje (eurá). Ďalší prepíše kľúče
// view (y, unit, yLabel, subtitle, values, tableColumns, labels, note …) a `pre`
// predradí kroky pred transformáciu view — napr. prepočet na % priemernej mzdy
// cez `derive`, ktorý musí bežať skôr, než agregácia zahodí stĺpec mzdy.
// `labels`, `columnFormats` a `values` sa zlúčia s tými pri view; `notePlus`
// pridá vety za poznámku view. Ostatné kľúče variant prepíše celé.
//
// Funkcia je čistá (bez DOM): volá ju prehliadač (lib/view.js) aj validácia
// (tools/validate-manifest.mjs), takže čo validácia skontroluje, to sa vykreslí.

/**
 * Spec karty vo zvolenom variante.
 *
 * Vstup:  spec (object) — view z manifestu, prípadne s `variants` (object[k])
 *         id (string|null) — zvolený variant; neznámy alebo prázdny = prvý
 * Výstup: object — spec s prepísanými kľúčmi a `pre` pred `transform`;
 *         `variant` nesie id použitého variantu, `variants` ostávajú pre ovládanie.
 *         View bez variantov vráti nezmenené.
 * Príklad: applyVariant({ y: 'priemer_eur', variants: [{ id: 'eur', label: '€' },
 *            { id: 'mzda', label: '% mzdy', y: 'priemer_mzda_pct' }] }, 'mzda').y
 *          -> 'priemer_mzda_pct'
 */
export function applyVariant(spec, id) {
  const vs = spec?.variants;
  if (!Array.isArray(vs) || !vs.length) return spec;
  const v = vs.find(x => x && x.id === id) || vs[0];
  const { id: vid, label: _label, pre, notePlus, ...over } = v;
  const out = { ...spec, ...over, variant: vid };
  if (Array.isArray(pre) && pre.length) out.transform = [...pre, ...(spec.transform || [])];
  // Popisy stĺpcov, formáty a šablóny sa dopĺňajú, nie nahrádzajú: variant
  // nesie len to, čo pridáva (a preklad ich tak nemusí opakovať).
  for (const k of ['labels', 'columnFormats', 'values']) {
    if (over[k] && spec[k]) out[k] = { ...spec[k], ...over[k] };
  }
  // `notePlus`: vety pridané k poznámke view (napr. odkiaľ je priemerná mzda).
  if (notePlus != null) {
    const base = over.note ?? spec.note;
    out.note = [...(base == null ? [] : [].concat(base)), ...[].concat(notePlus)];
  }
  return out;
}

/**
 * Všetky podoby view, ktoré sa dajú vykresliť — pre validáciu.
 *
 * Vstup:  views (object) — { id: view }
 * Výstup: object — { id: view, 'id · variant': view vo variante, … }; view bez
 *         variantov ostane jediný, prvý variant je pod pôvodným id
 * Príklad: expandVariants({ a: { variants: [{ id: 'eur' }, { id: 'mzda' }] } })
 *          -> { a: {…}, 'a · mzda': {…} }
 */
export function expandVariants(views) {
  const out = {};
  for (const [id, v] of Object.entries(views || {})) {
    const vs = Array.isArray(v?.variants) ? v.variants : [];
    out[id] = applyVariant(v, vs[0]?.id);
    for (const x of vs.slice(1)) out[`${id} · ${x.id}`] = applyVariant(v, x.id);
  }
  return out;
}

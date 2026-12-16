import { SOURCES } from '../meta.mjs';
import { ParseError, money, row, tables } from './common.mjs';

// Each tier's table heading. The page has used both "#### Batch" / "#### Flex" and
// "### Batch pricing data" / "### Flex pricing data" (2026-11-17); both spellings are read.
// "Ultrafast promotion" is the rate in force now for the models it lists, and "Ultrafast list"
// the rate the page announces for later (see ULTRAFAST_LIST_FROM below).
const TIER_HEADINGS = [
  ['### Standard pricing data', 'standard'],
  ['#### Batch', 'batch'],
  ['### Batch pricing data', 'batch'],
  ['#### Flex', 'flex'],
  ['### Flex pricing data', 'flex'],
  ['### Fast pricing data', 'fast'],
  ['### Ultrafast pricing data', 'ultrafast'],
  ['### Ultrafast promotion pricing data', 'ultrafast'],
  ['### Ultrafast list pricing data', 'ultrafast_list'],
];

function cleanId(cell) {
  return cell.replace(/\(.*?\)/g, '').replace(/`/g, '').trim();
}

// Reads one table into { id: prices } for a tier. Handles the 10-column short/long table,
// the 4-column Input/Output/Cached table and the Category table (with or without the 30m and
// 12h cache write columns, and with "(short context)" / "(long context)" rows).
function readTable(t, tier, out) {
  const h = t.header.map((x) => x.toLowerCase());
  const mi = h.indexOf('model');
  if (mi < 0) return;
  for (const r of t.rows) {
    const id = cleanId(r[mi]);
    const where = `openai ${tier} ${id}`;
    let p;
    if (h[mi + 1] === 'short context input') {
      p = {
        input: money(r[mi + 1], where),
        output: money(r[mi + 2], where),
        cache_read: money(r[mi + 3], where),
        cache_write_30m: money(r[mi + 4], where),
        cache_write_12h: money(r[mi + 5], where),
        long: {
          input: money(r[mi + 6], where),
          output: money(r[mi + 7], where),
          cache_read: money(r[mi + 8], where),
          cache_write_30m: money(r[mi + 9], where),
          cache_write_12h: money(r[mi + 10], where),
        },
      };
    } else if (h[mi + 1] === 'input' && h[mi + 2] === 'output' && h[mi + 3] === 'cached input') {
      if (/free/i.test(r[mi + 1])) continue;
      p = { input: money(r[mi + 1], where), output: money(r[mi + 2], where), cache_read: money(r[mi + 3], where) };
      const w30 = h.indexOf('30m write');
      const w12 = h.indexOf('12h write');
      if (w30 > mi) p.cache_write_30m = money(r[w30], where);
      if (w12 > mi) p.cache_write_12h = money(r[w12], where);
    } else {
      continue;
    }
    const bucket = (out[id] ??= {});
    if (/\(long context\)/i.test(r[mi])) {
      // The long-context row of a Category table: the long tier of the row above it.
      if (bucket[tier] && !bucket[tier].long) bucket[tier].long = p;
      continue;
    }
    if (!bucket[tier]) bucket[tier] = p;
  }
}

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'];

function isoDate(text) {
  const m = text.match(/^([A-Za-z]+) ([0-9]{1,2}), ([0-9]{4})$/);
  const mi = m ? MONTHS.indexOf(m[1].toLowerCase()) : -1;
  if (mi < 0) throw new ParseError(`openai: unreadable date "${text}"`);
  return `${m[3]}-${String(mi + 1).padStart(2, '0')}-${m[2].padStart(2, '0')}`;
}

function cw(p) {
  if (!p || (p.cache_write_30m == null && p.cache_write_12h == null)) return null;
  return { '30m': p.cache_write_30m, '12h': p.cache_write_12h };
}

function hasAny(o) {
  return o && Object.values(o).some((v) => v !== null && v !== undefined);
}

export function parseOpenAI(md, checked) {
  const src = SOURCES.openai.page;
  const cut = (label) => {
    const i = md.search(new RegExp(`^\\s*${label}\\s*$`, 'm'));
    return i;
  };
  // Sections that hold per-token text model prices. The page has had "Flagship models",
  // "Cyber models", "Life sciences models" and "Specialized models"; Cyber and Life sciences
  // are now rows of the Specialized table, so only Flagship and Specialized are required.
  const regions = [
    ['Flagship models', true],
    ['Cyber models', false],
    ['Life sciences models', false],
    ['Specialized models', true],
  ];
  // Every top-level section label seen on the page; a region ends at the next one.
  const LABELS = [
    'Flagship models',
    'Multimodal models',
    'Cyber models',
    'Life sciences models',
    'Specialized models',
    'Images',
    'Audio',
    'GPT-Live',
    'Transcription',
    'Tools',
    'Cloud platforms',
    'Finetuning',
    'Fine-tuning',
  ];
  // Up to 2026-12-15: "Short context: ≤272K input tokens. Long context: >272K input tokens."
  // From 2026-12-16: "Use **Short** for up to 272,000 input tokens. Above that, use **Long** ..."
  let thr = md.match(/Short context:\s*≤\s*([0-9]+)K input tokens/);
  if (!thr) {
    const t = md.match(/Use \**Short\** for up to ([0-9][0-9,]*) input tokens/);
    if (t) {
      const n = Number(t[1].replace(/,/g, ''));
      if (n % 1000 === 0) thr = [t[0], String(n / 1000)];
    }
  }
  if (!thr) throw new ParseError('openai: short/long context threshold sentence not found');
  const threshold = Number(thr[1]) * 1000;
  // "... Ultrafast costs 3 times the Standard rate through February 28, 2027, and 6 times the
  // Standard rate starting March 1, 2027": the date the Ultrafast list table takes over.
  const ulFrom = md.match(/Ultrafast costs[^.]*?starting ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})/);
  let ultrafastListFrom = ulFrom ? isoDate(ulFrom[1]) : null;
  // 2026-12-14 wording, with no list table: "Promotional Ultrafast pricing for GPT-6.2 Astra and Sol
  // ends February 28, 2027 (Pacific time). Starting March 1, Ultrafast costs 6× the Standard rate
  // for these models." The list price is then N times the model's Standard price.
  let ultrafastMultiple = null;
  const ultrafastPromoModels = new Set();
  const promo = md.match(
    /Promotional Ultrafast pricing for ([^\n]+?) ends ([A-Z][a-z]+ [0-9]{1,2}, ([0-9]{4}))[^.]*\.\s*Starting ([A-Z][a-z]+ [0-9]{1,2})(?:, ([0-9]{4}))?, Ultrafast costs ([0-9.]+)\s*(?:×|x|times) the Standard rate/,
  );
  if (promo) {
    const end = isoDate(promo[2]);
    let start = isoDate(`${promo[4]}, ${promo[5] || promo[3]}`);
    if (start && end && start <= end) start = isoDate(`${promo[4]}, ${Number(promo[3]) + 1}`);
    if (!start) throw new ParseError('openai: Ultrafast promotion sentence names no start date');
    ultrafastListFrom ??= start;
    ultrafastMultiple = Number(promo[6]);
    // "GPT-6.2 Astra and Sol" -> gpt-6.2-astra, gpt-6.2-sol (a bare name keeps the version before it).
    let prefix = null;
    for (const part of promo[1].split(/,\s*|\s+and\s+/)) {
      const full = part.trim().match(/^GPT-([0-9.]+)\s+(.+)$/i);
      if (full) prefix = `gpt-${full[1]}`;
      const name = (full ? full[2] : part).trim().toLowerCase().replace(/\s+/g, '-');
      if (prefix && name) ultrafastPromoModels.add(`${prefix}-${name}`);
    }
  }

  const models = {};
  let order = [];
  for (const [from, required] of regions) {
    const a = cut(from);
    if (a < 0) {
      if (required) throw new ParseError(`openai: section "${from}" not found`);
      continue;
    }
    const ends = LABELS.filter((l) => l !== from)
      .map((l) => {
        const re = new RegExp(`^\\s*${l}\\s*$`, 'gm');
        re.lastIndex = a + from.length;
        const m = re.exec(md);
        return m ? m.index : -1;
      })
      .filter((i) => i > a);
    const b = ends.length ? Math.min(...ends) : md.length;
    const region = md.slice(a, b);
    // Split region by tier headings; "Grouped Pricing Table data" sections in Specialized
    // are Standard first, then Fast.
    const marks = [];
    for (const [hd, tier] of TIER_HEADINGS) {
      let i = region.indexOf(hd);
      while (i >= 0) {
        marks.push([i, tier]);
        i = region.indexOf(hd, i + 1);
      }
    }
    if (from === 'Specialized models') {
      const std = region.search(/^\s*Standard\s*$/m);
      const fast = region.search(/^\s*Fast\s*$/m);
      if (std >= 0) marks.push([std, 'standard']);
      if (fast >= 0) marks.push([fast, 'fast']);
    }
    marks.sort((x, y) => x[0] - y[0]);
    for (let k = 0; k < marks.length; k++) {
      const [start, tier] = marks[k];
      const end = k + 1 < marks.length ? marks[k + 1][0] : region.length;
      const before = Object.keys(models).length;
      for (const t of tables(region.slice(start, end))) readTable(t, tier, models);
      if (Object.keys(models).length > before) order = Object.keys(models);
    }
  }
  if (!models['gpt-4o'] || !models['gpt-4o'].standard) throw new ParseError('openai: gpt-4o standard row missing, page shape changed');

  const rows = [];
  for (const id of order) {
    const m = models[id];
    const s = m.standard;
    if (!s) continue;
    const b = m.batch;
    const notes = [];
    let long_context = null;
    if (s.long && hasAny(s.long)) {
      long_context = {
        threshold_tokens: threshold,
        applies_when: `input tokens over ${thr[1]}K (page: short context is up to ${thr[1]}K input tokens)`,
        input: s.long.input,
        output: s.long.output,
        cache_write: cw(s.long),
        cache_read: s.long.cache_read,
        batch_input: b?.long?.input ?? null,
        batch_output: b?.long?.output ?? null,
      };
    }
    const other = {};
    for (const tier of ['flex', 'fast', 'ultrafast']) {
      if (m[tier]) other[tier] = { input: m[tier].input, output: m[tier].output, cache_read: m[tier].cache_read };
    }
    if (b && b.cache_read != null) notes.push(`batch cached input ${b.cache_read}`);
    const ul =
      m.ultrafast_list ??
      (ultrafastMultiple && ultrafastPromoModels.has(id) && m.ultrafast && s.input != null
        ? { input: s.input * ultrafastMultiple, output: s.output * ultrafastMultiple, cache_read: s.cache_read == null ? null : +(s.cache_read * ultrafastMultiple).toFixed(6) }
        : null);
    if (ul) {
      if (!ultrafastListFrom) throw new ParseError(`openai: ${id} has an Ultrafast list price but the page names no start date`);
      notes.push(
        `ultrafast is the promotional rate; from ${ultrafastListFrom} the page lists ultrafast at input ${ul.input}, output ${ul.output}, cached input ${ul.cache_read}`,
      );
    }
    notes.push('regional processing (data residency) adds 10% for models released on or after 2026-03-05');
    rows.push(
      row({
        provider: 'openai',
        model: id,
        input: s.input,
        output: s.output,
        cache_write: cw(s),
        cache_read: s.cache_read,
        batch_input: b?.input ?? null,
        batch_output: b?.output ?? null,
        long_context,
        other_tiers: other,
        source_url: src,
        checked,
        note: notes.join('; '),
      }),
    );
  }
  return { rows, unknown: [] };
}

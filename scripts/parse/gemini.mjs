import { GEMINI_TEXT_MODELS, SOURCES } from '../meta.mjs';
import { ParseError, cells, row } from './common.mjs';

const MONTHS = { january: 1, february: 2, march: 3, april: 4, may: 5, june: 6, july: 7, august: 8, september: 9, october: 10, november: 11, december: 12 };

function isoDate(text) {
  const m = text.match(/([A-Z][a-z]+) ([0-9]{1,2}), ([0-9]{4})/);
  if (!m) return null;
  const mo = MONTHS[m[1].toLowerCase()];
  return `${m[3]}-${String(mo).padStart(2, '0')}-${m[2].padStart(2, '0')}`;
}

// Parses a "Paid Tier" cell. Returns { now, long, threshold, later, effective }.
// Shapes seen on the page:
//   "$2.00 through November 30, 2026. $4.00 starting December 1, 2026."
//   "$1.25, prompts \<= 200k tokens $2.50, prompts \> 200k tokens"
//   "$0.30 (text / image / video) $1.00 (audio)"   (text price is the first)
//   "$0.03 $1.00 / 1,000,000 tokens per hour (storage price)"
function paid(cell) {
  const c = cell.replace(/\\/g, '');
  const firstPart = c.split(/\$[0-9.]+ \/ 1,000,000 tokens per hour/)[0];
  const prices = [...firstPart.matchAll(/\$([0-9]+(?:\.[0-9]+)?)/g)].map((m) => Number(m[1]));
  if (!prices.length) return null;
  const out = { now: prices[0], long: null, threshold: null, later: null, effective: null };
  const tier = c.match(/prompts\s*<=\s*([0-9]+)k tokens/);
  if (tier) {
    out.threshold = Number(tier[1]) * 1000;
    out.long = prices[1] ?? null;
  }
  const sched = firstPart.match(/through ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})\.\s*\$([0-9]+(?:\.[0-9]+)?)[^$]*?starting ([A-Z][a-z]+ [0-9]{1,2}, [0-9]{4})/);
  if (sched) {
    out.later = Number(sched[2]);
    out.effective = isoDate(sched[3]);
  }
  const storage = c.match(/\$([0-9.]+) \/ 1,000,000 tokens per hour/);
  out.storage = storage ? Number(storage[1]) : null;
  return out;
}

function tierTable(section, tierName) {
  const parts = section.split(/\n### /);
  const sub = parts.find((p) => p.split('\n')[0].trim() === tierName);
  if (!sub) return null;
  const res = {};
  for (const line of sub.split('\n')) {
    if (!line.startsWith('|')) continue;
    const c = cells(line);
    const label = c[0].toLowerCase();
    const val = c[c.length - 1];
    if (label.startsWith('input price')) res.input = paid(val);
    else if (label.startsWith('output price')) res.output = paid(val);
    else if (label.startsWith('context caching price')) res.cache = paid(val);
  }
  return res;
}

// The page source moved to Markdoc ({% tabs %}, {% tab title="Standard" %}, {% table %} with
// "* cell" lines and "---" row separators). This turns that into the markdown shape the parser
// reads: "### <tab title>" headings and "| a | b | c |" rows. Markdown input passes through.
export function fromMarkdoc(md) {
  if (!/\{%\s*tab\s+title=/.test(md)) return md;
  const out = [];
  let table = null;
  let rowCells = null;
  const flushRow = () => {
    if (rowCells && rowCells.length) table.push(`| ${rowCells.map((c) => c.replace(/\|/g, '/').trim()).join(' | ')} |`);
    rowCells = null;
  };
  for (const raw of md.split(/\r?\n/)) {
    const line = raw.trim();
    if (table) {
      if (/^\{%\s*\/table\s*%\}$/.test(line)) {
        flushRow();
        const [header, ...rows] = table;
        if (header) out.push(header, `|${' --- |'.repeat(header.split(' | ').length)}`, ...rows);
        out.push('');
        table = null;
      } else if (line === '---') {
        flushRow();
      } else if (line.startsWith('* ')) {
        (rowCells ??= []).push(line.slice(2));
      } else if (line && rowCells && rowCells.length) {
        rowCells[rowCells.length - 1] += ` ${line}`;
      }
      continue;
    }
    const tab = line.match(/^\{%\s*tab\s+title="([^"]+)"/);
    if (tab) {
      out.push('', `### ${tab[1]}`, '');
      continue;
    }
    if (/^\{%\s*table\s*%\}$/.test(line)) {
      table = [];
      continue;
    }
    // "## Gemini 4 Argon  {% id="gemini-4-argon" %}" -> "## Gemini 4 Argon"
    out.push(raw.replace(/\s*\{%[^%]*%\}\s*$/, ''));
  }
  return out.join('\n');
}

// From 2026-12-16 the page source has HTML tables (<table><tr><th>/<td> cells, blank lines
// inside cells) under a bare tier line ("Standard", "Batch", "Flex", "Priority"). This turns
// that into the same "### <tier>" headings and "| a | b | c |" rows. Other input passes through.
// "Contributor" (from 2026-12-16): invite-only, 50% off Standard for training on your data; given its
// own heading so its table is not read as part of Priority, and not priced.
const TIER_LINES = new Set(['Standard', 'Batch', 'Flex', 'Priority', 'Contributor']);
export function fromHtmlTables(md) {
  if (!/<table>/i.test(md)) return md;
  const text = (h) =>
    h
      .replace(/<br\s*\/?>/gi, ' ')
      // only real tags: cell text has "prompts <= 200k tokens ... prompts > 200k", which a
      // generic /<[^>]+>/ would eat
      .replace(/<\/?(?:a|b|i|p|em|strong|code|span|sup|sub|ul|ol|li|div)(?:\s[^>]*)?>/gi, ' ')
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&amp;/g, '&')
      .replace(/\s+/g, ' ')
      .replace(/\|/g, '/')
      .trim();
  let out = md.replace(/<table>([\s\S]*?)<\/table>/gi, (_, body) => {
    const rows = [...body.matchAll(/<tr>([\s\S]*?)<\/tr>/gi)].map((r) =>
      [...r[1].matchAll(/<t[hd][^>]*>([\s\S]*?)<\/t[hd]>/gi)].map((c) => text(c[1])),
    );
    if (!rows.length) return '';
    const [header, ...rest] = rows;
    return ['', `| ${header.join(' | ')} |`, `|${' --- |'.repeat(header.length)}`, ...rest.map((r) => `| ${r.join(' | ')} |`), ''].join('\n');
  });
  out = out
    .split('\n')
    .map((line) => (TIER_LINES.has(line.trim()) ? `### ${line.trim()}` : line))
    .join('\n')
    // "## Gemini 4 Carbon {#gemini-4-carbon}" -> "## Gemini 4 Carbon"
    .replace(/^(## .*?)\s*\{#[^}]*\}\s*$/gm, '$1');
  return out;
}

export function parseGemini(md, checked) {
  md = fromHtmlTables(fromMarkdoc(md));
  const src = SOURCES.google.page;
  const sections = md.split(/\n## /).slice(1);
  const found = new Map();
  const names = new Map();
  for (const s of sections) {
    const head = s.split('###')[0];
    names.set(s, head.split(/\r?\n/)[0].trim());
    const ids = [...head.matchAll(/\[`([^`]+)`\]/g)].map((m) => m[1]);
    for (const id of ids) if (GEMINI_TEXT_MODELS.includes(id)) found.set(id, s);
  }
  const rows = [];
  // A model that left the page keeps its last row (scripts/update.mjs marks it retired), but
  // most of the list missing means the page shape changed, not the models.
  const gone = GEMINI_TEXT_MODELS.filter((id) => !found.has(id));
  if (gone.length * 2 > GEMINI_TEXT_MODELS.length) throw new ParseError(`google: ${gone.join(', ')} not found on the pricing page`);
  for (const id of GEMINI_TEXT_MODELS) {
    const s = found.get(id);
    if (!s) continue;
    const std = tierTable(s, 'Standard');
    if (!std || !std.input || !std.output) throw new ParseError(`google: ${id} standard table unreadable`);
    const bat = tierTable(s, 'Batch');
    const notes = ['prices are the Paid Tier text-token prices'];
    const scheduled = [];
    const later = {};
    let eff = null;
    for (const [k, v] of [['input', std.input], ['output', std.output], ['cache_read', std.cache], ['batch_input', bat?.input], ['batch_output', bat?.output]]) {
      if (v && v.later != null) {
        later[k] = v.later;
        eff = v.effective;
      }
    }
    if (eff) {
      scheduled.push({ effective: eff, ...later });
      notes.push(`current prices are promotional until the day before ${eff}; scheduled holds the published later prices`);
    }
    if (std.cache?.storage != null) notes.push(`explicit cache storage ${std.cache.storage} USD per 1M tokens per hour`);
    if (/Implicit caching only/.test(s)) notes.push('implicit caching only');
    if (/\(audio\)/.test(s)) notes.push('audio input is priced higher; see page');
    let long_context = null;
    const thr = std.input.threshold;
    if (thr) {
      long_context = {
        threshold_tokens: thr,
        applies_when: `prompt over ${thr / 1000}k tokens`,
        input: std.input.long,
        output: std.output.long,
        cache_write: null,
        cache_read: std.cache?.long ?? null,
        batch_input: bat?.input?.long ?? null,
        batch_output: bat?.output?.long ?? null,
      };
    }
    const other = {};
    for (const t of ['Flex', 'Priority']) {
      const x = tierTable(s, t);
      if (!x || !x.input || !x.output) continue;
      const tier = { input: x.input.now, output: x.output.now, cache_read: x.cache?.now ?? null };
      // The Flex and Priority tabs have their own prices for prompts over the threshold.
      if (x.input.threshold && x.input.long != null) {
        tier.long_context = {
          threshold_tokens: x.input.threshold,
          applies_when: `prompt over ${x.input.threshold / 1000}k tokens`,
          input: x.input.long,
          output: x.output.long,
          cache_read: x.cache?.long ?? null,
        };
      }
      other[t.toLowerCase()] = tier;
    }
    rows.push(
      row({
        provider: 'google',
        model: id,
        name: names.get(s),
        input: std.input.now,
        output: std.output.now,
        cache_write: null,
        cache_read: std.cache?.now ?? null,
        batch_input: bat?.input?.now ?? null,
        batch_output: bat?.output?.now ?? null,
        long_context,
        other_tiers: other,
        scheduled,
        source_url: src,
        checked,
        note: notes.join('; '),
      }),
    );
  }
  // A new id on the page that looks like a text model (not image, audio, speech, live, video,
  // embedding or robotics) and is not in GEMINI_TEXT_MODELS is reported in the refresh summary
  // instead of being skipped silently (gemini-4-neon was, on 2026-12-16).
  const NOT_TEXT = /(image|banana|tts|audio|live|transcribe|embedding|robotics|omni|decision|customtools|veo|imagen|lyria)/;
  const unknown = [...new Set([...md.matchAll(/\[`(gemini-[^`]+)`\]/g)].map((m) => m[1]))].filter(
    (id) => !GEMINI_TEXT_MODELS.includes(id) && !NOT_TEXT.test(id),
  );
  return { rows, unknown };
}

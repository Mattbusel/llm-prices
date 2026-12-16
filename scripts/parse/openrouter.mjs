// OpenRouter prices from OpenRouter's own model list API (https://openrouter.ai/api/v1/models),
// the data https://openrouter.ai/models shows and bills by. Node standard library only.
//
// Prices there are USD per token as decimal strings ("0.0000025"). Each model becomes one row
// keyed by OpenRouter's id ("deepseek/deepseek-r1-0528"), so `openrouter/<id>` and
// lookup_provider("openrouter", "<id>") find OpenRouter's own price. A `:batch` variant becomes
// the batch price of its base model; `:free` variants, zero-priced and negative-priced (router)
// entries and models that do not output text are left out.
//
// Cache writes: `input_cache_write` is the upstream's default cache write. Its lifetime is only
// known where the upstream documents it: anthropic/* (5 minutes; `input_cache_write_1h` is the
// 1-hour write) and openai/* (30 minutes). Other vendors' cache-write prices are named in the
// row note and not priced.
//
// Time-of-day prices (`overrides` with `utc_days`, DeepSeek's peak and off-peak hours): the row's
// prices are the peak-hour prices and `other_tiers.offpeak` the off-peak ones, as on the
// deepseek rows, and the note lists the peak windows.

import { SOURCES } from '../meta.mjs';
import { ParseError, row } from './common.mjs';

/** "0.0000025" USD per token -> 2.5 USD per 1M tokens, on the decimal text (no float error). */
export function perTokenToPer1m(s) {
  const t = String(s).trim();
  if (!/^\d+(\.\d+)?$/.test(t)) return null;
  let [int, frac = ''] = t.split('.');
  frac = frac.padEnd(6, '0');
  const whole = (int + frac.slice(0, 6)).replace(/^0+(?=\d)/, '');
  const rest = frac.slice(6).replace(/0+$/, '');
  const v = Number(rest ? `${whole}.${rest}` : whole);
  return v > 0 ? v : null;
}

function prices(p) {
  return {
    input: perTokenToPer1m(p.prompt),
    output: perTokenToPer1m(p.completion),
    cache_read: p.input_cache_read === undefined ? null : perTokenToPer1m(p.input_cache_read),
  };
}

/** Cache-write prices keyed by lifetime, for vendors whose default lifetime is documented. */
function cacheWrites(id, p) {
  const vendor = id.replace(/^~/, '').split('/')[0];
  const w = p.input_cache_write === undefined ? null : perTokenToPer1m(p.input_cache_write);
  const w1h = p.input_cache_write_1h === undefined ? null : perTokenToPer1m(p.input_cache_write_1h);
  const out = {};
  if (vendor === 'anthropic') {
    if (w !== null) out['5m'] = w;
    if (w1h !== null) out['1h'] = w1h;
  } else if (vendor === 'openai') {
    if (w !== null) out['30m'] = w;
  }
  return Object.keys(out).length ? out : null;
}

const DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'];
const hhmm = (v) => `${String(Math.floor(v / 100)).padStart(2, '0')}:${String(v % 100).padStart(2, '0')}`;

/** Peak and off-peak price sets from `utc_days` overrides, or null when there are not exactly two. */
function timeOfDay(p) {
  const timed = (p.overrides || []).filter((o) => Array.isArray(o.utc_days));
  if (!timed.length) return null;
  const sets = new Map();
  for (const o of timed) {
    const pr = prices({
      prompt: o.prompt ?? p.prompt,
      completion: o.completion ?? p.completion,
      input_cache_read: o.input_cache_read ?? p.input_cache_read,
    });
    const key = JSON.stringify(pr);
    if (!sets.has(key)) sets.set(key, { pr, windows: [] });
    const days = o.utc_days.map((d) => String(d).toLowerCase());
    const dayText = DAYS.slice(0, 5).every((d) => days.includes(d)) && days.length === 5 ? 'Monday-Friday'
      : days.length === 2 && days.includes('saturday') && days.includes('sunday') ? 'Saturday-Sunday' : days.join(', ');
    const span = Number.isInteger(o.utc_start) ? `${hhmm(o.utc_start)}-${hhmm(o.utc_end === 0 ? 2400 : o.utc_end)} UTC` : 'all day';
    sets.get(key).windows.push(`${dayText} ${span}`);
  }
  if (sets.size !== 2) return null;
  const [a, b] = [...sets.values()].sort((x, y) => y.pr.input - x.pr.input);
  if (a.pr.input === null || a.pr.output === null || b.pr.input === null || b.pr.output === null) return null;
  return { peak: a.pr, offpeak: b.pr, peakWindows: a.windows };
}

/**
 * Parses the /api/v1/models JSON text. Returns { rows, unknown } (unknown is always empty: every
 * entry carries its own id).
 */
export function parseOpenRouter(text, checked) {
  let doc;
  try {
    doc = JSON.parse(text);
  } catch (e) {
    throw new ParseError(`openrouter: model list is not JSON (${e.message})`);
  }
  if (!doc || !Array.isArray(doc.data)) throw new ParseError('openrouter: model list has no data array');
  const batch = new Map();
  for (const m of doc.data) {
    if (typeof m.id === 'string' && m.id.endsWith(':batch') && m.pricing) batch.set(m.id.slice(0, -6), prices(m.pricing));
  }
  const rows = [];
  const seen = new Set();
  for (const m of doc.data) {
    const id = m.id;
    if (typeof id !== 'string' || !m.pricing || id.includes(':') || seen.has(id)) continue;
    const outputs = (m.architecture && m.architecture.output_modalities) || ['text'];
    if (!outputs.includes('text')) continue;
    let base = prices(m.pricing);
    if (base.input === null || base.output === null) continue;
    const tod = timeOfDay(m.pricing);
    if (tod) base = tod.peak;
    const writes = cacheWrites(id, m.pricing);
    seen.add(id);
    const b = batch.get(id);
    let longContext = null;
    const ov = (m.pricing.overrides || []).filter((o) => Number.isInteger(o.min_prompt_tokens) && o.min_prompt_tokens > 0);
    if (ov.length === 1) {
      const o = ov[0];
      const lc = prices({ prompt: o.prompt ?? m.pricing.prompt, completion: o.completion ?? m.pricing.completion, input_cache_read: o.input_cache_read });
      const lcWrites = cacheWrites(id, { input_cache_write: o.input_cache_write, input_cache_write_1h: o.input_cache_write_1h });
      if (lc.input !== null && lc.output !== null) {
        longContext = {
          threshold_tokens: o.min_prompt_tokens - 1,
          applies_when: `prompts of ${o.min_prompt_tokens} tokens or more (OpenRouter pricing.overrides min_prompt_tokens)`,
          input: lc.input,
          output: lc.output,
          cache_write: lcWrites,
          cache_read: lc.cache_read,
          batch_input: null,
          batch_output: null,
        };
      }
    }
    const fees = ['request', 'web_search', 'image', 'internal_reasoning'].filter((k) => m.pricing[k] !== undefined && perTokenToPer1m(m.pricing[k]) !== null);
    rows.push(
      row({
        provider: 'openrouter',
        model: id,
        name: typeof m.name === 'string' ? m.name.replace(/\u2014/g, '-') : null,
        aliases: typeof m.canonical_slug === 'string' && m.canonical_slug !== id ? [m.canonical_slug] : [],
        input: base.input,
        output: base.output,
        cache_write: writes,
        cache_read: base.cache_read,
        other_tiers: tod ? { offpeak: tod.offpeak } : null,
        batch_input: b ? b.input : null,
        batch_output: b ? b.output : null,
        long_context: longContext,
        source_url: `https://openrouter.ai/${id}`,
        checked,
        note:
          `OpenRouter's price for this model (pricing field of ${SOURCES.openrouter.fetch})` +
          (b ? `; batch prices are the ${id}:batch entry` : '') +
          (ov.length > 1 ? '; the model has several prompt-length price overrides, only the base price is kept' : '') +
          (tod ? `; input/output/cache_read are the peak-hour prices (${tod.peakWindows.join('; ')}); other_tiers.offpeak is the price at every other time` : '') +
          (m.pricing.input_cache_write !== undefined && !writes ? '; the API lists an input_cache_write price whose cache lifetime this vendor does not document, so it is not priced' : '') +
          (fees.length ? `; the API also lists ${fees.join(', ')} prices, which are not per-token and are left out` : ''),
      }),
    );
  }
  if (rows.length < 100) throw new ParseError(`openrouter: only ${rows.length} priced models; the API changed`);
  rows.sort((a, b) => (a.model < b.model ? -1 : a.model > b.model ? 1 : 0));
  return { rows, unknown: [] };
}

/** The model list cut down to the fields the parser reads, for test/pages. */
export function excerptOpenRouter(text) {
  const doc = JSON.parse(text);
  const data = doc.data.map((m) => ({
    id: m.id,
    canonical_slug: m.canonical_slug,
    name: m.name,
    architecture: { output_modalities: m.architecture && m.architecture.output_modalities },
    pricing: m.pricing,
  }));
  return JSON.stringify({ note: 'Excerpt of https://openrouter.ai/api/v1/models, kept only for parser tests.', data }, null, 1) + '\n';
}

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Pro, ProError, stalenessNote, GENERATED } from '../dist/esm/index.js';

test('stalenessNote', () => {
  const gen = new Date(`${GENERATED}T12:00:00Z`);
  assert.equal(stalenessNote(30, new Date(gen.getTime() + 10 * 86400000)), null);
  assert.match(stalenessNote(30, new Date(gen.getTime() + 45 * 86400000)), /45 days old.*prices\.tensorust\.com/);
});

test('Pro maps 401 and 402 and follows change pages', async () => {
  const fetch = async (url, init) => {
    const auth = init.headers.Authorization;
    if (auth === 'Bearer lapsed') return { status: 402, ok: false, text: async () => '{"error":"subscription is canceled"}' };
    if (auth !== 'Bearer good') return { status: 401, ok: false, text: async () => '{"error":"unknown API key"}' };
    const cursor = Number(new URL(url).searchParams.get('cursor'));
    const body = cursor === 0 ? { cursor, next_cursor: 1, head: 2, has_more: true, events: [{ seq: 1 }] } : { cursor, next_cursor: 2, head: 2, has_more: false, events: [{ seq: 2 }] };
    return { status: 200, ok: true, text: async () => JSON.stringify(body) };
  };
  assert.deepEqual((await new Pro('good', { fetch }).allChanges()).map((e) => e.seq), [1, 2]);
  await assert.rejects(new Pro('bad', { fetch }).changes(), (e) => e instanceof ProError && e.status === 401);
  await assert.rejects(new Pro('lapsed', { fetch }).changes(), (e) => e instanceof ProError && e.status === 402);
});

test('live catalog fetches once and routes on model prices absent from the bundled table', async () => {
  let calls = 0;
  const fetch = async () => {
    calls++;
    return { status: 200, ok: true, text: async () => JSON.stringify({
      prices_as_of: '2026-12-19', unit: 'USD per 1M tokens',
      models: [{ provider: 'openai', model: 'new-model', input: 2, output: 8 }]
    }) };
  };
  const catalog = await new Pro('good', { fetch }).liveCatalog();
  assert.equal(catalog.lookup('openai', 'new-model').cost(500000, 125000), 2);
  assert.equal(catalog.lookup('other', 'new-model'), null);
  assert.equal(calls, 1);
  await assert.rejects(new Pro('', { fetch }).liveCatalog(), /price-freshness/);
});

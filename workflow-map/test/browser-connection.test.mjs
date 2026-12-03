import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { setImmediate as nextTurn } from 'node:timers/promises';
import test from 'node:test';

const assets = new URL('../../plugins/acp/workflow-map/public/', import.meta.url);
const html = await readFile(new URL('index.html', assets), 'utf8');
const session = { token: 'decision-fixture', streamToken: 'stream-fixture' };

function element() {
  return {
    children: [], dataset: {}, style: {},
    showModal() { this.open = true; },
    close() { this.open = false; },
    classList: { toggle() {} },
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items; },
    getBoundingClientRect() { return { width: 1200, height: 800 }; },
    setAttribute() {}, addEventListener() {},
  };
}

function button(node, key) {
  if (node.dataset.pickerKey === key) return node;
  for (const child of node.children) {
    const found = button(child, key);
    if (found) return found;
  }
}

// Exercise the shipped module's boot, fetch, EventSource callbacks and DOM rendering.
async function openTab(t, { hash = '', stored, responseStatus = 200, api } = {}) {
  const ids = new Map(Array.from(html.matchAll(/id="([^"]+)"/g), match => [match[1], element()]));
  const get = id => ids.get(id);
  const requests = [];
  const streams = [];
  const storage = new Map(stored ? [['acp-workflow-session', stored]] : []);
  const location = new URL('http://127.0.0.1:12345/');
  location.hash = hash;
  const reply = { status: responseStatus };
  const globals = {
    document: { getElementById: get, createElement: element, body: element(), addEventListener() {} },
    window: { addEventListener() {} },
    location,
    history: { replaceState(_state, _title, path) { location.href = new URL(path, location).href; } },
    sessionStorage: {
      getItem: key => storage.get(key) ?? null,
      setItem: (key, value) => storage.set(key, value),
      removeItem: key => storage.delete(key),
    },
    fetch: async (url, options) => {
      requests.push({ url, ...options });
      if (api && url.startsWith('/api/runs/')) return api(url, options);
      return Response.json(options.method === 'POST' ? session : {}, { status: reply.status });
    },
    EventSource: class {
      constructor(url) { this.url = url; streams.push(this); }
      close() { this.closed = true; }
      snapshot(connection, runs = [], updatedAt = null, history) {
        this.onmessage({ data: JSON.stringify({ repo: 'fixture', connection, runs, updatedAt, history }) });
      }
    },
    ResizeObserver: class { observe() {} },
  };
  for (const [key, value] of Object.entries(globals)) {
    const previous = Object.getOwnPropertyDescriptor(globalThis, key);
    Object.defineProperty(globalThis, key, { configurable: true, value });
    t.after(() => {
      if (previous) Object.defineProperty(globalThis, key, previous);
      else delete globalThis[key];
    });
  }
  t.mock.timers.enable({ apis: ['setTimeout', 'setInterval'] });
  const script = new URL('app.js', assets);
  script.searchParams.set('tab', t.name);
  await import(script.href);
  await nextTurn();
  return { get, streams, requests, reply, location, storage };
}

test('a bare tab asks for the private launch link without starting a stream', async t => {
  const { get, requests, streams } = await openTab(t);
  assert.match(get('emptyTitle').textContent, /pair/i);
  assert.match(get('emptyText').textContent, /link/i);
  assert.equal(requests.length, 0);
  assert.equal(streams.length, 0);
});

test('a rejected launch key shows pairing recovery and is removed from the address', async t => {
  const { get, location, storage, streams } = await openTab(t, {
    hash: '#key=obsolete-fixture', stored: JSON.stringify(session), responseStatus: 403,
  });
  assert.equal(location.hash, '');
  assert.match(get('emptyTitle').textContent, /link|pair/i);
  assert.match(get('emptyText').textContent, /link/i);
  assert.equal(streams.length, 0);
  assert.equal(storage.size, 0);
});

test('a launch selects the delegated run when it arrives and respects later navigation', async t => {
  const { get, streams, location, requests } = await openTab(t, { hash: '#key=fixture&run=new' });
  assert.equal(location.hash, '');
  assert.deepEqual(JSON.parse(requests[0].body), { key: 'fixture' });
  const runs = ['old', 'new'].map(id => ({
    id, title: id, nodes: [{ id: 'run:' + id, kind: 'run', title: id }],
    status: 'running', edges: [], activity: [],
  }));
  streams[0].snapshot('live', runs.slice(0, 1));
  streams[0].snapshot('live', runs);
  assert.equal(get('runs').value, 'new');
  assert.equal(get('nodes').children[0].dataset.nodeId, 'run:new');
  get('runs').onclick();
  assert.equal(get('runPicker').open, true);
  button(get('runList'), 'open-old').onclick();
  assert.equal(get('runPicker').open, false);
  streams[0].snapshot('live', runs);
  assert.equal(get('runs').value, 'old');
});

test('the shipped picker groups duplicate titles and lets a person search, inspect, archive and restore one child', async t => {
  const { get, streams, requests } = await openTab(t, {
    stored: JSON.stringify(session),
    api: (_url, options) => Response.json(JSON.parse(options.body)),
  });
  const runs = ['plan', 'child', 'rerun'].map(id => ({
    id, title: 'Same title', status: 'completed', nodes: [{id:'run:'+id, kind:'run', title:id}],
    edges: [], activity: [],
  }));
  runs[1].planParentId = 'plan';
  runs[1].planItemId = 'ios.1';
  runs[1].attemptCount = 1;
  runs[1].nodes.push({id:'attempt:abc', kind:'attempt', title:'Build', status:'failed', details:[]});
  streams[0].snapshot('live', runs, null, runs);
  get('runs').onclick();
  const list = get('runList');
  assert.equal(list.children.length, 2);
  assert.equal(button(list, 'open-child'), undefined);
  button(list, 'group-plan').onclick();
  assert.ok(button(list, 'open-child'));
  get('runSearch').value = 'ios.1';
  get('runSearch').oninput();
  assert.equal(list.children.length, 1);
  button(list, 'attempts-child').onclick();
  button(list, 'attempt:abc').onclick();
  assert.equal(get('runs').value, 'child');
  assert.equal(get('inspect').children[1].textContent, 'Build');
  get('runs').onclick();
  await button(list, 'archive-child').onclick();
  assert.equal(button(list, 'open-child'), undefined);
  get('filterArchived').onclick();
  assert.ok(button(list, 'open-child'));
  await button(list, 'archive-child').onclick();
  assert.deepEqual(requests.map(r => [r.url, JSON.parse(r.body)]), [
    ['/api/runs/child/archive', {archived:true}], ['/api/runs/child/archive', {archived:false}],
  ]);
  get('filterHistory').onclick();
  assert.ok(button(list, 'open-child'));
});

test('a requested historical graph loads on demand and refreshes across a sequence change', async t => {
  const recent = { id:'recent', title:'Recent', nodes:[], edges:[], activity:[] };
  let older = { id:'older', title:'Earlier', lastSeq:2 };
  const { get, streams, requests } = await openTab(t, {
    hash:'#key=fixture&run=older',
    api: () => Response.json({ ...older, nodes:[{id:'run:older', kind:'run', title:older.title}], edges:[], activity:[] }),
  });
  const snapshot = () => streams[0].snapshot('live', [recent], null, [recent, older]);
  snapshot();
  await nextTurn();
  assert.equal(get('runs').value, 'older');
  assert.equal(get('nodes').children[0].dataset.nodeId, 'run:older');
  snapshot();
  assert.equal(requests.length, 2);
  older = { ...older, lastSeq:3, title:'Changed' };
  snapshot();
  await nextTurn();
  assert.equal(requests.length, 3);
  assert.equal(requests.at(-1).url, '/api/runs/older/history');
  assert.match(get('runs').textContent, /Changed/);
  older = { ...older, hostDelivery:{ disposition:'recorded', stale:true, checksPassed:false },
    nextAction:'You · record fresh host evidence for the changed run' };
  snapshot();
  await nextTurn();
  assert.equal(requests.length, 4, 'historical evidence refreshes even without a sequence change');
  get('runs').onclick();
  const labels = button(get('runList'), 'open-older').children.map(child => child.textContent).join(' ');
  assert.match(labels, /Historical host evidence/);
  assert.match(labels, /fresh host evidence/);
  assert.doesNotMatch(labels, /checks passed|decide closure/);
});

test('one paired tab renders offline, live idle, the first run and dated recovery', async t => {
  const { get, location, streams, requests } = await openTab(t, { hash: '#key=launch-fixture' });
  assert.equal(location.hash, '');
  assert.equal(requests[0].url, '/api/session');
  assert.deepEqual(JSON.parse(requests[0].body), { key: 'launch-fixture' });
  const stream = streams[0];
  assert.equal(stream.url, '/api/events?token=stream-fixture');
  stream.snapshot('offline');
  assert.equal(get('emptyTitle').textContent, 'Project daemon unavailable');
  assert.doesNotMatch(get('emptyText').textContent, /pair this browser|launch link/i);
  stream.snapshot('live');
  assert.equal(get('emptyTitle').textContent, 'No runs yet');
  const run = { id: 'r1', title: 'First run', nodes: [{ id: 'run:r1', kind: 'run', title: 'First run' }],
    status: 'running', edges: [], activity: [] };
  const date = '2026-11-27T16:00:00Z';
  stream.snapshot('live', [run], date);
  assert.equal(get('empty').hidden, true);
  assert.equal(get('nodes').children[0].dataset.nodeId, 'run:r1');
  stream.snapshot('offline', [run], date);
  assert.match(get('notice').textContent, /daemon unavailable/i);
  assert.ok(get('notice').textContent.includes(new Date(date).toLocaleString()));
  stream.onerror();
  assert.match(get('connection').textContent, /reconnecting/i);
  assert.equal(get('nodes').children[0].dataset.nodeId, 'run:r1');
  t.mock.timers.tick(5000);
  await nextTurn();
  assert.equal(requests.at(-1).method, 'GET');
  assert.equal(requests.at(-1).headers.Authorization, 'Bearer decision-fixture');
  assert.equal(streams.length, 2);
  streams.at(-1).snapshot('live', [run], date);
  assert.equal(get('connection').textContent, 'Connection live');
});

test('an unavailable viewer retries the stored session after transport recovers', async t => {
  const { get, streams, storage, reply } = await openTab(t, { stored: JSON.stringify(session) });
  reply.status = 503;
  streams[0].onerror();
  t.mock.timers.tick(5000);
  await nextTurn();
  assert.match(get('connection').textContent, /reconnecting/i);
  assert.equal(streams.length, 1);
  assert.equal(storage.size, 1);
  reply.status = 200;
  t.mock.timers.tick(5000);
  await nextTurn();
  assert.equal(streams.length, 2);
  streams[1].snapshot('offline');
  assert.equal(get('emptyTitle').textContent, 'Project daemon unavailable');
});

test('a revoked session stops reconnecting, clears stored access and offers pairing', async t => {
  const { get, streams, storage, reply } = await openTab(t, { stored: JSON.stringify(session) });
  reply.status = 403;
  streams[0].onerror();
  t.mock.timers.tick(5000);
  await nextTurn();
  assert.match(get('emptyTitle').textContent, /expired|pair again/i);
  assert.equal(storage.size, 0);
  assert.equal(streams[0].closed, true);
  t.mock.timers.tick(5000);
  assert.equal(streams.length, 1);
});

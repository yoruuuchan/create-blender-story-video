import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const HTML_PATH = path.join(ROOT, 'skills', 'create-blender-story-video', 'assets', 'render-monitor-dashboard', 'index.html');
const html = fs.readFileSync(HTML_PATH, 'utf8');

test('all inline dashboard scripts parse', () => {
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.ok(scripts.length > 0);
  for (const script of scripts) new vm.Script(script[1]);
});

test('delivery target is derived from the storyboard, not hardcoded', () => {
  assert.ok(html.includes('id="pipeline-delivery"'));
  assert.ok(html.includes('pipelineDelivery'));
  assert.ok(html.includes('shortSide'));
  assert.ok(!html.includes('交付目标 · 4K'));
});

function dashboardHelpers(globals = {}) {
  const start = html.indexOf('    function clamp(');
  const end = html.indexOf('    function renderSummary(', start);
  assert.ok(start >= 0 && end > start);
  const context = vm.createContext(globals);
  vm.runInContext(html.slice(start, end), context);
  return context;
}

test('creative steps reflect all shot records, including missing and accepted deviations', () => {
  const {creativeStep} = dashboardHelpers();
  function step(...states) {
    const shots = states.map((status) => status ? {gates: {lookdev: status}} : {});
    return [...creativeStep(shots, 'lookdev')];
  }
  assert.deepEqual(step(), ['', '未记录']);
  assert.deepEqual(step(null), ['', '未记录']);
  assert.deepEqual(step('pending'), ['', '待确认']);
  assert.deepEqual(step('pass', null), ['', '1/2 就绪']);
  assert.deepEqual(step('pass', 'pass'), ['is-done', '已验证']);
  assert.deepEqual(step('pass', 'accepted_deviation'), ['is-warn', '偏差已接受']);
  assert.deepEqual(step('fail', 'pass'), ['is-error', '未通过']);
});

test('a stale heartbeat is distinct from losing the dashboard connection', () => {
  const elements = {sourceStrip: {dataset: {}}, sourceCode: {}, sourceText: {}};
  const {setSource} = dashboardHelpers({elements, lastGoodAt: Date.now()});
  const data = {source: 'mixed', health: {stale: true, heartbeat_age_seconds: 100}};
  setSource(data);
  assert.equal(elements.sourceCode.textContent, '监督器心跳已过期');
  assert.equal(elements.sourceStrip.dataset.tone, 'warn');
  setSource(data, true);
  assert.equal(elements.sourceStrip.dataset.tone, 'danger');
  assert.match(elements.sourceText.textContent, /连接中断/);
  setSource({source: 'mixed', health: {stale: false}});
  assert.equal(elements.sourceStrip.dataset.tone, 'live');
});

test('frame progress and delivery labels preserve fractional values', () => {
  const {percentage, mediaStandard} = dashboardHelpers();
  assert.equal(percentage(100), '100%');
  assert.equal(percentage(18.3), '18.3%');
  assert.equal(mediaStandard(30000 / 1001, 'hevc', 'bt709'), '29.97 FPS · HEVC · REC.709');
});

test('polling never overlaps requests or schedules duplicate timers', async () => {
  const start = html.indexOf('    async function fetchStatus()');
  const end = html.indexOf('    function demoShots', start);
  assert.ok(start >= 0 && end > start);
  const functionSource = html.slice(start, end);
  let nextTimer = 0;
  const timers = new Map();
  let fetchCalls = 0;
  let releaseFetch;
  const context = {
    AbortController,
    Date,
    console,
    document: {hidden: false},
    elements: {},
    renderSummary() {},
    setSource() {},
    window: {
      setTimeout(callback) {
        const id = ++nextTimer;
        timers.set(id, callback);
        return id;
      },
      clearTimeout(id) {
        timers.delete(id);
      },
    },
    fetch() {
      fetchCalls++;
      return new Promise((resolve) => { releaseFetch = resolve; });
    },
  };
  vm.createContext(context);
  vm.runInContext(`
    let lastGoodSummary = null;
    let lastGoodAt = 0;
    let pollTimer = 0;
    let pollInFlight = false;
    ${functionSource}
    globalThis.fetchStatus = fetchStatus;
  `, context);

  const first = context.fetchStatus();
  const duplicate = context.fetchStatus();
  assert.equal(fetchCalls, 1);
  releaseFetch({ok: true, json: async () => ({schema_version: 1})});
  await Promise.all([first, duplicate]);
  assert.equal(timers.size, 1);

  const next = context.fetchStatus();
  const nextDuplicate = context.fetchStatus();
  assert.equal(fetchCalls, 2);
  releaseFetch({ok: true, json: async () => ({schema_version: 1})});
  await Promise.all([next, nextDuplicate]);
  assert.equal(timers.size, 1);
});

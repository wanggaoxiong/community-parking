// Run in Node without browser dependencies or real timers.
const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const source = name => fs.readFileSync(path.join(__dirname, '..', 'static', name), 'utf8');

function browser() {
  let now = 1000000;
  const events = {};
  const page = { addEventListener: (name, fn) => { events[name] = fn; } };
  const ctx = {
    window: page, document: page, navigator: { onLine: true }, Date: { now: () => now },
    setTimeout: (fn, ms) => { ctx.timer = { fn, ms }; }, clearTimeout: () => { ctx.timer = null; },
  };
  vm.runInNewContext(source('guidance.js'), ctx);
  const watch = page.ParkingGuidance.watch(() => ctx.stopped++);
  return Object.assign(ctx, { watch, actions: page.ParkingGuidance, events, stopped: 0,
    advance: ms => { now += ms; } });
}

test('an old response cannot restore guidance after a new request or offline event', () => {
  const { watch, events } = browser();
  const old = watch.begin();
  const latest = watch.begin();
  assert.equal(watch.latest(old), false);
  assert.equal(watch.latest(latest), true);
  assert.ok(watch.accept({ has_recommendation: true, valid_until: 1200 }));
  events.offline();
  assert.equal(watch.latest(latest), false);
  assert.equal(watch.current(), false);
});

test('304 renews heartbeat, never the camera deadline, including a suspended webview', () => {
  const b = browser();
  const data = { recommendation: { has_recommendation: true, valid_until: 1040 } };
  assert.ok(b.watch.accept(data));
  assert.equal(b.timer.ms, 30000);
  b.advance(24000);
  assert.ok(b.watch.accept(data));
  assert.equal(b.timer.ms, 16000);
  b.advance(16000);
  b.events.visibilitychange();
  assert.equal(b.watch.current(), false);
  assert.equal(b.stopped, 1);
  assert.equal(b.watch.accept(data), false);
  assert.equal(b.watch.accept({ has_recommendation: true }), false);
});

test('loss of heartbeat suspends even a previously healthy recommendation; fresh data recovers', () => {
  const b = browser();
  const data = { has_recommendation: true, valid_until: 1600 };
  b.watch.accept(data);
  b.advance(30000);
  b.timer.fn();
  assert.equal(b.watch.current(), false);
  assert.equal(b.stopped, 1);
  b.navigator.onLine = false;
  assert.equal(b.watch.accept(data), false);
  b.navigator.onLine = true;
  assert.ok(b.watch.accept(data));
  assert.ok(b.watch.current());
});

test('an offline map carries no live spots, speech, locks or walking route', () => {
  const { actions } = browser();
  const data = { site_map: { source_type: 'manual' }, units: ['A'], zones: ['stale'],
    spot_groups: ['stale'], active_locks: ['stale'], total_effective_free: 2,
    recommendation: { voice_text: 'stale', recommended_route: [1, 2], has_recommendation: true } };
  const map = actions.floorPlanOnly(data);
  assert.equal(map.site_map, data.site_map);
  assert.equal(map.units, data.units);
  assert.equal(map.recommendation.has_recommendation, false);
  assert.equal(map.zones.length, 0);
  assert.equal(map.total_effective_free, undefined);
  assert.ok(!JSON.stringify(map).includes('stale'));
});

test('the service worker never intercepts live parking or speech requests, including /w/ sites', () => {
  const events = {};
  const origin = 'https://test.invalid';
  const self = { location: { origin }, addEventListener: (name, fn) => { events[name] = fn; } };
  vm.runInNewContext(source('sw.js'), { self, URL });
  for (const prefix of ['', '/w/alpha']) {
    for (const endpoint of ['mobile/overview', 'mobile/recommend', 'voice/brief', 'voice/status', 'voice/map-overview']) {
      const request = { method: 'GET', url: `${origin}${prefix}/api/${endpoint}` };
      events.fetch({ request, respondWith: () => assert.fail(request.url) });
    }
  }
});

// GMP Critical Glucose Hold page (scope D1 = (b)): js/data/gmp-clinician.js + js/ui/gmp-hold-ui.js against a fake GMP
// Backend (fetch injected). SYNTHETIC data only. Run: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

const mem = new Map();
const store = () => ({ getItem: k => (mem.has(k) ? mem.get(k) : null), setItem: (k, v) => mem.set(k, String(v)), removeItem: k => mem.delete(k), clear: () => mem.clear() });
globalThis.sessionStorage = store();
globalThis.localStorage = store();
globalThis.location = { pathname: '/doctor_dashboard/gmp-hold.html', search: '', hash: '', replace() {} };
globalThis.document = globalThis.document ?? { documentElement: {}, cookie: '' };

const { CONFIG } = await import('../js/config.js');
const g = await import('../js/data/gmp-clinician.js');
const ui = await import('../js/ui/gmp-hold-ui.js');

const src = p => readFileSync(new URL('../' + p, import.meta.url), 'utf8');

const HOLD = { active_hold: { hold_id: 'h1', reason: 'critical_after_regeneration', episode_id: 'ep1', critical_event_id: 'e2',
  set_at: '2027-01-04T08:00:00Z', status: 'active', cleared_by: null, cleared_at: null, decision_reference: null },
  open_episode: { episode_id: 'ep1', status: 'on_hold', regeneration: 'refused', opened_at: '2027-01-04T07:00:00Z' },
  holds: [{ status: 'active', set_at: '2027-01-04T08:00:00Z' }], doctor_evaluation_required: true };
function fakeFetch(routes, log) {
  return async (url, init = {}) => {
    log.push({ url: String(url), method: init.method ?? 'GET', headers: init.headers, body: init.body ? JSON.parse(init.body) : null });
    const r = routes(String(url), init);
    return { ok: r.status >= 200 && r.status < 300, status: r.status, json: async () => r.body ?? {}, headers: { get: k => (r.headers ?? {})[k] ?? null } };
  };
}
const deps = (routes, log = []) => ({ fetchImpl: fakeFetch(routes, log), token: async () => 'doctor-token' });

test('scope D1 = (b): the hold page and its modules contain and import no approval screen or approval call', () => {
  for (const f of ['js/pages/gmp-hold.js', 'js/ui/gmp-hold-ui.js', 'js/data/gmp-clinician.js', 'js/data/gmp-hold-patient.js']) {
    const s = src(f);
    assert.doesNotMatch(s, /from ['"][^'"]*clinical-review/, `${f} imports a clinical-review (approval) module`);
    assert.doesNotMatch(s, /nutrition-targets|approveTargets|rejectTargets|submitTargets|createTargets|editTargets|confirmSection|\/review['"`]/, f);
  }
  const calls = [...src('js/data/gmp-clinician.js').matchAll(/gmpRequest\('(GET|POST)', [`'"]([^`'"$]+)/g)].map(m => `${m[1]} ${m[2]}`);
  assert.deepEqual(calls.sort(), ['GET /gmp/clinician/patients/', 'POST /gmp/meal-plans/holds/clear'].sort());
  assert.match(src('js/data/gmp-hold-patient.js'), /http\.get\(p\)/);           // the System Backend is only read
  for (const f of ['js/pages/gmp-hold.js', 'js/data/gmp-hold-patient.js']) assert.doesNotMatch(src(f), /http\.(post|put|patch|delete)/);
});

test('the patient uid is read from the System Backend patient-info answer (GET only)', async () => {
  const { patientUid } = await import('../js/data/gmp-hold-patient.js');
  const calls = [];
  assert.equal(await patientUid(7, async p => { calls.push(p); return { patient_uid: 'uid-7' }; }), 'uid-7');
  assert.deepEqual(calls, ['/patients/7/patient-info']);
  assert.equal(await patientUid(7, async () => ({})), null);                 // no uid -> null, never a guess
  for (const bad of [0, -1, 'x', null, 1.5]) assert.equal(await patientUid(bad, async () => { throw new Error('called'); }), null);
});

test('a System Backend failure is not reported as a patient without an account id', async () => {
  const { patientErrorKind } = await import('../js/data/gmp-hold-patient.js');
  assert.deepEqual([403, 404].map(status => patientErrorKind({ status })), ['no_uid', 'no_uid']);
  for (const e of [{ status: 500 }, { status: 503 }, { status: 429 }, new TypeError('Failed to fetch'), undefined]) assert.equal(patientErrorKind(e), 'patient_info');
  for (const lang of ['en', 'ar']) assert.ok((await import(`../js/i18n/${lang}.js`)).default['gh.err.patient_info'], lang);
});

test('not configured: nothing is requested and the page says so', async () => {
  CONFIG.gmpBaseUrl = null;
  const log = [];
  await assert.rejects(g.getHold('p1', deps(() => ({ status: 200 }), log)), e => e.kind === 'not_configured');
  assert.equal(log.length, 0);
  assert.match(ui.gmpNotConfiguredHtml(), /GMP Backend not configured/);
});

test('the hold is read with the doctor token for exactly this patient uid', async () => {
  CONFIG.gmpBaseUrl = 'http://gmp.test/';
  const log = [];
  const hold = await g.getHold('p1', deps(u => (u.endsWith('/gmp/clinician/patients/p1/hold') ? { status: 200, body: HOLD } : { status: 404 }), log));
  assert.equal(log[0].url, 'http://gmp.test/gmp/clinician/patients/p1/hold');
  assert.equal(log[0].headers.Authorization, 'Bearer doctor-token');
  assert.equal(hold.active.reason, 'critical_after_regeneration');
  assert.equal(hold.evaluationRequired, true);
});

test('a patient id with path characters is refused before any request', async () => {
  CONFIG.gmpBaseUrl = 'http://gmp.test';
  const log = [];
  for (const bad of ['../p2', 'p1/../p2', 'p1?x=1', '', null, 'a b']) {
    await assert.rejects(g.getHold(bad, deps(() => ({ status: 200, body: HOLD }), log)), e => e.kind === 'invalid_patient');
  }
  assert.equal(log.length, 0);
});

test('GMP answers map to clear error kinds, each with English and Arabic text', async () => {
  CONFIG.gmpBaseUrl = 'http://gmp.test';
  const en = (await import('../js/i18n/en.js')).default, ar = (await import('../js/i18n/ar.js')).default;
  for (const [status, kind] of [[401, 'session'], [403, 'forbidden'], [404, 'not_found'], [409, 'conflict'], [422, 'invalid'], [429, 'rate_limited'], [503, 'unavailable'], [500, 'server']]) {
    await assert.rejects(g.getHold('p1', deps(() => ({ status, body: { detail: 'TEST' }, headers: { 'Retry-After': '9' } }))),
      e => e.kind === kind && (status !== 429 || e.retryAfter === 9));
    assert.ok(`gh.err.${kind}` in en && `gh.err.${kind}` in ar, kind);
  }
  for (const k of ['network', 'reference_required', 'evaluation_required', 'no_uid', 'not_configured', 'patients', 'invalid_patient']) {
    assert.ok(`gh.err.${k}` in en && `gh.err.${k}` in ar, k);
  }
});

test('clearing sends the documented reference for this patient; invalid references never reach the server', async () => {
  CONFIG.gmpBaseUrl = 'http://gmp.test';
  const log = [];
  await g.clearHold('p1', '  REF-2027-01  ', deps(() => ({ status: 200, body: { status: 'cleared' } }), log));
  assert.deepEqual(log[0].body, { patient_uid: 'p1', decision_reference: 'REF-2027-01' });
  assert.equal(log[0].method, 'POST');
  for (const bad of ['', 'ab', 'x'.repeat(201), null]) {
    await assert.rejects(g.clearHold('p1', bad, deps(() => ({ status: 200 }), log)), e => e.kind === 'reference_required');
  }
  assert.equal(log.length, 1);
});

test('active hold: the clear form needs the evaluation confirmation and a 3-200 character reference', () => {
  const active = ui.gmpHoldHtml(g.normalizeHold(HOLD));
  assert.match(active, /data-gmp-hold="active"/);
  assert.match(active, /id="gh-clear"/);
  assert.match(active, /name="evaluated" type="checkbox" required/);
  assert.match(active, /name="reference"[^>]*minlength="3"[^>]*maxlength="200"[^>]*required/);
  const none = ui.gmpHoldHtml(g.normalizeHold({ active_hold: null, open_episode: null, holds: [] }));
  assert.doesNotMatch(none, /gh-clear/);
  assert.match(none, /data-gmp-hold="none"/);
});

test('hold history: every cleared hold is listed with its documented reference, and no raw text key is shown', () => {
  const html = ui.gmpHoldHtml(g.normalizeHold({ ...HOLD, holds: [
    { status: 'cleared', set_at: '2027-01-01T08:00:00Z', cleared_at: '2027-01-02T08:00:00Z', decision_reference: 'REF-1' },
    { status: 'cleared', set_at: '2027-01-02T09:00:00Z', cleared_at: '2027-01-03T08:00:00Z', decision_reference: 'REF-2' }, ...HOLD.holds] }));
  assert.match(html, /REF-1[\s\S]*REF-2/);
  assert.equal([...html.matchAll(/<li>/g)].length, 2);                       // the active hold is not "past"
  assert.doesNotMatch(html, /gh\.[a-z_.]+/);
});

test('scope D1: no assessment preview, plan or replacement view in navigation, pages, modules or texts', async () => {
  const outside = /assessment|preview|plans\/history|PlanHistory|gmpHistoryHtml|replacements?\//i;
  const layout = src('js/ui/layout.js');
  const gmpEntries = [...layout.matchAll(/\['([a-z]+)', '[a-z]+', '(gmp[^']*)'/g)].map(m => [m[1], m[2]]);
  assert.deepEqual(gmpEntries, [['gmphold', 'gmp-hold.html']]);
  assert.doesNotMatch(layout, /assessment|preview|plan-history/i);
  const pages = readdirSync(new URL('../', import.meta.url)).filter(f => f.endsWith('.html'));
  assert.deepEqual(pages.filter(f => /gmp|assess|preview|plan/i.test(f)), ['gmp-hold.html']);
  for (const f of ['js/data/gmp-clinician.js', 'js/pages/gmp-hold.js', 'js/ui/gmp-hold-ui.js']) {
    assert.doesNotMatch(src(f).replace(/^\s*\/\/.*$/gm, ''), outside, f);        // code, not comments
  }
  assert.deepEqual(Object.keys(g).filter(k => /^(get|clear)/.test(k)).sort(), ['clearHold', 'getHold']);
  for (const lang of ['en', 'ar']) {
    const keys = Object.keys((await import(`../js/i18n/${lang}.js`)).default);
    assert.deepEqual(keys.filter(k => /^gh\.(plans_|col\.|vs\.|tr\.|replaced|unreadable)/.test(k)), [], lang);
  }
});

test('backend text is escaped; the patient list links each patient to its hold page only', () => {
  const html = ui.gmpHoldHtml(g.normalizeHold({ active_hold: null, open_episode: null,
    holds: [{ status: 'cleared', set_at: '2027-01-04T08:00:00Z', cleared_at: '2027-01-05T08:00:00Z', decision_reference: '<img src=x onerror=alert(1)>' }] }));
  assert.doesNotMatch(html, /<img src=x/);
  const list = ui.patientListHtml({ 3: { name: '<b>Sara</b>' }, 1: { name: 'Ali' } });
  assert.doesNotMatch(list, /<b>Sara<\/b>/);
  assert.deepEqual([...list.matchAll(/href="([^"]+)"/g)].map(m => m[1]).sort(), ['gmp-hold.html?id=1', 'gmp-hold.html?id=3']);
  assert.match(list, /data-gh-scope/);
});

test('the sidebar has the Glucose hold entry next to the existing pages', () => {
  const s = src('js/ui/layout.js');
  assert.match(s, /\['gmphold', 'alert', 'gmp-hold.html'\]/);
  assert.match(s, /'gmp-hold.html': 'gmphold'/);
  assert.match(s, /'gmp-hold.html': 'gmp-hold'/);
});

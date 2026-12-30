// The Critical Glucose Hold page in a REAL browser, against the REAL GMP Backend code and the REAL DMS System Backend
// code (both as local test instances). Started by Backend/integration/run_dms_integration.py --dashboard <DMS
// doctor_dashboard>; it needs HOLD_DASHBOARD_DIR, HOLD_DMS_URL, HOLD_GMP_URL and HOLD_OUT. Synthetic patients only.
//
// The page under test is a temporary copy of the DMS dashboard with GMP's files and patch on top: the DMS dashboard
// itself does not contain the hold page yet. NOT real here: Firebase sign-in (browser.mjs), the System Backend's
// database (its own test double), and the sender of glucose events (a test-only route of the GMP test instance).
import { after, before, test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { extname, join, normalize } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Browser, sleep, tokenFor } from './browser.mjs';

// The plans use this time zone; the UTC date differs from it for three hours of every day.
const bahrainToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Bahrain' }).format(new Date());

const { HOLD_DASHBOARD_DIR: DMS_DASHBOARD, HOLD_DMS_URL: DMS, HOLD_GMP_URL: GMP, HOLD_OUT: OUT } = process.env;
const HERE = fileURLToPath(new URL('..', import.meta.url));
// doc1's patient numbers (Backend/integration/scenario_data.py: UI_PATIENTS, UI_FIRST_SEQ)
const N = { 'ui-hold': 201, 'ui-nohold': 202, 'ui-past': 203, 'ui-down': 204, 'ui-session': 207 };
const VIEW = /^\/gmp\/clinician\/patients\/[^/]+\/hold$/, CLEAR = '/gmp/meal-plans/holds/clear';
const ACTIVE = '[data-gmp-hold="active"]', NONE = '[data-gmp-hold="none"]', ERROR = '.cr-msg.cr-err:not([data-gmp-hold])';
const SUBMIT = '#gh-clear [type=submit]', CHECK = '#gh-clear [name=evaluated]', REF = '#gh-clear [name=reference]';

let browser, server, site, folder;
const pages = [], byPage = [];          // every tab, and what the hold pages themselves asked GMP for
const plans = {};

const gmp = async (method, path, uid, body) => {
  const res = await fetch(GMP + path, { method, headers: { ...(uid && { Authorization: `Bearer ${tokenFor(uid)}` }), 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) });
  return { status: res.status, body: await res.json().catch(() => null) };
};
const holdOf = async uid => (await gmp('GET', `/gmp/clinician/patients/${uid}/hold`, 'doc1')).body;
const control = q => gmp('POST', `/__e2e__/control?${q}`);
async function makePlan(uid) {
  const r = await gmp('POST', '/gmp/meal-plans', uid, { request_id: `browser-${uid}`, duration_days: 7, time_zone: 'Asia/Bahrain',
    start_date: bahrainToday() });
  assert.equal(r.status, 201, JSON.stringify(r.body));
  plans[uid] = r.body.plan.plan_id;
}

function buildDashboard() {
  folder = mkdtempSync(join(tmpdir(), 'gmp_hold_dashboard_'));
  const target = join(folder, 'doctor_dashboard');
  cpSync(DMS_DASHBOARD, target, { recursive: true, filter: p => !p.includes('node_modules') });
  cpSync(join(HERE, 'doctor_dashboard'), target, { recursive: true });
  execFileSync('git', ['apply', '--ignore-whitespace', join(HERE, 'patches', 'gmp_hold_dashboard_integration.patch')],
    { cwd: folder, env: { ...process.env, GIT_CEILING_DIRECTORIES: tmpdir() } });
  assert.match(readFileSync(join(target, 'js/ui/layout.js'), 'utf8'), /gmp-hold\.html/, 'the patch was applied');
  const example = readFileSync(join(target, 'js/config.example.js'), 'utf8');
  const config = example.replace(/apiBaseUrl: '[^']*'/, `apiBaseUrl: '${DMS}/api/v1'`).replace(/firebaseApiKey: '[^']*'/, `firebaseApiKey: 'test-key'`)
    .replace(/defaultLang: 'en'/, `defaultLang: 'en',\n  gmpBaseUrl: '${GMP}'`);
  assert.ok(config.includes('gmpBaseUrl') && config.includes(DMS));
  writeFileSync(join(target, 'js/config.js'), config);
  return target;
}

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json' };
async function serve(root) {
  server = createServer((req, res) => {
    const file = normalize(join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname)));
    try {
      if (!file.startsWith(root)) throw new Error('outside');
      const body = readFileSync(file);
      res.writeHead(200, { 'Content-Type': `${TYPES[extname(file)] ?? 'application/octet-stream'}`, 'Cache-Control': 'no-store' }).end(body);
    } catch { res.writeHead(404).end(); }
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  site = `http://127.0.0.1:${server.address().port}`;
}

const calls = p => p.requests.filter(r => r.url.startsWith(GMP) && r.method !== 'OPTIONS')
  .map(r => ({ method: r.method, path: new URL(r.url).pathname, body: r.body, status: r.status }));
const clears = p => calls(p).filter(c => c.path === CLEAR);
async function newPage() { const p = await browser.page(); pages.push(p); return p; }
const shot = async (p, name) => writeFileSync(join(OUT, `${name}.png`), await p.screenshot());

async function signIn(p, uid, next = 'gmp-hold.html') {
  await p.goto(`${site}/${next}`);
  await p.type('#login [name=email]', `${uid}@example.test`);
  await p.type('#login [name=password]', 'test-password');
  await p.click('#lbtn');
}
async function openHold(uid, who = 'doc1') {          // sign in through the login page, arrive on the patient's hold page
  const p = await newPage();
  await signIn(p, who, `gmp-hold.html?id=${N[uid]}`);
  await p.until('/gmp-hold\\.html/.test(location.pathname) && !!document.querySelector("#gh-root") && !document.querySelector("#gh-root .ld")', 'the hold page has loaded');
  return p;
}
async function fillAndSubmit(p, reference) {
  if (!await p.eval(`document.querySelector(${JSON.stringify(CHECK)}).checked`)) await p.click(CHECK);
  await p.type(REF, reference);
  await p.click(SUBMIT);
}
const reload = async p => { await p.eval('(document.body.dataset.old = "1")'); await p.send('Page.reload'); await p.until('!document.body.dataset.old && !!document.querySelector("#gh-root") && !document.querySelector("#gh-root .ld")', 'reloaded'); };

before(async () => {
  mkdirSync(OUT, { recursive: true });
  await serve(buildDashboard());
  await control('');
  for (const uid of ['ui-hold', 'ui-past']) await makePlan(uid);
  for (const n of [1, 2]) {                             // still critical after the one regeneration -> hold
    for (const uid of ['ui-hold', 'ui-past', 'ui-down', 'ui-session']) {
      const r = await gmp('POST', `/__e2e__/critical/${uid}?event_id=browser-${uid}-${n}`);
      if (n === 2) assert.equal(r.body.action, 'hold_set', uid);
    }
    await sleep(1500);
  }
  assert.equal((await gmp('POST', CLEAR, 'doc1', { patient_uid: 'ui-past', decision_reference: 'SYNTHETIC earlier visit' })).status, 200);
  browser = await Browser.start();
  console.log(`browser: ${browser.version}; dashboard ${site}`);
});
after(async () => {
  await browser?.close();
  server?.closeAllConnections(); server?.close();
  if (folder) rmSync(folder, { recursive: true, force: true });
});

test('01 without a sign-in the page goes to the login page; a wrong password is refused', async () => {
  const p = await newPage();
  await p.goto(`${site}/gmp-hold.html?id=${N['ui-hold']}`);
  await p.see('#login');
  assert.match(await p.eval('location.href'), /login\.html\?next=gmp-hold\.html/);
  await p.type('#login [name=email]', 'doc1@example.test');
  await p.type('#login [name=password]', 'wrong');
  await p.click('#lbtn');
  await p.until('!document.querySelector("#lerr").hidden');
  assert.match(await p.text('#lerr'), /not correct/);
  assert.deepEqual(calls(p), []);
});

test('02 the linked doctor finds the page in the menu and sees only their patients', async () => {
  const p = await newPage();
  await signIn(p, 'doc1', 'index.html');
  await p.until('/index\\.html/.test(location.pathname) && /Total Patients/.test(document.body.innerText)');
  await p.click('a[href^="gmp-hold.html"]');
  await p.see('[data-gh-patients]');
  const list = await p.text('[data-gh-patients]');
  for (const uid of Object.keys(N)) assert.ok(list.includes(`SYNTHETIC ${uid}`), uid);
  assert.match(await p.text('[data-gh-scope]'), /no approval of meal plans/);
  assert.deepEqual(calls(p), [], 'the list asks GMP for nothing');
  await shot(p, '02_patient_list');
  await p.click(`[data-gh-patients] a[href*="id=${N['ui-hold']}"]`);
  await p.see(ACTIVE);
  byPage.push(p);
});

test('03 active hold: shown, cleared only after evaluation, reference and confirmation; then it is history', async () => {
  const p = await openHold('ui-hold');
  byPage.push(p);
  await p.see(ACTIVE);
  assert.match(await p.text(ACTIVE), /paused[\s\S]*critical glucose reading/i);
  assert.match(await p.text('#gh-root'), /on hold[\s\S]*automatic update: done/i);
  await shot(p, '03a_active_hold');

  await p.click(SUBMIT);                                                      // nothing filled in
  await p.until(`/evaluated the patient/.test(document.querySelector(${JSON.stringify(ERROR)})?.innerText)`);
  await p.click(CHECK); await p.type(REF, ' a '); await p.click(SUBMIT);      // no usable reference
  await p.until(`/decision reference/.test(document.querySelector(${JSON.stringify(ERROR)})?.innerText)`);
  assert.equal(p.dialogs.length, 0);
  p.accept = false;                                                           // the doctor answers "Cancel"
  await p.type(REF, 'SYNTHETIC visit <b>7</b>'); await p.click(SUBMIT);
  for (let i = 0; i < 50 && !p.dialogs.length; i++) await sleep(50);
  await sleep(400);
  assert.equal(p.dialogs.length, 1);
  assert.deepEqual(clears(p), [], 'nothing was sent so far');
  assert.ok((await holdOf('ui-hold')).active_hold);

  p.accept = true;
  await p.click(SUBMIT);
  await p.see('#gh-msg .cr-ok');
  await p.see(NONE);
  assert.equal(await p.has('#gh-clear'), false);
  assert.deepEqual(clears(p).map(c => [c.method, c.status, JSON.parse(c.body)]),
    [['POST', 200, { patient_uid: 'ui-hold', decision_reference: 'SYNTHETIC visit <b>7</b>' }]]);
  await p.click('details.msec summary');
  assert.match(await p.text('details.msec li'), /SYNTHETIC visit <b>7<\/b>/, 'shown as text, not as markup');
  await shot(p, '03b_cleared');

  const stored = await holdOf('ui-hold');
  assert.equal(stored.active_hold, null);
  assert.equal(stored.doctor_evaluation_required, false);
  assert.deepEqual(stored.holds.map(h => [h.status, h.cleared_by, h.decision_reference]), [['cleared', 'doc1', 'SYNTHETIC visit <b>7</b>']]);
  assert.equal((await gmp('GET', '/gmp/meal-plans/active', 'ui-hold')).status, 200, 'the plan is untouched');
  await reload(p);
  await p.see(NONE);
  await p.click('details.msec summary');
  assert.match(await p.text('details.msec li'), /SYNTHETIC visit/);
});

test('04 no hold: nothing to clear and no history', async () => {
  const p = await openHold('ui-nohold');
  byPage.push(p);
  await p.see(NONE);
  assert.deepEqual([await p.has('#gh-clear'), await p.has('details.msec'), await p.has(ACTIVE)], [false, false, false]);
});

test('05 a hold cleared earlier is shown as history only', async () => {
  const p = await openHold('ui-past');
  byPage.push(p);
  await p.see(NONE);
  assert.equal(await p.has('#gh-clear'), false);
  await p.click('details.msec summary');
  assert.match(await p.text('details.msec li'), /SYNTHETIC earlier visit/);
  await shot(p, '05_history');
});

// The hold module of the page itself, and plain requests with the signed-in token: what a hidden button cannot protect
const attempt = (p, uid) => p.eval(`(async () => {
  const m = await import('./js/data/gmp-clinician.js'), a = await import('./js/data/auth.js'), out = [];
  for (const f of [() => m.getHold('${uid}'), () => m.clearHold('${uid}', 'SYNTHETIC not allowed')])
    out.push(await f().then(() => 'allowed', e => e.kind + ' ' + e.status));
  const token = await a.getIdToken();
  const r = await fetch('${GMP}/gmp/clinician/patients/${uid}/hold', { headers: { Authorization: 'Bearer ' + token } });
  return [...out, r.status, Object.keys(await r.json()).join()];
})()`);
const REFUSED = ['forbidden 403', 'forbidden 403', 403, 'detail'];

test('06 a doctor who is not linked sees no patient, and the backend refuses direct requests', async () => {
  const p = await newPage();
  await signIn(p, 'doc2');
  await p.until('/gmp-hold\\.html/.test(location.pathname) && /No linked patients/.test(document.body.innerText)');
  await p.goto(`${site}/gmp-hold.html?id=${N['ui-down']}`);
  await p.see(ERROR);
  assert.match(await p.text(ERROR), /account id is not available/);
  assert.deepEqual([await p.has(ACTIVE), await p.has('#gh-clear')], [false, false]);
  assert.deepEqual(calls(p), []);
  assert.deepEqual(await attempt(p, 'ui-down'), REFUSED);
  assert.ok((await holdOf('ui-down')).active_hold, 'still on hold');
  await shot(p, '06_unlinked_doctor');
});

test('07 patients and caregivers cannot sign in to the dashboard, and the backend refuses their requests', async () => {
  for (const uid of ['ui-down', 'care1']) {
    const p = await newPage();
    await signIn(p, uid);
    await p.until('!document.querySelector("#lerr")?.hidden');
    assert.match(await p.text('#lerr'), /not a doctor account/);
    assert.equal(await p.eval('sessionStorage.getItem("dms-auth")'), null);
    // a session forced into the browser storage does not help either
    await p.eval(`(sessionStorage.setItem('dms-auth', JSON.stringify({ idToken: '${tokenFor(uid)}', refreshToken: 'refresh-${uid}', exp: Date.now() + 3e6 })), 1)`);
    await p.goto(`${site}/gmp-hold.html?id=${N['ui-down']}`);
    await p.until('/gmp-hold\\.html/.test(location.pathname) && document.readyState === "complete"');
    assert.deepEqual(await attempt(p, 'ui-down'), REFUSED, uid);
    assert.deepEqual([await p.has(ACTIVE), await p.has('#gh-clear')], [false, false]);
  }
  assert.ok((await holdOf('ui-down')).active_hold);
});

test('08 an expired or revoked sign-in clears nothing and leads back to the login page', async () => {
  const p = await openHold('ui-session');
  byPage.push(p);
  await p.see(ACTIVE);
  const swap = (token, exp) => p.eval(`(sessionStorage.setItem('dms-auth', JSON.stringify({ idToken: '${token}', refreshToken: 'refresh-doc1', exp: ${exp} })), 1)`);
  await swap(tokenFor('doc1', 'it-expired-'), 'Date.now() + 3e6');            // refused by the server, not by the clock
  await fillAndSubmit(p, 'SYNTHETIC expired');
  await p.until(`/sign in again/i.test(document.querySelector(${JSON.stringify('#gh-msg')})?.innerText)`);
  assert.deepEqual(clears(p).map(c => c.status), [401]);
  assert.ok((await holdOf('ui-session')).active_hold);
  await p.goto(`${site}/gmp-hold.html?id=${N['ui-session']}`);                // the System Backend answers 401
  await p.see('#login');
  assert.equal(await p.eval('sessionStorage.getItem("dms-auth")'), null, 'signed out');

  const q = await openHold('ui-session');
  byPage.push(q);
  await q.eval(`(sessionStorage.setItem('dms-auth', JSON.stringify({ idToken: '${tokenFor('doc1', 'it-expired-')}', refreshToken: 'refresh-doc1', exp: 1 })), 1)`);
  await reload(q);                                                            // over by the clock: renewed quietly
  await q.see(ACTIVE);
  await q.eval(`(sessionStorage.setItem('dms-auth', JSON.stringify({ idToken: '${tokenFor('doc1')}', refreshToken: 'refresh-doc1', exp: 1 })), 1)`);
  q.refresh = 'refused';                                                      // a disabled account cannot renew
  await q.goto(`${site}/gmp-hold.html?id=${N['ui-session']}`);
  await q.see('#login');
});

test('09 a failing or unreachable backend is shown as an error, never as "no hold"', async () => {
  const p = await openHold('ui-down');
  byPage.push(p);
  await p.see(ACTIVE);
  try {
    for (const fault of ['store_down=true', 'source_unavailable=true']) {
      await control(fault);
      await reload(p);
      assert.match(await p.text(ERROR), /temporarily unavailable/, fault);
      assert.deepEqual([await p.has(NONE), await p.has('#gh-clear')], [false, false]);
      await control('');
      await reload(p);
      await p.see(ACTIVE);
      await control(fault);
      await fillAndSubmit(p, 'SYNTHETIC failure');
      await p.until('/temporarily unavailable/.test(document.querySelector("#gh-msg")?.innerText)');
      assert.equal(await p.has('#gh-msg .cr-ok'), false);
      await control('');
      await reload(p);
      await p.intercept(GMP + CLEAR);             // only the clearance fails: the page can still show the hold
      await fillAndSubmit(p, 'SYNTHETIC kept');
      await p.until(`/could not be reached/.test(document.querySelector("#gh-msg")?.innerText) && document.querySelector(${JSON.stringify(REF)})?.value === "SYNTHETIC kept" && document.querySelector(${JSON.stringify(CHECK)}).checked === false`);
      await p.intercept();
      await control('');
      assert.ok((await holdOf('ui-down')).active_hold, fault);
    }
    await shot(p, '09_unavailable');
  } finally { await control(''); }
  await p.intercept(GMP);                                                     // GMP cannot be reached at all
  await reload(p);
  assert.match(await p.text(ERROR), /could not be reached/);
  assert.equal(await p.has(NONE), false);
  await p.intercept();
  await reload(p);
  await p.see(ACTIVE);
  await p.intercept(`${DMS}/api/v1/patients/${N['ui-down']}/patient-info`);  // DMS cannot answer: not "no account id"
  await reload(p);
  assert.match(await p.text(ERROR), /information could not be loaded/);
  assert.equal(await p.has(NONE), false);
  await p.intercept();
  await reload(p);
  // somebody else cleared it while this page was open
  assert.equal((await gmp('POST', CLEAR, 'doc1', { patient_uid: 'ui-down', decision_reference: 'SYNTHETIC other tab' })).status, 200);
  await fillAndSubmit(p, 'SYNTHETIC second');
  await p.until('/no active hold to clear/.test(document.querySelector("#gh-msg")?.innerText)');
  await p.see(NONE);
  assert.deepEqual((await holdOf('ui-down')).holds.map(h => h.decision_reference), ['SYNTHETIC other tab']);
});

test('10 no assessment, plan or replacement for a doctor: not on the page, not requested, not reachable', async () => {
  const p = await openHold('ui-session');
  byPage.push(p);
  await p.see(ACTIVE);
  const controls = await p.eval(`[...document.querySelectorAll('#gh-root :is(a,button,input,select,textarea), #gh-msg :is(a,button,input)')].map(e => e.name || e.type || e.href)`);
  assert.deepEqual(controls, ['evaluated', 'reference', 'submit']);
  assert.doesNotMatch(await p.text('#gh-root'), /assessment|approve|reject|breakfast|lunch|dinner|kcal|replacement/i);
  const plan = plans['ui-past'], day = bahrainToday(), q = `duration_days=7&start_date=${day}&time_zone=Asia/Bahrain`;
  const base = '/gmp/clinician/patients/ui-past';
  const tries = [...['assessment-preview', 'assessment', 'plans/history', 'plans/active', `plans/${plan}`, 'replacements', 'approve'].map(x => `${base}/${x}?${q}`),
    `/gmp/meal-plans/${plan}`, '/gmp/meal-plans/active', `/gmp/meal-plans/assessment?${q}`, `/gmp/meal-plans/${plan}/replacements/meals?day_index=1&slot_id=lunch`];
  const ask = urls => p.eval(`(async () => { const t = await (await import('./js/data/auth.js')).getIdToken(), out = [];
    for (const u of ${JSON.stringify(urls)}) { const r = await fetch('${GMP}' + u, { headers: { Authorization: 'Bearer ' + t } }); out.push([r.status, await r.text()]); } return out; })()`);
  const got = await ask(tries);
  const made_up = tries.map(u => u.replaceAll(plan, 'mp-made-up-0000000000')), unknown = await ask(made_up);
  got.forEach(([status, body], i) => {
    assert.ok([403, 404, 409].includes(status), `${tries[i]}: ${status}`);
    assert.doesNotMatch(body, /"plan"|"days"|"assessment"|"meals"/, tries[i]);
    assert.deepEqual([status, body], unknown[i], `${tries[i]}: a real plan id is answered like one that does not exist`);
  });
  const posts = await p.eval(`(async () => { const t = await (await import('./js/data/auth.js')).getIdToken(), out = [];
    for (const [u, b] of ${JSON.stringify([['/gmp/meal-plans', { request_id: 'browser-doctor-1', duration_days: 7, start_date: day, time_zone: 'Asia/Bahrain' }],
      [`/gmp/meal-plans/${plan}/replacements/options`, { day_index: 1, slot_id: 'lunch' }]])}) {
      const r = await fetch('${GMP}' + u, { method: 'POST', body: JSON.stringify(b), headers: { Authorization: 'Bearer ' + t, 'Content-Type': 'application/json' } }); out.push([r.status, await r.text()]); } return out; })()`);
  for (const [status, body] of posts) { assert.ok([403, 404, 409].includes(status), `${status} ${body}`); assert.doesNotMatch(body, /"plan"|"alternatives"|"assessment"/); }
  p.requests = [];                                     // those were the test's own requests, not the page's
});

test('11 the Arabic page works right to left', async () => {
  const p = await openHold('ui-session');
  byPage.push(p);
  await p.eval(`(localStorage.setItem('dms-lang', 'ar'), 1)`);
  await reload(p);
  await p.see(ACTIVE);
  assert.equal(await p.eval('getComputedStyle(document.documentElement).direction'), 'rtl');
  assert.match(await p.text(ACTIVE), /[\u0600-\u06FF]/);
  assert.doesNotMatch(await p.text('#gh-root'), /gh\.[a-z_]+/);
  await shot(p, '11_arabic');
});

test('12 in the demo-data mode the page reaches neither backend', async () => {
  const p = await newPage();
  await p.goto(`${site}/gmp-hold.html?id=1&data=mock`);
  await sleep(1500);
  assert.deepEqual([await p.has(ACTIVE), await p.has('#gh-clear')], [false, false]);
  assert.deepEqual(p.requests.filter(r => r.url.startsWith(GMP) || r.url.startsWith(DMS)), []);
});

test('13 over the whole run the hold pages used only the two hold routes, and no page raised a script error', () => {
  const used = new Set(byPage.flatMap(calls).map(c => `${c.method} ${VIEW.test(c.path) ? 'view' : c.path}`));
  assert.deepEqual([...used].sort(), ['GET view', `POST ${CLEAR}`]);
  assert.deepEqual(pages.flatMap(p => p.errors), []);
  const outside = pages.flatMap(p => p.requests).map(r => new URL(r.url)).filter(u => u.protocol.startsWith('http') && u.hostname !== '127.0.0.1');
  assert.deepEqual([...new Set(outside.map(u => u.hostname))].filter(h => !/^(identitytoolkit|securetoken)\.googleapis\.com$/.test(h)), []);
});

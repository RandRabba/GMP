// A real Chromium browser (Edge or Chrome, headless) driven through its DevTools protocol, with Node's own WebSocket
// and fetch: nothing to install (Node 22 or newer). Own temporary profile; every host except 127.0.0.1 is blocked.
//
// The ONE thing answered here instead of by a server is Firebase sign-in: requests to identitytoolkit.googleapis.com
// and securetoken.googleapis.com are intercepted in the browser and get test tokens. No request leaves the computer.
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const FIREBASE = ['https://identitytoolkit.googleapis.com/*', 'https://securetoken.googleapis.com/*'];
export const sleep = ms => new Promise(r => setTimeout(r, ms));
const b64 = v => Buffer.from(typeof v === 'string' ? v : JSON.stringify(v)).toString('base64');

// "it-<uid>.<claims>.<signature>": both test servers read the uid before the first dot, the dashboard reads the claims
export const tokenFor = (uid, kind = 'it-') =>
  `${kind}${uid}.${Buffer.from(JSON.stringify({ user_id: uid, sub: uid, email: `${uid}@example.test` })).toString('base64url')}.test`;

export function findBrowser() {
  const found = [process.env.BROWSER_PATH, 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    '/usr/bin/microsoft-edge', '/usr/bin/google-chrome', '/usr/bin/chromium',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(p => p && existsSync(p));
  if (!found) throw new Error('no Edge or Chrome found; set BROWSER_PATH');
  return found;
}

export class Browser {
  static async start(path = findBrowser()) {
    const b = new Browser();
    b.profile = mkdtempSync(join(tmpdir(), 'gmp_hold_browser_'));
    b.process = spawn(path, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${b.profile}`, '--no-first-run',
      '--no-default-browser-check', '--disable-extensions', '--disable-sync', '--disable-background-networking',
      '--disable-background-mode', '--disable-component-update', '--window-size=1280,1000',
      '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1', 'about:blank'], { stdio: 'ignore' });
    const portFile = join(b.profile, 'DevToolsActivePort');
    for (let i = 0; i < 150 && !(existsSync(portFile) && readFileSync(portFile, 'utf8').includes('\n')); i++) await sleep(100);
    const [port, wsPath] = readFileSync(portFile, 'utf8').trim().split('\n');
    b.ws = new WebSocket(`ws://127.0.0.1:${port}${wsPath}`);
    await new Promise((ok, no) => { b.ws.onopen = ok; b.ws.onerror = no; });
    b.id = 0; b.waiting = new Map(); b.pages = new Map();
    b.ws.onmessage = m => {
      const d = JSON.parse(m.data);
      if (d.id) {
        const w = b.waiting.get(d.id); b.waiting.delete(d.id);
        d.error ? w.no(new Error(`${w.method}: ${d.error.message}`)) : w.ok(d.result);
      } else b.pages.get(d.sessionId)?.event(d.method, d.params);
    };
    b.version = (await b.send('Browser.getVersion')).product;
    return b;
  }

  send(method, params = {}, sessionId = undefined) {
    const id = ++this.id;
    return new Promise((ok, no) => {
      this.waiting.set(id, { ok, no, method });
      this.ws.send(JSON.stringify({ id, method, params, sessionId }));
    });
  }

  // a new tab with its own storage (like a separate private window)
  async page() {
    const { browserContextId } = await this.send('Target.createBrowserContext');
    const { targetId } = await this.send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await this.send('Target.attachToTarget', { targetId, flatten: true });
    const p = new Page(this, sessionId, browserContextId);
    this.pages.set(sessionId, p);
    for (const d of ['Page', 'Runtime', 'Network']) await p.send(`${d}.enable`);
    await p.intercept();
    return p;
  }

  async close() {
    const gone = new Promise(r => this.process.once('exit', r));
    await Promise.race([this.send('Browser.close').catch(() => {}), sleep(3000)]);
    if (await Promise.race([gone.then(() => false), sleep(8000).then(() => true)])) this.process.kill();
    for (let i = 0; i < 20; i++) { try { rmSync(this.profile, { recursive: true, force: true }); break; } catch { await sleep(250); } }
  }
}

class Page {
  constructor(browser, sessionId, contextId) {
    Object.assign(this, { browser, sessionId, contextId, requests: [], errors: [], dialogs: [], accept: true,
      refresh: 'ok', unreachable: null });
  }

  send(method, params) { return this.browser.send(method, params, this.sessionId); }
  close() { return this.browser.send('Target.disposeBrowserContext', { browserContextId: this.contextId }); }

  // ``unreachable``: requests whose address starts with this fail as if the server were not there
  intercept(unreachable = null) {
    this.unreachable = unreachable;
    return this.send('Fetch.enable', { patterns: [...FIREBASE, ...(unreachable ? [`${unreachable}*`] : [])].map(urlPattern => ({ urlPattern })) });
  }

  event(method, p) {
    if (method === 'Network.requestWillBeSent') this.requests.push({ id: p.requestId, method: p.request.method, url: p.request.url, body: p.request.postData ?? null, status: null });
    else if (method === 'Network.responseReceived') { const r = this.requests.findLast(x => x.id === p.requestId); if (r) r.status = p.response.status; }
    else if (method === 'Runtime.exceptionThrown') this.errors.push(p.exceptionDetails.exception?.description ?? p.exceptionDetails.text);
    else if (method === 'Page.javascriptDialogOpening') {
      this.dialogs.push({ type: p.type, message: p.message, accepted: this.accept });
      this.send('Page.handleJavaScriptDialog', { accept: this.accept }).catch(() => {});
    } else if (method === 'Fetch.requestPaused') this.answer(p).catch(() => {});
  }

  answer({ requestId, request }) {
    if (this.unreachable && request.url.startsWith(this.unreachable)) return this.send('Fetch.failRequest', { requestId, errorReason: 'ConnectionRefused' });
    const reply = (status, body) => this.send('Fetch.fulfillRequest', { requestId, responseCode: status, body: b64(body),
      responseHeaders: [['Access-Control-Allow-Origin', '*'], ['Access-Control-Allow-Headers', '*'], ['Access-Control-Allow-Methods', '*'],
        ['Content-Type', 'application/json']].map(([name, value]) => ({ name, value })) });
    if (request.method === 'OPTIONS') return reply(200, {});
    if (request.url.includes('signInWithPassword')) {
      const { email, password } = JSON.parse(request.postData);
      const uid = email.split('@')[0];
      return password === 'test-password'
        ? reply(200, { idToken: tokenFor(uid), refreshToken: `refresh-${uid}`, expiresIn: '3600', localId: uid })
        : reply(400, { error: { message: 'INVALID_LOGIN_CREDENTIALS' } });
    }
    if (request.url.includes('securetoken')) {
      const uid = new URLSearchParams(request.postData).get('refresh_token').replace('refresh-', '');
      return this.refresh === 'ok' ? reply(200, { id_token: tokenFor(uid), refresh_token: `refresh-${uid}`, expires_in: '3600' })
        : reply(400, { error: { message: 'TOKEN_EXPIRED' } });
    }
    return reply(404, {});
  }

  async eval(expression) {
    const r = await this.send('Runtime.evaluate', { expression: `(async () => (${expression}))()`, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  }

  async until(expression, what = expression) {
    let last = null;
    for (let i = 0; i < 150; i++) {
      try { last = await this.eval(expression); if (last) return last; } catch { /* the page is changing */ }
      await sleep(100);
    }
    throw new Error(`not seen in 15 s: ${what}\n${await this.eval('location.href + "\\n" + document.body.innerText.slice(0, 600)').catch(() => '')}`);
  }

  has(selector) { return this.eval(`!!document.querySelector(${JSON.stringify(selector)})`); }
  see(selector) { return this.until(`!!document.querySelector(${JSON.stringify(selector)})?.getClientRects().length`, selector); }
  text(selector) { return this.eval(`document.querySelector(${JSON.stringify(selector)})?.innerText ?? null`); }
  async goto(url) { await this.send('Page.navigate', { url }); await this.until(`location.href.startsWith(${JSON.stringify(url)}) || /login\\.html/.test(location.href)`); }

  // a real mouse click in the middle of the element (it must be visible and not covered)
  async click(selector) {
    await this.see(selector);
    await this.until(`(async () => { const e = document.querySelector(${JSON.stringify(selector)}), at = () => JSON.stringify(e.getBoundingClientRect());
      const before = at(); await new Promise(r => setTimeout(r, 150)); return e.isConnected && at() === before; })()`, `${selector} stands still`);
    const q = JSON.stringify(selector);
    const at = await this.eval(`(() => { const e = document.querySelector(${q}); e.scrollIntoView({ block: 'center', behavior: 'instant' });
      const r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, top = document.elementFromPoint(x, y);
      return { x, y, free: !!top && e.contains(top) }; })()`);
    if (!at.free) throw new Error(`${selector} is covered by another element`);
    for (const type of ['mousePressed', 'mouseReleased']) await this.send('Input.dispatchMouseEvent', { type, x: at.x, y: at.y, button: 'left', clickCount: 1 });
  }

  // replaces the field's content by typed text
  async type(selector, text) {
    await this.see(selector);
    await this.eval(`(() => { const e = document.querySelector(${JSON.stringify(selector)}); e.focus(); e.select(); return true; })()`);
    await this.send('Input.insertText', { text });
  }

  async screenshot() { return Buffer.from((await this.send('Page.captureScreenshot', { format: 'png' })).data, 'base64'); }
}

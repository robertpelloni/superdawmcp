#!/usr/bin/env node
// scripts/cdp_dashboard_audit.mjs
//
// Why this exists (v3.29.0 QA cycle): the SuperDAW Master Studio Console is the
// product's whole web surface, but nothing exercised it in a real browser. This
// drives the live Microsoft Edge instance over the DevTools Protocol (port 9222)
// against the locally-served dashboard (default :8081), attaches Runtime / Log /
// Network / Page telemetry, navigates every route, invokes the interactive tools
// the way a user would (via the page's own JS handlers), and reports every
// console error, uncaught exception, failed request, 4xx/5xx, and CSP/CORS block.
//
// Safety: opens ONE fresh audit tab (never touches existing user tabs / profile),
// avoids destructive actions (skips /api/quit so the running server survives),
// and labels any mutating test payloads [QA-AUDIT-TEST].
//
// Usage: node scripts/cdp_dashboard_audit.mjs [baseUrl] [cdpHost]

import { setTimeout as sleep } from 'node:timers/promises';

const BASE = process.argv[2] || 'http://127.0.0.1:8081';
const CDP = process.argv[3] || 'http://127.0.0.1:9222';

const findings = []; // {kind, route, detail}
function record(kind, route, detail) {
  findings.push({ kind, route, detail });
  const tag = { console_error: 'ERR ', exception: 'EXC ', net_fail: 'NET ',
                http_4xx5xx: 'HTTP', log: 'LOG ', info: 'INFO' }[kind] || kind;
  console.log(`  [${tag}] ${route}: ${detail}`);
}

// ---- minimal CDP client over a flattened session ----
class CDPClient {
  constructor(ws, sessionId) { this.ws = ws; this.sid = sessionId; this.id = 0; this.wait = new Map(); }
  static connect(url) {
    return new Promise((res, rej) => {
      const ws = new WebSocket(url);
      ws.onopen = () => res(ws);
      ws.onerror = (e) => rej(new Error('ws error ' + (e.message || e)));
    });
  }
  attach(ws) {
    ws.onmessage = (ev) => {
      let msg; try { msg = JSON.parse(ev.data); } catch { return; }
      if (msg.id && this.wait.has(msg.id)) { this.wait.get(msg.id)(msg); this.wait.delete(msg.id); }
      else if (msg.method) this._onEvent(msg);
    };
  }
  onEvent(fn) { this._onEvent = fn; }
  send(method, params = {}) {
    const id = ++this.id;
    const payload = { id, method, params };
    if (this.sid) payload.sessionId = this.sid;
    this.ws.send(JSON.stringify(payload));
    return new Promise((res) => this.wait.set(id, res));
  }
}

async function main() {
  console.log(`\n=== SuperDAW Dashboard CDP Audit ===\nTarget: ${BASE}\nCDP:    ${CDP}\n`);

  // 1. Discover browser websocket endpoint.
  const ver = await (await fetch(`${CDP}/json/version`)).json();
  const ws = await CDPClient.connect(ver.webSocketDebuggerUrl);
  const c = new CDPClient(ws, null);
  c.attach(ws);
  c.onEvent((m) => {
    const route = m.params?.frameId ? 'frame' : 'page';
    if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning', 'assert'].includes(m.params.type)) {
      const text = (m.params.args || []).map((a) => a.value ?? a.description ?? '').join(' ');
      record(m.params.type === 'error' ? 'console_error' : 'log', route, `${m.params.type}: ${text}`);
    } else if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails || {};
      record('exception', route, `${d.text || 'exception'} ${d.exception?.description || ''}`.trim());
    } else if (m.method === 'Network.loadingFailed') {
      record('net_fail', route, `${m.params.type}: ${m.params.errorText} (${m.params.blockedReason || ''})`.trim());
    } else if (m.method === 'Network.responseReceived') {
      const r = m.params.response || {};
      if (r.status >= 400) record('http_4xx5xx', route, `${r.status} ${r.request?.method || 'GET'} ${r.url}`);
    } else if (m.method === 'Log.entryAdded') {
      const e = m.params.entry || {};
      if (e.level === 'error' || e.level === 'warning') record('log', route, `${e.level}: ${e.text} @ ${e.url || ''}`.trim());
    }
  });

  // 2. Open ONE fresh audit tab (do not disturb existing tabs).
  const tgt = await (await fetch(`${CDP}/json/new?${encodeURIComponent(BASE)}`, { method: 'PUT' })).json();
  const sess = await c.send('Target.attachToTarget', { targetId: tgt.id, flatten: true });
  const sid = sess.result?.sessionId;
  if (!sid) { console.error('no session id'); process.exit(1); }
  c.sid = sid;

  await c.send('Runtime.enable');
  await c.send('Log.enable');
  await c.send('Network.enable');
  await c.send('Page.enable');

  // 3. Route manifest (from dashboard source: dashboard.go + remote.go).
  const routes = ['/', '/remote', '/obs'];

  for (const route of routes) {
    const url = BASE.replace(/\/$/, '') + route;
    console.log(`\n--- route ${route} ---`);
    await c.send('Page.navigate', { url });
    await sleep(1200); // allow load + any async JS / WS / fetch
    // Diagnose render state: blank page? JS alive?
    const probe = await c.send('Runtime.evaluate', {
      expression: `(() => ({
        ready: document.readyState,
        title: document.title,
        bodyLen: (document.body && document.body.innerHTML || '').length,
        hasWS: typeof WebSocket !== 'undefined',
        errBanner: /error|exception|traceback/i.test(document.body ? document.body.innerText.slice(0,2000) : '')
      }))()`,
      returnByValue: true,
    });
    const v = probe.result?.result?.value || {};
    console.log(`  render: ready=${v.ready} bodyLen=${v.bodyLen} errText=${v.errBanner}`);
    if (v.bodyLen < 50) record('info', route, `possible blank render (bodyLen=${v.bodyLen})`);
    if (v.errBanner) record('console_error', route, 'error/traceback text visible in page body');
  }

  // 4. Exercise interactive tools from the page's own JS handlers (as a user would).
  //    Read-only or clearly-labeled; skip destructive quitSuperDAW (keeps server alive).
  console.log('\n--- interactive tool exercise (/) ---');
  await c.send('Page.navigate', { url: BASE });
  await sleep(1000);
  const tools = [
    ['refreshPlugins()', 'refreshPlugins -> /api/plugins'],
    ['syncTransport(true)', 'transport play'],
    ['syncTransport(false)', 'transport stop'],
    ['typeof callMcp==="function" ? callMcp("superdaw_get_tracks",{}) : "missing"', 'callMcp get_tracks'],
    ['typeof generateEuclidean==="function" ? generateEuclidean() : "missing"', 'generateEuclidean'],
    ['typeof playNote==="function" ? playNote(60) : "missing"', 'playNote(60)'],
    ['typeof createTrack==="function" ? createTrack() : "missing"', 'createTrack'],
    ['typeof updateReadout==="function" ? updateReadout(0,"[QA-AUDIT-TEST]") : "missing"', 'updateReadout'],
  ];
  for (const [expr, label] of tools) {
    const r = await c.send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    const val = r.result?.result?.value;
    const ex = r.result?.exceptionDetails;
    if (ex) record('exception', 'tool:' + label, ex.text || JSON.stringify(ex));
    else console.log(`  ok ${label} -> ${JSON.stringify(val)?.slice(0, 80)}`);
    await sleep(250);
  }

  // 5. Exercise the API endpoints directly (valid + edge inputs), non-destructive.
  console.log('\n--- API endpoint probe (from page context, same-origin) ---');
  const apiProbe = await c.send('Runtime.evaluate', {
    awaitPromise: true,
    returnByValue: true,
    expression: `(async () => {
      const out = {};
      const j = async (u, opt) => { try { const r = await fetch(u, opt); return { status: r.status, body: (await r.text()).slice(0,120) }; } catch(e){ return { status:'ERR', body:String(e) }; } };
      out.call_ok    = await j('/api/call', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ name:'superdaw_link_status', arguments:{} }) });
      out.call_empty = await j('/api/call', { method:'POST', headers:{'Content-Type':'application/json'}, body: '{}' });
      out.call_bad   = await j('/api/call', { method:'POST', headers:{'Content-Type':'application/json'}, body: 'not-json' });
      out.plugins    = await j('/api/plugins');
      out.missing    = await j('/api/definitely-not-a-route');
      return out;
    })()`,
  });
  const api = apiProbe.result?.result?.value || {};
  for (const [k, v] of Object.entries(api)) {
    const bad = v.status === 'ERR' || (typeof v.status === 'number' && v.status >= 500);
    if (bad) record('http_4xx5xx', 'api:' + k, `${v.status} ${v.body}`);
    else console.log(`  api ${k}: ${v.status} ${String(v.body).slice(0, 80)}`);
  }

  // 6. Tally.
  console.log(`\n=== FINDINGS: ${findings.length} ===`);
  const by = findings.reduce((m, f) => ((m[f.kind] = (m[f.kind] || 0) + 1), m), {});
  console.log(JSON.stringify(by));
  const errs = findings.filter((f) => ['console_error', 'exception', 'net_fail', 'http_4xx5xx'].includes(f.kind));
  console.log(`\n=== ACTIONABLE (${errs.length}) ===`);
  for (const f of errs) console.log(`  ${f.kind} @ ${f.route}: ${f.detail}`);

  await fetch(`${CDP}/json/close/${tgt.id}`).catch(() => {});
  console.log('\nAUDIT DONE');
  process.exit(0);
}

main().catch((e) => { console.error('AUDIT FAILED:', e); process.exit(1); });

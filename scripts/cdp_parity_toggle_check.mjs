#!/usr/bin/env node
// scripts/cdp_parity_toggle_check.mjs
//
// Why: cdp_dashboard_audit.mjs proves the console renders without JS errors, but
// it doesn't assert the Dec 18 one-UI rule. This drives the live Edge over CDP
// and asserts:
//   1. Default view = "one-ui" (single always-visible surface; no tier gate).
//   2. No [data-tier="super"] block is hidden by CSS (display != none).
//   3. Legacy setViewMode() resolves to one-ui without hiding anything.
//   4. Theme / skin switching re-skins the design tokens and reverting restores
//      the default look (the whitelabel / competitor-skin system).
// It opens ONE fresh tab (never touches existing user tabs) and only reads state /
// calls the page's own setViewMode — no destructive actions.
//
// Usage: node scripts/cdp_parity_toggle_check.mjs [baseUrl] [cdpHost]
// Exit 0 = toggle behaves correctly; exit 1 = a defect was detected.

const BASE = process.argv[2] || 'http://127.0.0.1:8081';
const CDP = process.argv[3] || 'http://127.0.0.1:9222';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function connect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = (e) => rej(new Error(`ws ${e.message || e}`)); });
  let id = 0; const wait = new Map();
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && wait.has(msg.id)) { wait.get(msg.id)(msg); wait.delete(msg.id); }
  };
  return {
    send(method, params = {}, sessionId) {
      const mid = ++id;
      ws.send(JSON.stringify({ id: mid, method, params, sessionId }));
      return new Promise((res) => wait.set(mid, res));
    },
    close() { ws.close(); },
  };
}

function visibleState() {
  // Runs in-page: report the mode and every super-tier block's computed visibility.
  const mode = document.body.getAttribute('data-view');
  const els = [...document.querySelectorAll('[data-tier="super"]')];
  const hidden = els.filter((el) => getComputedStyle(el).display === 'none').length;
  return { mode, total: els.length, hidden, shown: els.length - hidden };
}

const failures = [];
function check(cond, msg) {
  if (cond) { console.log(`  PASS  ${msg}`); }
  else { failures.push(msg); console.log(`  FAIL  ${msg}`); }
}

(async () => {
  // Open one fresh audit tab against the dashboard (never touches user tabs).
  const tgt = await (await fetch(`${CDP}/json/new?${encodeURIComponent(BASE)}`, { method: 'PUT' })).json();
  const c = await connect(tgt.webSocketDebuggerUrl);
  const sid = tgt.sessionId;

  try {
    await c.send('Runtime.enable', {}, sid);
    await sleep(1500); // allow load + the init IIFE to apply data-view

    // 1. Default mode is one-ui.
    let r = await c.send('Runtime.evaluate', { expression: `(${visibleState.toString()})()`, returnByValue: true }, sid);
    let s = r.result.result.value;
    console.log(`  default state: mode=${s.mode} super-blocks=${s.total} hidden=${s.hidden} shown=${s.shown}`);
    check(s.mode === 'one-ui', `default view is "one-ui" (got "${s.mode}")`);
    check(s.hidden === 0, `no tier-gated blocks hidden (hidden=${s.hidden}, total=${s.total})`);

    // 2. Legacy toggle resolves to one-ui and reveals everything.
    await c.send('Runtime.evaluate', { expression: `setViewMode('super'); (${visibleState.toString()})()`, returnByValue: true }, sid);
    r = await c.send('Runtime.evaluate', { expression: `(${visibleState.toString()})()`, returnByValue: true }, sid);
    s = r.result.result.value;
    check(s.mode === 'one-ui' && s.hidden === 0, `legacy setViewMode keeps one-UI visible (hidden=${s.hidden}, mode=${s.mode})`);

    // 3. Legacy parity value also resolves to one-ui (no hiding).
    await c.send('Runtime.evaluate', { expression: `setViewMode('parity'); (${visibleState.toString()})()`, returnByValue: true }, sid);
    r = await c.send('Runtime.evaluate', { expression: `(${visibleState.toString()})()`, returnByValue: true }, sid);
    s = r.result.result.value;
    check(s.mode === 'one-ui' && s.hidden === 0, `legacy parity value does not hide (hidden=${s.hidden}, mode=${s.mode})`);

    // 4. Theme / skin switching actually re-skins the design tokens (whitelabel /
    //    competitor-skin system) — switching themes must change the resolved CSS
    //    custom properties, and reverting must restore the exact default look.
    const readTheme = `(() => { const cs = getComputedStyle(document.body); return { theme: document.body.getAttribute('data-theme'), bg: (cs.getPropertyValue('--bg-main')||'').trim() }; })()`;
    let tr = await c.send('Runtime.evaluate', { expression: `${readTheme}`, returnByValue: true }, sid);
    const baseline = tr.result.result.value;
    tr = await c.send('Runtime.evaluate', { expression: `setTheme('studio-light'); ${readTheme}`, returnByValue: true }, sid);
    const lightv = tr.result.result.value;
    await c.send('Runtime.evaluate', { expression: `setTheme('superdaw'); ${readTheme}`, returnByValue: true }, sid);
    tr = await c.send('Runtime.evaluate', { expression: `${readTheme}`, returnByValue: true }, sid);
    const darkv = tr.result.result.value;
    check(lightv.theme === 'studio-light' && lightv.bg !== darkv.bg, `studio-light theme re-skins tokens (bg=${lightv.bg} vs ${darkv.bg})`);
    check(darkv.theme === 'superdaw' && darkv.bg === baseline.bg, `superdaw default theme restored (bg=${darkv.bg})`);
  } finally {
    c.close();
    // Close only the audit tab we opened.
    await fetch(`${CDP}/json/close/${tgt.id}`);
  }

  console.log(failures.length ? `\nRESULT: FAIL (${failures.length} defect(s))` : '\nRESULT: PASS (one-UI always visible + theme switching behave correctly)');
  process.exit(failures.length ? 1 : 0);
})().catch((e) => { console.error('FATAL', e); process.exit(1); });

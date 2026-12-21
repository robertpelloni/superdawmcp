// CDP console/network defect audit — Master Directive §4.1 blocking-defect class.
// Visits each UI route in a dedicated tab with Runtime + Log + Network listeners and
// reports any console error/warning, uncaught exception, or 4xx/5xx request.
// Usage: node scripts/cdp_console_audit.mjs <cdp> <route1> [route2 ...]
//   e.g. node scripts/cdp_console_audit.mjs http://127.0.0.1:9222 http://127.0.0.1:8081/ http://127.0.0.1:8081/remote
const CDP = process.argv[2] || 'http://127.0.0.1:9222';
const ROUTES = process.argv.slice(3);
if (ROUTES.length === 0) {
  console.error('usage: node scripts/cdp_console_audit.mjs <cdp> <route1> [route2 ...]');
  process.exit(2);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function openTarget(url) {
  // PUT /json/new opens a fresh tab (does not touch existing user tabs).
  const res = await fetch(`${CDP}/json/new?${encodeURIComponent(url)}`, { method: 'PUT' });
  return res.json();
}
async function closeTarget(id) {
  try { await fetch(`${CDP}/json/close/${id}`); } catch { /* leave it rather than kill a user tab by mistake */ }
}

async function audit(url) {
  const t = await openTarget(url);
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('ws connect failed')); });
  let id = 0; const wait = new Map(); const findings = [];
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && wait.has(msg.id)) { wait.get(msg.id)(msg); wait.delete(msg.id); return; }
    const { method, params = {} } = msg;
    if (method === 'Runtime.consoleAPICalled' && (params.type === 'error' || params.type === 'warning')) {
      const text = (params.args || []).map((a) => a.value ?? a.description ?? '').join(' ');
      findings.push(`${params.type.toUpperCase()}: ${text}`);
    } else if (method === 'Runtime.exceptionThrown') {
      const d = params.exceptionDetails || {};
      const ex = d.exception ? (d.exception.description || d.exception.value || '') : '';
      findings.push(`EXCEPTION: ${d.text || ''} ${ex}`.trim());
    } else if (method === 'Log.entryAdded' && params.entry && (params.entry.level === 'error' || params.entry.level === 'warning')) {
      findings.push(`LOG ${params.entry.level.toUpperCase()}: ${params.entry.text} (${params.entry.url || ''})`);
    } else if (method === 'Network.responseReceived' && params.response && params.response.status >= 400) {
      findings.push(`NET ${params.response.status}: ${params.response.url}`);
    }
  };
  const send = (method, params = {}) => new Promise((res) => {
    const mid = ++id; wait.set(mid, res);
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
  await send('Runtime.enable');
  await send('Log.enable');
  await send('Network.enable');
  await send('Page.enable');
  await send('Page.reload', { ignoreCache: true }).catch(() => {});
  await sleep(2500); // let the page load + run its inline JS
  // A late exception after our window would be missed; do one more beat.
  await sleep(500);
  ws.close();
  await closeTarget(t.id);
  return findings;
}

(async () => {
  const seen = new Set(); let badRoutes = 0;
  for (const route of ROUTES) {
    let findings = [];
    try { findings = await audit(route); } catch (e) { findings = [`AUDIT-ERROR: ${e.message}`]; }
    const uniq = [...new Set(findings)];
    if (uniq.length === 0) {
      console.log(`PASS  ${route}  — no console errors, warnings, exceptions, or 4xx/5xx`);
    } else {
      badRoutes++;
      console.log(`FAIL  ${route}  — ${uniq.length} finding(s):`);
      uniq.slice(0, 25).forEach((f) => console.log('      - ' + f));
    }
    uniq.forEach((f) => seen.add(f));
  }
  console.log(badRoutes === 0
    ? `RESULT: PASS (0 console/network defects across ${ROUTES.length} route(s))`
    : `RESULT: FAIL (${badRoutes}/${ROUTES.length} route(s) with findings, ${seen.size} unique)`);
  process.exit(badRoutes === 0 ? 0 : 1);
})();
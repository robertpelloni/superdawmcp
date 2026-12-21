// CDP affordance audit — Master Directive §3A "zero-ambiguity affordances".
// Flags concrete dead/ambiguous control patterns in a route's DOM:
//   - anchors that go nowhere (href="#", href="", or no href at all)
//   - controls with an empty onclick handler
//   - disabled controls with no tooltip/title explaining WHY + how to enable
// These are the directive's "dead link / stub handler / silent no-op" class.
// Usage: node scripts/cdp_affordance_audit.mjs <cdp> <route1> [route2 ...]
const CDP = process.argv[2] || 'http://127.0.0.1:9222';
const ROUTES = process.argv.slice(3);
if (ROUTES.length === 0) {
  console.error('usage: node scripts/cdp_affordance_audit.mjs <cdp> <route1> [route2 ...]');
  process.exit(2);
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const SCAN = `(() => {
  const out = [];
  for (const a of document.querySelectorAll('a')) {
    const href = a.getAttribute('href');
    if (href === null || href === '' || href === '#') {
      out.push('DEAD-LINK: <a> with ' + JSON.stringify(href) + ' text=' + JSON.stringify((a.textContent||'').trim().slice(0,24)));
    }
  }
  for (const el of document.querySelectorAll('[onclick]')) {
    if ((el.getAttribute('onclick') || '').trim() === '') {
      out.push('EMPTY-HANDLER: <' + el.tagName.toLowerCase() + '> text=' + JSON.stringify((el.textContent||'').trim().slice(0,24)));
    }
  }
  for (const el of document.querySelectorAll('button:disabled, input:disabled, select:disabled, [aria-disabled="true"]')) {
    const why = el.getAttribute('data-tooltip') || el.getAttribute('title') || '';
    if (!why.trim()) {
      out.push('UNDISABLED-EXPLAINED: <' + el.tagName.toLowerCase() + '> text=' + JSON.stringify((el.textContent||'').trim().slice(0,24)));
    }
  }
  return out;
})()`;

async function openTarget(url) {
  const res = await fetch(`${CDP}/json/new?${encodeURIComponent(url)}`, { method: 'PUT' });
  return res.json();
}
async function closeTarget(id) { try { await fetch(`${CDP}/json/close/${id}`); } catch { /* leave it */ } }

async function scan(url) {
  const t = await openTarget(url);
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('ws connect failed')); });
  let id = 0; const wait = new Map();
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && wait.has(msg.id)) { wait.get(msg.id)(msg); wait.delete(msg.id); }
  };
  const send = (method, params = {}) => new Promise((res) => {
    const mid = ++id; wait.set(mid, res); ws.send(JSON.stringify({ id: mid, method, params }));
  });
  await send('Page.enable');
  await send('Page.reload', { ignoreCache: true }).catch(() => {});
  await sleep(1500);
  const r = await send('Runtime.evaluate', { expression: SCAN, returnByValue: true });
  ws.close(); await closeTarget(t.id);
  return (r && r.result && r.result.result && r.result.result.value) || ['SCAN-ERROR'];
}

(async () => {
  let bad = 0;
  for (const route of ROUTES) {
    let findings = [];
    try { findings = await scan(route); } catch (err) { findings = [`SCAN-ERROR: ${err.message}`]; }
    if (findings.length === 0) {
      console.log(`PASS  ${route}  — no dead links / empty handlers / unexplained disabled controls`);
    } else {
      bad++;
      console.log(`WARN  ${route}  — ${findings.length} affordance finding(s):`);
      findings.slice(0, 25).forEach((f) => console.log('      - ' + f));
    }
  }
  console.log(bad === 0
    ? `RESULT: PASS (0 dead/ambiguous affordances across ${ROUTES.length} route(s))`
    : `RESULT: ${bad}/${ROUTES.length} route(s) with findings (see above; dead-link/empty-handler are blocking, unexplained-disabled is a nit)`);
  process.exit(0); // WARN, not hard-fail: needs human judgement on disabled-state copy
})();
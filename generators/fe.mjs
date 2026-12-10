// Read and write files on Home Assistant through the File editor add-on (core_configurator), via ingress.
// usage: node fe.mjs get <path> | node fe.mjs list <dir> | node fe.mjs save <path> <local file>
//        node fe.mjs mkdir <parent dir> <name>
// Environment: HA_URL (for example http://homeassistant.local:8123) and HA_TOKEN_FILE (file holding a
// long-lived access token of an administrator). Needs Node 22 or later (built-in WebSocket).
import { readFileSync } from 'node:fs';

function env(name) {
  const v = process.env[name];
  if (!v) { console.error(`${name} is not set`); process.exit(2); }
  return v;
}
const token = readFileSync(env('HA_TOKEN_FILE'), 'utf8').trim();
const BASE = env('HA_URL').replace(/\/$/, '');
function ws(msgs) { return new Promise((res, rej) => { const s = new WebSocket(BASE.replace(/^http/, 'ws') + '/api/websocket'); let id = 0; const out = [];
  s.onmessage = e => { const m = JSON.parse(e.data);
    if (m.type === 'auth_required') s.send(JSON.stringify({ type: 'auth', access_token: token }));
    else if (m.type === 'auth_invalid') rej(new Error('auth_invalid'));
    else if (m.type === 'auth_ok') msgs.forEach(x => s.send(JSON.stringify({ ...x, id: ++id })));
    else if (m.type === 'result') { out[m.id - 1] = m; if (out.filter(Boolean).length === msgs.length) { s.close(); res(out); } } };
  s.onerror = rej; }); }
// An ingress session and the ingress path of the add-on, both asked from the Supervisor.
const [r1, r2] = await ws([{ type: 'supervisor/api', endpoint: '/ingress/session', method: 'post' }, { type: 'supervisor/api', endpoint: '/addons/core_configurator/info', method: 'get' }]);
if (!r1.success || !r2.success) { console.error(JSON.stringify([r1, r2])); process.exit(1); }
const session = r1.result.session, entry = r2.result.ingress_entry;
const H = { Cookie: 'ingress_session=' + session, Authorization: 'Bearer ' + token };
const FORM = { ...H, 'Content-Type': 'application/x-www-form-urlencoded' };
const [cmd, p, local] = process.argv.slice(2);
let r;
if (cmd === 'get') r = await fetch(`${BASE}${entry}/api/file?filename=${encodeURI(p)}`, { headers: H });
else if (cmd === 'list') r = await fetch(`${BASE}${entry}/api/listdir?path=${encodeURI(p)}`, { headers: H });
else if (cmd === 'mkdir') r = await fetch(`${BASE}${entry}/api/newfolder`, { method: 'POST', headers: FORM, body: new URLSearchParams({ path: p, name: local }) });
else if (cmd === 'save') r = await fetch(`${BASE}${entry}/api/save`, { method: 'POST', headers: FORM, body: new URLSearchParams({ filename: p, text: readFileSync(local, 'utf8') }) });
else { console.error('usage: node fe.mjs get <path> | list <dir> | save <path> <local file> | mkdir <parent dir> <name>'); process.exit(2); }
// get: raw content on stdout (can be redirected to a file), HTTP status on stderr.
const body = await r.text();
if (cmd === 'get') { console.error(r.status); process.stdout.write(body); if (!r.ok) process.exit(1); }
else { console.log(r.status, body.slice(0, 4000)); if (!r.ok) process.exit(1); }

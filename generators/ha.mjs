// Small Home Assistant WebSocket client.
// usage: node ha.mjs '<json message>' ['<json message>' ...]  -> prints the result (an array if several messages)
// Environment: HA_URL (for example http://homeassistant.local:8123) and HA_TOKEN_FILE (file holding a
// long-lived access token). Needs Node 22 or later (built-in WebSocket).
import { readFileSync } from 'node:fs';

function env(name) {
  const v = process.env[name];
  if (!v) { console.error(`${name} is not set`); process.exit(2); }
  return v;
}
const token = readFileSync(env('HA_TOKEN_FILE'), 'utf8').trim();
const url = env('HA_URL').replace(/\/$/, '').replace(/^http/, 'ws') + '/api/websocket';
const msgs = process.argv.slice(2).map(s => JSON.parse(s));
const ws = new WebSocket(url);
let id = 0; const pending = new Map(); const out = [];
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.type === 'auth_required') ws.send(JSON.stringify({ type: 'auth', access_token: token }));
  else if (m.type === 'auth_invalid') { console.error('auth_invalid'); process.exit(2); }
  else if (m.type === 'auth_ok') { for (const x of msgs) { const i = ++id; pending.set(i, true); ws.send(JSON.stringify({ ...x, id: i })); } if (!msgs.length) ws.close(); }
  else if (m.type === 'result') { out[m.id - 1] = m.success ? m.result : { error: m.error }; pending.delete(m.id); if (!pending.size) { console.log(JSON.stringify(msgs.length === 1 ? out[0] : out)); ws.close(); } }
};
ws.onerror = e => { console.error('ws error', e.message); process.exit(1); };

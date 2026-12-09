/**
 * maison-plan-card — plan 2D de l'appartement avec occupation par piece.
 *
 * Tout est en metres dans un repere plan : x vers la droite, y vers le bas.
 * Config (YAML) :
 *   rooms:   [{ id, name, shape: [[x,y],...], label: [x,y], outdoor?, presence?: [binary_sensor],
 *               lights?: [light|switch], bulb?: [x,y], info?: [sensor], tap?: entity_id }]
 *            bulb = position de la lampe : petit rond gris (fixe). Piece occupee = fond colore + points des
 *            personnes ; plus de badge de comptage depuis la 1.7.1
 *   closets: [[[x,y],...], ...]             rangements (armoire dans un mur) : trait fin, fond grise, pas une piece
 *   walls:   [[[x,y],[x,y],...], ...]          polylignes (portes = trous)
 *   dividers:[[[x,y],[x,y]], ...]             separations ouvertes (pointilles), ex. cuisine ouverte
 *   radars:  [{ prefix, name, pos: [x,y], heading: deg (0 = +x, 90 = +y), flip_x?, scale?, marker?: [x,y],
 *               fov?: deg, range?: m, max_targets?, target_x?, target_y? }]
 *            target_x / target_y : modele d'entity_id des cibles avec `{i}` (defaut `sensor.<prefix>_target_{i}_x|y`),
 *            pour un radar ESPHome LD2450 : `sensor.radar_couloir_cible_{i}_x`
 *            pos/heading = origine de calcul des cibles (issue du calage) ; marker = position dessinee du boitier ;
 *            scale = correction de la profondeur, scale_lateral = correction du lateral (defaut : scale) ;
 *            les FP2 cales ici : profondeur ~x1.0, lateral ~x0.89 (angles surestimes)
 *            presence? : binary_sensor du boitier (defaut binary_sensor.<prefix>_presence) : rond plein s'il detecte
 *   nodes:   [{ name, pos: [x,y], entity?, distance?, heading?, max? }]
 *            capteurs : sans entity = a venir (pointilles) ; avec entity (binary_sensor de presence) = installe,
 *            plein quand il detecte. distance (sensor en cm, radar LD2410 sans X/Y) + heading (deg) : dessine la
 *            personne a cette distance dans l'axe du capteur (max : plafond en m), tant que entity est a `on`
 *   show_fov, show_nodes, show_raw (debug : cibles par radar sans fusion)
 *   keep_outside (debug) : afficher aussi les cibles hors des pieces interieures (reflets derriere les murs,
 *                          dans la baie vitree du balcon)
 *   keep_inactive (debug) : afficher aussi les pistes perdues (actif = 0) que le radar envoie encore
 *   merge_distance: m (fusion des cibles vues par 2 radars, defaut 0.7)
 */
const VERSION = '1.7.1';

const pointInPoly = (p, poly) => {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > p[1]) !== (yj > p[1]) && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
};
const centroid = poly => {
  const n = poly.length;
  return [poly.reduce((s, p) => s + p[0], 0) / n, poly.reduce((s, p) => s + p[1], 0) / n];
};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

class MaisonPlanCard extends HTMLElement {
  setConfig(config) {
    if (!Array.isArray(config.rooms) || !config.rooms.length) throw new Error('maison-plan-card : "rooms" est obligatoire');
    this._config = { merge_distance: 0.7, show_fov: false, show_nodes: true, show_raw: false, radars: [], walls: [], dividers: [], closets: [], nodes: [], ...config };
    this._watched = null;
    this._built = false;
    if (this._hass) this._render(true);
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    const ids = this._watchedIds();
    const changed = !this._last || ids.some(id => this._last[id] !== hass.states[id]);
    if (!changed) return;
    this._last = Object.fromEntries(ids.map(id => [id, hass.states[id]]));
    this._render(false);
  }

  getCardSize() { return 7; }
  getGridOptions() { return { columns: 'full', min_columns: 6, rows: 'auto' }; }

  _watchedIds() {
    if (this._watched) return this._watched;
    const c = this._config, ids = new Set();
    c.rooms.forEach(r => [...(r.presence || []), ...(r.lights || []), ...(r.info || [])].forEach(e => ids.add(e)));
    (c.nodes || []).forEach(nd => { if (nd.entity) ids.add(nd.entity); if (nd.distance) ids.add(nd.distance); });
    c.radars.forEach(rd => ids.add(rd.presence || `binary_sensor.${rd.prefix}_presence`));
    c.radars.forEach(rd => {
      const n = rd.max_targets || 5;
      ids.add(`sensor.${rd.prefix}_target_count`);
      ids.add(`sensor.${rd.prefix}_targets`);
      for (let i = 1; i <= n; i++) { ids.add(this._tid(rd, i, 'x')); ids.add(this._tid(rd, i, 'y')); }
    });
    (c.persons || []).forEach(p => ids.add(p));
    return (this._watched = [...ids]);
  }

  _tid(rd, i, axis) { return (rd[`target_${axis}`] || `sensor.${rd.prefix}_target_{i}_${axis}`).replace('{i}', i); }
  _num(id) { const s = this._hass.states[id]; const v = s ? parseFloat(s.state) : NaN; return Number.isFinite(v) ? v : null; }
  _on(id) { const s = this._hass.states[id]; return !!s && s.state === 'on'; }

  /**
   * Coordonnees brutes (mm) des cibles d'un radar. Source principale : `sensor.<prefix>_targets`, liste
   * compacte en base64 mise a jour d'un bloc : [nombre][14 octets par cible : id, x, y, z, vitesse, snr,
   * classe, posture, actif], int16 big-endian en cm. Repli : slots `target_N_x|y` non nuls (le firmware
   * ne compacte pas les slots : une cible unique peut etre dans le slot 2).
   * Une piste perdue reste envoyee avec actif = 0 jusqu'a son expiration (fantome a l'endroit ou la personne
   * est sortie du champ) : ignoree, sauf `keep_inactive: true` (diagnostic).
   */
  _rawTargets(rd) {
    const packed = this._hass.states[`sensor.${rd.prefix}_targets`];
    if (packed && packed.state && !['unknown', 'unavailable'].includes(packed.state)) {
      try {
        const bin = atob(packed.state), b = Uint8Array.from(bin, ch => ch.charCodeAt(0));
        const i16 = o => { const v = (b[o] << 8) | b[o + 1]; return v > 32767 ? v - 65536 : v; };
        const out = [];
        for (let i = 0; i < b[0]; i++) {
          const o = 1 + i * 14;
          if (o + 14 > b.length) break;
          if (b[o + 13] === 0 && !this._config.keep_inactive) continue;
          out.push([i16(o + 1) * 10, i16(o + 3) * 10]);
        }
        return out;
      } catch (e) { /* repli sur les slots */ }
    }
    const out = [];
    for (let i = 1; i <= (rd.max_targets || 5); i++) {
      const lx = this._num(this._tid(rd, i, 'x')), ly = this._num(this._tid(rd, i, 'y'));
      if (lx !== null && ly !== null && !(lx === 0 && ly === 0)) out.push([lx, ly]);
    }
    return out;
  }

  /** Cibles d'un radar projetees dans le repere du plan. */
  _radarTargets(rd) {
    const a = ((rd.heading || 0) * Math.PI) / 180;
    const fwd = [Math.cos(a), Math.sin(a)], right = [-Math.sin(a), Math.cos(a)];
    const sx = rd.flip_x ? -1 : 1, kd = (rd.scale || 1) / 1000, kl = (rd.scale_lateral ?? rd.scale ?? 1) / 1000;
    return this._rawTargets(rd).filter(([lx, ly]) => !(lx === 0 && ly === 0)).map(([lx, ly]) => {
      const x = sx * lx * kl, y = ly * kd;
      return { radar: rd.prefix, p: [rd.pos[0] + fwd[0] * y + right[0] * x, rd.pos[1] + fwd[1] * y + right[1] * x] };
    });
  }

  /** Capteurs sans X/Y (LD2410) : une personne a `distance` cm dans l'axe du capteur, tant qu'il detecte. */
  _nodeTargets() {
    return this._config.nodes.filter(nd => nd.entity && nd.distance && this._on(nd.entity)).map(nd => {
      const cm = this._num(nd.distance), a = ((nd.heading || 0) * Math.PI) / 180;
      const d = Math.min(Math.max((cm ?? 0) / 100, 0.3), nd.max || 3);
      return { radar: nd.entity, p: [nd.pos[0] + Math.cos(a) * d, nd.pos[1] + Math.sin(a) * d] };
    });
  }

  /** Fusion simple : une cible vue par deux radars a moins de merge_distance = une personne. */
  _fused(all) {
    const d = this._config.merge_distance, res = [];
    all.forEach(t => {
      const hit = res.find(r => r.radars.indexOf(t.radar) === -1 && Math.hypot(r.p[0] - t.p[0], r.p[1] - t.p[1]) < d);
      if (hit) { hit.p = [(hit.p[0] + t.p[0]) / 2, (hit.p[1] + t.p[1]) / 2]; hit.radars.push(t.radar); }
      else res.push({ p: [...t.p], radars: [t.radar] });
    });
    return res;
  }

  _bounds() {
    const pts = [...this._config.rooms.flatMap(r => r.shape), ...this._config.walls.flat()];
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]), pad = 0.5;
    return [Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) - Math.min(...xs) + 2 * pad, Math.max(...ys) - Math.min(...ys) + 2 * pad];
  }

  _build() {
    const c = this._config, [bx, by, bw, bh] = this._bounds();
    const pts = poly => poly.map(p => p.join(',')).join(' ');
    const fov = c.radars.map(rd => {
      const half = ((rd.fov || 120) / 2) * Math.PI / 180, h = (rd.heading || 0) * Math.PI / 180, R = rd.range || 6;
      const p1 = [rd.pos[0] + R * Math.cos(h - half), rd.pos[1] + R * Math.sin(h - half)];
      const p2 = [rd.pos[0] + R * Math.cos(h + half), rd.pos[1] + R * Math.sin(h + half)];
      return `<path class="fov" d="M${rd.pos} L${p1} A${R},${R} 0 0 1 ${p2} Z"/>`;
    }).join('');
    const indoor = c.rooms.filter(r => !r.outdoor);
    this.innerHTML = `
      <ha-card>
        <style>
          .mp-wrap { padding: 12px 12px 8px; }
          .mp-head { display:flex; align-items:center; justify-content:space-between; gap:12px; padding: 4px 4px 10px; }
          .mp-title { font-size: 16px; font-weight: 500; color: var(--primary-text-color); }
          .mp-total { font-size: 13px; color: var(--secondary-text-color); }
          .mp-persons { display:flex; gap:6px; flex-wrap:wrap; }
          .mp-chip { display:flex; align-items:center; gap:6px; padding:3px 10px 3px 3px; border-radius:999px; font-size:12px;
                     background: var(--secondary-background-color); color: var(--secondary-text-color); cursor:pointer; }
          .mp-chip .av { width:22px; height:22px; border-radius:50%; display:grid; place-items:center; font-size:11px; font-weight:500;
                         background: var(--divider-color); color: var(--primary-text-color); background-size:cover; }
          .mp-chip.home .av { box-shadow: 0 0 0 2px var(--success-color, #43a047); }
          svg { width:100%; height:auto; display:block; touch-action: manipulation; }
          .room { fill: var(--secondary-background-color); fill-opacity: .55; transition: fill .4s, fill-opacity .4s; cursor:pointer; }
          .room.outdoor { fill: none; stroke: var(--divider-color); stroke-width: .04; stroke-dasharray: .15 .12; }
          .room.occ { fill: var(--primary-color); fill-opacity: .16; }
          .glow { fill: #ffb74d; opacity: 0; transition: opacity .6s; pointer-events:none; }
          .wall { fill:none; stroke: var(--primary-text-color); stroke-opacity:1; stroke-width:.11; stroke-linecap:square; stroke-linejoin:miter; }
          .closet { fill: var(--primary-text-color); fill-opacity:.08; stroke: var(--primary-text-color); stroke-opacity:.55; stroke-width:.025; pointer-events:none; }
          .bulb { fill: none; stroke: var(--secondary-text-color); stroke-opacity:.7; stroke-width:.03; pointer-events:none; }
          .div { fill:none; stroke: var(--primary-text-color); stroke-opacity:.35; stroke-width:.03; stroke-dasharray:.12 .1; }
          .lbl { font-size:.34px; font-weight:500; fill: var(--primary-text-color); text-anchor:middle; pointer-events:none; }
          .sub { font-size:.24px; fill: var(--secondary-text-color); text-anchor:middle; pointer-events:none; }
          .tgt { transition: transform .9s cubic-bezier(.4,0,.2,1), opacity .4s; pointer-events:none; }
          .tgt .halo { fill: var(--primary-color); opacity:.22; }
          .tgt .dot { fill: var(--primary-color); stroke: var(--card-background-color, #fff); stroke-width:.04; }
          .tgt.raw .dot { fill: var(--warning-color, #ff9800); }
          .radar { fill: var(--card-background-color, #fff); stroke: var(--primary-color); stroke-width:.04; transition: fill .3s; }
          .radar.on { fill: var(--primary-color); }
          .node { fill: none; stroke: var(--secondary-text-color); stroke-width:.03; stroke-dasharray:.06 .05; }
          .node.live { fill: var(--card-background-color, #fff); stroke: var(--primary-color); stroke-width:.04; stroke-dasharray:none; transition: fill .3s; }
          .node.live.on { fill: var(--primary-color); }
          .fov { fill: var(--primary-color); fill-opacity:.05; stroke: var(--primary-color); stroke-opacity:.25; stroke-width:.02; pointer-events:none; }
          @media (prefers-reduced-motion: reduce) { .tgt, .room, .glow { transition: none; } }
        </style>
        <div class="mp-wrap">
          <div class="mp-head">
            <div><div class="mp-title">${esc(c.title || 'Maison')}</div><div class="mp-total" id="total"></div></div>
            <div class="mp-persons" id="persons"></div>
          </div>
          <svg viewBox="${bx} ${by} ${bw} ${bh}" role="img" aria-label="Plan de l'appartement">
            <defs><clipPath id="inside">${indoor.map(r => `<polygon points="${pts(r.shape)}"/>`).join('')}</clipPath></defs>
            ${c.rooms.map(r => `<polygon class="room${r.outdoor ? ' outdoor' : ''}" data-room="${r.id}" points="${pts(r.shape)}"/>`).join('')}
            ${c.rooms.map(r => `<polygon class="glow" data-glow="${r.id}" points="${pts(r.shape)}"/>`).join('')}
            ${c.show_fov ? `<g clip-path="url(#inside)">${fov}</g>` : ''}
            ${c.closets.map(s => `<polygon class="closet" points="${pts(s)}"/>`).join('')}
            ${c.dividers.map(w => `<polyline class="div" points="${pts(w)}"/>`).join('')}
            ${c.walls.map(w => `<polyline class="wall" points="${pts(w)}"/>`).join('')}
            ${c.rooms.map(r => { const [lx, ly] = r.label || centroid(r.shape); return `
              <text class="lbl" x="${lx}" y="${ly}">${esc(r.name)}</text>
              <text class="sub" data-sub="${r.id}" x="${lx}" y="${ly + 0.36}"></text>`; }).join('')}
            ${c.rooms.filter(r => r.bulb).map(r => `<circle class="bulb" cx="${r.bulb[0]}" cy="${r.bulb[1]}" r=".13"><title>${esc((r.lights || [])[0] || r.name)}</title></circle>`).join('')}
            ${c.show_nodes ? c.nodes.map((nd, i) => nd.entity
              ? `<circle class="node live" data-node="${i}" cx="${nd.pos[0]}" cy="${nd.pos[1]}" r=".1"><title>${esc(nd.name)}</title></circle>`
              : `<circle class="node" cx="${nd.pos[0]}" cy="${nd.pos[1]}" r=".1"><title>${esc(nd.name)} (à venir)</title></circle>`).join('') : ''}
            ${c.radars.map((rd, i) => `<circle class="radar" data-radar="${i}" cx="${(rd.marker || rd.pos)[0]}" cy="${(rd.marker || rd.pos)[1]}" r=".11"><title>${esc(rd.name || rd.prefix)}</title></circle>`).join('')}
            <g id="targets"></g>
          </svg>
        </div>
      </ha-card>`;
    this.querySelectorAll('[data-room]').forEach(el => el.addEventListener('click', () => this._tap(el.dataset.room)));
    this._built = true;
  }

  _tap(id) {
    const r = this._config.rooms.find(x => x.id === id);
    const entityId = r.tap || (r.lights || [])[0] || (r.presence || [])[0] || (r.info || [])[0];
    if (!entityId) return;
    this.dispatchEvent(new CustomEvent('hass-more-info', { detail: { entityId }, bubbles: true, composed: true }));
  }

  _render(force) {
    if (!this._hass) return;
    if (!this._built || force) this._build();
    const c = this._config, h = this._hass;

    // Radars interieurs : une cible dans un espace exterieur (balcon) est un reflet dans la baie vitree.
    const inAnyRoom = t => c.rooms.some(r => !r.outdoor && pointInPoly(t.p, r.shape));
    const raw = [...c.radars.flatMap(rd => this._radarTargets(rd)), ...this._nodeTargets()].filter(t => c.keep_outside || inAnyRoom(t));
    const fused = this._fused(raw);
    const shown = c.show_raw ? raw.map(t => ({ ...t, raw: true })) : fused;

    c.nodes.forEach((nd, i) => { const el = nd.entity && this.querySelector(`[data-node="${i}"]`); if (el) el.classList.toggle('on', this._on(nd.entity)); });
    c.radars.forEach((rd, i) => { const el = this.querySelector(`[data-radar="${i}"]`); if (el) el.classList.toggle('on', this._on(rd.presence || `binary_sensor.${rd.prefix}_presence`)); });

    let total = 0;
    c.rooms.forEach(r => {
      const n = fused.filter(t => pointInPoly(t.p, r.shape)).length;
      const pres = (r.presence || []).some(e => this._on(e));
      const occupied = n > 0 || pres;
      total += n || (pres ? 1 : 0);
      this.querySelector(`[data-room="${r.id}"]`).classList.toggle('occ', occupied);
      const lit = (r.lights || []).filter(e => this._on(e));
      const bri = lit.reduce((m, e) => Math.max(m, (h.states[e].attributes.brightness ?? 255) / 255), 0);
      this.querySelector(`[data-glow="${r.id}"]`).style.opacity = lit.length ? (0.12 + 0.2 * bri).toFixed(2) : 0;
      const sub = (r.info || []).map(e => {
        const s = h.states[e]; if (!s || isNaN(parseFloat(s.state))) return null;
        const v = parseFloat(s.state), u = s.attributes.unit_of_measurement || '';
        return `${u === '%' ? Math.round(v) : v.toFixed(1)}${u === '°C' ? '°' : ' ' + u}`;
      }).filter(Boolean).join(' · ');
      this.querySelector(`[data-sub="${r.id}"]`).textContent = sub;
    });

    const g = this.querySelector('#targets');
    while (g.children.length < shown.length) {
      g.insertAdjacentHTML('beforeend', '<g class="tgt"><circle class="halo" r=".32"/><circle class="dot" r=".13"/></g>');
    }
    [...g.children].forEach((el, i) => {
      const t = shown[i];
      el.style.opacity = t ? 1 : 0;
      el.classList.toggle('raw', !!(t && t.raw));
      if (t) el.style.transform = `translate(${t.p[0]}px, ${t.p[1]}px)`;
    });

    this.querySelector('#total').textContent = total === 0 ? 'Personne détectée' : `${total} personne${total > 1 ? 's' : ''} détectée${total > 1 ? 's' : ''}`;
    this.querySelector('#persons').innerHTML = (c.persons || []).map(p => {
      const s = h.states[p]; if (!s) return '';
      const name = s.attributes.friendly_name || p, pic = s.attributes.entity_picture;
      const home = s.state === 'home';
      return `<div class="mp-chip${home ? ' home' : ''}" data-person="${p}">
        <div class="av" style="${pic ? `background-image:url('${esc(pic)}')` : ''}">${pic ? '' : esc(name[0])}</div>${esc(name)} · ${home ? 'ici' : s.state === 'not_home' ? 'absent' : s.state === 'unknown' ? 'inconnu' : esc(s.state)}</div>`;
    }).join('');
    this.querySelectorAll('[data-person]').forEach(el => el.addEventListener('click', () =>
      this.dispatchEvent(new CustomEvent('hass-more-info', { detail: { entityId: el.dataset.person }, bubbles: true, composed: true }))));
  }
}

customElements.define('maison-plan-card', MaisonPlanCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: 'maison-plan-card', name: 'Plan de la maison', description: 'Plan 2D avec occupation par piece et cibles radar en direct' });
console.info(`%c maison-plan-card %c ${VERSION} `, 'background:#03a9f4;color:#fff', 'background:#444;color:#fff');

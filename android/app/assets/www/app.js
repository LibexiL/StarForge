'use strict';
window.SF = (() => {
  const $ = s => document.querySelector(s), page = $('#page'), sheet = $('#sheet'), box = $('#sheet section');
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const TABS = [['Tonight', '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5z"/>'], ['Satellites', '<path d="M9 15l6-6M4 9l5-5 4 4-5 5zM11 16l5-5 4 4-5 5zM4 16a4 4 0 0 0 4 4"/>'],
    ['Aurora', '<path d="M4 20c0-7 3-7 3-15M10.500 20c0-7 3-7 3-16M17 20c0-7 3-7 3-14"/>'], ['Meteors', '<path d="M10 14l10-10M14 4l-4 4M20 10l-4 4"/><circle cx="7" cy="17" r="3"/>'],
    ['Launches', '<path d="M12 3c4 3 4.500 8 3 13H9C7.500 11 8 6 12 3zM9 12l-3 4v3l3-3M15 12l3 4v3l-3-3M12 19v2"/>']];
  const SKY = { clear: 'Clear', partly: 'Some cloud', cloudy: 'Cloudy', unknown: 'No forecast yet' };
  let S = { settings: {}, sky: null }, tab = +location.hash.slice(1) || 0, pick = 0, choice = null, sheetName = '';
  const tag = (text, sky) => `<span class="tag" style="--t:var(--${sky})">${esc(text)}</span>`;
  const save = o => { Object.assign(S.settings, o); Android.save(JSON.stringify(o)); };

  // ---- pages ----
  const card = (kind, when, sub, title, detail, tags = '', attr = '') =>
    `<${attr ? 'button' : 'div'} class="card" ${attr} style="--c:var(--${kind})"><i></i><div><small class="when">${esc(when)} · ${esc(sub)}</small><b>${esc(title)}</b><small>${esc(detail)}</small>${tags ? `<div class="tags">${tags}</div>` : ''}</div></${attr ? 'button' : 'div'}>`;
  const KIND = { satellite: 1, aurora: 2, meteor: 3, launch: 4 };
  const event = e => card(e.kind, e.time, e.sub, e.title, e.detail, e.sky ? tag(SKY[e.sky], e.sky) : '', `data-go="${KIND[e.kind]}"`);
  const pages = [
    k => `<h2>${esc(k.verdict)}</h2><p>${esc(k.line)}</p>${k.strip ? '<canvas id="strip" role="img" aria-label="Tonight\'s clouds, Moon and events"></canvas>' : ''}` +
      (S.notify === false ? '<div class="card"><div><b>Notifications are off</b><small>StarGazer can\'t tell you when something\'s up.</small><div class="tags"><button class="soft" data-do="notify">Turn on</button></div></div></div>' : '') +
      k.tonight.map(event).join('') + (k.facts ? `<p class="small">${esc(k.facts)} Grey is cloud: the lower it hangs, the more there is. The dashed line is the Moon.</p>` : '') +
      (k.soon.length ? '<h3>Coming up</h3>' + k.soon.map(event).join('') : '') + `<p class="small">${esc(S.status)}</p>`,
    k => { const p = k.passes[pick = Math.min(pick, Math.max(0, k.passes.length - 1))];
      return `<h2>Passes you can see this week</h2><p>${k.passes.length ? `At least ${k.minAlt}° up, in sunlight, with a dark sky below.` : 'None right now. They come in runs of a week or two, so check back soon.'}</p>` +
        (p ? `<div class="panel"><b>${esc(p.name)}, ${esc(p.day)}</b><canvas id="dome" style="height:300px" role="img" aria-label="${esc(p.where)}"></canvas><p class="small" style="margin:6px 0 0">${esc(p.where)} Hold this over your head with N facing north: the edge is the horizon and the middle is straight up.</p>${pick === 0 ? '<button class="go" data-find="pass" style="margin-top:12px;width:100%">Point me to it</button>' : ''}</div>` : '') +
        k.passes.map((q, i) => card('satellite', q.day, q.time, q.name, q.detail, tag(SKY[q.sky] + (q.cloud == null ? '' : ` ${q.cloud}%`), q.sky), `data-pass="${i}"`).replace('class="card"', `class="card${i === pick ? ' on' : ''}"`)).join(''); },
    k => { const a = k.aurora, n = (v, t) => `<div><b>${esc(v ?? '–')}</b>${t}</div>`;
      return `<h2>${esc(a.head)}</h2><p>${esc(a.sub)}</p><div class="nums">${n(a.kp, 'Kp right now')}${n(a.need, 'Kp you need')}${n(a.near == null ? null : a.near + '%', 'Chance within sight')}${n(a.over == null ? null : a.over + '%', 'Chance overhead')}</div>` +
        (a.slots.length ? '<div class="panel"><b>Kp, yesterday onward</b><canvas id="kp" style="height:210px;margin-top:8px" role="img" aria-label="Kp forecast chart"></canvas></div>' : '') +
        '<p class="small">Kp measures how stirred up the Earth\'s magnetic field is, from 0 to 9. "Within sight" is NOAA\'s model for the sky up to 700 km from you, because aurora that far off still shows low on the horizon.</p>'; },
    k => '<h2>Meteor showers</h2><p>Rates are for a dark spot with a clear sky, and already count the Moon. Near a city you\'ll see far fewer.</p>' +
      k.meteors.map(m => card('meteor', m.when, m.sub, m.name, m.detail, m.rate ? tag(`up to ${m.rate} an hour`, ['cloudy', 'partly', 'clear'][m.level]) : '')).join(''),
    k => '<h2>Upcoming launches</h2><p>"In sight" means close enough to spot from your place if the sky is clear.</p>' +
      (k.launches.map(l => card('launch', l.day + (l.time ? ' ' + l.time : ''), l.sub, l.name, l.detail, (l.inSight ? tag('In sight' + (l.cloud == null ? '' : `, ${l.cloud}% cloud`), l.sky) : '') + tag(l.status || '?', l.go ? 'clear' : 'cloudy'))).join('') || '<p>Waiting for the launch list.</p>')];

  const setup = () => `<h2>Where do you watch the sky?</h2><p>StarGazer works out passes, darkness and cloud for this spot. It's only sent to the weather service, to get your cloud forecast.</p>${finder()}`;
  const finder = () => '<input type="search" id="find" enterkeyhint="search" autocomplete="off" placeholder="Town, postcode or 40.71, -74.01" aria-label="Search for a place"><div class="found" id="found"></div><div style="margin:12px 0"><button class="soft" data-do="locate">Use my location</button></div>';

  let drawn = '';
  function render() {
    const ready = S.settings.lat != null, k = S.sky;
    $('#tabs').hidden = $('#gear').hidden = !ready; $('#aim').hidden = !ready || !k;
    $('#tabs').innerHTML = TABS.map(([n, i], j) => `<button data-tab="${j}" ${j === tab ? 'aria-current="page"' : ''}><svg viewBox="0 0 24 24" aria-hidden="true">${i}</svg>${n}</button>`).join('');
    const kind = ready ? k ? 't' + tab : 'wait' : 'setup';
    const html = !ready ? setup() : !k ? '<h2>Getting your sky ready…</h2>' : pages[tab](k);
    if (!(kind === 'setup' && drawn === 'setup')) { // don't wipe a search in progress
      const keep = kind === drawn ? page.scrollTop : 0;
      page.innerHTML = html; page.scrollTop = keep; drawn = kind;
    }
    if (k && ready) charts(k);
    look(); update();
  }
  function look() { const s = S.settings; Scenes.set(Scenes.NAMES[s.scene] ? s.scene : Scenes.FOR_TAB[S.settings.lat == null ? 0 : tab], s.motion !== false); }
  function update() {
    const u = S.update, el = $('#update');
    el.hidden = !u;
    if (!u) return;
    const busy = u.stage === 'downloading' || u.stage === 'installing';
    el.innerHTML = `<div>StarGazer ${esc(u.version)} is out<small>${esc(u.stage === 'downloading' ? `Downloading, ${u.progress}%` : busy ? 'Installing…' : u.problem || 'Free, from GitHub')}</small></div>${busy ? '' : '<button class="go" data-do="update">Update</button>'}`;
  }

  // ---- charts ----
  function canvas(id) { const c = $(id); if (!c) return null; const w = c.clientWidth, h = c.clientHeight, d = Math.min(3, devicePixelRatio || 1); c.width = w * d; c.height = h * d; const x = c.getContext('2d'); x.scale(d, d); x.font = '12px Nunito'; x.textBaseline = 'middle'; return [x, w, h]; }
  const css = n => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
  const STOPS = [[-18, [10, 14, 36]], [-12, [21, 27, 71]], [-6, [58, 58, 134]], [-1, [196, 104, 95]], [3, [232, 165, 106]]];
  const tone = a => { if (a <= -18) return STOPS[0][1]; for (let i = 1; i < 5; i++) if (a <= STOPS[i][0]) { const [p, q] = [STOPS[i - 1], STOPS[i]], f = (a - p[0]) / (q[0] - p[0]); return p[1].map((v, j) => Math.round(v + (q[1][j] - v) * f)); } return STOPS[4][1]; };
  function charts(k) {
    let c;
    if (k.strip && (c = canvas('#strip'))) strip(...c, k.strip);
    if (k.passes[pick] && (c = canvas('#dome'))) dome(...c, k.passes[pick]);
    if ((c = canvas('#kp'))) kp(...c, k.aurora);
  }
  function strip(x, w, H, s) {
    const h = H - 22, n = s.moon.length - 1;
    x.fillStyle = 'rgba(20,18,43,.55)'; x.fillRect(0, 0, w, H);
    let g = x.createLinearGradient(0, 0, w, 0); s.sun.forEach((a, i) => g.addColorStop(i / 40, `rgb(${tone(a)})`)); x.fillStyle = g; x.fillRect(0, 0, w, h);
    let r = 7; const rnd = () => (r = r * 16807 % 2147483647) / 2147483647;
    for (let i = 0; i < 90; i++) { const a = rnd(), b = rnd() ** 1.3, q = rnd(), dark = Math.max(0, Math.min(1, (-s.sun[Math.floor(a * 40)] - 7) / 8)); x.fillStyle = `rgba(255,255,255,${dark * (.35 + q * .5)})`; x.beginPath(); x.arc(a * w, b * (h - 50), .6 + q * .6, 0, 7); x.fill(); }
    const base = h - 42; let best = null, on = false;
    x.beginPath(); s.moon.forEach((a, i) => { if (a <= 0) { on = false; return; } const p = [i / n * w, base - (base - 18) * Math.min(a, 90) / 90]; on ? x.lineTo(...p) : x.moveTo(...p); on = true; if (!best || a > best[0]) best = [a, p]; });
    x.setLineDash([4, 4]); x.strokeStyle = 'rgba(255,244,214,.45)'; x.lineWidth = 1.3; x.stroke(); x.setLineDash([]);
    if (s.clouds && s.clouds.some(v => v != null)) {
      x.beginPath(); let first = null, end = 0; s.clouds.forEach((v, i) => { if (v == null) return; const px = i / n * w; if (first == null) { first = px; x.moveTo(px, -2); } x.lineTo(px, v / 100 * base); end = px; }); x.lineTo(end, -2);
      g = x.createLinearGradient(0, 0, 0, base); g.addColorStop(0, 'rgba(190,182,214,.66)'); g.addColorStop(1, 'rgba(164,156,200,.42)'); x.fillStyle = g; x.fill();
    }
    if (best) {
      const [px, py] = best[1], q = 8, f = 1 - 2 * s.lit;
      g = x.createRadialGradient(px, py, 0, px, py, 26); g.addColorStop(0, `rgba(255,244,214,${.43 * s.lit})`); g.addColorStop(1, 'rgba(255,244,214,0)'); x.fillStyle = g; x.fillRect(px - 26, py - 26, 52, 52);
      x.fillStyle = '#3b4170'; x.beginPath(); x.arc(px, py, q, 0, 7); x.fill();
      x.save(); x.translate(px, py); if (!s.waxing) x.scale(-1, 1); x.fillStyle = '#fff4d6'; x.beginPath(); x.arc(0, 0, q, -Math.PI / 2, Math.PI / 2); x.ellipse(0, 0, Math.abs(f) * q, q, 0, Math.PI / 2, -Math.PI / 2, f > 0); x.fill(); x.restore();
    }
    x.fillStyle = 'rgba(12,10,30,.74)'; x.fillRect(0, h - 34, w, 34);
    for (const e of s.events) {
      const a = Math.max(4, e.a * w), b = Math.min(w - 4, e.b * w), col = css(e.kind);
      if (b - a > 14) { x.globalAlpha = e.sky === 'cloudy' ? .3 : .55; x.fillStyle = col; x.beginPath(); x.roundRect(a, e.kind === 'meteor' ? h - 13 : h - 25, b - a, 8, 4); x.fill(); x.globalAlpha = 1; }
      else { x.beginPath(); x.arc(Math.min(Math.max((a + b) / 2, 8), w - 8), h - 21, 5.5, 0, 7); x.fillStyle = e.sky === 'cloudy' ? '#0b0b0c' : col; x.fill(); x.strokeStyle = col; x.lineWidth = 1.8; x.stroke(); }
    }
    if (s.now > 0 && s.now < 1) { x.strokeStyle = css('accent-text'); x.lineWidth = 2; x.beginPath(); x.moveTo(s.now * w, 0); x.lineTo(s.now * w, h); x.stroke(); }
    x.fillStyle = css('muted'); x.textAlign = 'center'; const every = [1, 2, 3, 4, 6].find(e => w / (s.hours.length / e) > 50) || 6;
    for (const [p, hr, t] of s.hours) if (hr % every === 0 && p * w > 22 && p * w < w - 22) x.fillText(t, p * w, H - 10);
  }
  function dome(x, w, h, p) {
    const cx = w / 2, cy = h / 2, r = Math.min(w, h) / 2 - 22, at = (alt, az) => { const d = r * (90 - alt) / 90, a = az * Math.PI / 180; return [cx - d * Math.sin(a), cy - d * Math.cos(a)]; };
    const g = x.createRadialGradient(cx, cy, 0, cx, cy, r); g.addColorStop(0, '#100e28'); g.addColorStop(.75, '#1f1b4a'); g.addColorStop(1, '#4a3a78');
    x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, 7); x.fill();
    x.strokeStyle = 'rgba(255,236,210,.18)'; x.setLineDash([4, 4]); for (const a of [30, 60]) { x.beginPath(); x.arc(cx, cy, r * (90 - a) / 90, 0, 7); x.stroke(); } x.setLineDash([]);
    x.fillStyle = css('muted'); x.textAlign = 'center'; x.font = '700 13px Nunito'; for (const [n, a, b] of [['N', 0, -1], ['E', -1, 0], ['S', 0, 1], ['W', 1, 0]]) x.fillText(n, cx + a * (r + 12), cy + b * (r + 12));
    const pts = p.track.map(q => at(...q)), col = css('satellite'); x.lineCap = x.lineJoin = 'round';
    for (const [lw, al] of [[9, .25], [2.6, 1]]) { x.globalAlpha = al; x.strokeStyle = col; x.lineWidth = lw; x.beginPath(); pts.forEach((q, i) => i ? x.lineTo(...q) : x.moveTo(...q)); x.stroke(); } x.globalAlpha = 1;
    const a = pts[pts.length - 3], b = pts[pts.length - 1], an = Math.atan2(b[1] - a[1], b[0] - a[0]); x.fillStyle = col; x.beginPath(); x.moveTo(b[0] + 9 * Math.cos(an), b[1] + 9 * Math.sin(an)); for (const d of [2.3, -2.3]) x.lineTo(b[0] + 8 * Math.cos(an + d), b[1] + 8 * Math.sin(an + d)); x.fill();
    x.font = '12px Nunito'; const marks = [[pts[0], p.startTime], [at(...p.peak), p.peakTime]]; if (Math.hypot(marks[0][0][0] - marks[1][0][0], marks[0][0][1] - marks[1][0][1]) < 20) marks.shift();
    for (const [q, t] of marks) { x.fillStyle = css('text'); x.beginPath(); x.arc(...q, 3.5, 0, 7); x.fill(); const left = q[0] > cx; x.textAlign = left ? 'right' : 'left'; x.fillText(t, q[0] + (left ? -9 : 9), q[1] - 11); }
  }
  function kp(x, w, h, a) {
    const L = 18, B = h - 22, y = v => B - (B - 12) * Math.min(v, 9) / 9, bw = (w - L) / (a.slots[a.slots.length - 1].i + 1); let used = -99;
    x.textAlign = 'right'; for (const k of [0, 3, 6, 9]) { x.strokeStyle = 'rgba(255,226,190,.15)'; x.beginPath(); x.moveTo(L, y(k)); x.lineTo(w, y(k)); x.stroke(); x.fillStyle = css('muted'); x.fillText(k, L - 6, y(k)); }
    a.slots.forEach((s, k) => { const i = s.i; x.globalAlpha = s.past ? .4 : 1; x.fillStyle = s.kp < 5 ? css('aurora') : s.kp < 7 ? css('meteor') : '#ff7d8b'; x.beginPath(); x.roundRect(L + i * bw + 1, y(s.kp), Math.max(2, bw - 2), Math.max(2, B - y(s.kp)), 3); x.fill(); x.globalAlpha = 1;
      if (k && s.day !== a.slots[k - 1].day && w - L - i * bw > 48 && i * bw - used > 62) { used = i * bw; x.fillStyle = css('muted'); x.textAlign = 'left'; x.fillText(s.day.slice(0, w < 420 && s.day.endsWith('day') && s.day !== 'Today' ? 3 : 9), L + i * bw, h - 9); } });
    if (a.needValue <= 9) { x.strokeStyle = css('text'); x.lineWidth = 1.4; x.setLineDash([5, 4]); x.beginPath(); x.moveTo(L, y(a.needValue)); x.lineTo(w, y(a.needValue)); x.stroke(); x.setLineDash([]); x.fillStyle = css('text'); x.textAlign = 'left'; x.fillText('What you need', L + 4, y(a.needValue) - 10); }
  }

  // ---- sheets ----
  function open(name) { sheetName = name; sheet.hidden = false; name === 'look' ? lookSheet() : settingsSheet(); box.scrollTop = 0; }
  function close() { sheet.hidden = true; sheetName = ''; }
  function lookSheet() {
    const s = S.settings, now = s.scene || 'match';
    box.innerHTML = '<h2>Background</h2><p>Each category has its own scene, or keep one everywhere.</p><div class="scenes">' + [['match', 'Match the category'], ...Object.entries(Scenes.NAMES)].map(([k, n]) => `<button data-scene="${k}" aria-pressed="${k === now}"><canvas></canvas>${n}</button>`).join('') + `</div><label class="row" style="margin-top:10px"><span>Moving</span><input type="checkbox" data-set="motion" ${s.motion !== false ? 'checked' : ''}></label>`;
    box.querySelectorAll('[data-scene]').forEach(b => Scenes.thumb(b.firstChild, b.dataset.scene === 'match' ? Scenes.FOR_TAB[tab] : b.dataset.scene));
  }
  const STEPS = [['max_cloud', 'Clear means at most', 5, 90, 5, '% cloud'], ['min_pass_alt', 'Passes at least this high', 10, 80, 5, '°'], ['satellite_lead_min', 'Warn before a pass', 2, 60, 1, ' min'],
    ['launch_lead_min', 'Warn before a launch', 5, 120, 5, ' min'], ['min_meteor_rate', 'Meteors an hour, at least', 5, 100, 5, ''], ['min_aurora_chance', 'Aurora chance, at least', 5, 90, 5, '%']];
  function settingsSheet() {
    const s = S.settings, sw = (k, t) => `<label class="row"><span>${t}</span><input type="checkbox" data-set="${k}" ${s[k] ? 'checked' : ''}></label>`;
    const hour = k => `<select data-num="${k}" aria-label="${k === 'quiet_from' ? 'Quiet from' : 'Quiet until'}">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${s[k] === h ? 'selected' : ''}>${s.clock_24h ? String(h).padStart(2, '0') + ':00' : `${h % 12 || 12} ${h < 12 ? 'AM' : 'PM'}`}</option>`).join('')}</select>`;
    box.innerHTML = `<h2>Settings</h2><h3>Place</h3><p>Now: ${esc(s.place)}</p>${finder()}<h3>Alerts</h3><p>Sky alerts only go out when the cloud forecast says you can see it.</p>` +
      sw('alert_satellites', 'Satellite passes') + sw('alert_aurora', 'Aurora') + sw('alert_meteors', 'Meteor shower peaks') + sw('alert_launches', 'Launches I could see from here') + sw('alert_webcasts', 'Every other launch too, clear or not') +
      STEPS.map(([k, t, lo, hi, st, u]) => `<div class="row"><span>${t}</span><button class="step" data-step="${k}" data-by="${-st}" aria-label="Less">−</button><output id="o-${k}">${s[k]}${u}</output><button class="step" data-step="${k}" data-by="${st}" aria-label="More">+</button></div>`).join('') +
      sw('quiet_enabled', 'Quiet hours') + `<div class="row"><span>From</span>${hour('quiet_from')}<span style="flex:none">to</span>${hour('quiet_to')}</div>` + sw('clock_24h', '24-hour clock') +
      `<h3>Updates</h3><div class="row"><span>New versions</span><select data-text="update_mode" aria-label="New versions">${[['auto', 'Install by itself'], ['notify', 'Tell me first'], ['off', 'Don\'t check']].map(([v, t]) => `<option value="${v}" ${s.update_mode === v ? 'selected' : ''}>${t}</option>`).join('')}</select></div>` +
      (S.installs ? '' : '<p>Android needs your OK once before StarGazer can install its own updates.</p><button class="soft" data-do="installs" style="margin-bottom:10px">Allow updates</button> ') + `<button class="soft" data-do="check">Check now</button><p class="small" style="margin-top:12px">You have StarGazer ${esc(S.version)}. ${esc(S.status)}</p>`;
  }

  // ---- taps ----
  document.addEventListener('click', e => {
    const b = e.target.closest('button, .shade'); if (!b) return;
    const d = b.dataset;
    if (b.className === 'shade') return close();
    if (b.closest('#point')) return;
    if (b.id === 'aim' || d.find) return Point.open(d.find);
    if (b.id === 'look' || b.id === 'gear') return open(b.id);
    if (d.tab || d.go) return go(+(d.tab || d.go));
    if (d.pass) { pick = +d.pass; render(); page.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    if (d.scene) { save({ scene: d.scene }); look(); return lookSheet(); }
    if (d.place) { const p = places[+d.place]; close(); drawn = ''; tab = 0; S.sky = null; save({ place: p.name, lat: p.lat, lon: p.lon, tz: p.tz || '' }); return render(); }
    if (d.step) { const st = STEPS.find(x => x[0] === d.step), v = Math.max(st[2], Math.min(st[3], S.settings[d.step] + +d.by)); $('#o-' + d.step).textContent = v + st[5]; return save({ [d.step]: v }); }
    ({ locate: () => { say('Finding you…'); Android.locate(); }, notify: () => Android.openNotify(), installs: () => Android.openInstalls(), check: () => Android.checkUpdate(), update: () => Android.update() })[d.do]?.();
  });
  document.addEventListener('change', e => { const d = e.target.dataset; if (d.set) { save({ [d.set]: e.target.checked }); if (d.set === 'motion') look(); } else if (d.num) save({ [d.num]: +e.target.value }); else if (d.text) save({ [d.text]: e.target.value }); });
  let wait = 0, places = [];
  document.addEventListener('input', e => { if (e.target.id !== 'find') return; clearTimeout(wait); const t = e.target.value.trim(), m = t.match(/^(-?\d+(?:\.\d+)?)[ ,]+(-?\d+(?:\.\d+)?)$/); $('#found').innerHTML = '';
    if (m && Math.abs(m[1]) <= 90 && Math.abs(m[2]) <= 180) return list([{ name: `${+m[1]}, ${+m[2]}`, lat: +m[1], lon: +m[2] }]); if (t.length > 1) wait = setTimeout(() => Android.search(t), 400); });
  const list = p => { places = p; const el = $('#found'); if (el) el.innerHTML = p.map((q, i) => `<button data-place="${i}">${esc(q.name)}</button>`).join(''); };
  function go(i) { close(); tab = i; pick = 0; render(); page.scrollTop = 0; }
  let hush = 0;
  function say(t) { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(hush); hush = setTimeout(() => el.classList.remove('on'), 3600); }
  addEventListener('resize', () => S.sky && S.settings.lat != null && charts(S.sky));
  document.fonts.ready.then(() => S.sky && render());

  return { go, say,
    show(s) { S = s; if (tab > 4) tab = 0; render(); },
    awake: on => Scenes.awake(on && !Point.on),
    insets(t, b) { const r = document.documentElement.style; r.setProperty('--top', t + 'px'); r.setProperty('--bottom', b + 'px'); },
    found(text, p) { const el = $('#find'); if (!el || el.value.trim() !== text) return; if (!p) $('#found').innerHTML = '<p>Couldn\'t search. Check your connection, or type coordinates.</p>'; else if (!p.length) $('#found').innerHTML = '<p>No match. Try a nearby town.</p>'; else list(p); },
    located(lat, lon) { close(); drawn = ''; tab = 0; S.sky = null; save({ place: 'My location', lat: +lat.toFixed(3), lon: +lon.toFixed(3), tz: '' }); render(); },
    turn: Point.turn, map: Point.map, noCompass: Point.none,
    back() { if (Point.on) { Point.close(); return true; } if (!sheet.hidden) { close(); return true; } if (tab && S.settings.lat != null) { go(0); return true; } return false; } };
})();
if (window.Android) Android.ready();

'use strict';
/* Point mode: a live map of the sky behind the phone. Android sends which way the phone faces; this draws what's there. */
const Point = (() => {
  const $ = s => document.querySelector(s), root = $('#point'), cv = $('#point canvas'), info = $('#info'), picks = $('#picks');
  const R = Math.PI / 180, { sin, cos, max, min, abs, atan2, asin, acos, hypot, round, floor } = Math;
  const NAMES = ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'], SHORT = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
  const css = n => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
  const clamp = v => max(-1, min(1, v));
  const vec = (alt, az) => [cos(alt * R) * sin(az * R), cos(alt * R) * cos(az * R), sin(alt * R)]; // east, north, up
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = v => { const n = hypot(...v) || 1; return v.map(q => q / n); };
  const facing = (alt, az) => ({ d: vec(alt, az), r: [cos(az * R), -sin(az * R), 0], u: vec(alt + 90, az) });
  let x, w = 0, h = 0, on = false, data = null, target = null, frame = 0, clock = 0, spin = 0, unsure = 3, locked = '', live = false, missing = false, colors = {}, told = '';
  let want = facing(20, 0), view = want; // the phone's right, up and forward; and the smoothed copy that's drawn

  function open(id) {
    on = true; root.hidden = false; target = id || null; locked = told = ''; live = missing = false;
    for (const k of ['satellite', 'meteor', 'aurora', 'launch', 'moon', 'sun', 'planet', 'accent-text', 'text', 'muted']) colors[k] = css(k);
    size(); spin = +Android.screenTurn() || 0; Scenes.awake(false); Android.point(true); Android.map();
    clearInterval(clock); clock = setInterval(() => Android.map(), 45000);
    cancelAnimationFrame(frame); frame = requestAnimationFrame(draw);
  }
  function close() { if (!on) return; on = false; root.hidden = true; clearInterval(clock); cancelAnimationFrame(frame); Scenes.awake(true); Android.point(false); }
  function size() { const d = min(2.5, devicePixelRatio || 1); w = innerWidth; h = innerHeight; cv.width = w * d; cv.height = h * d; x = cv.getContext('2d'); x.scale(d, d); }
  addEventListener('resize', () => { if (on) { size(); spin = +Android.screenTurn() || 0; } });

  function turn(m, decline, sure) {
    live = true; missing = false; unsure = sure;
    const c = cos(decline * R), s = sin(decline * R), fix = v => [v[0] * c + v[1] * s, v[1] * c - v[0] * s, v[2]], n = v => v.map(q => -q); // magnetic north to true north
    const X = fix([m[0], m[3], m[6]]), Y = fix([m[1], m[4], m[7]]), Z = fix([m[2], m[5], m[8]]);
    const [r, u] = [[X, Y], [Y, n(X)], [n(X), n(Y)], [n(Y), X]][spin];
    want = { r, u, d: n(Z) };
  }
  function settle() {
    const mix = (a, b) => a.map((v, i) => v + (b[i] - v) * .24), d = unit(mix(view.d, want.d)); let r = mix(view.r, want.r);
    const q = dot(r, d); r = unit(r.map((v, i) => v - q * d[i]));
    view = { d, r, u: [r[1] * d[2] - r[2] * d[1], r[2] * d[0] - r[0] * d[2], r[0] * d[1] - r[1] * d[0]] };
  }
  // On a phone without a compass, a finger looks around instead.
  let drag = null;
  cv.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY]; });
  cv.addEventListener('pointermove', e => {
    if (!drag || live) return;
    want = facing(max(-80, min(85, asin(clamp(want.d[2])) / R + (e.clientY - drag[1]) * .16)), atan2(want.d[0], want.d[1]) / R - (e.clientX - drag[0]) * .16);
    drag = [e.clientX, e.clientY];
  });
  addEventListener('pointerup', () => { drag = null; }); addEventListener('pointercancel', () => { drag = null; });

  /** Where a thing is this instant: satellites move along the path Android worked out. */
  function where(t) {
    if (!t.path) return [t.alt, t.az];
    const i = max(0, (Date.now() / 1000 - data.at) / t.step), a = min(t.path.length - 2, floor(i)), f = min(1, i - a), p = t.path[a], q = t.path[a + 1], dz = (q[1] - p[1] + 540) % 360 - 180;
    return [p[0] + (q[0] - p[0]) * f, p[1] + dz * f];
  }
  const focus = () => max(w, h) * .72, mid = () => h * .43;
  const project = v => { const z = dot(v, view.d); return z < .05 ? null : [w / 2 + focus() * dot(v, view.r) / z, mid() - focus() * dot(v, view.u) / z]; };
  const line = pts => { let pen = false; x.beginPath(); for (const v of pts) { const p = project(v); if (!p) { pen = false; continue; } pen ? x.lineTo(...p) : x.moveTo(...p); pen = true; } x.stroke(); };
  const disc = (p, r, c) => { x.fillStyle = c; x.beginPath(); x.arc(p[0], p[1], r, 0, 7); x.fill(); };
  const near = (p, m) => p && p[0] > -m && p[0] < w + m && p[1] > -m && p[1] < h + m;

  function land(bright) {
    // Turn the page so the horizon is level, then paint sky above it and ground below.
    const alt = asin(clamp(view.d[2])), f = focus(), far = hypot(w, h) * 1.5, y = Math.tan(max(-1.4, min(1.4, alt))) * f, k = (a, b) => a + b * bright | 0;
    x.fillStyle = '#0c0b20'; x.fillRect(0, 0, w, h);
    x.save(); x.translate(w / 2, mid()); x.rotate(atan2(view.r[2], view.u[2]) || 0);
    let g = x.createLinearGradient(0, y - f * 1.3, 0, y);
    g.addColorStop(0, `rgb(${k(15, 40)},${k(14, 62)},${k(38, 92)})`); g.addColorStop(.7, `rgb(${k(36, 60)},${k(31, 76)},${k(76, 82)})`); g.addColorStop(1, `rgb(${k(112, 90)},${k(70, 74)},${k(106, 40)})`);
    x.fillStyle = g; x.fillRect(-far, min(-far, y - far), far * 2, y - min(-far, y - far));
    g = x.createLinearGradient(0, y, 0, y + f * .5); g.addColorStop(0, '#1e1a3c'); g.addColorStop(1, '#0d0b1e');
    x.fillStyle = g; x.fillRect(-far, y, far * 2, max(far, far - y)); x.restore();
  }

  const draws = {
    glow(p, col, a) { const r = x.createRadialGradient(...p, 0, ...p, 46); r.addColorStop(0, col); r.addColorStop(1, 'rgba(255,236,203,0)'); x.globalAlpha = a * .45; x.fillStyle = r; x.fillRect(p[0] - 46, p[1] - 46, 92, 92); x.globalAlpha = a; disc(p, 15, col); },
    aurora(p) { for (let i = -3; i < 4; i++) { const top = p[1] - 60 + 6 * abs(i), q = x.createLinearGradient(0, top, 0, p[1] + 14); q.addColorStop(0, 'rgba(95,227,166,0)'); q.addColorStop(1, `rgba(95,227,166,${.35 + .12 * sin(Date.now() / 700 + i)})`); x.fillStyle = q; x.fillRect(p[0] + i * 15 - 6, top, 12, p[1] + 14 - top); } },
    meteor(p, col) { x.strokeStyle = col; x.lineWidth = 2; for (let i = 0; i < 8; i++) { const q = i * 45 * R, s = 9 + (Date.now() / 45 + i * 9) % 26; x.beginPath(); x.moveTo(p[0] + s * cos(q), p[1] + s * sin(q)); x.lineTo(p[0] + (s + 9) * cos(q), p[1] + (s + 9) * sin(q)); x.stroke(); } },
    start(p, col) { x.strokeStyle = col; x.lineWidth = 2.2; x.beginPath(); x.arc(...p, 7, 0, 7); x.stroke(); },
    sat(p, col) { disc(p, 5.5, col); x.strokeStyle = col; x.lineWidth = 2.4; x.beginPath(); x.moveTo(p[0] - 13, p[1]); x.lineTo(p[0] + 13, p[1]); x.stroke(); }
  };

  function draw() {
    if (!on) return;
    frame = requestAnimationFrame(draw); settle();
    const bright = data ? max(0, min(1, (data.sunAlt + 12) / 14)) : 0, dim = 1 - .75 * bright;
    land(bright);
    if (!data) return tell(null, '');
    x.textAlign = 'center'; x.textBaseline = 'middle';
    x.strokeStyle = 'rgba(255,226,190,.35)'; x.lineWidth = 1.2; line(Array.from({ length: 73 }, (_, i) => vec(0, i * 5)));
    SHORT.forEach((n, i) => { const p = project(vec(-3.2, i * 45)); if (!near(p, 30)) return; x.font = i % 2 ? '700 13px Nunito' : '800 20px Nunito'; x.fillStyle = i ? i % 2 ? colors.muted : colors.text : colors['accent-text']; x.fillText(n, ...p); });

    x.strokeStyle = `rgba(205,190,240,${.34 * dim})`; x.font = '13px Nunito';
    for (const s of data.shapes) {
      for (const l of s.lines) line(l.map(p => vec(...p)));
      const c = unit(s.lines.flat().map(p => vec(...p)).reduce((a, b) => a.map((v, i) => v + b[i]))), p = project(c);
      if (c[2] > 0 && near(p, 40)) { x.fillStyle = `rgba(205,190,240,${.75 * dim})`; x.fillText(s.name, p[0], p[1] + 24); }
    }
    x.font = '12px Nunito';
    for (const [name, a, z, mag] of data.stars) {
      const p = project(vec(a, z)); if (!near(p, 20)) continue;
      x.globalAlpha = (a < 0 ? .22 : .95) * dim; disc(p, max(1, 3.3 - mag * .8), '#fff6e4');
      if (name && a > 0) { x.fillStyle = colors.muted; x.fillText(name, p[0], p[1] + 14); }
    }
    x.globalAlpha = 1;

    let closest = null; const aim = data.things.find(t => t.id === target);
    for (const t of data.things) {
      const [a, z] = where(t), v = vec(a, z), p = project(v), off = acos(clamp(dot(v, view.d))) / R, col = colors[t.kind];
      if (off < 9 && (!closest || off < closest.off)) closest = { t, off };
      if (t.track) {
        x.strokeStyle = col; x.lineWidth = 2.6; x.lineCap = 'round'; x.setLineDash([1, 8]); line(t.track.map(q => vec(...q))); x.setLineDash([]); x.lineCap = 'butt';
        const e = project(vec(...t.track[t.track.length - 1])); if (near(e, 20)) { x.font = '12px Nunito'; x.fillStyle = col; x.fillText(t.to, e[0], e[1] - 14); }
      }
      if (!near(p, 60)) continue;
      const fade = a < 0 ? .5 : 1, big = t.kind === 'moon' || t.kind === 'sun'; x.globalAlpha = fade;
      if (big) draws.glow(p, col, fade); else if (t.track) draws.start(p, col); else if (t.path) draws.sat(p, col); else if (draws[t.kind]) draws[t.kind](p, col); else disc(p, 6, col);
      x.font = '700 14px Nunito'; x.fillStyle = colors.text; x.fillText(t.track ? `${t.name}, ${t.from}` : t.name, p[0], p[1] + (big ? 29 : 24)); x.globalAlpha = 1;
    }

    // The ring in the middle, and an arrow toward whatever was picked
    let hint = '';
    if (aim) {
      const [a, z] = where(aim), v = vec(a, z), off = acos(clamp(dot(v, view.d))) / R;
      if (off > 7) {
        const up = asin(clamp(view.d[2])) / R, side = (z - atan2(view.d[0], view.d[1]) / R + 900) % 360 - 180, rise = a - up, parts = [];
        if (abs(side) > 6 && abs(up) < 75) parts.push(`turn ${side > 0 ? 'right' : 'left'} ${round(abs(side))}°`);
        if (abs(rise) > 5) parts.push(`tilt ${rise > 0 ? 'up' : 'down'} ${round(abs(rise))}°`);
        hint = parts.join(', then ') || 'almost there'; hint = hint[0].toUpperCase() + hint.slice(1);
        x.save(); x.translate(w / 2, mid()); x.rotate(atan2(-dot(v, view.u), dot(v, view.r))); x.fillStyle = colors['accent-text'];
        x.beginPath(); x.moveTo(84, 0); x.lineTo(58, -16); x.lineTo(65, 0); x.lineTo(58, 16); x.fill(); x.restore(); locked = '';
      } else if (locked !== aim.id) { locked = aim.id; Android.buzz(); }
    } else locked = '';
    x.strokeStyle = locked || (!aim && closest) ? colors['accent-text'] : 'rgba(232,230,225,.55)'; x.lineWidth = locked ? 3.5 : 2;
    x.beginPath(); x.arc(w / 2, mid(), 40, 0, 7); x.stroke();
    tell(aim || (closest && closest.t), hint);
  }

  function tell(t, hint) {
    const up = asin(clamp(view.d[2])) / R, face = missing ? 'Drag to look around' : abs(up) > 78 ? up > 0 ? 'Straight up' : 'Straight down' : `Facing ${NAMES[round((atan2(view.d[0], view.d[1]) / R + 360) / 45) % 8]}`;
    if ($('#facing').textContent !== face) $('#facing').textContent = face;
    const shaky = live && unsure < 2, title = hint || (t ? t.name : missing ? 'No compass on this device' : 'Point your phone at the sky');
    const text = shaky ? 'The compass is unsure. Wave the phone in a slow figure eight, away from metal.' : t ? (hint ? t.name + '. ' : '') + t.detail + '.'
      : (data && data.clouds != null ? `${data.clouds}% cloud right now. ` : '') + 'Pick something below and follow the arrow.';
    if (told === title + text) return;
    told = title + text; info.innerHTML = '<b></b><span></span>'; info.firstChild.textContent = title; info.lastChild.textContent = text;
  }
  function list() {
    const all = data.things.filter(t => t.kind !== 'sun').sort((a, b) => (b.alt > 0) - (a.alt > 0)), key = all.map(t => t.id + (t.alt > 0)).join() + target;
    if (picks.dataset.key === key) return;
    const at = picks.scrollLeft; picks.dataset.key = key; picks.innerHTML = '';
    for (const t of all) {
      const b = document.createElement('button'); b.textContent = t.name.length > 24 ? t.name.slice(0, 23) + '…' : t.name; b.style.setProperty('--c', `var(--${t.kind})`);
      if (t.alt < 0) { b.className = 'under'; b.setAttribute('aria-label', t.name + ', below the horizon'); }
      b.setAttribute('aria-pressed', t.id === target); b.onclick = () => { target = target === t.id ? null : t.id; locked = ''; list(); }; picks.append(b);
    }
    picks.scrollLeft = at;
  }
  $('#unpoint').onclick = close;
  return { open, close, turn, map(d) { data = d; if (target && !d.things.some(t => t.id === target)) target = null; list(); }, none() { missing = true; }, get on() { return on; } };
})();

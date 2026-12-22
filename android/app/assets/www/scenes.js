'use strict';
/* The moving backgrounds, matching starforge/ui/scenes.py. */
const Scenes = (() => {
  const NAMES = { starry: 'Starry night', satellites: 'Satellites', aurora: 'Aurora', meteors: 'Falling stars', launches: 'Rocket launch' };
  const FOR_TAB = ['starry', 'satellites', 'aurora', 'meteors', 'launches'];
  const SKIES = { starry: ['#12112b', '#27234f', '#6b4568'], satellites: ['#0f1430', '#1f2a58', '#4f5486'], aurora: ['#0c1530', '#15304a', '#2c5a62'],
    meteors: ['#130f2c', '#2f2357', '#8a5064'], launches: ['#17112e', '#3f2a57', '#c26a55'] };
  const { sin, cos, PI, max, min, floor } = Math, TAU = PI * 2;
  const rng = seed => { let a = (seed * 2654435761) >>> 0; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };

  class Scenery {
    constructor(w, h, dpr) {
      Object.assign(this, { w, h, dpr, fixed: {} });
      const r = rng(11);
      this.stars = Array.from({ length: Math.round(min(170, 50 + w * h / 4500)) }, () => [r(), r() ** 1.25 * .86, [.7, .9, 1.1, 1.6][floor(r() * 4)], .5 + r() * 1.7, r() * 6.3]);
      this.clouds = Array.from({ length: 5 }, () => [r(), .1 + r() * .52, .7 + r() * .65, .004 + r() * .005]);
      this.s = max(.3, min(1.1, h / 780));
    }
    layer(name, paint) {
      if (!this.fixed[name]) {
        const c = document.createElement('canvas');
        c.width = this.w * this.dpr; c.height = this.h * this.dpr;
        const x = c.getContext('2d'); x.scale(this.dpr, this.dpr); paint(x); this.fixed[name] = c;
      }
      return this.fixed[name];
    }
    put(x, c) { x.drawImage(c, 0, 0, this.w, this.h); }
    sky(name) {
      return this.layer(name, x => { const g = x.createLinearGradient(0, 0, 0, this.h), k = SKIES[name]; g.addColorStop(0, k[0]); g.addColorStop(.55, k[1]); g.addColorStop(.93, k[2]); x.fillStyle = g; x.fillRect(0, 0, this.w, this.h); });
    }
    home() { return [this.w * .74, this.h * .935, this.s]; }
    ridge(x, base, size, ph) { const f = x / max(this.w, 420); return this.h * (base - size * (.5 * sin(f * 5.1 + ph) + .32 * sin(f * 11.3 + ph * 2) + .18 * sin(f * 23 + ph))); }
    pine(x, px, y, tall, color) {
      x.fillStyle = color;
      for (let i = 0; i < 3; i++) { const top = y - tall * (1 - .27 * i), half = tall * (.13 + .07 * i); x.beginPath(); x.moveTo(px, top); x.lineTo(px + half, top + tall * .46); x.lineTo(px - half, top + tall * .46); x.fill(); }
    }
    land() {
      return this.layer('land', x => {
        for (const [base, size, ph, color] of [[.86, .03, .4, '#2a2450'], [.905, .024, 2.2, '#1e1a3c'], [.955, .014, 4, '#141129']]) {
          if (base === .955) this.cabin(x);
          x.fillStyle = color; x.beginPath(); x.moveTo(0, this.h);
          for (let i = 0; i <= 60; i++) x.lineTo(this.w * i / 60, this.ridge(this.w * i / 60, base, size, ph));
          x.lineTo(this.w, this.h); x.fill();
          if (base === .905) { const r = rng(5); for (let i = 0; i < this.w / 20; i++) { const q = r() * this.w; this.pine(x, q, this.ridge(q, base, size, ph) + 4, (16 + r() * 18) * this.s, '#1e1a3c'); } }
        }
        const [cx, cy, s] = this.home();
        for (const [dx, tall] of [[-128, 70], [-98, 96], [74, 104], [104, 78]]) this.pine(x, cx + dx * s, cy + 14 * s, tall * s, '#110e24');
      });
    }
    cabin(x) {
      const [cx, cy, s] = this.home();
      x.save(); x.translate(cx, cy); x.scale(s, s);
      x.fillStyle = '#0f0c20'; x.fillRect(22, -86, 11, 30);
      x.fillStyle = '#231a30'; x.fillRect(-44, -46, 88, 56);
      x.strokeStyle = 'rgba(12,9,24,.5)'; x.lineWidth = 1;
      for (let i = 1; i < 6; i++) { x.beginPath(); x.moveTo(-44, -46 + i * 9); x.lineTo(44, -46 + i * 9); x.stroke(); }
      x.fillStyle = '#110d22'; x.beginPath(); x.moveTo(-56, -42); x.lineTo(0, -84); x.lineTo(56, -42); x.fill();
      x.fillStyle = '#17112a'; x.fillRect(12, -30, 18, 40);
      x.restore();
    }
    glow(x, cx, cy, r, stops) { const g = x.createRadialGradient(cx, cy, 0, cx, cy, r); for (const [o, c] of stops) g.addColorStop(o, c); x.fillStyle = g; x.fillRect(cx - r, cy - r, 2 * r, 2 * r); }
    dot(x, cx, cy, r) { x.beginPath(); x.arc(cx, cy, r, 0, TAU); x.fill(); }

    draw(x, name, t) {
      this.put(x, this.sky(name));
      const dim = { aurora: .7, launches: .75 }[name] || 1;
      x.fillStyle = '#fff6e4';
      for (const [sx, sy, r, sp, ph] of this.stars) { x.globalAlpha = .84 * (.62 + .38 * sin(t * sp + ph)) * dim * (1 - sy * .55) * this.alpha; this.dot(x, sx * this.w, sy * this.h, r); }
      x.globalAlpha = this.alpha;
      this[name](x, t);
      x.globalAlpha = this.alpha;
      if (name === 'starry' || name === 'launches') for (const [cx, cy, size, sp] of this.clouds) {
        const w = 420 * size * (.5 + this.s / 2), px = ((cx + t * sp) % 1) * (this.w + 2 * w) - w;
        x.drawImage(this.puff(), px, cy * this.h, w, w * .3);
      }
      this.put(x, this.land());
      this.warm(x, t);
    }
    puff() {
      if (!this._puff) { const c = this._puff = document.createElement('canvas'); c.width = 240; c.height = 90; const x = c.getContext('2d');
        for (const [a, b, r] of [[60, 56, 42], [105, 42, 46], [150, 50, 44], [188, 60, 34]]) this.glow(x, a, b, r, [[0, 'rgba(214,200,232,.13)'], [1, 'rgba(214,200,232,0)']]); }
      return this._puff;
    }
    warm(x, t) {
      const [cx, cy, s] = this.home(), f = .9 + .06 * sin(t * 2.3) + .04 * sin(t * 5.9 + 1), wx = cx - 18 * s, wy = cy - 21 * s;
      this.glow(x, wx, wy, 120 * s, [[0, `rgba(255,186,96,${.47 * f})`], [.35, `rgba(255,160,80,${.15 * f})`], [1, 'rgba(255,160,80,0)']]);
      x.fillStyle = `rgb(255,${206 * f | 0},${126 * f | 0})`; x.fillRect(wx - 11 * s, wy - 10 * s, 22 * s, 20 * s);
      x.strokeStyle = '#231a30'; x.lineWidth = 1.8 * s; x.beginPath(); x.moveTo(wx, wy - 10 * s); x.lineTo(wx, wy + 10 * s); x.moveTo(wx - 11 * s, wy); x.lineTo(wx + 11 * s, wy); x.stroke();
      for (let i = 0; i < 7; i++) { const a = (t * .11 + i / 7) % 1; x.fillStyle = `rgba(220,208,232,${.2 * max(0, sin(PI * min(1, a * 1.08)))})`; this.dot(x, cx + (27 + 26 * a * a + 5 * sin(a * 7 + i)) * s, cy - (88 + 105 * a) * s, (4 + 13 * a) * s); }
    }
    starry(x, t) {
      const cx = this.w * .8, cy = this.h * (this.h > this.w ? .5 : .19), k = .5 + this.s / 2, b = 130 * k * (1 + .04 * sin(t * .6));
      this.glow(x, cx, cy, b, [[0, 'rgba(255,236,200,.34)'], [1, 'rgba(255,236,200,0)']]);
      const r = 25 * k; x.save(); x.beginPath(); x.rect(cx - 2 * r, cy - 2 * r, 4 * r, 4 * r); x.arc(cx - r * .44, cy - r * .24, r * .88, 0, TAU); x.clip('evenodd'); x.fillStyle = '#ffeccb'; this.dot(x, cx, cy, r); x.restore();
    }
    satellites(x, t) {
      [[34, .42, .30, 1], [47, .22, .12, .7], [61, .62, .42, .55]].forEach(([period, y0, bow, k], i) => {
        const size = k * (.55 + this.s * .45), f = (t / period + i * .37) % 1, back = i === 1;
        const at = g => [((back ? 1 - g : g) * 1.2 - .1) * this.w, (y0 - bow * sin(PI * g)) * this.h], [px, py] = at(f), end = at(f - .13 * k);
        const g = x.createLinearGradient(px, py, end[0], end[1]); g.addColorStop(0, 'rgba(150,208,255,.42)'); g.addColorStop(1, 'rgba(150,208,255,0)');
        x.strokeStyle = g; x.lineWidth = 2 * size; x.beginPath(); x.moveTo(px, py); for (let j = 1; j < 9; j++) x.lineTo(...at(f - j * .016 * k)); x.stroke();
        x.save(); x.translate(px, py); x.rotate((-18 + 8 * sin(t * .3 + i)) * PI / 180); x.scale(size, size);
        x.fillStyle = '#5f86d8'; x.fillRect(-24, -5.5, 16, 11); x.fillRect(8, -5.5, 16, 11);
        x.strokeStyle = '#a9c4f5'; x.lineWidth = 1; x.beginPath(); for (const q of [-16, 16]) { x.moveTo(q, -5.5); x.lineTo(q, 5.5); } x.moveTo(-8, 0); x.lineTo(8, 0); x.stroke();
        x.fillStyle = '#f4e6d0'; x.beginPath(); x.roundRect(-6, -7, 12, 14, 3); x.fill();
        const gl = max(0, sin(t * .8 + i * 2)) ** 12; if (gl > .02) this.glow(x, 0, 0, 26, [[0, `rgba(255,255,255,${.9 * gl})`], [1, 'rgba(255,255,255,0)']]);
        x.restore();
      });
    }
    aurora(x, t) {
      const W = 90, H = 80, tick = floor(t * 12);
      if (!this._au) { this._au = document.createElement('canvas'); this._au.width = W; this._au.height = H; }
      if (this._tick !== tick) {
        this._tick = tick;
        const q = this._au.getContext('2d'); q.globalCompositeOperation = 'source-over'; q.clearRect(0, 0, W, H); q.globalCompositeOperation = 'lighter';
        [[.60, .46, '72,232,158', .16], [.48, .36, '92,200,214', -.11], [.70, .52, '176,112,226', .08]].forEach(([base, tall, col, sp], k) => {
          for (let i = 0; i < W; i++) {
            const f = i / W * min(1, .45 + this.w / 1400), foot = H * (base + .09 * sin(f * 6.3 + t * sp + k * 2) + .045 * sin(f * 15 - t * sp * 1.7 + k));
            const shine = .5 + .28 * sin(f * 19 + t * sp * 3 + k) + .22 * sin(f * 43 - t * sp * 4); if (shine <= .03) continue;
            const top = foot - H * tall * (.72 + .28 * sin(f * 9 + t * .2 + k)), g = q.createLinearGradient(0, top, 0, foot + 2);
            g.addColorStop(0, `rgba(${col},0)`); g.addColorStop(.75, `rgba(${col},${.44 * shine})`); g.addColorStop(1, `rgba(${col},0)`);
            q.fillStyle = g; q.fillRect(i, top, 1, foot + 2 - top);
          }
        });
      }
      x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.drawImage(this._au, 0, 0, this.w, this.h);
    }
    meteors(x, t) {
      const reach = max(this.w, this.h * .7);
      for (let slot = 0; slot < 5; slot++) {
        const every = 3.1 + slot * .83, u = t + slot * 1.7, n = floor(u / every), age = u - n * every, r = rng(n * 31 + slot + 1), life = .8 + r() * .7;
        const x0 = (.25 + r() * .95) * this.w, y0 = (-.05 + r() * .47) * this.h, a = (142 + r() * 12) * PI / 180, far = (.34 + r() * .28) * reach, len = 110 + r() * 100, wide = 1.8 + r() * 1.4;
        if (age > life) continue;
        const f = age / life, px = x0 + cos(a) * far * f, py = y0 + sin(a) * far * f, tail = min(far * f, len), tx = px - cos(a) * tail, ty = py - sin(a) * tail, k = f > 0 && f < .98 ? max(0, sin(PI * f)) ** .6 : 0;
        if (tail < 1) continue;
        const g = x.createLinearGradient(px, py, tx, ty); g.addColorStop(0, `rgba(255,244,214,${.96 * k})`); g.addColorStop(.3, `rgba(255,206,140,${.47 * k})`); g.addColorStop(1, 'rgba(255,180,130,0)');
        x.strokeStyle = g; x.lineWidth = wide; x.lineCap = 'round'; x.beginPath(); x.moveTo(px, py); x.lineTo(tx, ty); x.stroke();
        x.fillStyle = `rgba(255,250,235,${k})`; this.dot(x, px, py, 2.4);
      }
    }
    launches(x, t) {
      const f = (t % 22) / 15, x0 = this.w * .26, y0 = this.h * .88; if (f > 1.4) return;
      const fade = f < 1 ? 1 : max(0, 1 - (f - 1) / .4), at = u => [x0 + this.w * .4 * u ** 2.1, y0 - this.h * u ** 1.35], near = max(0, 1 - f * 1.8), k = .55 + this.s * .45;
      if (near) this.glow(x, x0, y0, this.h * .22, [[0, `rgba(255,170,90,${.58 * near})`], [1, 'rgba(255,140,80,0)']]);
      const u = min(f, 1);
      for (let i = 0; i < 46; i++) { const v = u * i / 45, old = u - v, [qx, qy] = at(v), hot = max(0, 1 - old * 9), r = (3 + 22 * old) * k; x.fillStyle = `rgba(255,${196 + 30 * (1 - hot) | 0},${150 + 72 * (1 - hot) | 0},${(.29 * (1 - old * .75) + .35 * hot) * fade})`; this.dot(x, qx + 27 * sin(i * 1.9) * old * k, qy, r); }
      if (f >= 1.02) return;
      const a = at(u), b = at(max(0, u - .01));
      x.save(); x.translate(...a); if (u > .01) x.rotate(Math.atan2(a[1] - b[1], a[0] - b[0]) + PI / 2); x.scale(k, k);
      x.fillStyle = 'rgba(255,214,130,.92)'; x.beginPath(); x.moveTo(-4, 12); x.lineTo(4, 12); x.lineTo(0, 36 + 4 * sin(t * 41)); x.fill();
      x.fillStyle = '#fbf1e4'; x.beginPath(); x.moveTo(0, -20); x.quadraticCurveTo(6.5, -11, 5.5, 2); x.lineTo(5.5, 13); x.lineTo(-5.5, 13); x.lineTo(-5.5, 2); x.quadraticCurveTo(-6.5, -11, 0, -20); x.fill();
      x.fillStyle = '#ff8f6b'; for (const m of [-1, 1]) { x.beginPath(); x.moveTo(5.5 * m, 5); x.lineTo(11 * m, 15); x.lineTo(5.5 * m, 13); x.fill(); }
      x.fillStyle = '#5f86d8'; this.dot(x, 0, -5, 2.4);
      x.restore();
    }
  }
  Scenery.prototype.alpha = 1;

  /* The full-screen one. About 30 frames a second, and none at all while the app is out of sight. */
  const canvas = document.getElementById('sky'), ctx = canvas.getContext('2d', { alpha: false });
  let scenery, scene = 'starry', old = null, since = 0, moving = true, awake = true, frame = 0, last = 0;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const running = () => moving && awake && !calm.matches && !document.hidden;
  function size() { const d = min(2, devicePixelRatio || 1), w = innerWidth, h = innerHeight; if (!w || !h) return; canvas.width = w * d; canvas.height = h * d; ctx.scale(d, d); scenery = new Scenery(w, h, d); paint(performance.now()); }
  function paint(now) {
    if (!scenery) return;
    const t = running() ? now / 1000 + 8 : 8.6, f = (now - since) / 800;
    scenery.alpha = 1; ctx.globalAlpha = 1;
    if (old && f < 1 && running()) { scenery.draw(ctx, old, t); scenery.alpha = ctx.globalAlpha = f; } else old = null;
    scenery.draw(ctx, scene, t);
    ctx.globalAlpha = 1; ctx.fillStyle = 'rgba(18,15,40,.2)'; ctx.fillRect(0, 0, scenery.w, scenery.h);
  }
  function loop(now) { frame = 0; if (!running()) return; if (now - last > 30) { last = now; paint(now); } frame = requestAnimationFrame(loop); }
  function kick() { if (running() && !frame) frame = requestAnimationFrame(loop); else if (!running()) paint(performance.now()); }
  addEventListener('resize', size); document.addEventListener('visibilitychange', kick); calm.addEventListener('change', kick);
  size();
  return { NAMES, FOR_TAB,
    set(name, move) { if (name !== scene) { old = scene; since = performance.now(); scene = name; } moving = move; kick(); },
    awake(on) { awake = on; kick(); },
    thumb(c, name) { const w = 160, h = 92, d = 2; c.width = w * d; c.height = h * d; const x = c.getContext('2d'); x.scale(d, d); const s = new Scenery(w, h, d); s.s = .42; s.draw(x, name, name === 'launches' ? 6 : name === 'meteors' ? 9.7 : 8.6); } };
})();

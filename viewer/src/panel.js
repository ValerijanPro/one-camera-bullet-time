// Measurements over time, and the timeline. Plain canvas; two limbs, two colours, the same everywhere.
const css = (n) => `#${n.toString(16).padStart(6, '0')}`;
const CHARTS = [
  { key: 'hand_kmh', label: 'Hand speed', unit: 'km/h', digits: 0 },
  { key: 'foot_kmh', label: 'Foot speed', unit: 'km/h', digits: 0 },
  { key: 'knee', label: 'Knee angle', unit: '°', digits: 0, min: 40, max: 180 },
  { key: 'elbow', label: 'Elbow angle', unit: '°', digits: 0, min: 40, max: 180 },
];

export class Panel {
  // clip.charts replaces the default ones; `one`: a single line for both people, in the colour of the ruler
  build(charts) {
    if (this.charts === charts) return;
    this.charts = charts; this.rows = []; const box = this.el.querySelector('.charts'); box.replaceChildren();
    for (const c of charts) {
      const d = document.createElement('div'); d.className = `chart${c.one ? ' one' : ''}`;
      d.innerHTML = `<div class="head"><span>${c.label}</span><span class="val"><b class="l"></b><b class="r"></b><i>${c.unit}</i></span></div><canvas></canvas>`;
      box.appendChild(d);
      this.rows.push({ c, canvas: d.querySelector('canvas'), l: d.querySelector('.l'), r: d.querySelector('.r') });
    }
  }

  constructor(el, timeline, opts) {
    this.o = opts; this.el = el; this.rows = [];
    this.error = el.querySelector('.error'); this.fall = el.querySelector('.fall'); this.timeline = timeline; this.tl = timeline.querySelector('canvas'); this.time = timeline.querySelector('.time');
    let down = false; const seek = (e) => { const b = this.tl.getBoundingClientRect(); this.o.onSeek(Math.min(Math.max((e.clientX - b.left) / b.width, 0), 1) * (this.clip.frames - 1)); };
    this.tl.addEventListener('pointerdown', (e) => { down = true; this.tl.setPointerCapture(e.pointerId); seek(e); });
    this.tl.addEventListener('pointermove', (e) => down && seek(e));
    this.tl.addEventListener('pointerup', () => { down = false; });
  }

  setClip(clip) {
    this.clip = clip; this.build(clip.charts || CHARTS); this.lastFrame = -1;
    ['l', 'r'].forEach((k, i) => { this.el.querySelector(`.key .${k}`).textContent = clip.people ? clip.people[i] : ['Left', 'Right'][i]; });
    this.error.hidden = !clip.error_mm; this.rows.forEach((r) => { r.canvas.parentElement.hidden = clip.clock === 'unknown' && r.c.unit === 'km/h'; }); this.draw();
  }
  resize() { if (this.clip) this.draw(); }

  static fit(canvas) {
    const r = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w) return null;
    canvas.width = w * r; canvas.height = h * r;
    const g = canvas.getContext('2d'); g.scale(r, r); return { g, w, h };
  }

  draw() {                                                                 // the static part; the playhead is a CSS element
    for (const row of this.rows) {
      const p = Panel.fit(row.canvas); if (!p) continue;
      const { g, w, h } = p, s = row.c.one ? [this.clip.series[row.c.key]] : ['left', 'right'].map((x) => this.clip.series[`${x}_${row.c.key}`]);
      const lo = row.c.min ?? 0, hi = row.c.max ?? Math.max(10, ...s.flat()) * 1.06;
      g.strokeStyle = '#2b3430'; g.lineWidth = 1; g.beginPath(); g.moveTo(0, h - 0.5); g.lineTo(w, h - 0.5); g.stroke();
      s.forEach((v, k) => {
        g.strokeStyle = row.c.one ? '#ffd479' : css(k ? this.o.right : this.o.left); g.lineWidth = 2; g.lineJoin = 'round'; g.beginPath();
        v.forEach((y, i) => { const X = i / (v.length - 1) * w, Y = h - 2 - (Math.min(Math.max(y, lo), hi) - lo) / (hi - lo) * (h - 4); i ? g.lineTo(X, Y) : g.moveTo(X, Y); });
        g.stroke();
      });
    }
    const p = Panel.fit(this.tl); if (!p) return;
    const { g, w, h } = p, T = this.clip.frames, x = (i) => i / (T - 1) * w;
    g.fillStyle = '#1b221f'; g.fillRect(0, h / 2 - 2, w, 4);
    ['left', 'right'].forEach((_, k) => {                                  // planted feet, one lane each
      g.fillStyle = css(k ? this.o.right : this.o.left);
      this.clip.planted.forEach((f, i) => { if (f[k] > 0.5) g.fillRect(x(i), k ? h / 2 + 5 : h / 2 - 8, w / T + 0.6, 3); });
    });
    g.fillStyle = '#fff1b8'; const m = x(this.clip.moment); g.beginPath(); g.moveTo(m - 5, 0); g.lineTo(m + 5, 0); g.lineTo(m, 7); g.fill();
  }

  update(frame) {
    const c = this.clip, i = Math.round(Math.min(Math.max(frame, 0), c.frames - 1)), at = `${frame / (c.frames - 1) * 100}%`;
    if (i !== this.lastFrame || c !== this.lastClip) {
      for (const r of this.rows) if (r.c.one) r.l.textContent = c.series[r.c.key][i].toFixed(r.c.digits); else { r.l.textContent = c.series[`left_${r.c.key}`][i].toFixed(r.c.digits); r.r.textContent = c.series[`right_${r.c.key}`][i].toFixed(r.c.digits); }
      if (c.error_mm) this.error.querySelector('b').textContent = c.error_mm[i].toFixed(0);
      this.time.textContent = `${(i / c.fps).toFixed(2)} s`;
      const f = (c.flights || []).find((x) => i >= x.from && i < x.to);
      const text = c.note ? c.note : c.clock === 'gravity' ? `Filmed in slow motion, about <b>${c.slower.toFixed(0)}×</b>. Gravity set the clock, so the speeds are real`
        : f ? `In the air ${f.seconds.toFixed(2)} s, falling at <b>${f.g.toFixed(1)} m/s²</b>`
          : c.clock === 'unknown' ? 'Playback speed unknown and nobody jumps, so no speeds are shown' : c.clock === 'assumed' ? 'Speeds assume that the video plays in real time' : '';
      this.fall.hidden = !text; this.fall.innerHTML = text;
      this.lastFrame = i; this.lastClip = c;
    }
    this.el.style.setProperty('--at', at); this.timeline.style.setProperty('--n', frame / (c.frames - 1));
  }
}

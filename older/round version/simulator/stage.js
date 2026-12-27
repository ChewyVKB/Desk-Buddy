'use strict';
// One robot on the page: photographs of the body turning, the glow under it, and the live screen laid onto the glass.
{
  const { Glass, SHAPES } = window.Buddy;
  const W = 760, H = 800, STEP = 4, FAR = 60; // the photographs: one every 4 degrees, 60 to each side
  const GLOW = { idle: '#ffd2a0', listening: '#4fe0d6', thinking: '#a68cff', speaking: '#ffb070', sleeping: '#6d7295', private: '#ff4a55' };

  // The front is a file of its own, so it shows at once. The other angles come together in one bundle (tools/pack.py).
  const turning = new Promise((ok) => { const s = document.getElementById('turning'); if (window.FRAMES || !s) ok(); else for (const e of ['load', 'error']) s.addEventListener(e, ok); });

  // The transform that puts a square of `size` units onto four corners.
  function onto(size, [a, b, c, d]) {
    const dx1 = b[0] - c[0], dx2 = d[0] - c[0], sx = a[0] - b[0] + c[0] - d[0];
    const dy1 = b[1] - c[1], dy2 = d[1] - c[1], sy = a[1] - b[1] + c[1] - d[1];
    const den = dx1 * dy2 - dx2 * dy1, g = (sx * dy2 - dx2 * sy) / den, h = (dx1 * sy - sx * dy1) / den;
    const m = [b[0] - a[0] + g * b[0], d[0] - a[0] + h * d[0], a[0], b[1] - a[1] + g * b[1], d[1] - a[1] + h * d[1], a[1]];
    const s = 1 / size;
    return `matrix3d(${[m[0] * s, m[3] * s, 0, g * s, m[1] * s, m[4] * s, 0, h * s, 0, 0, 1, 0, m[2], m[5], 0, 1].map((v) => v.toFixed(8)).join()})`;
  }

  class Robot {
    constructor(shape, hub) {
      this.shape = shape;
      this.hub = hub;
      this.where = window.WHERE[shape];
      this.frames = new Map();
      this.el = document.createElement('div');
      this.el.className = `robot ${shape}`;
      this.shadow = Object.assign(new Image(), { className: 'shadow', src: `robot/${shape}_shadow.webp`, alt: '' });
      this.body = Object.assign(document.createElement('canvas'), { width: W, height: H });
      this.glow = Object.assign(document.createElement('div'), { className: 'glow' });
      for (const p of ['maskImage', 'webkitMaskImage']) this.glow.style[p] = `url(robot/${shape}_glow.webp)`;
      this.glass = new Glass(shape, hub);
      this.lever = Object.assign(document.createElement('button'), { className: 'lever', type: 'button', title: 'Privacy switch' });
      this.lever.setAttribute('aria-label', 'Privacy switch on the robot');
      this.lever.onclick = () => hub.page.flip();
      this.el.append(this.shadow, this.body, this.glow, this.glass.el, this.lever);
      this.pan = this.speed = 0;
      this.drawn = null;
      this._load();
    }

    async _load() { // the front first, then outward, so it can be used at once
      const order = [0];
      for (let p = STEP; p <= FAR; p += STEP) order.push(p, -p);
      for (const p of order) {
        if (p) await turning;
        const image = new Image(), packed = window.FRAMES?.[`${this.shape}_${p}`];
        image.src = packed ? `data:image/webp;base64,${packed}` : `robot/${this.shape}_${p}.webp`;
        await image.decode().catch(() => {});
        if (this.gone) return;
        if (image.naturalWidth) { this.frames.set(p, image); if (Math.abs(p - this.pan) <= STEP) this.drawn = null; }
      }
    }

    // Turns toward an angle the way the real neck does: it starts gently, it has a top speed, and it stops without swinging.
    turn(to, dt) {
      const k = 34, c = 2 * Math.sqrt(k);
      this.speed += ((to - this.pan) * k - this.speed * c) * dt;
      this.speed = Math.max(-140, Math.min(140, this.speed));
      this.pan += this.speed * dt;
      if (Math.abs(to - this.pan) < 0.05 && Math.abs(this.speed) < 0.3) { this.pan = to; this.speed = 0; }
      this.paint();
    }

    paint() {
      const pan = Math.max(-FAR, Math.min(FAR, this.pan));
      if (this.drawn !== null && Math.abs(this.drawn - pan) < 0.02) return;
      this.drawn = pan;
      const low = Math.min(FAR - STEP, Math.floor(pan / STEP) * STEP), part = (pan - low) / STEP, g = this.body.getContext('2d');
      const a = this.frames.get(low), b = this.frames.get(low + STEP), only = part < 0.02 ? a : part > 0.98 ? b : null;
      g.clearRect(0, 0, W, H);
      const near = (p) => [...this.frames.entries()].sort((x, y) => Math.abs(x[0] - p) - Math.abs(y[0] - p))[0]?.[1];
      if (only || !a || !b) { const image = only ?? a ?? b ?? near(pan); if (image) g.drawImage(image, 0, 0); }
      else { g.drawImage(a, 0, 0); g.globalAlpha = part; g.drawImage(b, 0, 0); g.globalAlpha = 1; }
      const p = this.where[low], q = this.where[low + STEP];
      this.glass.el.style.transform = onto(SHAPES[this.shape].size, p.map((xy, i) => xy.map((v, j) => v + (q[i][j] - v) * part)));
    }

    light(mode) { this.glow.style.backgroundColor = GLOW[mode] ?? GLOW.idle; this.glow.style.opacity = mode === 'sleeping' ? 0.35 : 1; }
    remove() { this.gone = true; this.glass.remove(); this.el.remove(); }
  }

  // Photograph pixels to a millimetre, read off the screen's own corners.
  const perMm = (shape) => { const [a, b] = window.WHERE[shape][0]; return (b[0] - a[0]) / SHAPES[shape].mm; };
  window.Buddy = Object.assign(window.Buddy ?? {}, { Robot, perMm, FRAME: { W, H } });
}

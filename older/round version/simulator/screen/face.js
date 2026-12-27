'use strict';
{
// The face: two soft lights on black glass, and a thin rim of light around the edge. Everything moves on springs, so
// nothing starts or stops with a jerk, and any mood can melt into any other half-way through.

const TAU = Math.PI * 2;

class Spring {
  constructor(value, stiffness = 170, damping = 1) {
    this.at = this.to = value;
    this.speed = 0;
    this.k = stiffness;
    this.c = 2 * Math.sqrt(stiffness) * damping;
  }
  step(dt) {
    // Solved for the end of the step, so it stays calm however long a frame takes.
    this.speed = (this.speed + (this.to - this.at) * this.k * dt) / (1 + this.c * dt + this.k * dt * dt);
    this.at += this.speed * dt;
    return this.at;
  }
}

// top, middle, bottom, glow
const LIGHT = {
  idle: [[255, 255, 255], [240, 240, 255], [186, 202, 255], [120, 146, 255]],
  listening: [[255, 255, 255], [222, 255, 250], [122, 232, 226], [56, 206, 206]],
  thinking: [[255, 255, 255], [236, 228, 255], [178, 158, 255], [136, 104, 255]],
  speaking: [[255, 255, 255], [255, 243, 230], [255, 200, 158], [255, 150, 92]],
  sleeping: [[150, 156, 184], [116, 122, 156], [84, 90, 128], [48, 54, 92]],
  private: [[232, 206, 208], [214, 160, 164], [190, 108, 116], [190, 40, 52]],
};

// width, height, roundness, upper lid, lower lid, lid slope, smile, drop
const REST = { w: 130, h: 182, n: 2.12, top: 0, low: 0, slope: 0, smile: 0, y: 0 };
const LOOKS = {
  idle: {},
  listening: { w: 138, h: 196 },
  thinking: { w: 130, h: 164, top: 0.2, low: 0.1 },
  speaking: { h: 176 },
  sleeping: { w: 138, h: 96, smile: -1, y: 34 },
  private: { w: 138, h: 96, smile: -1, y: 18 },
};

const mix = (a, b, t) => a + (b - a) * t;
const clamp = (v, low, high) => Math.min(high, Math.max(low, v));

class Eye {
  constructor(side) {
    this.side = side; // -1 is the eye on the left of the screen
    this.is = Object.fromEntries(Object.entries(REST).map(([k, v]) => [k, new Spring(v, 210, 0.86)]));
    this.open = new Spring(1, 900, 1);
  }
  aim(look) {
    for (const k in REST) this.is[k].to = look[k] ?? REST[k];
  }
  step(dt) {
    for (const k in this.is) this.is[k].step(dt);
    this.open.step(dt);
  }
}

class Face {
  // `geo` says how big the glass is, what shape it has and where the eyes rest on it.
  constructor(canvas, geo) {
    this.geo = geo;
    this.size = geo.size;
    this.smallY = null; // where the small eyes go; null for just above a card
    this.gone = new Spring(0, 120, 1); // 1 while a picture needs the whole glass
    this.ctx = canvas.getContext('2d', { alpha: false });
    this.eyes = [new Eye(-1), new Eye(1)];
    this.x = new Spring(0, 130);
    this.y = new Spring(0, 130);
    this.roll = new Spring(0, 90, 0.8);
    this.small = new Spring(0, 120, 0.95); // 0 full face, 1 moved up to make room for a card
    this.voice = new Spring(0, 700, 1);
    this.mouth = new Spring(0, 150, 1); // how much of the mouth is there
    this.dim = new Spring(1, 20);
    this.rimPart = new Spring(0, 90, 1);
    this.rimShow = new Spring(0, 70, 1);
    this.colour = LIGHT.idle.map((c) => [...c]);
    this.mode = 'idle';
    this.private = false;
    this.level = 0;
    this.gazeAt = [0, 0];
    this.progress = null; // 0 to 1, or null
    this.progressColour = null;
    this.nextBlink = 2;
    this.blinks = [];
    this.acts = [];
    this.now = 0;
    this.last = 0;
    this.glow = this._sprite();
    this.frames = 0;
    this._frame = this._frame.bind(this);
  }

  start() { requestAnimationFrame(this._frame); }
  stop() { this.stopped = true; }

  _sprite() {
    // One soft blob, tinted when it is drawn. Real shadows cost too much sixty times a second.
    const c = document.createElement('canvas');
    c.width = c.height = 256;
    const g = c.getContext('2d');
    const r = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    for (let i = 0; i <= 12; i++) {
      const t = i / 12;
      r.addColorStop(t, `rgba(255,255,255,${(Math.exp(-t * t * 5.2) * (1 - t)).toFixed(4)})`);
    }
    g.fillStyle = r;
    g.fillRect(0, 0, 256, 256);
    return c;
  }

  setMode(mode) { this.mode = mode; }
  gaze(x, y) { this.gazeAt = [x, y]; }
  compact(on) { this.small.to = on ? 1 : 0; }

  // Small acts laid over whatever the face is doing: each is a function of the time since it began.
  feel(name) {
    const start = this.now;
    const act = (length, run) => this.acts.push({ start, length, run });
    const bump = (t, length) => Math.sin(clamp(t / length, 0, 1) * Math.PI);
    if (name === 'nod') act(0.85, (t, p) => { p.y += Math.sin(t * TAU / 0.42) * 30 * (1 - t / 0.85); });
    if (name === 'shake') act(0.95, (t, p) => { p.x += Math.sin(t * TAU / 0.46) * 40 * (1 - t / 0.95); });
    if (name === 'perk') act(0.7, (t, p) => { p.grow += 0.12 * bump(t, 0.7); p.y -= 16 * bump(t, 0.7); });
    if (name === 'happy') act(1.9, (t, p) => { p.look = { w: 148, h: 120, smile: 1 }; p.y -= 10 * bump(t, 1.9); });
    if (name === 'sad') act(2.4, (t, p) => { p.look = { h: 160, top: 0.24, slope: 0.26, y: 20 }; p.y += 26 * bump(t, 2.4); });
    if (name === 'curious') act(1.7, (t, p) => { p.roll += 0.1 * bump(t, 1.7); p.uneven = 0.16 * bump(t, 1.7); });
    if (name === 'wink') act(0.55, (t, p) => { p.wink = true; });
  }

  _blink(now) {
    if (now > this.nextBlink) {
      this.blinks.push(now);
      if (Math.random() < 0.16) this.blinks.push(now + 0.24);
      this.nextBlink = now + 2.2 + Math.random() * 4.6;
    }
    this.blinks = this.blinks.filter((b) => now - b < 0.14);
    return this.blinks.some((b) => now >= b && now - b < 0.09);
  }

  _frame(ms) {
    if (this.stopped) return;
    const now = ms / 1000;
    const dt = Math.min(0.05, now - this.last || 0.016);
    this.last = now;
    this.now = now;
    this.draw(now, dt);
    this.frames++;
    requestAnimationFrame(this._frame);
  }

  draw(now, dt) {
    const g = this.ctx;
    const resting = this.mode === 'idle' || this.mode === 'sleeping';
    const mood = this.private && resting ? 'private' : this.mode;
    const closed = mood === 'sleeping' || mood === 'private';
    const pose = { x: 0, y: 0, roll: 0, grow: 0, uneven: 0, wink: false, look: null };
    this.acts = this.acts.filter((a) => now - a.start < a.length);
    for (const a of this.acts) a.run(now - a.start, pose);

    const wants = LIGHT[mood];
    const soft = 1 - Math.exp(-dt * 5);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) this.colour[i][j] = mix(this.colour[i][j], wants[i][j], soft);

    let [gx, gy] = this.gazeAt;
    if (mood === 'thinking') { // looking for the answer somewhere up there
      gx = Math.sin(now * 0.9) * 0.55;
      gy = 0.75 + Math.sin(now * 1.7) * 0.1;
    }
    if (closed) gx = gy = 0;
    const small = this.small.step(dt);
    if (small > 0.5 && !closed) gy = mix(gy, -0.5, 0.35); // a glance at the card now and then
    this.x.to = gx * 74 + pose.x;
    this.y.to = -gy * 54 + pose.y;
    this.roll.to = pose.roll - gx * 0.035;
    const x = this.x.step(dt), y = this.y.step(dt), roll = this.roll.step(dt);
    const breath = Math.sin(now * TAU / (closed ? 6 : 4.4));
    this.voice.to = this.mode === 'speaking' ? this.level : 0;
    const voice = this.voice.step(dt);
    this.mouth.to = this.mode === 'speaking' && small < 0.5 ? 1 : 0;
    const mouth = this.mouth.step(dt);

    g.globalCompositeOperation = 'source-over';
    g.fillStyle = '#000';
    g.fillRect(0, 0, this.size, this.size);

    const gone = this.gone.step(dt);
    const scale = mix(this.geo.eye, 0.4, small) * (1 + pose.grow) * Math.max(0.001, 1 - gone);
    this.lowY ??= new Spring(this.geo.smallY, 120, 1);
    this.lowY.to = this.smallY ?? this.geo.smallY;
    const cy = mix(this.geo.faceY, this.lowY.step(dt), small);
    const c = this.colour;
    const blinking = !closed && this._blink(now);

    g.save();
    g.translate(this.size / 2 + x * scale * mix(1, 0.8, small), cy + (y + breath * (closed ? 5 : 2.5)) * scale);
    g.rotate(roll);
    g.scale(scale, scale);

    const glow = (this.mode === 'speaking' ? 0.42 + voice * 0.3 : 0.4 + breath * 0.04) * (closed ? 0.55 : 1);
    for (const eye of this.eyes) {
      const look = { ...LOOKS[mood], ...pose.look };
      if (pose.uneven) look.h = (look.h ?? REST.h) * (1 + eye.side * pose.uneven);
      if (pose.wink) { if (eye.side > 0) { look.smile = 1; look.h = 100; } else look.low = 0.14; }
      eye.aim(look);
      eye.open.to = blinking ? 0.07 : 1;
      eye.step(dt);
      // The eye that turns away from you gets a little narrower, as if it sat on a ball.
      const turn = 1 - clamp(eye.side * (x / 74) * 0.13, -0.05, 0.16);
      const v = (k) => eye.is[k].at;
      const cx = eye.side * (112 + v('w') * 0.06);
      const w = v('w') * turn * (1 + (1 - eye.open.at) * 0.08) * (1 + breath * 0.006);
      const h = v('h') * clamp(eye.open.at, 0.05, 1.2) * (1 + voice * 0.05);
      this._glow(cx, v('y'), w * 3.1, h * 2.2 + 90, c[3], glow);
      this._eye(cx, v('y'), w, h, eye, c, now);
    }
    if (mouth > 0.02) this._mouth(voice, mouth, c);
    g.restore();
    this._rim(now, dt, mood, c);
    this.dim.step(dt);
    if (this.dim.at < 0.995) {
      g.fillStyle = `rgba(0,0,0,${(1 - this.dim.at).toFixed(3)})`;
      g.fillRect(0, 0, this.size, this.size);
    }
  }

  _glow(x, y, w, h, tint, strength) {
    // Tinting a white blob by drawing it through a colour that is already on the way.
    const g = this.ctx;
    if (!this.tinted) {
      this.tinted = document.createElement('canvas');
      this.tinted.width = this.tinted.height = 256;
      this.tintKey = '';
    }
    const key = tint.map((v) => Math.round(v / 6)).join();
    if (key !== this.tintKey) {
      const t = this.tinted.getContext('2d');
      t.globalCompositeOperation = 'copy';
      t.drawImage(this.glow, 0, 0);
      t.globalCompositeOperation = 'source-in';
      t.fillStyle = `rgb(${tint.map(Math.round).join()})`;
      t.fillRect(0, 0, 256, 256);
      this.tintKey = key;
    }
    g.globalAlpha = strength;
    g.globalCompositeOperation = 'lighter';
    g.drawImage(this.tinted, x - w / 2, y - h / 2, w, h);
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'source-over';
  }

  _eye(cx, cy, w, h, eye, c, now) {
    const g = this.ctx;
    const v = (k) => eye.is[k].at;
    // The outline is drawn a little too small and then stroked with a wide, round pen, so every shape it can take has
    // soft edges. A smile folds the whole eye into one bent line, and the pen gives that line its thickness.
    const smile = v('smile'), bent = clamp(Math.abs(smile), 0, 1);
    const pen = mix(Math.min(46, w * 0.42, h * 0.46), Math.min(30, h * 0.3), bent);
    const a = Math.max(0.5, (w - pen) / 2), b = Math.max(0.5, (h - pen) / 2);
    const n = v('n'), slope = v('slope') * eye.side;
    const upper = 1 - 2 * v('top'), lower = 1 - 2 * v('low');
    const points = 28;
    g.beginPath();
    for (let i = 0; i < points * 2; i++) {
      const t = (i / (points * 2)) * TAU;
      const cos = Math.cos(t), sin = Math.sin(t);
      const px = a * Math.sign(cos) * Math.abs(cos) ** (2 / n);
      let py = b * Math.sign(sin) * Math.abs(sin) ** (2 / n);
      // Lids squeeze their half of the eye. Nothing is ever cut off flat.
      py = sin < 0 ? py * upper - slope * px * sin * 1.1 : py * lower;
      const u = px / a;
      py = mix(py, 0, bent) + smile * h * 0.34 * ((1 - Math.sqrt(1 - 0.72 * u * u)) * 2.12 - 0.4);
      i ? g.lineTo(cx + px, cy + py) : g.moveTo(cx + px, cy + py);
    }
    g.closePath();
    const lean = Math.sin(now * 0.35 + eye.side) * w * 0.22;
    const paint = g.createLinearGradient(cx - lean, cy - h * 0.55, cx + lean, cy + h * 0.55);
    paint.addColorStop(0, css(c[0]));
    paint.addColorStop(0.45, css(c[1]));
    paint.addColorStop(1, css(c[2]));
    g.fillStyle = g.strokeStyle = paint;
    g.lineWidth = pen;
    g.lineJoin = g.lineCap = 'round';
    g.fill();
    g.stroke();
  }

  _mouth(voice, there, c) {
    const g = this.ctx;
    const w = (34 + voice * 26) * there, sag = 12 * (1 - voice * 0.6) * there;
    g.beginPath();
    g.moveTo(-w, 158);
    g.quadraticCurveTo(0, 158 + sag * 2, w, 158);
    g.lineWidth = (10 + voice * 34) * there;
    g.lineCap = 'round';
    g.strokeStyle = css(c[1], there);
    g.stroke();
  }

  // The edge of the glass, starting at the top and going clockwise. Returns how long it is.
  _edge(inset) {
    const g = this.ctx, S = this.size, m = S / 2;
    g.beginPath();
    if (this.geo.round) {
      g.arc(m, m, m - inset, -TAU / 4, TAU * 0.75);
      return TAU * (m - inset);
    }
    const r = this.geo.corner - inset, a = inset, b = S - inset;
    g.moveTo(m, a);
    g.arcTo(b, a, b, b, r);
    g.arcTo(b, b, a, b, r);
    g.arcTo(a, b, a, a, r);
    g.arcTo(a, a, b, a, r);
    g.closePath();
    return 4 * (b - a - 2 * r) + TAU * r;
  }

  // The soft glow inside a squarish edge. It is drawn once, in many thin steps, and only coloured after that.
  _aura(colour, strength) {
    const S = this.size, make = () => Object.assign(document.createElement('canvas'), { width: S, height: S });
    const paint = (canvas, run) => { const keep = this.ctx; this.ctx = canvas.getContext('2d'); run(this.ctx); this.ctx = keep; };
    if (!this.edgeLight) {
      this.edgeLight = make();
      this.edgeTinted = make();
      paint(this.edgeLight, (g) => {
        this._edge(0);
        g.strokeStyle = 'rgba(255,255,255,.034)';
        for (let i = 1; i <= 48; i++) { g.lineWidth = i * 2.1; g.stroke(); }
      });
    }
    paint(this.edgeTinted, (g) => {
      g.globalCompositeOperation = 'copy';
      g.drawImage(this.edgeLight, 0, 0);
      g.globalCompositeOperation = 'source-in';
      g.fillStyle = colour;
      g.fillRect(0, 0, S, S);
    });
    this.ctx.globalAlpha = strength;
    this.ctx.drawImage(this.edgeTinted, 0, 0);
    this.ctx.globalAlpha = 1;
  }

  _rim(now, dt, mood, c) {
    const g = this.ctx, m = this.size / 2;
    g.lineCap = 'round';
    this.rimShow.to = this.progress === null ? 0 : 1;
    if (this.progress !== null) this.rimPart.to = clamp(this.progress, 0, 1);
    const show = this.rimShow.step(dt), part = this.rimPart.step(dt);
    if (show > 0.02) {
      g.lineWidth = 9;
      g.strokeStyle = `rgba(255,255,255,${(0.1 * show).toFixed(3)})`;
      const long = this._edge(11);
      g.stroke();
      if (part > 0.004) {
        g.strokeStyle = css(this.progressColour ?? c[2], show);
        g.setLineDash([long * Math.min(0.9999, part), long * 2]);
        g.stroke();
        g.setLineDash([]);
      }
      return;
    }
    if (mood === 'listening') {
      if (this.geo.round) {
        const p = g.createRadialGradient(m, m, 352 - this.level * 40, m, m, 402);
        p.addColorStop(0, css(c[3], 0));
        p.addColorStop(0.55, css(c[3], 0.05 + this.level * 0.1));
        p.addColorStop(1, css(c[3], 0.34 + this.level * 0.4));
        g.fillStyle = p;
        g.fillRect(0, 0, this.size, this.size);
      } else {
        this._aura(css(c[3]), 0.36 + this.level * 0.42);
      }
    } else if (mood === 'thinking') {
      const p = g.createConicGradient(now * 2.6, m, m);
      p.addColorStop(0, css(c[2], 0));
      p.addColorStop(0.55, css(c[2], 0));
      p.addColorStop(0.985, css(c[2], 0.95));
      p.addColorStop(1, css(c[2], 0));
      g.strokeStyle = p;
      g.lineWidth = 9;
      this._edge(11);
      g.stroke();
    } else if (mood === 'private') {
      g.strokeStyle = 'rgba(255,64,74,.5)';
      g.lineWidth = 5;
      this._edge(8);
      g.stroke();
    }
  }
}

function css(c, alpha = 1) {
  return `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${alpha.toFixed(3)})`;
}

window.Buddy = Object.assign(window.Buddy ?? {}, { Face });
}

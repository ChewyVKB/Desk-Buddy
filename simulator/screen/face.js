'use strict';
// Made by tools/from_robot.py from the robot's own file. Change that one.
{
// The face: two soft lights on black glass. Everything moves on springs, so nothing starts or stops with a jerk, and any
// mood can melt into any other half-way through. No light ever touches the edge, so nobody sees where the screen ends.

// The glass is 1104 by 621 units of 0.11 mm. The eyes rest in the middle, and move to the left when a card comes up.
const GLASS = { W: 1104, H: 621, mm: 120.96, corner: 30, eye: 1, apart: 146, x: 552, y: 296, smallX: 119, smallY: 292, small: 0.43 };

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
  // `sharp` is how many pixels of the canvas one unit gets.
  constructor(canvas, sharp = 1.5) {
    this.sharp = sharp;
    canvas.width = Math.round(GLASS.W * sharp);
    canvas.height = Math.round(GLASS.H * sharp);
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
    this.part = new Spring(0, 90, 1); // how far the bar under the small eyes is
    this.bar = new Spring(0, 70, 1); // and whether it shows
    this.lift = new Spring(0, 90, 1); // a little higher while words stand below
    this.dots = new Spring(0, 110, 1); // three dots while it thinks
    this.ears = new Spring(0, 60, 1); // light around the eyes while it listens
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
    if (!closed) gx = mix(gx, 0.62, small * 0.6); // the card is on its right, and it looks there too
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
    g.setTransform(this.sharp, 0, 0, this.sharp, 0, 0);
    g.fillStyle = '#000';
    g.fillRect(0, 0, GLASS.W, GLASS.H);

    const gone = this.gone.step(dt);
    const scale = mix(GLASS.eye, GLASS.small, small) * (1 + pose.grow) * Math.max(0.001, 1 - gone);
    const mx = mix(GLASS.x, GLASS.smallX, small), my = mix(GLASS.y - this.lift.step(dt) * 46, GLASS.smallY, small);
    const c = this.colour;
    const blinking = !closed && this._blink(now);

    g.save();
    g.translate(mx + x * scale * mix(1.25, 0.6, small), my + (y + breath * (closed ? 5 : 2.5)) * scale);
    g.rotate(roll);
    g.scale(scale, scale);

    this.ears.to = mood === 'listening' ? 0.3 + this.level * 0.7 : 0;
    const ears = this.ears.step(dt);
    if (ears > 0.02) this._glow(0, 0, 720 + ears * 170, 470 + ears * 90, c[3], ears * 0.5);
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
      const cx = eye.side * (mix(GLASS.apart, 112, small) + v('w') * 0.06);
      const w = v('w') * turn * (1 + (1 - eye.open.at) * 0.08) * (1 + breath * 0.006);
      const h = v('h') * clamp(eye.open.at, 0.05, 1.2) * (1 + voice * 0.05);
      this._glow(cx, v('y'), w * 3.1, h * 2.2 + 90, c[3], glow);
      this._eye(cx, v('y'), w, h, eye, c, now);
    }
    if (mouth > 0.02) this._mouth(voice, mouth, c);
    this.dots.to = mood === 'thinking' && small < 0.5 ? 1 : 0;
    const dots = this.dots.step(dt);
    if (dots > 0.02) this._dots(now, dots, c);
    g.restore();
    this._bar(dt, c, small * (1 - gone));
    this.dim.step(dt);
    if (this.dim.at < 0.995) {
      g.fillStyle = `rgba(0,0,0,${(1 - this.dim.at).toFixed(3)})`;
      g.fillRect(0, 0, GLASS.W, GLASS.H);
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

  // Three dots that take turns, where the mouth would be.
  _dots(now, there, c) {
    const g = this.ctx;
    for (let i = 0; i < 3; i++) {
      const up = Math.max(0, Math.sin(now * 5.4 - i * 0.85));
      g.beginPath();
      g.arc((i - 1) * 40, 172 - up * 13, (8 + up * 3) * there, 0, TAU);
      g.fillStyle = css(c[2], (0.45 + up * 0.55) * there);
      g.fill();
    }
  }

  // Time left, or how far along: a small bar under the small eyes.
  _bar(dt, c, small) {
    const g = this.ctx, long = 132, x = GLASS.smallX - long / 2, y = GLASS.smallY + 98;
    this.bar.to = this.progress === null ? 0 : 1;
    if (this.progress !== null) this.part.to = clamp(this.progress, 0, 1);
    const show = this.bar.step(dt) * small, part = this.part.step(dt);
    if (show < 0.02) return;
    g.lineCap = 'round';
    g.lineWidth = 11;
    const line = (colour, to) => { g.beginPath(); g.moveTo(x, y); g.lineTo(x + long * to, y); g.strokeStyle = colour; g.stroke(); };
    line(`rgba(255,255,255,${(0.13 * show).toFixed(3)})`, 1);
    if (part > 0.004) line(css(this.progressColour ?? c[2], show), part);
  }
}

function css(c, alpha = 1) {
  return `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${alpha.toFixed(3)})`;
}
window.Buddy = Object.assign(window.Buddy ?? {}, { GLASS, Face });
}

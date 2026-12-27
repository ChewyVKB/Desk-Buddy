'use strict';
// Made by tools/from_robot.py from the robot's own file. Change that one.
{
const { GLASS, FACES, FRONT, POINTS, WHERE } = window.Buddy;
// The robot's body on a page: pictures of it turning and nodding, the glow under it, and the live screen laid onto the
// glass. `deskbuddy sim` puts the robot's real screen there; the demo page puts a copy of it.


const W = 950, H = 800;
const PAN = 5, FAR = 60, TILT = 8, LOW = -16, HIGH = 32, REST = 8; // the angles there are pictures of
const UNDER = 400; // the pictures of what is behind the head start this far down
const GLOW = { idle: '#ffd2a0', listening: '#4fe0d6', thinking: '#a68cff', speaking: '#ffb070', sleeping: '#6d7295', private: '#ff4a55' };
const RAD = Math.PI / 180;
const limit = (v, low, high) => Math.min(high, Math.max(low, v));

// The front is a file of its own, so it shows at once. The other angles come together in one bundle (tools/pack.py).
const turning = new Promise((ok) => { const s = document.getElementById('turning'); if (window.FRAMES || !s) ok(); else for (const e of ['load', 'error']) s.addEventListener(e, ok); });

// The transform that puts a sheet of w by h units onto four corners, row by row.
function sheet(w, h, [a, b, c, d]) {
  const dx1 = b[0] - c[0], dx2 = d[0] - c[0], sx = a[0] - b[0] + c[0] - d[0];
  const dy1 = b[1] - c[1], dy2 = d[1] - c[1], sy = a[1] - b[1] + c[1] - d[1];
  const den = dx1 * dy2 - dx2 * dy1, g = (sx * dy2 - dx2 * sy) / den, k = (dx1 * sy - sx * dy1) / den;
  return [(b[0] - a[0] + g * b[0]) / w, (d[0] - a[0] + k * d[0]) / h, a[0], (b[1] - a[1] + g * b[1]) / w, (d[1] - a[1] + k * d[1]) / h, a[1], g / w, k / h, 1];
}
const css = (m) => `matrix3d(${[m[0], m[3], 0, m[6], m[1], m[4], 0, m[7], 0, 0, 1, 0, m[2], m[5], 0, m[8]].map((v) => v.toFixed(9)).join()})`;

// The transform that moves four corners onto four others.
function bend(from, to) {
  const [a, b, c, d, e, f, g, h, i] = sheet(1, 1, from), m = sheet(1, 1, to);
  const back = [e * i - f * h, c * h - b * i, b * f - c * e, f * g - d * i, a * i - c * g, c * d - a * f, d * h - e * g, b * g - a * h, a * e - b * d];
  const all = [0, 1, 2].flatMap((r) => [0, 1, 2].map((s) => m[r * 3] * back[s] + m[r * 3 + 1] * back[s + 3] + m[r * 3 + 2] * back[s + 6]));
  return css(all.map((v) => v / all[8]));
}

// Where a point of the head (millimetres from the axis it nods on) is in the picture. The same camera drew the pictures.
const EYE = [0, -900 * Math.cos(8 * RAD), 58.5 + 900 * Math.sin(8 * RAD)], LENS = (900 / 155) * H;
function project(points, pan, tilt) {
  const sp = Math.sin(pan * RAD), cp = Math.cos(pan * RAD), st = Math.sin(-tilt * RAD), ct = Math.cos(-tilt * RAD), s8 = Math.sin(8 * RAD), c8 = Math.cos(8 * RAD);
  const out = new Float64Array((points.length / 3) * 2);
  for (let i = 0, j = 0; i < points.length; i += 3) {
    const x = points[i], y = points[i + 1] * ct - points[i + 2] * st - 12, z = points[i + 1] * st + points[i + 2] * ct + 76.2;
    const a = x * cp - y * sp - EYE[0], b = x * sp + y * cp - EYE[1], c = z - EYE[2], far = b * c8 - c * s8;
    out[j++] = W / 2 + (a / far) * LENS;
    out[j++] = H / 2 - ((b * s8 + c * c8) / far) * LENS;
  }
  return out;
}
const SKIN = POINTS.map((v) => v / 10);
const EDGE = [[1, 1, 0], [-1, 1, 90], [-1, -1, 180], [1, -1, 270]].flatMap(([sx, sz, from]) => [0, 10, 20, 30, 40, 50, 60, 70, 80, 90].flatMap((g) => {
  const [w, h, r, y] = FRONT, a = (from + g) * RAD;
  return [sx * (w - r) + r * Math.cos(a), y, sz * (h - r) + r * Math.sin(a)];
}));

// Moves the way the real neck does: it starts gently, it has a top speed, and it stops without swinging.
class Joint {
  constructor(at, most) { this.at = this.to = at; this.speed = 0; this.most = most; }
  step(dt) {
    const k = 34;
    this.speed = limit(this.speed + ((this.to - this.at) * k - this.speed * 2 * Math.sqrt(k)) * dt, -this.most, this.most);
    this.at += this.speed * dt;
    if (Math.abs(this.to - this.at) < 0.05 && Math.abs(this.speed) < 0.3) { this.at = this.to; this.speed = 0; }
  }
}

class Body {
  // `screen` is anything that is GLASS.W by GLASS.H in size. `flip` is called when somebody presses the switch.
  constructor(screen, flip, folder = 'robot/') {
    this.folder = folder;
    this.screen = screen;
    this.frames = new Map();
    this.el = document.createElement('div');
    this.el.className = 'robot';
    this.shadow = Object.assign(new Image(), { className: 'shadow', src: `${folder}shadow.webp`, alt: '' });
    this.body = Object.assign(document.createElement('canvas'), { width: W, height: H });
    this.heads = [0, 1, 2, 3].map(() => Object.assign(document.createElement('canvas'), { width: W, height: H, className: 'head' }));
    this.skin = Object.assign(document.createElement('canvas'), { width: W, height: H });
    this.seen = new Map();
    this.glow = Object.assign(document.createElement('div'), { className: 'glow' });
    for (const p of ['mask', 'webkitMask']) this.glow.style[p] = `url(${folder}glow.webp) 0 0 / 100% 100%`;
    screen.classList.add('screen');
    this.lever = Object.assign(document.createElement('button'), { className: 'lever', type: 'button', title: 'Privacy switch' });
    this.lever.setAttribute('aria-label', 'Privacy switch on the robot');
    this.lever.onclick = flip;
    this.el.append(this.shadow, this.body, this.glow, this.skin, ...this.heads, screen, this.lever);
    this.pan = new Joint(0, 140);
    this.tilt = new Joint(REST, 90);
    this.drawn = '';
    this._load();
  }

  async _load() { // the front first, then outward, so it can be used at once
    const all = [];
    for (let t = LOW; t <= HIGH; t += TILT) for (let p = -FAR; p <= FAR; p += PAN) all.push([p, t]);
    all.sort((a, b) => Math.hypot(a[0], (a[1] - REST) * 2) - Math.hypot(b[0], (b[1] - REST) * 2));
    for (const [p, t] of all) {
      const key = `${p}_${t}`;
      if (p || t !== REST) await turning;
      const [head, under] = await Promise.all([key, `under_${key}`].map(async (name) => {
        const image = new Image(), packed = window.FRAMES?.[name];
        image.src = packed ? `data:image/webp;base64,${packed}` : `${this.folder}${name}.webp`;
        await image.decode().catch(() => {});
        return image;
      }));
      if (head.naturalWidth && under.naturalWidth) { this.frames.set(key, { head, under }); this.drawn = ''; }
    }
  }

  // It comes to rest only at angles there is a picture of, so a still robot is always sharp.
  face(pan, tilt) {
    this.pan.to = limit(Math.round(pan / PAN) * PAN, -FAR, FAR);
    this.tilt.to = limit(Math.round((tilt - REST) / TILT) * TILT + REST, LOW, HIGH);
  }

  // Follows a neck that moves by itself, and settles on the nearest picture once that has stopped.
  follow(pan, tilt) { this.pan.at = pan; this.tilt.at = tilt; this.moved = performance.now(); }

  step(dt) {
    if (this.moved && performance.now() - this.moved > 250) { this.moved = 0; this.face(this.pan.at, this.tilt.at); }
    if (!this.moved) { this.pan.step(dt); this.tilt.step(dt); }
    this.paint();
  }

  // The outline of the front, and every face of the skin with how large it looks, in one of the pictures.
  look(p, t) {
    const name = `${p}_${t}`;
    if (!this.seen.has(name)) this.seen.set(name, { at: project(SKIN, p, t), edge: project(EDGE, p, t) });
    return this.seen.get(name);
  }

  // Wraps the pictures onto the shape of the head, face by face, each from the picture that shows it best.
  wrap(pan, tilt, pictures) {
    const g = this.skin.getContext('2d'), to = project(SKIN, pan, tilt), from = pictures.map(([p, t, part]) => [this.look(p, t).at, this.frames.get(`${p}_${t}`).head, part]);
    const size = (q, a, b, c) => (q[b] - q[a]) * (q[c + 1] - q[a + 1]) - (q[c] - q[a]) * (q[b + 1] - q[a + 1]);
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, W, H);
    for (let f = 0; f < FACES.length; f += 3) {
      const a = FACES[f] * 2, b = FACES[f + 1] * 2, c = FACES[f + 2] * 2, big = -size(to, a, b, c);
      if (big < 0.2) continue; // it faces away
      const use = from.map(([q, image, part]) => [q, image, part * limit(-size(q, a, b, c) / big - 0.1, 0, 0.7)]).sort((x, y) => y[2] - x[2]);
      let sum = 0;
      for (const [q, image, part] of use) {
        sum += part;
        if (part < 0.002 || part / sum < 0.04) continue;
        const d = size(q, a, b, c), mx = (to[a] + to[b] + to[c]) / 3, my = (to[a + 1] + to[b + 1] + to[c + 1]) / 3;
        const xx = ((to[b] - to[a]) * (q[c + 1] - q[a + 1]) - (to[c] - to[a]) * (q[b + 1] - q[a + 1])) / d, xy = ((to[c] - to[a]) * (q[b] - q[a]) - (to[b] - to[a]) * (q[c] - q[a])) / d;
        const yx = ((to[b + 1] - to[a + 1]) * (q[c + 1] - q[a + 1]) - (to[c + 1] - to[a + 1]) * (q[b + 1] - q[a + 1])) / d, yy = ((to[c + 1] - to[a + 1]) * (q[b] - q[a]) - (to[b + 1] - to[a + 1]) * (q[c] - q[a])) / d;
        g.save();
        g.globalAlpha = part / sum;
        g.beginPath();
        for (const i of [a, b, c]) { // a hair larger than it is, so no line shows between two faces
          const dx = to[i] - mx, dy = to[i + 1] - my, more = 1 + 0.8 / Math.max(1, Math.hypot(dx, dy));
          g.lineTo(mx + dx * more, my + dy * more);
        }
        g.clip();
        g.setTransform(xx, yx, xy, yy, to[a] - xx * q[a] - xy * q[a + 1], to[a + 1] - yx * q[a] - yy * q[a + 1]);
        g.drawImage(image, 0, 0, W, H);
        g.restore();
      }
    }
  }

  // Between two pictures the skin is wrapped onto its shape and the front is bent to the exact angle, so every edge stays one
  // clean line. What is behind the head stands still, so that part can simply fade.
  paint() {
    const pan = limit(this.pan.at, -FAR, FAR), tilt = limit(this.tilt.at, LOW, HIGH), key = `${pan.toFixed(2)} ${tilt.toFixed(2)}`;
    if (this.drawn === key) return;
    this.drawn = key;
    const p0 = Math.min(FAR - PAN, Math.floor(pan / PAN) * PAN), t0 = Math.min(HIGH - TILT, Math.floor((tilt - LOW) / TILT) * TILT + LOW);
    const u = (pan - p0) / PAN, v = (tilt - t0) / TILT, g = this.body.getContext('2d');
    const four = [[p0, t0, (1 - u) * (1 - v)], [p0 + PAN, t0, u * (1 - v)], [p0, t0 + TILT, (1 - u) * v], [p0 + PAN, t0 + TILT, u * v]];
    const corners = [0, 1, 2, 3].map((i) => [0, 1].map((j) => four.reduce((s, [p, t, part]) => s + WHERE[`${p},${t}`][i][j] * part, 0)));
    const has = ([p, t]) => this.frames.has(`${p}_${t}`), front = [[0, REST, 1]].filter(has);
    let there = four.filter((a) => a[2] > 0.02 && has(a));
    if (!there.length) there = front;
    let sum = 0;
    g.clearRect(0, UNDER, W, H - UNDER);
    for (const [p, t, part] of there) { sum += part; g.globalAlpha = part / sum; g.drawImage(this.frames.get(`${p}_${t}`).under, 0, UNDER, W, H - UNDER); }
    g.globalAlpha = 1;
    const soft = (x) => { const y = limit((x - 0.35) / 0.3, 0, 1); return y * y * (3 - 2 * y); }; // mostly one picture, a short change halfway
    const a = soft(u), b = soft(v), near = [(1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b];
    let heads = four.map(([p, t], i) => [p, t, near[i]]).filter((x) => x[2] > 0.001 && has(x)).sort((x, y) => y[2] - x[2]);
    if (!heads.length) heads = there.slice(0, 1);
    const still = !u && !v;
    this.skin.hidden = still;
    if (!still) this.wrap(pan, tilt, four.map(([p, t], i) => [p, t, near[i] + 0.004]).filter(has));
    sum = 0;
    this.heads.forEach((sheetOf, i) => {
      sheetOf.hidden = !heads[i];
      if (!heads[i]) return;
      const [p, t, part] = heads[i], name = `${p}_${t}${still ? '' : ' front'}`;
      sum += part;
      if (sheetOf.dataset.shows !== name) {
        const c = sheetOf.getContext('2d');
        c.clearRect(0, 0, W, H);
        c.save();
        if (!still) { const { edge } = this.look(p, t); c.beginPath(); for (let j = 0; j < edge.length; j += 2) c.lineTo(edge[j], edge[j + 1]); c.clip(); }
        c.drawImage(this.frames.get(`${p}_${t}`).head, 0, 0, W, H);
        c.restore();
        sheetOf.dataset.shows = name;
      }
      sheetOf.style.opacity = part / sum;
      sheetOf.style.transform = still ? 'none' : bend(WHERE[`${p},${t}`], corners);
    });
    this.screen.style.transform = css(sheet(GLASS.W, GLASS.H, corners));
  }

  light(mode) { this.glow.style.backgroundColor = GLOW[mode] ?? GLOW.idle; this.glow.style.opacity = mode === 'sleeping' ? 0.35 : 1; }
}

// Picture points to a millimetre, read off the screen's own corners.
const perMm = () => { const [a, b] = WHERE[`0,${REST}`]; return (b[0] - a[0]) / GLASS.mm; };
const FRAME = { W, H };
const NECK = { FAR, LOW, HIGH, REST };
window.Buddy = Object.assign(window.Buddy ?? {}, { Body, perMm, FRAME, NECK });
}

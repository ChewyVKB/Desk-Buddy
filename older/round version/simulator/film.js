'use strict';
// A short study video, drawn as it plays: how the Moon makes tides. 1280 by 720, like any wide video, with its words
// near the edges, because that is what a round screen could cut off.
{
  const TAU = Math.PI * 2;
  const ease = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
  const LINES = [
    [0.2, 'The Moon pulls on the ocean.'], [2.3, 'On the side that faces it, the water rises in a bulge.'],
    [6.0, 'On the far side, there is a second bulge.'], [9.1, 'The Earth turns underneath them once a day.'],
    [11.9, 'So most coasts get two high tides, and two low ones.'],
  ];
  const stars = Array.from({ length: 90 }, (_, i) => [(i * 733) % 1280, (i * 397) % 720, 0.6 + ((i * 7) % 5) / 4]);

  function draw(g, t) {
    g.globalAlpha = 1;
    const sky = g.createLinearGradient(0, 0, 0, 720);
    sky.addColorStop(0, '#0b1030'); sky.addColorStop(1, '#1b2554');
    g.fillStyle = sky; g.fillRect(0, 0, 1280, 720);
    g.fillStyle = '#cdd6ff';
    for (const [x, y, r] of stars) { g.globalAlpha = 0.35 + 0.3 * Math.sin(t * 1.3 + x); g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); }
    g.globalAlpha = 1;
    const ex = 520, ey = 352, R = 148;
    const near = ease((t - 1.6) / 1.8), far = ease((t - 7.2) / 1.2), turn = Math.max(0, t - 9) * 0.62;
    // water: a circle pulled out toward the Moon, and later away from it too
    g.beginPath();
    for (let i = 0; i <= 120; i++) {
      const a = (i / 120) * TAU, c = Math.cos(a);
      const out = R + 24 + 62 * (c > 0 ? near * c ** 4 : far * c ** 4) - 12 * Math.max(near, far) * Math.sin(a) ** 4;
      g.lineTo(ex + Math.cos(a) * out, ey + Math.sin(a) * out);
    }
    g.closePath();
    const sea = g.createLinearGradient(ex - 230, 0, ex + 230, 0);
    sea.addColorStop(0, '#2f7fe6'); sea.addColorStop(0.5, '#1f5fc4'); sea.addColorStop(1, '#55b4ff');
    g.fillStyle = sea; g.fill();
    // land, turning
    g.save(); g.beginPath(); g.arc(ex, ey, R, 0, TAU); g.clip();
    g.fillStyle = '#2766b8'; g.fillRect(ex - R, ey - R, 2 * R, 2 * R);
    g.translate(ex, ey); g.rotate(turn); g.fillStyle = '#58b368';
    for (const [x, y, w, hh, r] of [[-62, -58, 66, 44, 0.5], [58, -10, 50, 74, -0.3], [-40, 74, 58, 34, 0.2], [18, -108, 44, 20, 0]]) { g.beginPath(); g.ellipse(x, y, w, hh, r, 0, TAU); g.fill(); }
    g.restore();
    g.save(); g.beginPath(); g.arc(ex, ey, R, 0, TAU); g.clip();
    const shade = g.createRadialGradient(ex + 60, ey - 50, 30, ex, ey, R * 1.15);
    shade.addColorStop(0, 'rgba(255,255,255,.18)'); shade.addColorStop(1, 'rgba(4,8,40,.5)');
    g.fillStyle = shade; g.fillRect(ex - R, ey - R, 2 * R, 2 * R); g.restore();
    // a little flag on the coast, to follow round
    if (t > 9) {
      const a = turn - 0.25, x = ex + Math.cos(a) * R, y = ey + Math.sin(a) * R;
      g.save(); g.translate(x, y); g.rotate(a + TAU / 4); g.strokeStyle = '#fff'; g.lineWidth = 4; g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -44); g.stroke();
      g.fillStyle = '#ff6b5e'; g.beginPath(); g.moveTo(0, -44); g.lineTo(30, -34); g.lineTo(0, -24); g.fill(); g.restore();
    }
    // the Moon and its pull
    const mx = 1065, my = 340 + Math.sin(t * 0.7) * 8;
    g.fillStyle = '#e8e6dc'; g.beginPath(); g.arc(mx, my, 58, 0, TAU); g.fill();
    g.fillStyle = 'rgba(120,118,110,.35)';
    for (const [x, y, r] of [[-18, -16, 13], [20, 8, 17], [-10, 26, 9], [22, -28, 8]]) { g.beginPath(); g.arc(mx + x, my + y, r, 0, TAU); g.fill(); }
    g.strokeStyle = '#ffd27a'; g.lineCap = 'round'; g.lineWidth = 6;
    for (let i = 0; i < 3; i++) {
      const p = (t * 0.5 + i / 3) % 1, x = 960 - p * 170;
      g.globalAlpha = Math.sin(p * Math.PI) * (0.4 + 0.6 * near); g.beginPath(); g.moveTo(x + 14, my - 16); g.lineTo(x, my); g.lineTo(x + 14, my + 16); g.stroke();
    }
    g.globalAlpha = 1;
    const tag = (text, x, y, on) => { if (on <= 0) return; g.globalAlpha = on; g.fillStyle = '#fff'; g.font = '500 30px Round, sans-serif'; g.textAlign = 'center'; g.fillText(text, x, y); g.globalAlpha = 1; };
    tag('Moon', mx, my + 100, 1); tag('High tide', 820, 262, near * (1 - ease((t - 9.2) / 0.6)) + ease((t - 12.2) / 0.6)); tag('High tide', 226, 262, far * (1 - ease((t - 9.2) / 0.6)) + ease((t - 12.2) / 0.6));
    tag('Low tide', ex, 146, ease((t - 14.2) / 0.6));
    g.textAlign = 'left'; g.fillStyle = '#fff'; g.font = '600 44px Round, sans-serif'; g.fillText('How tides work', 48, 78);
    const line = LINES.findLast(([at]) => t >= at)?.[1] ?? '';
    g.font = '400 34px Text, sans-serif'; g.textAlign = 'center';
    const w = g.measureText(line).width + 56;
    g.fillStyle = 'rgba(6,9,30,.72)'; g.beginPath(); g.roundRect(640 - w / 2, 622, w, 62, 31); g.fill();
    g.fillStyle = '#fff'; g.fillText(line, 640, 664);
  }

  // Its clock follows the narrator when there is sound, and runs by itself when there is none.
  class Film {
    constructor(length) { this.length = length; this.at = 0; this.since = null; }
    time() { return this.since === null ? this.at : Math.min(this.length, this.at + (performance.now() - this.since) / 1000); }
    play() { if (this.time() >= this.length - 0.05) this.at = 0; if (this.since === null) this.since = performance.now(); }
    pause() { this.at = this.time(); this.since = null; }
    draw(g, t) { draw(g, t); }
  }
  window.Buddy = Object.assign(window.Buddy ?? {}, { Film });
}

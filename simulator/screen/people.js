'use strict';
// Made by tools/from_robot.py from the robot's own file. Change that one.
{
// People in the drawn room. You can drag them; a tap makes one speak; and two of them can talk to each other.

const SHAPE = '<svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="23" r="13"/><path d="M8 58c2-15 11-21 24-21s22 6 24 21z"/></svg><span></span><p></p>';
const CALLS = ['Hey, over here!', 'Look at me.', 'Can you see me?'];
const TALK = [[0, 'Lunch after class?'], [1, 'Sure, twelve thirty?'], [0, 'Meet you at the library.'], [1, 'Good. See you there!']];

class People {
  constructor(room) {
    this.room = room;
    this.speaker = null; // whoever spoke last
    this.talking = false;
    this.list = [['You', 0.13, 0.3], ['Ana', 0.87, 0.62]].map(([name, x, y]) => this._make({ name, x, y }));
  }

  _make(p) {
    p.el = Object.assign(document.createElement('button'), { type: 'button', className: 'person', hidden: true, innerHTML: SHAPE });
    p.el.querySelector('span').textContent = p.name;
    this.room.append(p.el);
    let from = null;
    p.el.addEventListener('pointerdown', (e) => { p.el.setPointerCapture(e.pointerId); from = { x: e.clientX, y: e.clientY, px: p.x, py: p.y, moved: false }; });
    p.el.addEventListener('pointermove', (e) => {
      if (!from) return;
      const dx = e.clientX - from.x, dy = e.clientY - from.y, box = this.room.getBoundingClientRect();
      from.moved ||= Math.hypot(dx, dy) > 6;
      p.x = Math.min(0.96, Math.max(0.04, from.px + dx / box.width));
      p.y = Math.min(0.92, Math.max(0.08, from.py + dy / box.height));
      this.place();
    });
    p.el.addEventListener('pointerup', () => { if (from && !from.moved) this.speak(p, CALLS[Math.floor(Math.random() * CALLS.length)]); from = null; });
    return p;
  }

  place() {
    for (const p of this.list) {
      p.el.style.transform = `translate(calc(${p.x * this.room.clientWidth}px - 50%), calc(${p.y * this.room.clientHeight}px - 50%))`;
      p.el.classList.toggle('right', p.x > 0.6);
      p.el.classList.toggle('high', p.y * this.room.clientHeight < 130);
    }
  }

  speak(p, text) {
    for (const q of this.list) q.el.classList.toggle('speaks', q === p);
    p.el.querySelector('p').textContent = text;
    this.speaker = p;
    clearTimeout(this.quiet);
    this.quiet = setTimeout(() => p.el.classList.remove('speaks'), 1100 + text.length * 55);
  }

  // Brings them in and lets them talk, or sends them away.
  talk(on) {
    clearTimeout(this.next);
    this.talking = on;
    this.speaker = null;
    for (const p of this.list) { p.el.hidden = !on; p.el.classList.remove('speaks'); }
    this.place();
    if (!on) return;
    let line = 0;
    const go = () => {
      const [who, text] = TALK[line++ % TALK.length];
      this.speak(this.list[who], text);
      this.next = setTimeout(go, 2600 + text.length * 45);
    };
    this.next = setTimeout(go, 500);
  }

  get speaksNow() { return this.list.find((p) => p.el.classList.contains('speaks')) ?? null; }
}
window.Buddy = Object.assign(window.Buddy ?? {}, { People });
}

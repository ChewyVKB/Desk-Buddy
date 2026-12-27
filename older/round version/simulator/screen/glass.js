'use strict';
// One screen: messages from the robot become light and cards, touches go back. This is the robot's own app.js made into a
// class, so the page can show a round and a squarish one side by side. Pictures and videos filling the glass are new.
{
  const { Face, makeCards, clock, h, icon } = window.Buddy;

  // Everything is measured in units of 0.1095 mm, so the two shapes keep their true sizes next to each other.
  const SHAPES = {
    round: { round: true, size: 800, mm: 87.6, eye: 1, faceY: 388, smallY: 128, C: 400, TOP: 208, LEFT: 28, W: 744, H: 564,
      less: 0, k: 1, tall: 66, gap: 10, quizBottom: 706, shownBottom: 548, under: 98, fadeAt: 720 },
    square: { round: false, size: 658, mm: 72, corner: 160, foot: 142, eye: 0.9, faceY: 320, smallY: 80, C: 329, TOP: 150, LEFT: 18, W: 622, H: 490,
      less: 46, k: 0.84, tall: 58, gap: 8, quizBottom: 612, shownBottom: 470, under: 82, fadeAt: 640 },
  };

  // The biggest box of a picture's shape that fits the glass uncut, and how much of the glass it leaves for the eyes.
  function whole(geo, ratio) {
    const S = geo.size;
    if (geo.round) {
      const d = S - 8, height = d / Math.hypot(1, ratio), width = height * ratio;
      return { left: (S - width) / 2, top: (S - height) / 2, width, height, radius: Math.min(30, height / 8) };
    }
    // The corners of the picture are rounded too, and they have to lie inside the round corners of the glass.
    const R = geo.corner, round = (w, h) => Math.min(60, w / 6, h / 6);
    const fits = (w, h, top) => [top, S - h - top].every((edge) => {
      const r = round(w, h), dx = R - (S - w) / 2 - r, dy = R - edge - r;
      return edge >= 0 && (dx <= 0 || dy <= 0 || Math.hypot(dx, dy) <= R - r + 0.5);
    });
    let width = Math.min(S, S * ratio);
    if (!fits(width, width / ratio, (S - width / ratio) / 2)) {
      let low = 0;
      for (let i = 0; i < 22; i++) { const w = (low + width) / 2; fits(w, w / ratio, (S - w / ratio) / 2) ? low = w : width = w; }
      width = low;
    }
    const height = width / ratio, free = S - height;
    // It moves down a little when that makes room for the eyes above it.
    const top = [free > 240 ? free * 0.56 : 118].find((t) => fits(width, height, t)) ?? free / 2;
    return { left: (S - width) / 2, top, width, height, radius: round(width, height) };
  }

  class Glass {
    constructor(shape, hub) {
      this.shape = shape;
      this.geo = SHAPES[shape];
      this.hub = hub;
      const make = (tag, props = {}) => h(tag, props);
      const S = this.geo.size;
      this.canvas = make('canvas.face', { width: S, height: S, 'aria-label': 'The robot’s face' });
      this.show = make('div.show');
      this.credit = make('div.credit');
      this.paused = make('div.paused', { hidden: true });
      this.paused.append(icon('play'));
      this.words = make('p.words', { 'aria-live': 'polite' });
      this.chip = make('button.chip', { hidden: true });
      this.sheet = make('section.sheet');
      this.count = make('div.count', { hidden: true });
      this.toast = make('div.toast', { role: 'status' });
      this.el = h(`div.glass.${shape}`, {}, this.canvas, this.show, this.credit, this.paused, this.words, this.chip, this.sheet, this.count, this.toast);
      this.face = new Face(this.canvas, this.geo);
      this.cards = makeCards(this.geo);
      this.view = { kind: 'face', data: {} };
      this.confirm = this.music = this.current = this.picture = null;
      this.status = {};
      this.shownFor = '';
      this.mode = 'idle';
      this.isPrivate = this.muted = false;
      this.linked = true;
      this.later = {};
      this.ui = {
        type: (text) => hub.typed(text),
        verdict: (id, answer, held) => hub.verdict(id, answer, held),
        timerEnds: (d) => {
          const due = (this.status.timers ?? []).map((t) => Date.parse(t.due));
          return due.length ? due.reduce((a, b) => (Math.abs(b - d.ends) < Math.abs(a - d.ends) ? b : a)) : d.ends;
        },
      };
      this.send = (what, value = '') => hub.tap(what, value);
      this._fingers();
      this.ticker = setInterval(() => this.tick(), 250);
      this.face.start();
    }

    remove() { window.removeEventListener('pointerup', this.lift); clearInterval(this.ticker); this.face.stop(); this._drop(); this.el.remove(); }
    after(name, ms, run) { clearTimeout(this.later[name]); this.later[name] = setTimeout(run, ms); }

    // -- the sheet ----------------------------------------------------------------------------------

    // A question to approve covers everything. Music shows itself for a while when a song begins.
    wanted() {
      if (this.confirm) return ['confirm', this.confirm];
      if (this.view.kind === 'picture') return ['picture', this.view.data];
      if (this.cards[this.view.kind]) return [this.view.kind, this.view.data];
      if (this.music?.open) return ['music', this.music];
      return ['face', null];
    }

    render(force = false) {
      const [kind, data] = this.wanted(), { sheet, face } = this;
      if (kind === 'picture') this._picture(data); else if (this.picture) this._drop();
      const id = kind === 'face' || kind === 'picture' ? kind : kind + JSON.stringify(data);
      if (id === this.shownFor && !force) return;
      const sameKind = this.shownFor.startsWith(kind);
      this.shownFor = id;
      const old = [...sheet.querySelectorAll('.page')];
      if (kind === 'face' || kind === 'picture') {
        sheet.classList.remove('up');
        this.current = null;
        if (kind === 'face') { face.compact(false); face.progress = null; }
        this.after('empty', 640, () => sheet.replaceChildren());
        if (kind === 'picture') this.words.classList.remove('on');
        return;
      }
      clearTimeout(this.later.empty);
      const page = this.cards[kind](data, this.send, this.ui);
      page.began = performance.now();
      page.classList.add('in');
      for (const o of old) { o.classList.add('out'); setTimeout(() => o.remove(), 240); }
      sheet.append(page);
      if (!sheet.querySelector('.grab')) sheet.append(h('button.grab', { 'aria-label': 'Close', onclick: () => this.dismiss() }));
      page.fit?.();
      this.current = page;
      this.tick();
      requestAnimationFrame(() => requestAnimationFrame(() => page.classList.remove('in')));
      sheet.classList.add('up');
      face.compact(true);
      if (!sameKind) this.words.classList.remove('on');
    }

    dismiss() {
      if (this.confirm) this.hub.verdict(this.confirm.id, 'no', false);
      else if (this.picture || this.cards[this.view.kind]) this.send('close');
      else if (this.music) this.send('music', 'fold');
    }

    tick() {
      const { face, current, music, status } = this;
      if (current) {
        if (current.every && !current.every()) this.send('close');
        const left = current.timer ? 1 - (performance.now() - current.began) / 1000 / current.timer : null;
        face.progress = left ?? current.progress ?? null;
        face.progressColour = current.colour ?? (left !== null && left < 0.2 ? [255, 130, 144] : null);
        if (left !== null && left <= 0 && !current.over) { current.over = true; this.send('late'); }
      }
      const soon = (status.timers ?? [])[0];
      let text = '';
      if (!current && !this.picture) {
        if (soon) text = clock((Date.parse(soon.due) - Date.now()) / 1000);
        else if (music?.playing) text = `♪ ${music.title}`;
        else if (!this.linked) text = 'On my own';
        else if (this.muted && !this.isPrivate) text = 'Muted';
      }
      this.chip.hidden = !text;
      this.chip.textContent = text;
    }

    // -- pictures and videos ------------------------------------------------------------------------

    _picture(d) {
      const item = d.items[d.at];
      if (this.picture?.item !== item) {
        this._stopMedia();
        let media;
        if (item.film) {
          media = h('canvas', { width: 1280, height: 720 });
          const g = media.getContext('2d');
          const paint = () => { if (this.picture?.media !== media) return; item.film.draw(g, item.film.time()); requestAnimationFrame(paint); };
          requestAnimationFrame(paint);
        } else if (item.video) {
          media = h('video', { src: item.src, loop: true, playsinline: true });
          media.muted = !this.first;
          media.play().catch(() => { media.muted = true; media.play().catch(() => {}); });
        } else {
          media = h('img', { src: item.src, alt: item.title ?? '' });
        }
        this.show.replaceChildren(media);
        this.picture = { item, media };
        this.credit.replaceChildren(item.title ?? '', item.credit ? h('small', {}, item.credit) : '');
        this.credit.classList.toggle('on', Boolean(item.title));
        this.after('credit', 3800, () => this.credit.classList.remove('on'));
      }
      this.box = d.size === 'fill' ? { left: 0, top: 0, width: this.geo.size, height: this.geo.size, radius: this.geo.round ? 400 : this.geo.corner }
        : whole(this.geo, item.ratio);
      const b = this.box, s = this.show.style;
      Object.assign(s, { left: `${b.left}px`, top: `${b.top}px`, width: `${b.width}px`, height: `${b.height}px`, borderRadius: `${b.radius}px` });
      this.show.classList.add('up');
      const room = b.top > 112; // the small eyes are about 73 units tall
      this.face.compact(true);
      this.face.smallY = room ? Math.max(b.top / 2 + (this.geo.round ? 14 : 4), 60) : this.geo.smallY;
      this.face.gone.to = room ? 0 : 1;
      this.face.progress = item.film ? item.film.time() / item.film.length : d.items.length > 1 ? (d.at + 1) / d.items.length : null;
      if (item.film || item.video) this.after('playing', 0, () => this._playing());
      const still = d.paused;
      this.paused.hidden = !still;
      if (item.video) still ? this.picture.media.pause() : this.picture.media.play().catch(() => {});
    }

    _playing() {
      const p = this.picture;
      if (!p) return;
      const { item, media } = p;
      this.face.progress = item.film ? item.film.time() / item.film.length : media.duration ? media.currentTime / media.duration : null;
      this.after('playing', 120, () => this._playing());
    }

    _stopMedia() { const m = this.picture?.media; if (m?.pause) { m.pause(); m.removeAttribute('src'); m.load(); } }

    _drop() {
      this._stopMedia();
      this.picture = null;
      this.show.classList.remove('up');
      this.credit.classList.remove('on');
      this.paused.hidden = true;
      this.face.smallY = null;
      this.face.gone.to = 0;
    }

    // -- words under the face -----------------------------------------------------------------------

    caption(m) {
      const mine = m.role === 'you', { words } = this;
      // Its own words are written out only when they can't be heard, or when reading along helps.
      if (!m.text || (!mine && !(this.muted || this.isPrivate || this.status.french))) { if (mine) words.classList.remove('on'); return; }
      if (this.current || this.picture) { // a card has the room below, so an answer nobody can hear goes above it
        if (!mine && (this.muted || this.isPrivate)) this._aside(m.text);
        return;
      }
      const text = m.text.length > 130 ? `… ${m.text.slice(-126).replace(/^\S*\s/, '')}` : m.text;
      words.textContent = text;
      words.classList.toggle('you', mine);
      words.classList.add('on');
      this.after('words', mine ? 2400 : 2600 + text.length * 55, () => words.classList.remove('on'));
    }

    // Two short lines at a time, so they never reach the card.
    _aside(text) {
      const parts = text.match(/\S.{0,56}\S(?=\s|$)|\S+/g) ?? [], next = () => {
        const part = parts.shift();
        if (!part) return;
        this.say('', part);
        this.after('aside', 900 + part.length * 48, next);
      };
      next();
    }

    say(title, text) {
      this.toast.replaceChildren(title ? h('b', {}, title) : '', text);
      this.toast.classList.add('on');
      this.after('toast', 2600 + text.length * 50, () => this.toast.classList.remove('on'));
    }

    // -- messages from the robot --------------------------------------------------------------------

    receive(m) {
      const { face } = this;
      switch (m.t) {
        case 'mode':
          this.mode = m.mode;
          face.setMode(m.mode);
          face.dim.to = m.mode === 'sleeping' ? 0.6 : 1;
          if (m.mode !== 'speaking') face.level = 0;
          break;
        case 'gaze': face.gaze(m.x, m.y); break;
        case 'mouth': if (this.mode === 'speaking') face.level = m.level; break;
        case 'hearing': if (this.mode === 'listening') face.level = m.level; break;
        case 'feel': face.feel(m.name); break;
        case 'private':
          this.isPrivate = face.private = m.on;
          if (m.on) this.say('Privacy', 'Microphones and camera are off');
          break;
        case 'link': this.linked = m.up; this.tick(); break;
        case 'volume': this.muted = m.level === 0; this.tick(); break;
        case 'night': this.el.classList.toggle('night', m.on); break;
        case 'status': this.status = m; this.tick(); break;
        case 'caption': this.caption(m); break;
        case 'view': this.view = { kind: m.kind, data: m.data }; this.render(); break;
        case 'confirm': this.confirm = m; this.render(); break;
        case 'confirm_gone': if (this.confirm?.id === m.id) { this.confirm = null; this.render(); } break;
        case 'music': this.music = m.track ? { ...m.track, position: m.position } : null; this.render(); this.tick(); break;
        case 'toast': this.say(m.title, m.text); break;
        case 'chime': face.feel('perk'); break;
        case 'look':
          this.count.hidden = m.count < 0;
          this.count.classList.toggle('flash', m.count === 0);
          this.count.replaceChildren(m.count > 0 ? h('span', {}, String(m.count)) : '');
          face.compact(m.count >= 0 || Boolean(this.current));
          face.gone.to = m.count >= 0 ? 1 : 0;
          this.sheet.style.visibility = m.count >= 0 ? 'hidden' : '';
          break;
      }
    }

    // -- fingers ------------------------------------------------------------------------------------

    _fingers() {
      let down = null;
      const { el } = this;
      const units = () => this.geo.size / (el.getBoundingClientRect().width || this.geo.size); // the page draws the glass at any size
      // A finger may leave the glass before it lifts, so the end of a swipe is heard anywhere on the page.
      el.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY, e.timeStamp]; });
      window.addEventListener('pointerup', this.lift = (e) => {
        if (!down) return;
        const k = units(), dx = (e.clientX - down[0]) * k, dy = (e.clientY - down[1]) * k, quick = e.timeStamp - down[2] < 700;
        const still = Math.hypot(dx, dy) < 24;
        down = null;
        const onCard = e.target.closest?.('.sheet .scroll');
        if (this.picture && !this.confirm) {
          if (still) this.send('picture', 'tap');
          else if (dy > 90 && dy > Math.abs(dx)) this.dismiss();
          else if (Math.abs(dx) > 70) this.send('picture', dx < 0 ? 'next' : 'back');
          return;
        }
        if (this.current && !onCard && quick && dy > 90) this.dismiss();
        else if (still && quick && e.target === this.canvas) this.current ? this.dismiss() : this.hub.poke();
      });
      this.chip.addEventListener('click', () => { if (this.music) this.send('music', 'open'); });
      el.addEventListener('contextmenu', (e) => e.preventDefault());
      el.addEventListener('dragstart', (e) => e.preventDefault());
    }
  }

  window.Buddy = Object.assign(window.Buddy ?? {}, { Glass, SHAPES, whole });
}

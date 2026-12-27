'use strict';
// Made by tools/from_robot.py from the robot's own file. Change that one.
{
const { cards, Face, GLASS, clock, h, icon } = window.Buddy;
// The screen: messages from the robot become light and cards, touches go back. The same file runs on the robot and in the
// simulator; `hub` is whoever listens to the fingers: tap(what, value), typed(text), verdict(id, answer, held), poke().


class Glass {
  constructor(hub, sharp) {
    this.hub = hub;
    this.canvas = h('canvas.face', { 'aria-label': 'The robot’s face' });
    this.behind = h('canvas.behind', { width: 64, height: 36 }); // the picture again, soft, where the picture itself doesn't reach
    this.media = h('div.media');
    this.show = h('div.show', {}, this.behind, this.media);
    this.credit = h('div.credit');
    this.along = h('i');
    this.line = h('div.line', {}, this.along);
    this.paused = h('div.paused', { hidden: true }, icon('play'));
    this.words = h('p.words', { 'aria-live': 'polite' });
    this.chip = h('button.chip', { hidden: true });
    this.sheet = h('section.sheet', { 'aria-live': 'polite' });
    this.count = h('div.count', { hidden: true });
    this.toast = h('div.toast', { role: 'status' });
    this.shade = h('div.shade', { 'aria-hidden': 'true' });
    this.el = h('div.glass', {}, this.canvas, this.words, this.sheet, this.chip, this.show, this.credit, this.line, this.paused, this.count, this.toast, this.shade);
    this.face = new Face(this.canvas, sharp);
    this.view = { kind: 'face', data: {} };
    this.confirm = this.music = this.current = this.picture = null;
    this.status = {};
    this.shownFor = '';
    this.mode = 'idle';
    this.isPrivate = this.muted = this.pretend = false;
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

  // -- the sheet ------------------------------------------------------------------------------------

  // A question to approve covers everything. Music shows itself for a while when a song begins.
  wanted() {
    if (this.confirm) return ['confirm', this.confirm];
    if (this.view.kind === 'picture') return ['picture', this.view.data];
    if (cards[this.view.kind]) return [this.view.kind, this.view.data];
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
      face.progress = null;
      face.compact(false);
      this.after('empty', 560, () => sheet.replaceChildren());
      if (kind === 'picture') this._hush();
      this.tick();
      return;
    }
    clearTimeout(this.later.empty);
    const page = cards[kind](data, this.send, this.ui);
    page.dataset.kind = kind;
    page.began = performance.now();
    page.classList.add('in');
    for (const o of old) { o.classList.add('out'); setTimeout(() => o.remove(), 240); }
    sheet.append(page);
    if (!sheet.querySelector('.grab')) sheet.append(h('button.grab', { 'aria-label': 'Close', onclick: () => this.dismiss() }, icon('close')));
    page.fit?.();
    this.current = page;
    this.tick();
    requestAnimationFrame(() => requestAnimationFrame(() => page.classList.remove('in')));
    sheet.classList.add('up');
    sheet.classList.toggle('asks', kind === 'confirm' || kind === 'ask' || kind === 'pop');
    face.compact(true);
    if (!sameKind) this._hush();
  }

  dismiss() {
    if (this.confirm) this.hub.verdict(this.confirm.id, 'no', false);
    else if (this.picture || cards[this.view.kind]) this.send('close');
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
    // One quiet line: under the eyes, or under the small eyes next to a card.
    const soon = (status.timers ?? [])[0], kind = current?.dataset.kind;
    let text = '';
    if (!this.picture) {
      if (soon && kind !== 'timer') text = clock((Date.parse(soon.due) - Date.now()) / 1000);
      else if (current) text = '';
      else if (music?.playing) text = `♪ ${music.title}`;
      else if (!this.linked) text = 'On my own';
      else if (this.muted && !this.isPrivate && !this.pretend) text = 'Muted';
    }
    this.chip.hidden = !text;
    this.chip.textContent = text;
    this.chip.classList.toggle('aside', Boolean(current));
  }

  // -- pictures and videos --------------------------------------------------------------------------

  // Always the whole glass. What has another shape than the glass gets its own soft colours beside it, never black bars.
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
      } else if (item.youtube) {
        media = h('iframe', { src: `https://www.youtube-nocookie.com/embed/${item.youtube}?autoplay=1&rel=0&playsinline=1`,
          allow: 'autoplay; encrypted-media', sandbox: 'allow-scripts allow-same-origin allow-presentation', title: item.title || 'Video' });
      } else if (item.video) {
        media = h('video', { src: item.src, loop: true, playsinline: true });
        media.muted = Boolean(item.quiet);
        media.play().catch(() => { media.muted = true; media.play().catch(() => {}); });
      } else {
        media = h('img', { src: item.src, alt: item.title ?? '', referrerpolicy: 'no-referrer' });
      }
      for (const e of ['load', 'loadeddata']) media.addEventListener(e, () => this._soft());
      this.media.replaceChildren(media);
      this.picture = { item, media };
      this.credit.replaceChildren(item.title ?? '', item.credit ? h('small', {}, item.credit) : '');
      this._name();
    }
    // An ordinary photo fills the glass too: it loses a strip at the edge that nobody misses. A drawing with words doesn't.
    const near = !item.ratio || Math.abs(Math.log(item.ratio / (GLASS.W / GLASS.H))) < 0.18;
    this.show.classList.toggle('fill', d.size === 'fill' || (near && d.size !== 'whole'));
    this.show.classList.add('up');
    this.face.gone.to = 1;
    this._along();
    this.paused.hidden = !d.paused;
    if (item.video) d.paused ? this.picture.media.pause() : this.picture.media.play().catch(() => {});
    if (d.paused) this._name();
  }

  _name() {
    this.credit.classList.toggle('on', Boolean(this.credit.textContent));
    this.line.classList.add('on');
    this.after('credit', 3800, () => { this.credit.classList.remove('on'); this.line.classList.remove('on'); });
  }

  _soft() {
    const p = this.picture;
    if (!p || p.media.tagName === 'IFRAME') return;
    const m = p.media, w = m.videoWidth || m.naturalWidth || m.width, hi = m.videoHeight || m.naturalHeight || m.height;
    if (!w) return;
    if (!p.item.ratio) { p.item.ratio = w / hi; this._picture(this.view.data); }
    const k = Math.max(64 / w, 36 / hi), g = this.behind.getContext('2d');
    try { g.drawImage(m, (64 - w * k) / 2, (36 - hi * k) / 2, w * k, hi * k); } catch { /* it isn't ready yet */ }
  }

  _along() {
    const p = this.picture;
    if (!p) return;
    const { item, media } = p, d = this.view.data;
    const part = item.film ? item.film.time() / item.film.length : item.video && media.duration ? media.currentTime / media.duration
      : d.items?.length > 1 ? (d.at + 1) / d.items.length : null;
    this.line.hidden = part === null;
    this.along.style.width = `${(part ?? 0) * 100}%`;
    if (item.film || item.video) { if (!this.show.classList.contains('fill')) this._soft(); this.after('along', 250, () => this._along()); }
  }

  _stopMedia() { const m = this.picture?.media; if (m?.pause) { m.pause(); m.removeAttribute('src'); m.load(); } }

  _drop() {
    this._stopMedia();
    this.picture = null;
    this.show.classList.remove('up');
    this.credit.classList.remove('on');
    this.line.classList.remove('on');
    this.paused.hidden = true;
    this.face.gone.to = 0;
    this.after('media', 400, () => { if (!this.picture) this.media.replaceChildren(); });
  }

  // -- words under the face -------------------------------------------------------------------------

  caption(m) {
    const mine = m.role === 'you', { words } = this;
    // Its own words are written out only when they can't be heard, or when reading along helps.
    if (!m.text || (!mine && !(this.muted || this.isPrivate || this.status.french))) { if (mine) this._hush(); return; }
    if (this.current || this.picture) { // a card has the room, so an answer nobody can hear goes over it
      if (!mine && (this.muted || this.isPrivate)) this._aside(m.text);
      return;
    }
    const text = m.text.length > 150 ? `… ${m.text.slice(-146).replace(/^\S*\s/, '')}` : m.text;
    words.textContent = text;
    words.classList.toggle('you', mine);
    words.classList.add('on');
    this.face.lift.to = 1;
    this.after('words', mine ? 2400 : 2600 + text.length * 55, () => this._hush());
  }

  _hush() { this.words.classList.remove('on'); this.face.lift.to = 0; }

  // A line or two at a time.
  _aside(text) {
    const parts = text.match(/\S.{0,68}\S(?=\s|$)|\S+/g) ?? [], next = () => {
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

  // -- messages from the robot ----------------------------------------------------------------------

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
      case 'light': this.shade.style.opacity = 1 - m.level; break;
      case 'night': this.el.classList.toggle('night', m.on); break;
      case 'status': this.status = m; this.tick(); break;
      case 'caption': this.caption(m); break;
      case 'view': this.view = { kind: m.kind, data: m.data }; this.render(); break;
      case 'confirm': this.confirm = m; this.render(); break;
      case 'confirm_gone': if (this.confirm?.id === m.id) { this.confirm = null; this.render(); } break;
      case 'confirm_nudge': this.say('', m.text); break;
      case 'music': this.music = m.track ? { ...m.track, position: m.position } : null; this.render(true); this.tick(); break;
      case 'toast': this.say(m.title, m.text); break;
      case 'chime': face.feel('perk'); break;
      case 'look':
        this.count.hidden = m.count < 0;
        this.count.classList.toggle('flash', m.count === 0);
        this.count.replaceChildren(m.count > 0 ? h('span', {}, String(m.count)) : '');
        face.gone.to = m.count >= 0 ? 1 : 0;
        this.sheet.style.visibility = m.count >= 0 ? 'hidden' : '';
        break;
      case 'simulator': this.pretend = m.on; this.tick(); break;
    }
  }

  // -- fingers --------------------------------------------------------------------------------------

  _fingers() {
    let down = null;
    const { el } = this;
    const units = () => GLASS.W / (el.getBoundingClientRect().width || GLASS.W); // the page draws the glass at any size
    // A finger may leave the glass before it lifts, so the end of a swipe is heard anywhere on the page.
    el.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY, e.timeStamp]; });
    window.addEventListener('pointerup', this.lift = (e) => {
      if (!down) return;
      const k = units(), dx = (e.clientX - down[0]) * k, dy = (e.clientY - down[1]) * k, quick = e.timeStamp - down[2] < 700;
      const still = Math.hypot(dx, dy) < 24;
      down = null;
      const onCard = e.target.closest?.('.sheet .scroll, .sheet button');
      if (this.picture && !this.confirm) {
        if (still) { this._name(); this.send('picture', 'tap'); }
        else if (dy > 90 && dy > Math.abs(dx)) this.dismiss();
        else if (Math.abs(dx) > 70) this.send('picture', dx < 0 ? 'next' : 'back');
        return;
      }
      if (this.current && !onCard && quick && dy > 90 && dy > Math.abs(dx)) this.dismiss();
      else if (still && quick && e.target === this.canvas) this.current ? this.dismiss() : this.hub.poke();
    });
    this.chip.addEventListener('click', () => { if (this.music && !this.current) this.send('music', 'open'); });
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    el.addEventListener('dragstart', (e) => e.preventDefault());
  }
}
window.Buddy = Object.assign(window.Buddy ?? {}, { Glass });
}

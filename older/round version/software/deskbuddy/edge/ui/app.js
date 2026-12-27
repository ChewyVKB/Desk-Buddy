// The screen's side of the conversation: messages from the robot become light and cards, touches go back.

import { cards } from './cards.js';
import { Face } from './face.js';
import { clock, h } from './text.js';

const $ = (id) => document.getElementById(id);
const glass = $('glass'), sheet = $('sheet'), words = $('words'), chip = $('chip'), toast = $('toast'), count = $('count'), player = $('player');
const face = new Face($('face'));
const key = new URLSearchParams(location.hash.slice(1)).get('key') ?? '';
let socket = null;
let view = { kind: 'face', data: {} }, confirm = null, music = null, status = {}, current = null, shownFor = '';
let mode = 'idle', isPrivate = false, linked = true, muted = false, pretend = false;
const later = {};

const post = (message) => socket?.readyState === 1 && socket.send(JSON.stringify(message));
const send = (what, value = '') => post({ t: 'tap', do: what, value });
const after = (name, ms, run) => { clearTimeout(later[name]); later[name] = setTimeout(run, ms); };

const ui = {
  type: (text) => post({ t: 'typed', text }),
  verdict: (id, answer, held) => post({ t: 'verdict', id, answer, held }),
  timerEnds(d) {
    const due = (status.timers ?? []).map((t) => Date.parse(t.due));
    return due.length ? due.reduce((a, b) => (Math.abs(b - d.ends) < Math.abs(a - d.ends) ? b : a)) : d.ends;
  },
};

// -- the sheet --------------------------------------------------------------------------------------

// A question to approve covers everything. Music shows itself for a while when a song begins.
function wanted() {
  if (confirm) return ['confirm', confirm];
  if (cards[view.kind]) return [view.kind, view.data];
  if (music?.open) return ['music', music];
  return ['face', null];
}

function render(force = false) {
  const [kind, data] = wanted();
  const id = kind === 'face' ? '' : kind + JSON.stringify(data);
  if (id === shownFor && !force) return;
  const sameKind = shownFor.startsWith(kind);
  shownFor = id;
  const old = [...sheet.querySelectorAll('.page')];
  if (kind === 'face') {
    sheet.classList.remove('up');
    face.compact(false);
    face.progress = null;
    current = null;
    after('empty', 640, () => sheet.replaceChildren());
    return;
  }
  clearTimeout(later.empty);
  const page = cards[kind](data, send, ui);
  page.began = performance.now();
  page.classList.add('in');
  for (const o of old) { o.classList.add('out'); setTimeout(() => o.remove(), 240); }
  sheet.append(page);
  if (kind !== 'video' && !sheet.querySelector('.grab')) sheet.append(h('button.grab', { 'aria-label': 'Close', onclick: dismiss }));
  sheet.classList.toggle('bare', Boolean(page.bare));
  page.fit?.();
  current = page;
  tick();
  requestAnimationFrame(() => requestAnimationFrame(() => page.classList.remove('in')));
  sheet.classList.add('up');
  face.compact(true);
  if (!sameKind) hideWords();
}

function dismiss() {
  if (confirm) ui.verdict(confirm.id, 'no', false);
  else if (cards[view.kind]) send('close');
  else if (music) { music.open = false; render(); }
}

function tick() {
  if (current) {
    if (current.every && !current.every()) send('close');
    const left = current.timer ? 1 - (performance.now() - current.began) / 1000 / current.timer : null;
    face.progress = left ?? current.progress ?? null;
    face.progressColour = current.colour ?? (left !== null && left < 0.2 ? [255, 130, 144] : null);
  }
  const soon = (status.timers ?? [])[0];
  let text = '';
  if (!current) {
    if (soon) text = clock((Date.parse(soon.due) - Date.now()) / 1000);
    else if (music?.playing) text = `♪ ${music.title}`;
    else if (!linked) text = 'On my own';
    else if (muted && !isPrivate && !pretend) text = 'Muted';
  }
  chip.hidden = !text;
  chip.textContent = text;
}

// -- words under the face ---------------------------------------------------------------------------

function hideWords() { words.classList.remove('on'); }

function caption(m) {
  const mine = m.role === 'you';
  // Its own words are written out only when they can't be heard, or when reading along helps.
  if (!m.text || (!mine && !(muted || isPrivate || status.french))) { if (mine) hideWords(); return; }
  if (current) { // a card has the room below, so an answer nobody can hear goes above it
    if (!mine && (muted || isPrivate)) say('', m.text.length > 110 ? `… ${m.text.slice(-104).replace(/^\S*\s/, '')}` : m.text);
    return;
  }
  const text = m.text.length > 130 ? `… ${m.text.slice(-126).replace(/^\S*\s/, '')}` : m.text;
  words.textContent = text;
  words.classList.toggle('you', mine);
  words.classList.add('on');
  after('words', mine ? 2400 : 2600 + text.length * 55, hideWords);
}

// -- music ------------------------------------------------------------------------------------------

function play(m) {
  if (m.action === 'stop') { player.pause(); player.removeAttribute('src'); music = null; }
  if (m.action === 'pause') { player.pause(); if (music) music.playing = false; }
  if (m.action === 'play') {
    if (m.track) {
      music = { ...m.track, more: m.more, open: true, position: () => (player.duration ? player.currentTime / (music.seconds || player.duration) : null) };
      player.src = `/media/song/${m.track.id}`;
      after('music', 9000, () => { if (music) { music.open = false; render(); } });
    }
    if (music) music.playing = true;
    player.play().catch(() => { if (music) music.playing = false; });
  }
  render(true);
}
player.addEventListener('ended', () => send('music', 'ended'));
player.addEventListener('error', () => player.getAttribute('src') && say('Music', 'That song could not be played.'));

function duck() { player.volume = mode === 'idle' || mode === 'sleeping' ? 1 : 0.15; }

function say(title, text) {
  toast.replaceChildren(title ? h('b', {}, title) : '', text);
  toast.classList.add('on');
  after('toast', 2600 + text.length * 50, () => toast.classList.remove('on'));
}

// -- messages from the robot ------------------------------------------------------------------------

const hear = {
  mode(m) { mode = m.mode; face.setMode(mode); face.dim.to = mode === 'sleeping' ? 0.6 : 1; if (mode !== 'speaking') face.level = 0; duck(); },
  gaze(m) { face.gaze(m.x, m.y); },
  mouth(m) { if (mode === 'speaking') face.level = m.level; },
  hearing(m) { if (mode === 'listening') face.level = m.level; },
  feel(m) { face.feel(m.name); },
  private(m) { isPrivate = face.private = m.on; if (m.on) { player.pause(); say('Privacy', 'Microphones and camera are off'); } },
  link(m) { linked = m.up; tick(); },
  volume(m) { muted = m.level === 0; tick(); },
  night(m) { glass.classList.toggle('night', m.on); },
  status(m) { status = m; tick(); },
  caption,
  view(m) {
    if (m.kind === 'timer') m.data.ends = Date.now() + m.data.seconds * 1000;
    view = { kind: m.kind, data: m.data };
    render();
    if (m.kind === 'timer') after('timer', 6000, () => view.kind === 'timer' && send('close'));
  },
  confirm(m) { confirm = m; render(); },
  confirm_gone(m) { if (confirm?.id === m.id) { confirm = null; render(); } },
  confirm_nudge(m) { say('', m.text); },
  music: play,
  toast(m) { say(m.title, m.text); },
  chime() { face.feel('perk'); },
  look(m) {
    count.hidden = m.count < 0;
    count.classList.toggle('flash', m.count === 0);
    count.replaceChildren(m.count > 0 ? h('span', {}, String(m.count)) : '');
    face.compact(m.count >= 0 || Boolean(current));
    sheet.style.visibility = m.count >= 0 ? 'hidden' : '';
  },
  simulator(m) { pretend = m.on; document.body.classList.toggle('mouse', m.on); tick(); },
};

export function receive(message) { hear[message.t]?.(message); }

function connect() {
  socket = new WebSocket(`ws://${location.host}/ws`);
  socket.onopen = () => post({ key });
  socket.onmessage = (e) => receive(JSON.parse(e.data));
  socket.onclose = () => { hear.mode({ mode: 'sleeping' }); setTimeout(connect, 1000); };
}

// -- fingers ----------------------------------------------------------------------------------------

let down = null;
glass.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY, e.timeStamp]; });
glass.addEventListener('pointerup', (e) => {
  if (!down) return;
  const dy = e.clientY - down[1], quick = e.timeStamp - down[2] < 600;
  const still = Math.hypot(e.clientX - down[0], dy) < 24;
  const onCard = e.target.closest('#sheet .scroll, #sheet button');
  if (current && !onCard && quick && dy > 90) dismiss();
  else if (still && quick && e.target.id === 'face') current ? dismiss() : post({ t: 'poke' });
  down = null;
});
chip.addEventListener('click', () => { if (music) { music.open = true; render(); after('music', 9000, () => { if (music) { music.open = false; render(); } }); } });
document.addEventListener('contextmenu', (e) => e.preventDefault());

setInterval(tick, 250);

let counted = { frames: face.frames, at: performance.now() };
setInterval(() => {
  const now = performance.now();
  if (!document.hidden) post({ t: 'frames', rate: Math.round((face.frames - counted.frames) / ((now - counted.at) / 1000)) });
  counted = { frames: face.frames, at: now };
}, 5000);
face.start();
if (key) connect();
window.buddy = { receive, face };

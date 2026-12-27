// The robot's side of the glass: the line to the robot's program, the music, and the size of this screen.

import { GLASS } from './face.js';
import { Glass } from './glass.js';

const player = document.getElementById('player');
const key = new URLSearchParams(location.hash.slice(1)).get('key') ?? '';
const later = {};
let socket = null, music = null, photos = null;

const post = (message) => socket?.readyState === 1 && socket.send(JSON.stringify(message));
const after = (name, ms, run) => { clearTimeout(later[name]); later[name] = setTimeout(run, ms); };

const glass = new Glass({
  typed: (text) => post({ t: 'typed', text }),
  verdict: (id, answer, held) => post({ t: 'verdict', id, answer, held }),
  poke: () => post({ t: 'poke' }),
  tap(what, value) {
    if (what === 'picture') turn(value);
    else if (what === 'music' && (value === 'open' || value === 'fold')) openMusic(value === 'open');
    else if (what !== 'late') post({ t: 'tap', do: what, value }); // the robot keeps time itself
  },
}, 1.6);
document.body.append(glass.el);

function size() {
  const k = Math.min(innerWidth / GLASS.W, innerHeight / GLASS.H);
  glass.el.style.transform = `scale(${k}) translate(-50%, -50%)`;
  glass.el.style.borderRadius = k * GLASS.W >= innerWidth - 1 ? '' : '30px';
}
addEventListener('resize', size);
size();

// -- pictures -----------------------------------------------------------------------------------------

function turn(way) {
  if (!photos) return;
  if (way === 'tap') { if (photos.items.length < 2) return; way = 'next'; }
  photos.at = (photos.at + (way === 'back' ? photos.items.length - 1 : 1)) % photos.items.length;
  glass.receive({ t: 'view', kind: 'picture', data: photos });
}

function view(m) {
  photos = null;
  if (m.kind === 'photos') photos = { at: 0, size: 'auto', items: m.data.photos.map((x) => ({ src: x.image, title: x.title, credit: x.credit })) };
  if (m.kind === 'video') photos = { at: 0, size: 'auto', items: [{ youtube: /^[\w-]{11}$/.test(m.data.id) ? m.data.id : '', title: m.data.title }] };
  if (m.kind === 'timer') m.data.ends = Date.now() + m.data.seconds * 1000;
  glass.receive(photos ? { t: 'view', kind: 'picture', data: photos } : m);
  // A timer goes back to being a line under the eyes.
  if (m.kind === 'timer') after('timer', 6000, () => glass.view.kind === 'timer' && post({ t: 'tap', do: 'close', value: '' }));
}

// -- music --------------------------------------------------------------------------------------------

const position = () => (player.duration ? player.currentTime / (music?.seconds || player.duration) : null);
const showMusic = () => glass.receive({ t: 'music', track: music, position });
function openMusic(on) {
  if (!music) return;
  music.open = on;
  showMusic();
  if (on) after('music', 9000, () => openMusic(false));
}

function play(m) {
  if (m.action === 'stop') { player.pause(); player.removeAttribute('src'); music = null; }
  if (m.action === 'pause') { player.pause(); if (music) music.playing = false; }
  if (m.action === 'play') {
    if (m.track) {
      music = { ...m.track, more: m.more, open: true };
      player.src = `/media/song/${m.track.id}`;
      after('music', 9000, () => openMusic(false));
    }
    if (music) music.playing = true;
    player.play().catch(() => { if (music) { music.playing = false; showMusic(); } });
  }
  showMusic();
}
player.addEventListener('ended', () => post({ t: 'tap', do: 'music', value: 'ended' }));
player.addEventListener('error', () => player.getAttribute('src') && glass.say('Music', 'That song could not be played.'));

// -- the line to the robot ----------------------------------------------------------------------------

export function receive(m) {
  if (m.t === 'music') { play(m); return; }
  if (m.t === 'view') { view(m); return; }
  if (m.t === 'private' && m.on) player.pause();
  if (m.t === 'simulator') document.body.classList.toggle('mouse', m.on);
  glass.receive(m);
  if (m.t === 'mode') player.volume = m.mode === 'idle' || m.mode === 'sleeping' ? 1 : 0.15;
}

function connect() {
  socket = new WebSocket(`ws://${location.host}/ws`);
  socket.onopen = () => post({ key });
  socket.onmessage = (e) => receive(JSON.parse(e.data));
  socket.onclose = () => { receive({ t: 'mode', mode: 'sleeping' }); setTimeout(connect, 1000); };
}

const { face } = glass;
let counted = { frames: face.frames, at: performance.now() };
setInterval(() => {
  const now = performance.now();
  if (!document.hidden) post({ t: 'frames', rate: Math.round((face.frames - counted.frames) / ((now - counted.at) / 1000)) });
  counted = { frames: face.frames, at: now };
}, 5000);
if (key) connect();
window.buddy = { receive, face, glass };

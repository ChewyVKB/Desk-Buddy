// A robot on your computer: the robot's own program and its own screen, with pictures of the body in place of the real one.
// The people in the room are told to the program as its camera and microphones would tell it. It decides who to look at.

import { Body, FRAME, NECK } from './body.js';
import { People } from './people.js';

const $ = (id) => document.getElementById(id);
const key = new URLSearchParams(location.hash.slice(1)).get('key') ?? '';
const room = $('room'), screen = $('screen'), people = new People(room);
let socket, isPrivate = false, mode = 'idle', walking = 0, pointer = null, mid = 0, eyes = 0;
const post = (m) => socket?.readyState === 1 && socket.send(JSON.stringify(m));

screen.src = `/#key=${encodeURIComponent(key)}`;
const body = new Body(screen, () => post({ t: 'sim', do: 'private', on: !isPrivate }), '/ui/body/');
room.append(body.el);

function layout() {
  const w = room.clientWidth, h = room.clientHeight, s = Math.min(w / 1000, (h - 24) / 740), y = h - 792 * s;
  body.el.style.transform = `translate(${w / 2 - (FRAME.W / 2) * s}px, ${y}px) scale(${s})`;
  mid = w / 2;
  eyes = y + 290 * s;
  people.place();
}
new ResizeObserver(layout).observe(room);

function connect() {
  socket = new WebSocket(`ws://${location.host}/ws`);
  socket.onopen = () => { post({ key }); $('away').hidden = true; };
  socket.onclose = () => { $('away').hidden = false; setTimeout(connect, 1000); };
  socket.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.t === 'mode') mode = m.mode;
    if (m.t === 'private') { isPrivate = m.on; $('privacy').setAttribute('aria-pressed', m.on); body.el.classList.toggle('private', m.on); }
    if (m.t === 'pose') body.follow(m.pan, m.tilt);
    body.light(isPrivate ? 'private' : mode);
  };
}
connect();
body.light('idle');

let last = performance.now();
requestAnimationFrame(function frame(now) {
  body.step(Math.min(0.05, (now - last) / 1000));
  last = now;
  requestAnimationFrame(frame);
});

// -- the room -----------------------------------------------------------------------------------------

// Where a point of the room is, seen from the robot: degrees to the side, degrees up.
const angles = (x, y) => ({ pan: Math.atan2(x - mid, room.clientWidth * 0.3) * 180 / Math.PI, tilt: NECK.REST + Math.atan2(eyes - y, room.clientHeight * 0.75) * 180 / Math.PI });

setInterval(() => { // as often as the real camera
  const w = room.clientWidth, h = room.clientHeight, faces = [];
  let voice = null;
  if (people.talking) {
    for (const p of people.list) faces.push({ ...angles(p.x * w, p.y * h), size: 0.2 });
    const one = people.speaksNow;
    if (one) voice = angles(one.x * w, one.y * h).pan;
  } else if (walking) {
    const t = (performance.now() - walking) / 1000, p = people.list[0];
    p.x = 0.5 + 0.44 * Math.sin(t / 2.2);
    p.y = 0.34 + 0.2 * Math.sin(t / 1.45);
    people.place();
    faces.push({ ...angles(p.x * w, p.y * h), size: 0.25 });
  } else if (pointer) faces.push({ ...angles(pointer.x, pointer.y), size: 0.25 });
  if (faces.length) post({ t: 'sim', do: 'room', faces, voice });
}, 85);

// Your pointer is a person walking about. While you use the buttons or touch the screen, you sit in front of it.
const front = () => { pointer = { x: mid, y: eyes }; };
room.addEventListener('pointermove', (e) => { const r = room.getBoundingClientRect(); pointer = { x: e.clientX - r.left, y: e.clientY - r.top }; });
for (const el of [room, screen]) el.addEventListener(el === room ? 'pointerleave' : 'pointerenter', front);
document.documentElement.addEventListener('pointerleave', () => { pointer = null; });

const press = (id, on) => $(id).setAttribute('aria-pressed', Boolean(on));
function walk(on) {
  walking = on ? performance.now() : 0;
  people.list[0].el.hidden = !on;
  if (!on) Object.assign(people.list[0], { x: 0.13, y: 0.3 });
  press('walk', on);
}
function two(on) { people.talk(on); press('two', on); }
$('two').addEventListener('click', () => { if (walking) walk(false); two(!people.talking); });
$('walk').addEventListener('click', () => { if (people.talking) two(false); walk(!walking); });

// -- talking to it ------------------------------------------------------------------------------------

$('talk').addEventListener('submit', (e) => { e.preventDefault(); if ($('say').value.trim()) post({ t: 'typed', text: $('say').value }); $('say').value = ''; });
document.querySelectorAll('[data-say]').forEach((b) => b.addEventListener('click', () => post({ t: 'typed', text: b.dataset.say })));
$('privacy').addEventListener('click', () => post({ t: 'sim', do: 'private', on: !isPrivate }));

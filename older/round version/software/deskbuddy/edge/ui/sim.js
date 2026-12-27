// A robot on your computer: the same program and the same screen, with a drawn body in place of the real one.
const $ = (id) => document.getElementById(id);
const key = new URLSearchParams(location.hash.slice(1)).get('key') ?? '';
$('screen').src = `/#key=${encodeURIComponent(key)}`;

const LIGHT = { idle: '#ffd9ae', listening: '#8ff0ea', thinking: '#c3b0ff', speaking: '#ffc79a', sleeping: '#8d92b0' };
let socket, isPrivate = false, person = null, mode = 'idle';
const post = (m) => socket?.readyState === 1 && socket.send(JSON.stringify(m));

function connect() {
  socket = new WebSocket(`ws://${location.host}/ws`);
  socket.onopen = () => post({ key });
  socket.onclose = () => setTimeout(connect, 1000);
  socket.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.t === 'mode') mode = m.mode;
    if (m.t === 'private') { isPrivate = m.on; $('privacy').setAttribute('aria-pressed', m.on); }
    if (m.t === 'pose') {
      // Turning and tilting a ball, seen from the front.
      const x = Math.sin(m.pan * Math.PI / 180) * 26, y = -Math.sin(m.tilt * Math.PI / 180) * 60;
      const wide = Math.max(0.12, Math.cos(m.pan * Math.PI / 180));
      $('plate').style.transform = `translate(calc(-50% + ${x}%), calc(-50% + ${y}px)) scaleX(${wide.toFixed(3)})`;
      $('plate').style.visibility = Math.abs(m.pan) > 88 ? 'hidden' : '';
    }
    $('base').style.setProperty('--glow', isPrivate ? '#ff6b76' : LIGHT[mode] ?? LIGHT.idle);
  };
}
connect();

const fitScreen = () => $('robot').style.setProperty('--k', $('plate').offsetWidth / 424);
addEventListener('resize', fitScreen);
fitScreen();
$('talk').addEventListener('submit', (e) => { e.preventDefault(); post({ t: 'typed', text: $('say').value }); $('say').value = ''; });
document.querySelectorAll('[data-say]').forEach((b) => b.addEventListener('click', () => post({ t: 'typed', text: b.dataset.say })));
$('privacy').addEventListener('click', () => post({ t: 'sim', do: 'private', on: !isPrivate }));

// The pointer is a face in the room, and it follows it. "Someone moves" walks a person around instead.
let pointer = null;
const at = (x, y) => {
  const r = $('room').getBoundingClientRect();
  pointer = { pan: ((x - r.left) / r.width - 0.5) * 100, tilt: (0.5 - (y - r.top) / r.height) * 40 };
};
$('room').addEventListener('pointermove', (e) => at(e.clientX, e.clientY));
// The robot's screen is a page of its own, so the pointer has to be passed on from there.
$('screen').addEventListener('load', () => $('screen').contentWindow.addEventListener('pointermove', (e) => {
  const r = $('screen').getBoundingClientRect();
  at(r.left + (e.clientX * r.width) / 800, r.top + (e.clientY * r.height) / 800);
}));
document.documentElement.addEventListener('pointerleave', () => { pointer = null; });
setInterval(() => pointer && !person && post({ t: 'sim', do: 'face', ...pointer }), 85); // as often as the real camera
$('person').addEventListener('click', () => {
  if (person) { clearInterval(person); person = null; } else {
    const t0 = performance.now();
    person = setInterval(() => post({ t: 'sim', do: 'face', pan: 55 * Math.sin((performance.now() - t0) / 2600), tilt: 8 }), 90);
  }
  $('person').setAttribute('aria-pressed', Boolean(person));
});

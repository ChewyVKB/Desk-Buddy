'use strict';
{
  const { Hub, SCENES, match, Robot, perMm, SHAPES, whole, FRAME } = window.Buddy;
  const $ = (id) => document.getElementById(id);
  const root = $('robots'), room = $('room');

  const GROUPS = [
    ['Study', [['cards', 'French flashcards'], ['quiz', 'Biology quiz'], ['chain', 'Help with the chain rule'], ['look', 'Check my homework'], ['notes', 'Search my notes'], ['due', 'What’s due?'], ['pop', 'It offers a pop quiz']]],
    ['French', [['french', 'Talk in French'], ['speaking', 'Pronunciation drill']]],
    ['Pictures and video', [['lighthouse', 'A photo'], ['mountains', 'A wide photo'], ['cell', 'A labelled diagram'], ['video', 'A study video'], ['#file', 'Your own picture or video'], ['sky', 'Why is the sky blue?']]],
    ['My day', [['today', 'Today’s calendar'], ['weather', 'Weather'], ['timer', 'Timer, 20 seconds'], ['remind', 'Reminder, 10 seconds'], ['list', 'Shopping list'], ['invite', 'Invite Ana']]],
    ['Messages and shopping', [['mail', 'New email'], ['mailreply', 'Reply to one'], ['text', 'Text Ana'], ['shop', 'Find a cable'], ['checkout', 'Check out']]],
    ['Homelab and agents', [['lab', 'How’s the homelab?'], ['agent', 'Send Claude Code to fix it']]],
    ['The robot itself', [['hello', 'Say hey buddy'], ['music', 'Play music'], ['sleep', 'Good night'], ['*happy', 'Happy'], ['*curious', 'Curious'], ['*sad', 'Sad'], ['*wink', 'Wink'], ['!walk', 'Walk around it'], ['!private', 'Privacy switch'], ['!offline', 'Lose the hub'], ['!night', 'Night colours'], ['!mute', 'Mute']]],
  ];

  let robots = [], shape = 'round', view = 'robot', factor = 1, box = null, looking = null, walking = 0;
  const held = {};
  let ask = null, talk = null, mic = null;
  try { factor = Number(localStorage.getItem('buddy-real')) || 1; shape = localStorage.getItem('buddy-shape') || 'round'; } catch { /* nothing kept here */ }

  // -- what the hub shows outside the robot ---------------------------------------------------------

  let hide = 0;
  const heard = (text, mine) => {
    const p = $('heard');
    p.textContent = text;
    p.classList.toggle('robot-says', !mine);
    p.classList.add('on');
    clearTimeout(hide);
    hide = setTimeout(() => p.classList.remove('on'), 2600 + text.length * 45);
  };
  const page = {
    you: (words) => words && heard(`You: ${words}`, true),
    said: (words) => { if (!hub.sound || view !== 'robot') heard(words, false); },
    deaf: () => heard('It can’t hear you. The switch cut the power to its microphones.', false),
    replies: (list) => $('replies').replaceChildren(...list.map(([text, run]) => Object.assign(document.createElement('button'), { type: 'button', textContent: text, onclick: run }))),
    mode: () => light(),
    view: (m) => { const on = m.kind === 'picture'; $('fit').hidden = !on; if (on) { press('size', m.data.size); measure(m.data); } if (on !== page.was) { page.was = on; layout(); } if (m.kind === 'face') mark(null); },
    size: (size) => hub.setSize(size),
    phone: () => { $('phone').hidden = false; setTimeout(() => { $('phone').hidden = true; }, 9000); },
    flip: () => toggles.private(),
    speak: null, quiet: () => talk?.stop?.(),
  };
  const hub = new Hub(page);
  window.hub = hub;

  const press = (kind, value) => document.querySelectorAll(`[data-${kind}]`).forEach((b) => b.setAttribute('aria-pressed', b.dataset[kind] === value));
  const mark = (id) => document.querySelectorAll('#groups button[data-id]').forEach((b) => b.classList.toggle('now', b.dataset.id === id));
  const light = () => robots.forEach((r) => { r.light(hub.isPrivate ? 'private' : hub.mode); r.el.classList.toggle('private', hub.isPrivate); });

  // How big a picture would really be, on each screen.
  function measure(d) {
    const { ratio } = d.items[d.at];
    const size = (s) => {
      const g = SHAPES[s], k = g.mm / g.size;
      if (d.size === 'fill') return `fills all ${Math.round(g.mm)} mm, edges cut off`;
      const b = whole(g, ratio);
      return `${Math.round(b.width * k)} × ${Math.round(b.height * k)} mm`;
    };
    $('measure').textContent = shape === 'both' ? `Round: ${size('round')}. Squarish: ${size('square')}.` : `On the robot: ${size(shape)}`;
  }

  // -- drawing --------------------------------------------------------------------------------------

  function build() {
    robots.forEach((r) => { hub.leave(r.glass); r.remove(); });
    robots = (shape === 'both' ? ['round', 'square'] : [shape]).map((s) => {
      const r = new Robot(s, hub);
      root.append(r.el);
      hub.join(r.glass);
      return r;
    });
    press('shape', shape);
    light();
    layout();
    if (hub.last.view?.kind === 'picture') measure(hub.last.view.data);
  }

  function layout() {
    const w = room.clientWidth, h = room.clientHeight, n = robots.length, { W, H } = FRAME;
    room.classList.toggle('close', view === 'close');
    room.classList.toggle('real', view === 'real');
    // The body fills x 40 to 720 and y 30 to 780 of its photograph.
    robots.forEach((r, i) => {
      const cell = w / n, mid = cell * (i + 0.5), glass = window.WHERE[r.shape][0], gw = glass[1][0] - glass[0][0], gy = (glass[0][1] + glass[2][1]) / 2;
      let s, y;
      if (view === 'close') { s = Math.min(cell - 24, h - 86) / Math.max(...robots.map((x) => window.WHERE[x.shape][0][1][0] - window.WHERE[x.shape][0][0][0])); y = (h + 62) / 2 - gy * s; }
      else if (view === 'real') { s = (96 / 25.4) * factor / perMm(r.shape); y = Math.max(6 - 30 * s, (h - H * s) / 2); }
      else { s = Math.min(cell / 690, (h - 40) / 762); y = h - 786 * s; }
      Object.assign(r.el.style, { transform: `translate(${mid - (W / 2) * s}px, ${y}px) scale(${s})` });
      r.scale = s;
      r.mid = mid;
      r.top = y + 45 * s;
      r.reach = 330 * s;
    });
    $('ruler').hidden = view !== 'real';
    $('bar').style.width = `${85.6 * (96 / 25.4) * factor}px`;
    box = room.getBoundingClientRect();
  }

  // The head follows you: the pointer, or somebody walking past. It faces the front while there is something to touch.
  let last = performance.now();
  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    let at = looking;
    if (walking) {
      const x = 0.5 + 0.44 * Math.sin((now - walking) / 1900);
      at = { x: x * (box?.width ?? 0), y: (box?.height ?? 0) * 0.5 };
      $('you').style.transform = `translateX(calc(${at.x}px - 50%))`;
    }
    const busy = hub.last.view && hub.last.view.kind !== 'face' || hub.waiting || hub.last.music?.track?.open;
    for (const r of robots) {
      let to = 0, up = 0;
      if (at && view !== 'close' && hub.mode !== 'sleeping' && !hub.isPrivate && (!busy || walking)) {
        const off = at.x - r.mid;
        if (walking || Math.abs(off) > r.reach || at.y < r.top) to = Math.max(-58, Math.min(58, (off / (box.width / robots.length)) * 125));
        up = Math.max(-1, Math.min(1, ((box.height * 0.45) - at.y) / (box.height * 0.5)));
        if (!walking && to === 0) { r.glass.receive({ t: 'gaze', x: Math.max(-1, Math.min(1, off / r.reach)) * 0.7, y: up }); r.turn(0, dt); continue; }
      }
      if (Math.abs(to - r.pan) > 7 || r.moving) { r.moving = Math.abs(to - r.pan) > 0.6; r.turn(to, dt); } else r.turn(r.pan, dt);
      r.glass.receive({ t: 'gaze', x: Math.max(-1, Math.min(1, (to - r.pan) / 24)), y: busy ? 0 : up * 0.7 });
    }
    requestAnimationFrame(frame);
  }

  // -- the controls ---------------------------------------------------------------------------------

  const toggles = {
    walk: () => { walking = walking ? 0 : performance.now(); $('you').hidden = !walking; if (walking && !hub.isPrivate) { hub.reset(); hub.face(); hub.act((t) => t.say('follow')); } set('walk', walking); },
    private: () => { hub.setPrivate(!hub.isPrivate); set('private', hub.isPrivate); light(); },
    offline: () => { hub.setOffline(!hub.offline); set('offline', hub.offline); },
    night: () => { held.night = !held.night; hub.setNight(held.night); set('night', held.night); },
    mute: () => { hub.setSound(!hub.sound); set('mute', !hub.sound); },
  };
  const set = (id, on) => document.querySelector(`[data-id="!${id}"]`).setAttribute('aria-pressed', Boolean(on));

  $('groups').append(...GROUPS.map(([title, items]) => {
    const s = document.createElement('section'), d = document.createElement('div');
    s.append(Object.assign(document.createElement('h2'), { textContent: title }), d);
    d.append(...items.map(([id, text]) => {
      const b = Object.assign(document.createElement('button'), { type: 'button', textContent: text });
      b.dataset.id = id;
      if (id[0] === '!') b.setAttribute('aria-pressed', 'false');
      b.onclick = () => {
        if (id === '#file') $('file').click();
        else if (id[0] === '*') { hub.end(); hub.feel(id.slice(1)); }
        else if (id[0] === '!') toggles[id.slice(1)]();
        else { mark(id); hub.ask(id); }
      };
      return b;
    }));
    return s;
  }));
  document.querySelectorAll('[data-shape]').forEach((b) => { b.onclick = () => { shape = b.dataset.shape; try { localStorage.setItem('buddy-shape', shape); } catch { /* not kept */ } build(); }; });
  document.querySelectorAll('[data-view]').forEach((b) => { b.onclick = () => { view = b.dataset.view; press('view', view); layout(); }; });
  document.querySelectorAll('[data-size]').forEach((b) => { b.onclick = () => hub.setSize(b.dataset.size); });
  $('card').value = factor;
  $('card').oninput = () => { factor = Number($('card').value); try { localStorage.setItem('buddy-real', factor); } catch { /* not kept */ } layout(); };

  room.addEventListener('pointermove', (e) => { box = room.getBoundingClientRect(); looking = { x: e.clientX - box.left, y: e.clientY - box.top }; });
  room.addEventListener('pointerleave', () => { looking = null; });

  // Your own picture or video. It stays in this tab and goes nowhere.
  let mine = null;
  async function own(file) {
    if (!file || !/^(image|video)\//.test(file.type)) { if (file) heard('That file isn’t a picture or a video.', false); return; }
    if (mine) URL.revokeObjectURL(mine);
    mine = URL.createObjectURL(file);
    const video = file.type.startsWith('video/'), probe = video ? document.createElement('video') : new Image();
    const ready = new Promise((ok, no) => { probe[video ? 'onloadedmetadata' : 'onload'] = ok; probe.onerror = no; });
    probe.src = mine;
    try { await ready; } catch { heard('This browser can’t open that file.', false); return; }
    const w = video ? probe.videoWidth : probe.naturalWidth, h = video ? probe.videoHeight : probe.naturalHeight;
    mark('#file');
    hub.reset();
    hub.pictures([{ src: mine, video, ratio: w && h ? w / h : 16 / 9, title: '' }]);
    hub.act((t) => (video ? t.wait(0) : t.say('yours')));
  }
  $('file').onchange = () => { own($('file').files[0]); $('file').value = ''; };
  document.addEventListener('dragover', (e) => e.preventDefault());
  document.addEventListener('drop', (e) => { e.preventDefault(); own(e.dataTransfer?.files[0]); });

  // -- anything else you say ------------------------------------------------------------------------

  const PROMPT = 'You are the voice of Desk Buddy, a small calm desk robot for a student. Answer the last thing the person said. Reply as JSON: '
    + '{"say": "what you say aloud, plain spoken words, at most 35 words", "title": "2 to 4 words for the screen", "text": "short Markdown for a small screen, at most 60 words, or empty when saying it is enough"}. '
    + 'You cannot send, buy or change anything in this demo. The person said: ';
  function speak(text) {
    const id = match(text);
    if (id) { mark(id); hub.ask(id, text); return; }
    mark(null);
    if (hub.isPrivate) { page.deaf(); return; }
    page.you(text);
    hub.reset();
    hub.act(async (t) => {
      hub.face();
      hub.tell({ t: 'mode', mode: 'thinking' });
      if (hub.offline) { await t.wait(700); await t.say('cant'); return; }
      let answer = null;
      if (ask) { try { answer = await ask.json(PROMPT + JSON.stringify(text)); } catch { answer = null; } } else await t.wait(900);
      t.live();
      if (!answer?.say) { hub.tell({ t: 'toast', title: 'Demo', text: 'On the robot, this goes to Claude or your own model.' }); await t.say('unknown'); return; }
      if (answer.text) hub.show('text', { title: String(answer.title ?? ''), text: String(answer.text) });
      await t.tell(String(answer.say).slice(0, 400));
    });
  }
  $('talk').onsubmit = (e) => { e.preventDefault(); const text = $('say').value.trim(); if (text) speak(text); $('say').value = ''; };

  // Three extras that claude.ai may offer this page: real answers, a voice for them, and your microphone.
  $('mic').innerHTML = '<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"><rect x="17" y="6" width="14" height="24" rx="7"/><path d="M10 23a14 14 0 0 0 28 0M24 37v6"/></svg>';
  const use = (name) => window.claude?.use?.(name).catch(() => null) ?? Promise.resolve(null);
  use('sample').then((s) => { ask = s; });
  use('tts').then((t) => { talk = t; if (t) page.speak = (text) => t.speak(text).catch(() => {}); });
  use('dictation').then((d) => {
    if (!d) return;
    mic = d;
    let words = '';
    $('mic').hidden = false;
    d.onPartial(({ text }) => { $('say').value = `${words}${text}`; });
    d.onFinal(({ text }) => { words += `${text} `; $('say').value = words; });
    d.onState(({ state }) => {
      const on = state === 'listening';
      $('mic').classList.toggle('on', on);
      if (on) return;
      const said = words.trim();
      words = '';
      $('say').value = '';
      if (said) speak(said); else if (hub.mode === 'listening') hub.tell({ t: 'mode', mode: 'idle' });
    });
    $('mic').onclick = () => {
      if (hub.isPrivate) { page.deaf(); return; }
      if ($('mic').classList.contains('on')) { mic.stop(); return; }
      mic.start().then(() => { hub.act(async () => { hub.tell({ t: 'mode', mode: 'listening' }); }); }).catch((e) => { if (e?.code === 'not_granted') $('mic').hidden = true; });
    };
  });

  new ResizeObserver(layout).observe(room);
  hub.tell({ t: 'volume', level: 0.8 });
  hub.status();
  build();
  requestAnimationFrame(frame);
  document.fonts?.ready.then(() => robots.forEach((r) => r.glass.render(true)));
}

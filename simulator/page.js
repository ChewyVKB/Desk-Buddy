'use strict';
{
  const { Hub, SCENES, match, Glass, Body, People, WHERE, perMm, GLASS, FRAME, NECK } = window.Buddy;
  const $ = (id) => document.getElementById(id);
  const root = $('robots'), room = $('room');

  const GROUPS = [
    ['Study', [['cards', 'French flashcards'], ['quiz', 'Biology quiz'], ['chain', 'Help with the chain rule'], ['look', 'Check my homework'], ['notes', 'Search my notes'], ['due', 'What’s due?'], ['pop', 'It offers a pop quiz']]],
    ['French', [['french', 'Talk in French'], ['speaking', 'Pronunciation drill']]],
    ['Pictures and video', [['lighthouse', 'A photo'], ['mountains', 'A wide photo'], ['cell', 'A labelled diagram'], ['video', 'A study video'], ['#file', 'Your own picture or video'], ['sky', 'Why is the sky blue?']]],
    ['My day', [['today', 'Today’s calendar'], ['weather', 'Weather'], ['timer', 'Timer, 20 seconds'], ['remind', 'Reminder, 10 seconds'], ['list', 'Shopping list'], ['invite', 'Invite Ana']]],
    ['Messages and shopping', [['mail', 'New email'], ['mailreply', 'Reply to one'], ['text', 'Text Ana'], ['shop', 'Find a cable'], ['checkout', 'Check out']]],
    ['Homelab and agents', [['lab', 'How’s the homelab?'], ['agent', 'Send Claude Code to fix it']]],
    ['The robot itself', [['hello', 'Say hey buddy'], ['music', 'Play music'], ['sleep', 'Good night'], ['*happy', 'Happy'], ['*curious', 'Curious'], ['*sad', 'Sad'], ['*wink', 'Wink'], ['!walk', 'Walk around it'], ['!talk', 'Two people talk'], ['!private', 'Privacy switch'], ['!offline', 'Lose the hub'], ['!night', 'Night colours'], ['!mute', 'Mute']]],
  ];

  let robot = null, view = 'robot', factor = 1, box = null, looking = null, walking = 0;
  const held = {};
  let ask = null, talk = null, mic = null;
  try { factor = Number(localStorage.getItem('buddy-real')) || 1; } catch { /* nothing kept here */ }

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
    view: (m) => { const on = m.kind === 'picture'; $('fit').hidden = !on; if (on) { measure(m.data); } if (on !== page.was) { page.was = on; layout(); } if (m.kind === 'face') mark(null); },
    size: (size) => hub.setSize(size),
    phone: () => { $('phone').hidden = false; setTimeout(() => { $('phone').hidden = true; }, 9000); },
    flip: () => toggles.private(),
    speak: null, quiet: () => talk?.stop?.(),
  };
  const hub = new Hub(page);
  window.hub = hub;

  const press = (kind, value) => document.querySelectorAll(`[data-${kind}]`).forEach((b) => b.setAttribute('aria-pressed', b.dataset[kind] === value));
  const mark = (id) => document.querySelectorAll('#groups button[data-id]').forEach((b) => b.classList.toggle('now', b.dataset.id === id));
  const light = () => { robot?.light(hub.isPrivate ? 'private' : hub.mode); robot?.el.classList.toggle('private', hub.isPrivate); };

  // How big a picture really is on the robot.
  function measure(d) {
    const { ratio } = d.items[d.at], all = GLASS.W / GLASS.H, near = Math.abs(Math.log(ratio / all)) < 0.18;
    const fill = d.size === 'fill' || (d.size === 'auto' && near), k = GLASS.mm / GLASS.W;
    press('size', fill ? 'fill' : 'whole');
    const w = Math.min(GLASS.W, GLASS.H * ratio) * k;
    $('measure').textContent = fill ? `Fills the whole screen, ${Math.round(GLASS.mm)} × ${Math.round(GLASS.H * k)} mm` : `${Math.round(w)} × ${Math.round(w / ratio)} mm on the robot`;
  }

  // -- drawing --------------------------------------------------------------------------------------

  function layout() {
    const w = room.clientWidth, h = room.clientHeight, { W, H } = FRAME, [a, b, c] = WHERE[`0,${NECK.REST}`], r = robot;
    room.classList.toggle('close', view === 'close');
    room.classList.toggle('real', view === 'real');
    // The body fills x 88 to 862 and y 48 to 782 of its picture.
    let s, y;
    if (view === 'close') { s = Math.min((w - 24) / (b[0] - a[0]), (h - 80) / (c[1] - a[1])); y = (h + 56) / 2 - ((a[1] + c[1]) / 2) * s; }
    else if (view === 'real') { s = (96 / 25.4) * factor / perMm(); y = Math.max(6 - 48 * s, (h - H * s) / 2); }
    else { s = Math.min(w / 960, (h - 66) / 740); y = h - 792 * s; }
    r.el.style.transform = `translate(${w / 2 - (W / 2) * s}px, ${y}px) scale(${s})`;
    Object.assign(r, { scale: s, mid: w / 2, eyes: y + ((a[1] + c[1]) / 2) * s, top: y + 60 * s, reach: 390 * s });
    $('ruler').hidden = view !== 'real';
    $('bar').style.width = `${85.6 * (96 / 25.4) * factor}px`;
    box = room.getBoundingClientRect();
    people.place();
  }

  // -- people in the room -----------------------------------------------------------------------------

  // Two people you can drag around. The robot turns to whoever speaks, up and down too.
  const people = new People(room);

  // The head follows whoever speaks, somebody walking past, or your pointer. It faces the front while there is something to touch.
  let last = performance.now(), was = '';
  const angles = (at) => [Math.atan2(at.x - robot.mid, box.width * 0.3) * 180 / Math.PI, NECK.REST + Math.atan2(robot.eyes - at.y, box.height * 0.75) * 180 / Math.PI];
  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000), r = robot;
    last = now;
    let at = null, whole = true;
    const speaker = people.speaker;
    if (people.talking) at = speaker && { x: speaker.x * box.width, y: speaker.y * box.height };
    else if (walking) {
      const t = (now - walking) / 1000;
      at = { x: (0.5 + 0.44 * Math.sin(t / 1.9)) * box.width, y: (0.36 + 0.2 * Math.sin(t / 1.27)) * box.height };
      $('you').style.transform = `translate(calc(${at.x}px - 50%), calc(${at.y}px - 50%))`;
    } else if (looking && view !== 'close') {
      at = looking;
      whole = Math.abs(at.x - r.mid) > r.reach || at.y < r.top; // close to it, only the eyes move
    }
    const busy = !speaker && !walking && (hub.last.view && hub.last.view.kind !== 'face' || hub.waiting || hub.last.music?.track?.open);
    let pan = 0, tilt = NECK.REST;
    if (at && !busy && hub.mode !== 'sleeping' && !hub.isPrivate && view !== 'close') {
      [pan, tilt] = angles(at);
      if (whole) { const want = `${Math.round(pan / 5)} ${Math.round(tilt / 8)}`; if (want !== was && (Math.abs(pan - r.pan.to) > 4 || Math.abs(tilt - r.tilt.to) > 5)) { was = want; r.face(pan, tilt); } } else r.face(0, NECK.REST);
    } else r.face(0, NECK.REST);
    r.step(dt);
    const near = (v) => Math.max(-1, Math.min(1, v));
    glass.receive({ t: 'gaze', x: busy ? 0 : near((pan - r.pan.at) / 24), y: busy ? 0 : near((tilt - r.tilt.at) / 18) * 0.8 });
    requestAnimationFrame(frame);
  }

  // -- the controls ---------------------------------------------------------------------------------

  const toggles = {
    talk: () => {
      const on = !people.talking;
      if (on && walking) toggles.walk();
      if (on) { if (view !== 'robot') setView('robot'); hub.end(); }
      people.talk(on);
      set('talk', on);
    },
    walk: () => { if (!walking && people.talking) toggles.talk(); walking = walking ? 0 : performance.now(); $('you').hidden = !walking; if (walking && view !== 'robot') setView('robot'); if (walking && !hub.isPrivate) { hub.reset(); hub.face(); hub.act((t) => t.say('follow')); } set('walk', walking); },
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
        else { if (people.talking) toggles.talk(); mark(id); hub.ask(id); }
      };
      return b;
    }));
    return s;
  }));
  const setView = (v) => { if (v !== 'robot' && people.talking) toggles.talk(); view = v; press('view', view); layout(); };
  document.querySelectorAll('[data-view]').forEach((b) => { b.onclick = () => setView(b.dataset.view); });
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

  const glass = new Glass(hub, 1.5);
  robot = new Body(glass.el, () => page.flip());
  root.append(robot.el);
  hub.join(glass);
  light();
  layout();
  new ResizeObserver(layout).observe(room);
  hub.tell({ t: 'volume', level: 0.8 });
  hub.status();
  requestAnimationFrame(frame);
  document.fonts?.ready.then(() => glass.render(true));
}

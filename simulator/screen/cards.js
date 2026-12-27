'use strict';
// Made by tools/from_robot.py from the robot's own file. Change that one.
{
const { clock, fit, h, icon, prose } = window.Buddy;
// One function per card. Each gets its data and a way to answer, and returns the page to put on the sheet.
// The sheet is 854 by 593 units: wide enough for things side by side, so little has to scroll.


const page = (...children) => h('div.page', {}, ...children);
const eyebrow = (text) => h('div.eyebrow', {}, text ?? '');
const middle = (...children) => h('div.middle', {}, ...children);
const dock = (...children) => h('div.dock', {}, ...children);
const pill = (text, press, kind = '') => h(`button.pill${kind && `.${kind}`}`, { onclick: press }, h('span', {}, text));
const round = (name, press, label, kind = '') => h(`button.dot${kind && `.${kind}`}`, { onclick: press, 'aria-label': label }, icon(name));
const gap = (n) => h('div', { style: { height: `${n}px` } });
const money = (v) => `$${Number(v).toFixed(2).replace(/\.00$/, '')}`;

function hour(time) {
  const n = Number(time.slice(0, 2));
  return `${n % 12 || 12} ${n < 12 ? 'am' : 'pm'}`;
}

function listPage(title, items, empty, ...more) {
  // Short lists of short things stand in two columns.
  const two = items.length > 4 && items.every((i) => i.classList.contains('row') && !i.querySelector('small') && i.textContent.length < 27);
  const list = h(`div.rows.scroll${two ? '.two' : ''}`, {}, items.length ? items : h('div.mid.dim.none', {}, empty));
  const p = page(eyebrow(title), list, ...more);
  if (more.length) p.classList.add('docked');
  return p;
}

const cards = {
  card(d, send) {
    const front = h('div.big', {}, d.front);
    const p = page(eyebrow(d.title));
    if (d.flipped) {
      const back = h('div.big', {}, d.back);
      front.className = 'mid dim';
      p.append(middle(front, gap(14), back, d.note ? h('div.dim.note', {}, d.note) : null),
        dock(...[['again', 'Again'], ['hard', 'Hard'], ['good', 'Good'], ['easy', 'Easy']].map(([k, t]) =>
          pill(t, () => send('rate', k), d.suggested === k ? `${k}.hint` : k))));
      p.classList.add('docked');
      p.fit = () => { fit(front, { height: 100 }, 42, 26); fit(back, { height: d.note ? 190 : 230 }, 92, 34); };
    } else {
      p.append(middle(front), h('div.foot.dim', {}, 'Say it, or tap to turn'));
      p.addEventListener('click', () => send('flip'));
      p.fit = () => fit(front, { height: 330 }, 108, 38);
    }
    p.progress = d.total ? d.done / d.total : null;
    return p;
  },

  quiz(d, send) {
    const shown = d.picked !== null && d.picked !== undefined;
    const question = h('div.mid', {}, d.question);
    // Once it is answered only the right one and the one you picked stay, and the reason takes the room.
    const left = d.choices.map((text, i) => ({ text, i })).filter(({ i }) => !shown || i === d.answer || i === d.picked);
    const choices = h('div.choices', {}, left.map(({ text, i }) => {
      const state = !shown ? '' : i === d.answer ? '.right' : '.wrong';
      return h(`button.choice${state}`, { onclick: () => shown || send('answer', i) },
        h('b', {}, state === '.right' ? icon('check') : state === '.wrong' ? icon('close') : 'ABCD'[i]), h('span', {}, text));
    }));
    const why = shown ? h('div.why', {}, d.why || (d.picked === d.answer ? 'That’s it.' : '')) : null;
    const p = page(eyebrow(`${d.title ? `${d.title}  ·  ` : ''}${d.number} of ${d.total}`), middle(question), choices, why);
    p.classList.add(shown ? 'answered' : 'open');
    if (shown) p.addEventListener('click', () => send('next'));
    p.fit = () => {
      fit(question, { height: shown ? 130 : 250 }, shown ? 38 : 50, 27);
      for (const c of p.querySelectorAll('.choice span')) fit(c, { height: 74 }, 31, 20);
      if (why) fit(why, { height: 186 }, 34, 23);
    };
    p.timer = shown ? 0 : d.seconds;
    return p;
  },

  say(d, send) {
    const line = h('div.big', {}, d.words?.length ? d.words.flatMap(([w, mark], i) => [i ? ' ' : '', h(`span.said-${mark}`, {}, w)]) : d.french);
    const p = page(eyebrow(`${d.number} of ${d.total}`),
      middle(line, h('div.dim.note', {}, d.english), d.hints?.length ? h('div.tips', {}, d.hints.map(([w, t]) => h('div', {}, h('b', {}, w), t))) : null),
      dock(round('hear', () => send('replay'), 'Hear it again'), round('next', () => send('next'), 'Next', 'main')));
    p.classList.add('docked');
    p.fit = () => fit(line, { height: d.hints?.length ? 170 : 240 }, 82, 36);
    p.progress = d.score === null || d.score === undefined ? null : d.score / 100;
    p.colour = d.score >= 85 ? [88, 224, 189] : d.score >= 60 ? [255, 200, 110] : [255, 130, 144];
    return p;
  },

  summary(d, send) {
    const p = page(eyebrow(d.title), middle(h('div.num', {}, String(d.right), h('span.of', {}, ` / ${d.done}`)),
      d.streak ? h('div.mid', { style: { marginTop: '16px' } }, `${d.streak} day${d.streak === 1 ? '' : 's'} in a row`) : null,
      d.note ? h('div.dim.note', {}, d.note) : null), dock(pill('Done', () => send('close'))));
    p.classList.add('docked');
    p.progress = d.done ? d.right / d.done : 0;
    p.colour = [88, 224, 189];
    return p;
  },

  pop(_, send) {
    const p = page(middle(h('div.big', {}, 'Pop quiz?'), h('div.dim.note', {}, 'Three quick cards')),
      dock(pill('Not now', () => send('pop', false), 'light'), pill('Let’s go', () => send('pop', true))));
    p.classList.add('docked', 'bald');
    return p;
  },

  ask(d, send) {
    const title = h('div.mid', {}, d.title);
    const p = page(middle(title, d.text ? h(`div.scroll.told${d.text.length < 110 && !d.text.includes('\n') ? '.short' : ''}`, {}, ...prose(d.text)) : null),
      dock(pill('No', () => send('answer', 'no'), 'light'), pill('Yes', () => send('answer', 'yes'))));
    p.classList.add('docked', 'bald');
    p.fit = () => fit(title, { height: d.text ? 130 : 330 }, 50, 30);
    return p;
  },

  timer(d, send, ui) {
    const digits = h('div.num.huge', {}, clock(d.seconds));
    const p = page(eyebrow(d.label || 'Timer'), middle(digits), dock(pill('Cancel', () => ui.type('cancel the timer'), 'light')));
    p.classList.add('docked');
    p.every = () => {
      const left = (ui.timerEnds(d) - Date.now()) / 1000;
      digits.textContent = clock(left);
      digits.classList.toggle('long', left >= 3600);
      p.progress = Math.max(0, left / d.seconds);
      return left > 0;
    };
    return p;
  },

  list(d) {
    return listPage(d.title, d.items.map((i) => h(`div.row${i.quiet ? '.quiet' : ''}`, {},
      h('div.grow', {}, i.text, i.detail ? h('small', {}, i.detail) : null))), d.empty || 'Nothing here');
  },

  agenda(d) {
    const out = [];
    let day = '', first = true;
    for (const e of d.events) {
      if (e.day && e.day !== day) { day = e.day; out.push(h('div.day', {}, day)); }
      const lead = first && !e.all_day;
      first &&= !lead;
      out.push(h(`div.row${lead ? '.now' : ''}`, {}, h('div.side.when', {}, e.all_day ? 'all day' : e.time),
        h('div.grow', {}, e.title, e.where ? h('small', {}, e.where) : null), e.until && !e.all_day ? h('div.side.dim', {}, `to ${e.until}`) : null));
    }
    return listPage(d.title, out, 'Nothing planned');
  },

  weather(d) {
    const now = d.now, later = h('div.hours');
    let days = false;
    const fill = () => later.replaceChildren(...(days
      ? d.days.slice(0, 7).map((x) => h('div.hour', {}, h('small', {}, x.day.slice(0, 5)), icon(x.icon), `${x.high}°`, h('small', {}, `${x.low}°`)))
      : d.hours.slice(0, 7).map((x) => h('div.hour', {}, h('small', {}, hour(x.time)), `${x.temperature}°`, h('span.wet', {}, x.rain >= 10 ? `${x.rain}%` : '·')))));
    fill();
    const p = page(eyebrow(d.place), middle(h('div.sky', {}, icon(now.icon), h('div.num', {}, String(now.temperature), h('sup', {}, '°')),
      h('div.air', {}, h('div.mid', {}, `${now.sky[0].toUpperCase()}${now.sky.slice(1)}`), h('div.dim', {}, `Feels like ${now.feels_like}°`), now.wind ? h('div.dim', {}, `Wind ${now.wind}`) : null)), later));
    p.addEventListener('click', () => { if (d.days?.length) { days = !days; fill(); } });
    return p;
  },

  text(d) {
    const words = h('div.prose.scroll', {}, ...prose(d.text)), p = page(eyebrow(d.title), words);
    p.fit = () => { // as big as it goes without scrolling
      for (const size of [38, 35, 32, 30, 28]) { words.style.fontSize = `${size}px`; if (words.scrollHeight <= words.clientHeight + 4) return; }
    };
    return p;
  },

  cart(d, _, ui) {
    return listPage(`${d.shop} cart  ·  ${money(d.left_today)} left today`, d.items.map((i) => h('div.row', {}, h('div.badge', {}, String(i.quantity)),
      h('div.grow', {}, i.title), h('div.side', {}, money(i.limit * i.quantity)))), 'The cart is empty',
    dock(pill(`Check out  ${money(d.total)}`, () => ui.type('check out the cart'))));
  },

  music(d, send) {
    const title = h('div.mid', {}, d.title);
    const art = d.art ? h('img', { src: `/media/art/${d.art}`, alt: '', onerror: () => art.replaceWith(icon('note')) }) : icon('note');
    const p = page(h('div.playing', {}, h('div.cover', {}, art), h('div.song', {}, title, h('div.dim', {}, d.artist), h('div.keys', {},
      round('back', () => send('music', 'previous'), 'Previous'),
      round(d.playing ? 'pause' : 'play', () => send('music', d.playing ? 'pause' : 'resume'), 'Play or pause', 'main'),
      round('skip', () => send('music', 'next'), 'Next')))));
    p.fit = () => fit(title, { height: 170 }, 54, 30);
    p.every = () => { p.progress = d.position() ?? null; return true; };
    return p;
  },

  confirm(d, _, ui) {
    const yes = h('button.pill', {}, h('i'), h('span', {}, d.hold ? `Hold to ${d.yes.toLowerCase()}` : d.yes));
    const facts = h('dl.facts', {}, d.lines.flatMap(([k, v]) => [h('dt', {}, k), h('dd', {}, v)]));
    if (d.hold) {
      let timer = 0;
      const stop = () => { clearTimeout(timer); yes.classList.remove('holding'); };
      yes.addEventListener('pointerdown', (e) => {
        yes.setPointerCapture(e.pointerId);
        yes.classList.add('holding');
        timer = setTimeout(() => ui.verdict(d.id, 'yes', true), 870);
      });
      for (const end of ['pointerup', 'pointercancel', 'lostpointercapture']) yes.addEventListener(end, stop);
    } else {
      yes.addEventListener('click', () => ui.verdict(d.id, 'yes', false));
    }
    const p = page(h('div.eyebrow.loud', {}, d.title), h('div.slip.scroll', {}, facts,
      d.careful?.length ? h('div.careful', {}, `Came up while I was reading ${d.careful.join(' and ')}`) : null,
      d.body ? h('div.letter', {}, d.body) : null), dock(pill('No', () => ui.verdict(d.id, 'no', false), 'light'), yes));
    p.classList.add('docked');
    p.timer = d.seconds;
    return p;
  },
};
window.Buddy = Object.assign(window.Buddy ?? {}, { cards });
}

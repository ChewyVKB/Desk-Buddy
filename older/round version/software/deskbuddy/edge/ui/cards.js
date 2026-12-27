// One function per card. Each gets its data and a way to answer, and returns the page to put on the sheet.

import { clock, fit, h, icon, prose } from './text.js';

const C = 400, TOP = 208, LEFT = 28; // where the sheet begins on the glass

// A round button on the circle's edge. Angles are degrees from straight down; positive is to the right.
function rim(angle, content, press, kind = '', label = '') {
  const a = angle * Math.PI / 180, r = 300;
  return h(`button.dot${kind ? `.${kind}` : ''}`, {
    style: { left: `${C + r * Math.sin(a) - LEFT}px`, top: `${C + r * Math.cos(a) - TOP}px` }, 'aria-label': label || undefined, onclick: press,
  }, content);
}

// How wide the glass is at a height, leaving a margin.
const widthAt = (y, margin = 30) => 2 * Math.sqrt(Math.max(0, (372 - margin) ** 2 - (y - C) ** 2));

const eyebrow = (text) => h('div.eyebrow', {}, text ?? '');
const page = (...children) => h('div.page', {}, ...children);
const pill = (text, press, light = false) => h(`button.pill${light ? '.light' : ''}`, { onclick: press }, h('span', {}, text));
const round = (name, press, label) => h('button.dot', { onclick: press, 'aria-label': label }, icon(name));

// Rows follow the edge of the glass: the nearer to the top or bottom, the narrower, as if they lay on a ball.
function curve(list) {
  const box = list.getBoundingClientRect(), scale = box.height / list.offsetHeight || 1;
  for (const row of list.querySelectorAll('.row')) {
    const r = row.getBoundingClientRect();
    const y = list.offsetTop + TOP + ((r.top + r.bottom) / 2 - box.top) / scale;
    const reach = Math.abs(y - C) + 14;
    row.style.width = `${Math.min(604, Math.max(400, widthAt(C + reach, 26)))}px`;
    row.style.opacity = Math.min(1, Math.max(0, (720 - y) / 70)) * (row.classList.contains('quiet') ? 0.55 : 1);
  }
}

function rows(items, empty, bottom = 18) {
  const list = h('div.middle.scroll', { style: { bottom: `${bottom}px`, display: 'block' } },
    h('div.rows', { style: { paddingBottom: bottom > 50 ? '20px' : '96px' } }, items.length ? items : h('div.mid.dim', {}, empty)));
  list.addEventListener('scroll', () => curve(list), { passive: true });
  list.settle = () => { curve(list); curve(list); };
  return list;
}

const listPage = (title, list, ...more) => { const p = page(eyebrow(title), list, ...more); p.fit = list.settle; return p; };

export const cards = {
  card(d, send) {
    const front = h('div.big', {}, d.front);
    const middle = h('div.middle', { style: { bottom: d.flipped ? '176px' : '120px' } }, front);
    const p = page(eyebrow(d.title), middle);
    if (d.flipped) {
      const back = h('div.big', {}, d.back);
      front.className = 'mid dim';
      middle.append(h('div', { style: { height: '12px' } }), back);
      if (d.note) middle.append(h('div.dim', { style: { marginTop: '14px', fontSize: '26px' } }, d.note));
      const rate = (value) => () => send('rate', value);
      [['again', 'Again', -37], ['hard', 'Hard', -12.4], ['good', 'Good', 12.4], ['easy', 'Easy', 37]].forEach(([k, t, a]) => {
        p.append(rim(a, t, rate(k), d.suggested === k ? `${k}.hint` : k));
      });
      p.fit = () => { fit(front, { height: 96 }, 38, 24); fit(back, { height: d.note ? 150 : 190 }, 74, 30); };
    } else {
      middle.append(h('div.dim', { style: { marginTop: '26px', fontSize: '27px' } }, 'Say it, or tap to turn'));
      p.addEventListener('click', () => send('flip'));
      p.fit = () => fit(front, { height: 250 }, 86, 32);
    }
    p.progress = d.total ? d.done / d.total : null;
    return p;
  },

  quiz(d, send) {
    const shown = d.picked !== null && d.picked !== undefined;
    const question = h('div.mid', {}, d.question);
    // Once it is answered only the right one and the one you picked stay, and the reason takes the room.
    const left = d.choices.map((text, i) => ({ text, i })).filter(({ i }) => !shown || i === d.answer || i === d.picked);
    const tall = 66, gap = 10, bottom = shown ? 548 : 706;
    const first = bottom - left.length * tall - (left.length - 1) * gap;
    const p = page(eyebrow(`${d.title ? `${d.title}  ·  ` : ''}${d.number} of ${d.total}`),
      h('div.middle', { style: { top: '84px', bottom: 'auto', height: `${first - TOP - 98}px` } }, question),
      h('div.choices', { style: { top: `${first - TOP}px` } }, left.map(({ text, i }, n) => {
        const y = first + n * (tall + gap) + tall;
        const state = !shown ? '' : i === d.answer ? '.right' : '.wrong';
        return h(`button.choice${state}`, { style: { width: `${Math.min(600, widthAt(y - 14, 26))}px` }, onclick: () => shown || send('answer', i) },
          h('b', {}, state === '.right' ? icon('check') : state === '.wrong' ? icon('close') : 'ABCD'[i]), h('span', {}, text));
      })));
    if (shown) {
      p.append(h('div.middle.dim', { style: { top: `${bottom - TOP + 16}px`, bottom: '64px', left: '120px', right: '120px', justifyContent: 'flex-start' } },
        d.why || (d.picked === d.answer ? 'That’s it.' : '')));
      p.addEventListener('click', () => send('next'));
    }
    p.fit = () => {
      fit(question, { height: first - TOP - 98 }, 40, 24);
      for (const c of p.querySelectorAll('.choice span')) fit(c, { height: 60 }, 28, 18);
      if (shown) fit(p.lastElementChild, { height: p.lastElementChild.clientHeight + 1 }, 29, 20);
    };
    p.timer = shown ? 0 : d.seconds;
    return p;
  },

  say(d, send) {
    const line = h('div.big', {}, d.words?.length ? d.words.flatMap(([w, mark], i) => [i ? ' ' : '', h(`span.said-${mark}`, {}, w)]) : d.french);
    const p = page(eyebrow(`${d.number} of ${d.total}`),
      h('div.middle', { style: { bottom: '178px' } }, line, h('div.dim', { style: { marginTop: '14px' } }, d.english),
        d.hints?.length ? h('div.tips', {}, d.hints.map(([w, t]) => h('div', {}, h('b', {}, w), t))) : null),
      rim(-13, icon('hear'), () => send('replay'), '', 'Hear it again'), rim(13, icon('next'), () => send('next'), 'main', 'Next'));
    p.fit = () => fit(line, { height: d.hints?.length ? 124 : 200 }, 66, 30);
    p.progress = d.score === null || d.score === undefined ? null : d.score / 100;
    p.colour = d.score >= 85 ? [88, 224, 189] : d.score >= 60 ? [255, 200, 110] : [255, 130, 144];
    return p;
  },

  summary(d, send) {
    const p = page(eyebrow(d.title), h('div.middle', { style: { bottom: '160px' } },
      h('div.num', {}, String(d.right), h('span.dim', { style: { fontSize: '70px', letterSpacing: '0' } }, ` / ${d.done}`)),
      h('div.mid', { style: { marginTop: '18px', fontSize: '32px' } }, d.streak ? `${d.streak} day${d.streak === 1 ? '' : 's'} in a row` : ''),
      d.note ? h('div.dim', { style: { marginTop: '10px', maxWidth: '440px' } }, d.note) : null),
    h('div.dock', {}, pill('Done', () => send('close'))));
    p.progress = d.done ? d.right / d.done : 0;
    p.colour = [88, 224, 189];
    return p;
  },

  pop(_, send) {
    return page(h('div.middle', { style: { bottom: '190px' } }, h('div.big', {}, 'Pop quiz?'), h('div.dim', { style: { marginTop: '14px' } }, 'Three quick cards')),
      h('div.dock', { style: { bottom: '74px' } }, round('close', () => send('pop', false), 'Not now'), pill('Let’s go', () => send('pop', true))));
  },

  ask(d, send) {
    const title = h('div.mid', {}, d.title);
    const p = page(h('div.middle', { style: { top: '58px', bottom: '176px' } }, title,
      d.text ? h('div.scroll', { style: { marginTop: '16px', maxHeight: '190px', fontSize: '27px', textAlign: 'left', width: '100%' } }, ...prose(d.text)) : null),
    h('div.dock', {}, pill('No', () => send('answer', 'no'), true), pill('Yes', () => send('answer', 'yes'))));
    p.querySelectorAll('.pill').forEach((b) => { b.style.minWidth = '150px'; });
    p.fit = () => fit(title, { height: 150 }, 44, 28);
    return p;
  },

  timer(d, send, ui) {
    const digits = h('div.num', { style: { fontSize: '164px' } }, clock(d.seconds));
    const p = page(eyebrow(d.label || 'Timer'), h('div.middle', { style: { bottom: '150px' } }, digits),
      h('div.dock', {}, pill('Cancel', () => ui.type('cancel the timer'), true)));
    p.every = () => {
      const left = (ui.timerEnds(d) - Date.now()) / 1000;
      digits.textContent = clock(left);
      digits.style.fontSize = left >= 3600 ? '118px' : '164px';
      p.progress = Math.max(0, left / d.seconds);
      return left > 0;
    };
    return p;
  },

  list(d) {
    return listPage(d.title, rows(d.items.map((i) => h(`div.row${i.quiet ? '.quiet' : ''}`, {},
      h('div.grow', {}, i.text, i.detail ? h('small', {}, i.detail) : null))), d.empty || 'Nothing here'));
  },

  agenda(d) {
    const out = [];
    let day = '', first = true;
    for (const e of d.events) {
      if (e.day && e.day !== day) { day = e.day; out.push(h('div.day', {}, day)); }
      const lead = first && !e.all_day;
      first &&= !lead;
      out.push(h(`div.row${lead ? '.now' : ''}`, {}, h('div.side', {}, e.all_day ? 'all day' : e.time),
        h('div.grow', {}, e.title, e.where ? h('small', {}, e.where) : null)));
    }
    return listPage(d.title, rows(out, 'Nothing planned'));
  },

  weather(d) {
    const now = d.now;
    const later = h('div.hours');
    let days = false;
    const fill = () => later.replaceChildren(...(days
      ? d.days.map((x) => h('div.hour', {}, h('small', {}, x.day.slice(0, 5)), icon(x.icon), `${x.high}°`, h('small', {}, `${x.low}°`)))
      : d.hours.map((x) => h('div.hour', {}, h('small', {}, hour(x.time)), `${x.temperature}°`, h('span.wet', {}, x.rain >= 10 ? `${x.rain}%` : '·')))));
    fill();
    const p = page(eyebrow(d.place), h('div.middle', { style: { bottom: '118px' } },
      h('div.sky', {}, icon(now.icon), h('div.num', {}, String(now.temperature), h('sup', {}, '°'))),
      h('div.dim', { style: { marginTop: '6px' } }, `${now.sky[0].toUpperCase()}${now.sky.slice(1)}, feels like ${now.feels_like}°`), later));
    p.addEventListener('click', () => { days = !days; fill(); });
    return p;
  },

  photos(d) {
    let at = 0;
    const picture = h('img.photo', { alt: '', referrerpolicy: 'no-referrer' });
    const credit = h('div.credit');
    const p = page(picture, credit);
    const show = () => {
      const x = d.photos[at];
      picture.src = x.image;
      picture.alt = x.title;
      credit.replaceChildren(x.title, h('small', {}, x.credit));
      p.progress = d.photos.length > 1 ? (at + 1) / d.photos.length : null;
    };
    p.addEventListener('click', () => { at = (at + 1) % d.photos.length; show(); });
    show();
    return p;
  },

  video(d, send) {
    const p = page(/^[\w-]{11}$/.test(d.id) ? h('iframe.film', { src: `https://www.youtube-nocookie.com/embed/${d.id}?autoplay=1&rel=0&playsinline=1`,
      allow: 'autoplay; encrypted-media', sandbox: 'allow-scripts allow-same-origin allow-presentation', title: d.title || 'Video' }) : 'No video',
    h('div.dock', { style: { bottom: '46px' } }, round('close', () => send('close'), 'Close')));
    p.bare = true;
    return p;
  },

  text(d) {
    return page(eyebrow(d.title), h('div.prose.scroll.fade', {}, ...prose(d.text)));
  },

  cart(d, _, ui) {
    const list = rows(d.items.map((i) => h('div.row', {}, h('div.badge', {}, String(i.quantity)), h('div.grow', {}, i.title),
      h('div.side', {}, money(i.limit * i.quantity)))), 'The cart is empty', 160);
    return listPage(`${d.shop} cart  ·  ${money(d.left_today)} left today`, list,
      h('div.dock', {}, pill(`Check out  ${money(d.total)}`, () => ui.type('check out the cart'))));
  },

  music(d, send) {
    const art = h('img', { src: `/media/art/${d.art}`, alt: '', onerror: () => art.replaceWith(icon('note')) });
    const p = page(h('div.middle', { style: { top: '44px', bottom: '168px' } }, h('div.cover', {}, art),
      h('div.mid', { style: { fontSize: '34px' } }, d.title), h('div.dim', {}, d.artist)),
    rim(-25, icon('back'), () => send('music', 'previous'), '', 'Previous'),
    rim(0, icon(d.playing ? 'pause' : 'play'), () => send('music', d.playing ? 'pause' : 'resume'), 'main', 'Play or pause'),
    rim(25, icon('skip'), () => send('music', 'next'), '', 'Next'));
    p.every = () => { p.progress = d.position() ?? null; return true; };
    return p;
  },

  confirm(d, _, ui) {
    const lead = d.hold ? `Hold to ${d.yes.toLowerCase()}` : d.yes;
    const yes = h('button.pill', {}, h('i'), h('span', {}, lead));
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
    const p = page(h('div.eyebrow', { style: { color: 'var(--ink)', fontSize: '34px', top: '40px', left: '120px', right: '120px' } }, d.title),
      h('div.middle.scroll.fade', { style: { top: '88px', bottom: '152px', display: 'block' } }, h('div', { style: { padding: '24px 6px 50px' } }, facts,
        d.careful?.length ? h('div.careful', {}, `Came up while I was reading ${d.careful.join(' and ')}`) : null,
        d.body ? h('div.letter', {}, d.body) : null)),
      h('div.dock', {}, round('close', () => ui.verdict(d.id, 'no', false), 'No'), yes));
    p.timer = d.seconds;
    p.calm = true;
    return p;
  },
};

const money = (v) => `$${Number(v).toFixed(2).replace(/\.00$/, '')}`;

function hour(time) {
  const n = Number(time.slice(0, 2));
  return `${n % 12 || 12} ${n < 12 ? 'am' : 'pm'}`;
}

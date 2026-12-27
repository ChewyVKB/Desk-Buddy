'use strict';
{
// Building pages safely. Words from mail, the web and language models only ever become text, never HTML.

function h(tag, props = {}, ...children) {
  const [name, ...classes] = tag.split('.');
  const e = document.createElement(name || 'div');
  if (classes.length) e.className = classes.join(' ');
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'style') Object.assign(e.style, v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false && c !== ''));
  return e;
}

const S = (inner, fill = false) => `<svg viewBox="0 0 48 48" fill="${fill ? 'currentColor' : 'none'}" stroke="currentColor" `
  + `stroke-width="4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;
const CLOUD = '<path d="M14 33h21a8 8 0 0 0 1.2-15.9A12 12 0 0 0 13.4 19 7.2 7.2 0 0 0 14 33z"/>';
const ICONS = {
  close: S('<path d="M14 14l20 20M34 14L14 34"/>'),
  check: S('<path d="M10 25l9 9 19-21"/>'),
  next: S('<path d="M10 24h27M27 13l11 11-11 11"/>'),
  play: S('<path d="M17 11l20 13-20 13z"/>', true),
  pause: S('<path d="M17 12v24M31 12v24" stroke-width="7"/>'),
  skip: S('<path d="M12 13l15 11-15 11z"/><path d="M35 13v22"/>', true),
  back: S('<path d="M36 13L21 24l15 11z"/><path d="M13 13v22"/>', true),
  hear: S('<path d="M9 19v10h6l9 8V11l-9 8z"/><path d="M31 18a8 8 0 0 1 0 12M36 12a16 16 0 0 1 0 24"/>'),
  note: S('<path d="M18 35V12l20-4v23"/><circle cx="13" cy="35" r="5"/><circle cx="33" cy="31" r="5"/>'),
  sun: S('<circle cx="24" cy="24" r="9" fill="#ffb938" stroke="none"/><g stroke="#ffb938"><path d="M24 5v4M24 39v4M5 24h4M39 24h4'
    + 'M10.600 10.600l2.800 2.800M34.600 34.600l2.800 2.800M37.400 10.600l-2.800 2.800M13.400 34.600l-2.800 2.800"/></g>'),
  part: S('<circle cx="31" cy="17" r="8" fill="#ffb938" stroke="none"/><g fill="#a9b8ee" stroke="none" transform="translate(-2 4)">' + CLOUD + '</g>'),
  cloud: S('<g fill="#a9b8ee" stroke="none">' + CLOUD + '</g>'),
  rain: S('<g fill="#a9b8ee" stroke="none" transform="translate(0 -5)">' + CLOUD + '</g><g stroke="#4f7bf0"><path d="M16 34l-2 6M25 34l-2 6M34 34l-2 6"/></g>'),
  storm: S('<g fill="#8f9bd0" stroke="none" transform="translate(0 -5)">' + CLOUD + '</g><path d="M26 27l-6 8h7l-4 8" stroke="#ffb938"/>'),
  snow: S('<g fill="#a9b8ee" stroke="none" transform="translate(0 -5)">' + CLOUD + '</g><g stroke="#8ec5ff" stroke-width="5"><path d="M15 36h.1M24 40h.1M33 36h.1"/></g>'),
  fog: S('<g stroke="#a9b8ee"><path d="M10 17h28M14 25h26M8 33h26"/></g>'),
};

function icon(name) {
  const t = document.createElement('template');
  t.innerHTML = ICONS[name] ?? ICONS.cloud; // only ever one of the drawings above
  return t.content.firstChild;
}

function sum(source, display) {
  const e = h(display ? 'div' : 'span');
  try {
    window.katex.render(source, e, { displayMode: display, throwOnError: false, trust: false, maxExpand: 200, maxSize: 20 });
  } catch {
    e.textContent = source;
  }
  return e;
}

const INLINE = /(\\\(.+?\\\)|\$(?!\s)(?:\\.|[^$\\])+?(?<!\s)\$(?!\d)|`[^`]+`|\*\*.+?\*\*|(?<![\w*])\*[^*\s][^*]*\*(?!\w)|\[[^\]]+\]\([^)\s]+\)|<\/?fr>)/g;

function inline(text) {
  const parts = text.split(INLINE).filter(Boolean).map((part) => {
    if (/^<\/?fr>$/.test(part)) return '';
    if (part.startsWith('\\(')) return sum(part.slice(2, -2), false);
    if (/^\$[^$]+\$$/.test(part)) return sum(part.slice(1, -1), false);
    if (/^`.+`$/.test(part)) return h('code', {}, part.slice(1, -1));
    if (/^\*\*.+\*\*$/.test(part)) return h('b', {}, ...inline(part.slice(2, -2)));
    if (/^\*[^*]+\*$/.test(part)) return h('i', {}, ...inline(part.slice(1, -1)));
    const link = part.match(/^\[([^\]]+)\]\(/);
    return link ? link[1] : part;
  });
  for (let i = 1; i < parts.length; i++) { // a full stop stays with the sum before it
    const mark = typeof parts[i] === 'string' && parts[i - 1]?.tagName === 'SPAN' && parts[i].match(/^[.,;:!?)]+/)?.[0];
    if (!mark) continue;
    parts[i - 1] = h('span', { style: { whiteSpace: 'nowrap' } }, parts[i - 1], mark);
    parts[i] = parts[i].slice(mark.length);
  }
  return parts;
}

function prose(source) {
  const out = [];
  const lines = String(source).replace(/\r/g, '').split('\n');
  const list = /^(\s*)(?:[-*•]|(\d+)[.)])\s+(.*)$/;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (/^\s*```/.test(line)) {
      const code = [];
      while (++i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i]);
      out.push(h('pre', {}, h('code', {}, code.join('\n'))));
      continue;
    }
    const maths = line.trim().match(/^(\$\$|\\\[)(.*)$/);
    if (maths) {
      const end = maths[1] === '$$' ? '$$' : '\\]';
      let body = maths[2];
      while (!body.includes(end) && ++i < lines.length) body += `\n${lines[i]}`;
      out.push(sum(body.split(end)[0], true));
      continue;
    }
    const head = line.match(/^(#{1,6})\s+(.*)$/);
    if (head) { out.push(h(head[1].length < 3 ? 'h2' : 'h3', {}, ...inline(head[2]))); continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) continue;
    if (/^\s*\|.*\|\s*$/.test(line)) {
      const rows = [];
      for (; i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i]); i++) {
        if (!/^[\s|:-]+$/.test(lines[i])) rows.push(lines[i].trim().slice(1, -1).split('|').map((c) => c.trim()));
      }
      i--;
      out.push(h('table', {}, rows.map((r, n) => h('tr', {}, r.map((c) => h(n ? 'td' : 'th', {}, ...inline(c)))))));
      continue;
    }
    if (list.test(line)) {
      const ordered = /^\s*\d/.test(line);
      const items = [];
      for (; i < lines.length && list.test(lines[i]); i++) items.push(h('li', {}, ...inline(lines[i].match(list)[3])));
      i--;
      out.push(h(ordered ? 'ol' : 'ul', {}, items));
      continue;
    }
    const words = [line.trim()];
    while (i + 1 < lines.length && lines[i + 1].trim() && !/^\s*(#|```|\||\$\$|\\\[)/.test(lines[i + 1]) && !list.test(lines[i + 1])) {
      words.push(lines[++i].trim());
    }
    out.push(h('p', {}, ...inline(words.join(' '))));
  }
  return out;
}

// Make text as large as the room for it allows.
function fit(e, room, largest, smallest) {
  let size = largest;
  e.style.fontSize = `${size}px`;
  while (size > smallest && (e.scrollHeight > room.height || e.scrollWidth > e.clientWidth + 1)) {
    size -= 2;
    e.style.fontSize = `${size}px`;
  }
}

function clock(seconds) {
  const s = Math.max(0, Math.ceil(seconds));
  const two = (n) => String(n).padStart(2, '0');
  return s >= 3600 ? `${Math.floor(s / 3600)}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}`;
}

window.Buddy = Object.assign(window.Buddy ?? {}, { h, icon, prose, fit, clock, sum });
}

'use strict';
// A stand-in for the robot's hub. It plays out everything the robot does with made-up people, mail and shops, and follows
// the real program's rules: what needs a finger, what a spoken yes may approve, and what still works without the hub.
{
  const { LINES, Film } = window.Buddy;
  const VOICE = window.VOICE;
  class Cancelled extends Error {}

  // The recorded lines come in one bundle (tools/pack.py). Until it has arrived the robot moves its mouth and shows the words.
  const made = {};
  const clipOf = (name) => {
    const packed = window.CLIPS?.[name];
    return made[name] ??= packed && URL.createObjectURL(new Blob([Uint8Array.from(atob(packed), (c) => c.charCodeAt(0))], { type: 'audio/mpeg' }));
  };

  const day = (n) => new Date(Date.now() + n * 864e5).toLocaleDateString('en-US', { weekday: 'long' });
  const CARDS = [
    { front: 'the library', back: 'la bibliothèque', note: 'Not librairie: that is a bookshop.', wrong: 'la librairie' },
    { front: 'I don’t understand', back: 'je ne comprends pas', note: 'ne goes before the verb and pas after it.', wrong: 'je pas comprends' },
    { front: 'the grapefruit', back: 'le pamplemousse', note: 'Masculine, even though it ends in -e.', wrong: 'la pamplemousse' },
    { front: 'to be hungry', back: 'avoir faim', note: 'Literally: to have hunger.', wrong: 'être faim' },
  ];
  const QUIZ = [
    { question: 'Which organelle makes most of the ATP in an animal cell?', choices: ['The nucleus', 'Mitochondria', 'Rough endoplasmic reticulum', 'Golgi apparatus'], answer: 1, why: 'Cellular respiration happens there, and that is where most ATP comes from.' },
    { question: 'What do enzymes do to the energy a reaction needs to start?', choices: ['Raise it', 'Lower it', 'Leave it the same', 'Store it'], answer: 1, why: 'They lower it, so the reaction runs faster.' },
    { question: 'Water moves across a cell membrane by…', choices: ['Osmosis', 'Mitosis', 'Translation', 'Digestion'], answer: 0, why: 'It moves toward the side with more dissolved in it.' },
  ];
  const SAY = [
    { french: 'Je voudrais un pain au chocolat, s’il vous plaît.', english: 'I would like a chocolate croissant, please.', slip: [3], hints: [['pain', 'IN is nasal: no hard N.']], score: 88 - 10 },
    { french: 'Où est la bibliothèque ?', english: 'Where is the library?', slip: [3], hints: [['bibliothèque', 'TH is just T.']], score: 71 },
    { french: 'Je ne comprends pas.', english: 'I don’t understand.', slip: [2], hints: [['comprends', 'The D and the S are silent.']], score: 74 },
  ];
  const PICTURES = [
    { src: 'pics/lighthouse.jpg', ratio: 3 / 2, title: 'Lighthouse at dusk', credit: 'Made for this demo', voice: 'lighthouse' },
    { src: 'pics/mountains.jpg', ratio: 2, title: 'Mountain lake', credit: 'Made for this demo', voice: 'mountains' },
    { src: 'pics/cell.png', ratio: 4 / 3, title: 'Animal cell', credit: 'Made for this demo', voice: 'cell' },
  ];

  class Hub {
    constructor(page) {
      this.page = page; // where the simulator writes what is said, what you could answer, and what is on your phone
      this.glasses = [];
      this.turn = 0;
      this.last = {}; // the newest message of each kind, for a screen that joins late
      this.sound = true;
      this.offline = this.isPrivate = false;
      this.mode = 'idle';
      this.doing = {};
      this.waiting = null; // the question to approve
      this.timers = [];
      this.jobs = new Set();
      this.audio = new Audio();
      this.audio.preload = 'auto';
      this.film = new Film(VOICE.tides?.[0] ?? 15);
      this.size = 'whole';
      this.shopping = ['Coffee filters', 'Rice', 'Batteries, AA'];
      this.cart = null;
    }

    // -- the screens --------------------------------------------------------------------------------

    join(glass) {
      this.glasses.push(glass);
      for (const kind of ['private', 'link', 'night', 'volume', 'status', 'mode', 'music', 'view', 'confirm']) if (this.last[kind]) glass.receive(this.last[kind]);
    }
    leave(glass) { this.glasses = this.glasses.filter((g) => g !== glass); }
    tell(m) {
      this.last[m.t] = m;
      if (m.t === 'confirm_gone') delete this.last.confirm;
      if (m.t === 'mode') { this.mode = m.mode; this.page.mode(m.mode); }
      if (m.t === 'view') this.page.view(m);
      this.glasses.forEach((g, i) => { g.first = i === 0; g.receive(m); });
    }
    show(kind, data = {}) { this.tell({ t: 'view', kind, data }); }
    face() { this.show('face'); }
    feel(name) { this.tell({ t: 'feel', name }); }
    status() { this.tell({ t: 'status', french: Boolean(this.french), timers: this.timers.map(({ due, label }) => ({ due, text: label })) }); }

    // -- turns: whatever starts last wins, and everything before it stops -------------------------

    async act(run) {
      const mine = ++this.turn;
      this.hush();
      const live = () => { if (mine !== this.turn) throw new Cancelled(); };
      const wait = (ms) => new Promise((ok, no) => setTimeout(() => (mine === this.turn ? ok() : no(new Cancelled())), ms));
      const t = {
        wait, live,
        think: async (ms = 900) => { this.tell({ t: 'mode', mode: 'thinking' }); await wait(ms); },
        say: async (name, after) => {
          await this._speak(name, LINES[name].map((p) => p[1]).join(' '), VOICE[name], live);
          this.tell({ t: 'mode', mode: after ?? (this.doing.listen ? 'listening' : 'idle') });
        },
        tell: async (text) => { await this._speak(null, text, null, live); this.tell({ t: 'mode', mode: 'idle' }); },
      };
      try { await run(t); } catch (e) { if (!(e instanceof Cancelled)) throw e; }
    }

    async _speak(name, text, voice, live) {
      live();
      this.tell({ t: 'mode', mode: 'speaking' });
      this.tell({ t: 'caption', role: 'buddy', text: text.replace('A T P', 'ATP') });
      this.page.said(text.replace('A T P', 'ATP'));
      const [long, loud] = voice ?? [Math.max(1.4, text.length * 0.06), null];
      let began = performance.now(), clip = null;
      if (name && this.sound && voice && clipOf(name)) {
        clip = this.audio;
        clip.src = clipOf(name);
        clip.volume = 1;
        await clip.play().then(() => { began = performance.now(); }, () => { clip = null; });
        live();
      } else if (this.sound && this.page.speak) this.page.speak(text);
      if (this.music) this.music.duck(true);
      for (;;) {
        const at = clip && !clip.ended ? clip.currentTime : (performance.now() - began) / 1000;
        if (at >= long || clip?.ended) break;
        const level = loud ? Number(loud[Math.floor(at / 0.04)] ?? 0) / 9 : 0.35 + 0.35 * Math.sin(at * 17) * Math.sin(at * 5.3);
        this.tell({ t: 'mouth', level: Math.max(0, level) });
        await new Promise((ok) => setTimeout(ok, 40));
        live();
      }
      this.tell({ t: 'mouth', level: 0 });
      if (this.music) this.music.duck(false);
    }

    hush() { this.audio.pause(); this.page.quiet?.(); if (this.music) this.music.duck(false); }

    // You say something. The robot hears it, unless its microphones have no power.
    ask(id, words) {
      const s = SCENES[id];
      words ??= s.say;
      if (this.isPrivate) { this.page.deaf(); return; }
      this.page.you(words);
      this.reset();
      this.act(async (t) => {
        if (words) {
          this.tell({ t: 'mode', mode: 'listening' });
          const long = Math.min(1700, 500 + words.length * 24);
          for (let at = 0; at < long; at += 60) { this.tell({ t: 'hearing', level: 0.3 + 0.5 * Math.abs(Math.sin(at / 90) * Math.sin(at / 37)) }); await t.wait(60); }
          this.tell({ t: 'hearing', level: 0 });
          this.tell({ t: 'caption', role: 'you', text: words });
          await t.think(s.quick ? 450 : 1100);
        }
        if (this.offline && !s.alone) { this.face(); await t.say('cant'); return; }
        await s.run(this, t, words);
      });
    }

    // An answer inside something that is already going on.
    reply(words, run) {
      if (this.isPrivate) { this.page.deaf(); return; }
      this.page.you(words);
      this.act(async (t) => { this.tell({ t: 'mode', mode: 'thinking' }); await t.wait(500); await run(t); });
    }

    reset() {
      this.doing = {};
      this.french = false;
      if (this.waiting) { clearTimeout(this.waiting.clock); this.tell({ t: 'confirm_gone', id: this.waiting.id }); this.waiting = null; }
      this.film.pause();
      this.page.replies([]);
      if (this.mode === 'sleeping') this.tell({ t: 'mode', mode: 'idle' });
      this.status();
    }

    end() { this.reset(); this.face(); this.act(async () => { this.tell({ t: 'mode', mode: 'idle' }); }); }

    // -- fingers on the glass -----------------------------------------------------------------------

    tap(what, value) {
      if (what === 'music') { this._music(value); return; }
      if (what === 'close' && !this.doing.close) { this.end(); return; }
      this.doing[what]?.(value);
    }
    poke() {
      if (this.mode === 'sleeping') { this.tell({ t: 'mode', mode: 'idle' }); this.feel('perk'); this.act((t) => t.say('wake')); return; }
      this.feel(['happy', 'curious', 'wink'][Math.floor(Math.random() * 3)]);
      if (!this.isPrivate) this.act((t) => t.say('poke'));
    }
    typed(text) {
      if (text === 'cancel the timer') { this.timers = []; this.status(); this.face(); this.act((t) => t.say('notimer')); }
      if (text === 'check out the cart') this.ask('checkout');
    }

    // Asks for a yes. A finger always counts; a spoken yes only for letters that did not start from someone else's words.
    approve(q, yes, no) {
      const id = `q${Date.now()}`;
      const settle = (answer) => {
        if (this.waiting?.id !== id) return;
        clearTimeout(this.waiting.clock);
        this.waiting = null;
        this.tell({ t: 'confirm_gone', id });
        this.page.replies([]);
        this.act(answer === 'yes' ? yes : no);
      };
      this.waiting = { id, hold: q.hold, settle, clock: setTimeout(() => settle('no'), 120000) };
      this.tell({ t: 'confirm', id, body: '', careful: [], seconds: 120, ...q });
      this.page.replies([
        ['“Yes, do it”', () => {
          if (this.isPrivate) { this.page.deaf(); return; }
          this.page.you('Yes, do it');
          if (q.hold) this.tell({ t: 'toast', title: '', text: 'That one needs your finger. Hold the button on my screen.' });
          else settle('yes');
        }],
        ['“No”', () => { this.page.you('No'); settle('no'); }],
      ]);
    }
    verdict(id, answer, held) {
      const q = this.waiting;
      if (!q || q.id !== id) return;
      if (answer === 'yes' && q.hold && !held) return;
      q.settle(answer);
    }

    // Something that happens later, whatever is on the screen by then.
    after(seconds, run) { const j = setTimeout(() => { this.jobs.delete(j); run(); }, seconds * 1000); this.jobs.add(j); return j; }
    busy() { return Boolean(this.waiting || this.doing.busy || this.mode === 'speaking'); }

    // -- the switches -------------------------------------------------------------------------------

    setPrivate(on) {
      this.isPrivate = on;
      this.reset();
      this.face();
      this.act(async () => { this.tell({ t: 'mode', mode: 'idle' }); });
      this._stopMusic();
      this.tell({ t: 'private', on });
    }
    setOffline(on) {
      this.offline = on;
      this.reset();
      this.face();
      this.tell({ t: 'link', up: !on });
      this.act((t) => t.say(on ? 'alone' : 'back'));
    }
    setNight(on) { this.tell({ t: 'night', on }); }
    setSound(on) {
      this.sound = on;
      if (!on) this.hush();
      this.music?.mute(!on);
      this.tell({ t: 'volume', level: on ? 0.8 : 0 });
    }
    setSize(size) {
      this.size = size;
      if (this.last.view?.kind === 'picture') this.show('picture', { ...this.last.view.data, size });
    }

    // -- pictures -----------------------------------------------------------------------------------

    pictures(items, at = 0) {
      const put = (n, more = {}) => { this.show('picture', { items, at: n, size: this.size, ...more }); };
      put(at);
      let now = at;
      const go = (by) => { if (items.length < 2) return; now = (now + by + items.length) % items.length; put(now); };
      this.doing = {
        picture: (how) => {
          const item = items[now];
          if (how === 'next') go(1);
          else if (how === 'back') go(-1);
          else if (item.film || item.video) this._pause(items, now);
          else if (items.length > 1) go(1);
          else this.page.size(this.size === 'whole' ? 'fill' : 'whole');
        },
      };
    }
    _pause(items, at) {
      const on = !this.last.view.data.paused, { film } = items[at];
      if (film) {
        if (on) { film.pause(); this.audio.pause(); } else { film.play(); this._narrate(); }
      }
      this.show('picture', { items, at, size: this.size, paused: on });
    }
    _narrate() {
      if (!this.sound || !clipOf('tides')) return;
      const { audio, film } = this, at = film.time();
      audio.src = clipOf('tides');
      audio.volume = 1;
      audio.play().then(() => { audio.currentTime = at; }).catch(() => {});
    }

    // -- music --------------------------------------------------------------------------------------

    _music(value) {
      const m = this.music;
      if (!m) return;
      if (value === 'pause') m.pause(); else if (value === 'resume') m.play();
      else if (value === 'next' || value === 'previous') m.skip(value === 'next' ? 1 : -1);
      if (value === 'fold') m.open = false; else if (value === 'open') m.open = true;
      if (value !== 'fold') this._foldLater();
      this._showMusic();
    }
    _foldLater() { clearTimeout(this.fold); this.fold = setTimeout(() => { if (this.music) { this.music.open = false; this._showMusic(); } }, 9000); }
    _showMusic() {
      const m = this.music;
      this.tell({ t: 'music', track: m ? { title: m.title, artist: 'Made for this demo', playing: m.playing, open: m.open } : null, position: () => m?.position() ?? null });
    }
    _stopMusic() { this.music?.stop(); this.music = null; clearTimeout(this.fold); this._showMusic(); }
  }

  // -- flashcards, quizzes and speaking -------------------------------------------------------------

  function cards(hub, picks, title) {
    const queue = picks.map((i) => ({ i })), again = new Set();
    let done = 0, right = 0, total = queue.length, flipped = false, suggested = '';
    const put = () => { const c = CARDS[queue[0].i]; hub.show('card', { title, front: c.front, back: flipped ? c.back : '', note: flipped ? c.note : '', flipped, suggested, done, total }); };
    const answers = () => {
      const c = CARDS[queue[0].i];
      hub.page.replies([[`“${c.back}”`, () => said(true)], [`“${c.wrong}”`, () => said(false)]]);
    };
    const next = (aloud) => { flipped = false; suggested = ''; put(); answers(); hub.act((t) => t.say(`card${queue[0].i}`)); };
    const said = (ok) => {
      if (flipped) return;
      const { i } = queue[0];
      hub.reply(ok ? CARDS[i].back : CARDS[i].wrong, async (t) => {
        flipped = true; suggested = ok ? 'good' : 'again';
        hub.feel(ok ? 'nod' : 'curious'); put(); hub.page.replies([]);
        await t.say(`card${i}${ok ? 'y' : 'n'}`);
      });
    };
    const finish = () => {
      hub.reset(); hub.feel('happy');
      hub.show('summary', { title: 'Cards done', done, right, streak: 6, note: '' });
      hub.doing = { close: () => hub.end() };
      hub.act((t) => t.say(right === done ? 'cardsall' : 'cardssome'));
    };
    hub.doing = {
      busy: true, listen: true,
      flip: () => { if (flipped) return; flipped = true; put(); hub.page.replies([]); hub.act((t) => t.say(`card${queue[0].i}b`)); },
      rate: (rating) => {
        const card = queue.shift();
        done++; right += rating !== 'again';
        if (rating === 'again' && !again.has(card.i)) { again.add(card.i); queue.splice(Math.min(4, queue.length), 0, card); total++; }
        if (queue.length) next(); else finish();
      },
      close: () => { if (done) finish(); else hub.end(); },
    };
    put(); answers();
    return (t) => t.say(`card${queue[0].i}`);
  }

  function quiz(hub) {
    let at = 0, right = 0, picked = null;
    const put = () => {
      const q = QUIZ[at], shown = picked !== null;
      hub.show('quiz', { title: 'Biology', number: at + 1, total: QUIZ.length, question: q.question, choices: q.choices, picked, answer: shown ? q.answer : null, why: shown ? q.why : '', seconds: shown ? 0 : 45 });
      hub.page.replies(shown ? [['“Next”', () => { hub.page.you('Next'); hub.tap('next'); }]] : q.choices.map((c, i) => [`“${'ABCD'[i]}”`, () => { hub.page.you('ABCD'[i]); hub.tap('answer', i); }]));
    };
    const answer = (i) => {
      if (picked !== null) return;
      picked = i;
      const ok = i === QUIZ[at].answer;
      right += ok;
      hub.feel(ok ? 'nod' : 'curious'); put();
      hub.act((t) => t.say(`quiz${at}${ok ? 'y' : 'n'}`));
    };
    hub.doing = {
      busy: true, listen: true, answer, late: () => answer(-1),
      next: () => {
        if (picked === null) return;
        at++; picked = null;
        if (at < QUIZ.length) { put(); hub.act((t) => t.say(`quiz${at}`)); return; }
        const n = right;
        hub.reset(); hub.feel(n >= 2 ? 'happy' : 'nod');
        hub.show('summary', { title: 'Biology', done: QUIZ.length, right: n, streak: null, note: n < QUIZ.length ? 'The ones you missed are now flashcards.' : '' });
        hub.doing = { close: () => hub.end() };
        hub.act((t) => t.say(`score${n}`));
      },
    };
    put();
    return (t) => t.say('quiz0');
  }

  function speaking(hub) {
    let at = 0, said = null, clear = 0, tries = 0;
    const put = () => {
      const l = SAY[at], words = l.french.split(' ').filter((w) => w !== '?');
      hub.show('say', { french: l.french, english: l.english, words: words.map((w, i) => [w, said === null ? '' : said || !l.slip.includes(i) ? 'good' : tries > 1 ? 'missed' : 'close']), hints: said === false ? l.hints : [], score: said === null ? null : said ? 100 : l.score, number: at + 1, total: SAY.length });
      hub.page.replies([['Say it well', () => attempt(true)], ['Say it with a slip', () => attempt(false)]]);
    };
    const attempt = (ok) => hub.reply(SAY[at].french, async (t) => {
      tries++; said = ok; put(); hub.feel(ok ? 'happy' : 'curious');
      if (ok) SAY[at].ok = true;
      await t.say(ok ? 'clear' : `say${at}n`);
    });
    SAY.forEach((l) => { l.ok = false; });
    hub.doing = {
      busy: true, listen: true,
      replay: () => hub.act((t) => t.say(`say${at}`)),
      next: () => {
        at++; said = null; tries = 0;
        if (at < SAY.length) { put(); hub.act((t) => t.say(`say${at}`)); return; }
        clear = SAY.filter((l) => l.ok).length;
        hub.reset(); hub.feel('happy');
        hub.show('summary', { title: 'Speaking', done: SAY.length, right: clear, streak: null, note: '' });
        hub.doing = { close: () => hub.end() };
        hub.act((t) => t.say(`bravo${clear}`));
      },
    };
    put();
    return (t) => t.say('say0');
  }

  function french(hub) {
    hub.french = true; hub.status(); hub.face();
    hub.doing = { busy: true, listen: true, close: () => hub.end() };
    const stop = ['“Stop French”', () => hub.reply('Stop French', async (t) => { hub.reset(); hub.face(); await t.say('english'); })];
    const third = () => hub.page.replies([['“Avec mes amis.”', () => hub.reply('Avec mes amis.', async (t) => { hub.page.replies([]); hub.feel('happy'); hub.doing.listen = false; await t.say('talk3'); hub.french = false; hub.status(); hub.doing = {}; })], stop]);
    const second = () => hub.page.replies([
      ['“Un film de science-fiction.”', () => hub.reply('Un film de science-fiction.', async (t) => { third(); hub.feel('perk'); await t.say('talk2'); })],
      ['“How do I say science fiction?”', () => hub.reply('How do I say science fiction?', async (t) => { third(); hub.tell({ t: 'toast', title: 'New card', text: 'science fiction: la science-fiction' }); await t.say('talk2q'); })], stop]);
    hub.page.replies([
      ['“Je suis allé au cinéma.”', () => hub.reply('Je suis allé au cinéma.', async (t) => { second(); hub.feel('nod'); await t.say('talk1y'); })],
      ['“J’ai allé au cinéma.” (a mistake)', () => hub.reply('J’ai allé au cinéma.', async (t) => { second(); hub.feel('curious'); hub.tell({ t: 'toast', title: 'Small fix', text: 'je suis allé, not j’ai allé' }); await t.say('talk1n'); })], stop]);
    return (t) => t.say('talk0');
  }

  // -- everything you can ask for -------------------------------------------------------------------
  // alone: works without the hub.  quick: a rule answers it, with no language model, so it is faster.

  const MAIL = [
    { text: 'Prof. Laurent', detail: 'Essay moved to Monday. Is that OK?' }, { text: 'School library', detail: 'Two books are due soon' },
    { text: 'Ana', detail: 'Photos from Saturday' }, { text: 'Newsletter', detail: 'Nothing you need', quiet: true },
  ];
  const mailReply = (hub) => {
    hub.approve({ title: 'Send this email?', yes: 'Send', hold: true, careful: ['an email from Prof. Laurent'],
      lines: [['From', 'you@example.org'], ['To', 'prof.laurent@school.example'], ['Subject', 'Re: Essay deadline']],
      body: 'Hi Professor Laurent,\n\nMonday at noon works for me. Thank you for the extra time.\n\nBest,\nSam' },
    async (t) => { hub.face(); hub.feel('nod'); await t.say('sent'); }, async (t) => { hub.face(); await t.say('notsent'); });
    return (t) => t.say('draft');
  };

  const SCENES = {
    cards: { say: 'Quiz me on my French cards', alone: true, quick: true, run: (hub, t) => cards(hub, [0, 1, 2, 3], 'French starter')(t) },
    quiz: { say: 'Give me a biology quiz', alone: true, run: (hub, t) => quiz(hub)(t) },
    chain: { say: 'Help me with the chain rule', run: async (hub, t) => {
      hub.show('text', { title: 'The chain rule', text: 'For $y = \\sin(x^2)$, work from the outside in:\n\n1. The outside is **sin**, which turns into $\\cos(x^2)$.\n2. The inside is $x^2$, which turns into $2x$.\n\nMultiply the two:\n$$\\frac{dy}{dx} = 2x\\cos(x^2)$$\nTry the next one yourself: $y = (3x + 1)^4$.' });
      await t.say('chain'); } },
    look: { say: 'Check my homework', run: async (hub, t) => {
      await t.say('hold', 'idle');
      for (const n of [3, 2, 1, 0]) { hub.tell({ t: 'look', count: n }); await t.wait(n ? 800 : 500); }
      hub.tell({ t: 'look', count: -1 }); await t.think(1500);
      hub.show('text', { title: 'Line 2 has a slip', text: 'Your page says:\n$$2x + 6 = 14$$\n$$2x = 20$$\nMoving the $6$ across changes its sign:\n$$2x = 14 - 6$$\nWhat do you get for $x$?' });
      hub.doing = { listen: true };
      hub.page.replies([['“x is four”', () => hub.reply('x is four', async (u) => { hub.feel('happy'); hub.page.replies([]); hub.doing.listen = false; await u.say('slipyes'); })],
        ['“x is ten”', () => hub.reply('x is ten', async (u) => { hub.feel('curious'); await u.say('slipno'); })]]);
      await t.say('slip'); } },
    notes: { say: 'What do my notes say about osmosis?', run: async (hub, t) => {
      hub.show('text', { title: 'Osmosis', text: '**From your own notes**\n\n- Water moves across a membrane toward the side with more dissolved in it\n- It takes no energy\n- Red blood cells swell in pure water\n\n*biology-week-4.pdf, page 2*' });
      await t.say('notes'); } },
    due: { say: 'What homework is due?', alone: true, quick: true, run: async (hub, t) => {
      hub.show('list', { title: 'Due', items: [{ text: 'French essay', detail: 'Tomorrow' }, { text: 'Biology lab report', detail: day(3) }, { text: 'Calculus, set 7', detail: day(5) }] }); await t.say('due'); } },
    pop: { say: '', alone: true, run: async (hub, t) => {
      hub.tell({ t: 'chime' }); hub.show('pop');
      const answer = (yes) => { hub.page.replies([]); if (yes) hub.act(cards(hub, [2, 0, 3], 'Pop quiz')); else { hub.reset(); hub.face(); hub.act((u) => u.say('popno')); } };
      hub.doing = { pop: answer };
      hub.page.replies([['“Let’s go”', () => { hub.page.you('Let’s go'); answer(true); }], ['“Not now”', () => { hub.page.you('Not now'); answer(false); }]]);
      await t.say('pop'); } },

    french: { say: 'Let’s talk in French', run: (hub, t) => french(hub)(t) },
    speaking: { say: 'Practise my French speaking', alone: true, quick: true, run: (hub, t) => speaking(hub)(t) },

    lighthouse: { say: 'Show me a lighthouse', run: async (hub, t) => { hub.pictures(PICTURES, 0); await t.say('lighthouse'); } },
    mountains: { say: 'Show me a mountain lake', run: async (hub, t) => { hub.pictures(PICTURES, 1); await t.say('mountains'); } },
    cell: { say: 'Show me an animal cell', run: async (hub, t) => { hub.pictures(PICTURES, 2); await t.say('cell'); } },
    video: { say: 'Play a video about tides', run: async (hub, t) => {
      const { film } = hub;
      await t.say('video', 'idle');
      film.pause(); film.at = 0;
      hub.pictures([{ film, ratio: 16 / 9, title: '' }]);
      film.play(); hub._narrate(); } },
    sky: { say: 'Why is the sky blue?', run: async (hub, t) => {
      hub.show('text', { title: 'Why the sky is blue', text: 'Sunlight is every colour mixed together.\n\nTiny molecules of air **scatter blue** about four times as much as red, so blue light reaches your eyes from all over the sky.\n\nAt sunset the light crosses far more air. Most of the blue is gone by then, and the reds are what is left.' });
      await t.say('sky'); } },

    today: { say: 'What’s on today?', run: async (hub, t) => {
      hub.show('agenda', { title: 'Today', events: [{ title: 'French 201', time: '9:30', where: 'Hall 4, room 212' }, { title: 'Study group', time: '1:00', where: 'Library' }, { title: 'Dentist', time: '4:15', where: '' }] }); await t.say('today'); } },
    invite: { say: 'Invite Ana to a study group on Thursday at four', run: async (hub, t) => {
      hub.approve({ title: 'Send this invitation?', yes: 'Send', hold: false, lines: [['What', 'Study group'], ['When', 'Thursday, 4:00 to 5:30'], ['Where', 'Library'], ['Invites', 'ana@example.org']] },
        async (u) => { hub.face(); hub.feel('nod'); await u.say('sent'); }, async (u) => { hub.face(); await u.say('notsent'); });
      await t.say('invite', 'listening'); } },
    remind: { say: 'Remind me to stretch in ten seconds', alone: true, quick: true, run: async (hub, t) => {
      hub.face();
      hub.after(11, () => { hub.tell({ t: 'chime' }); hub.tell({ t: 'toast', title: 'Reminder', text: 'Stretch' }); if (!hub.busy() && !hub.isPrivate) hub.act((u) => u.say('stretch')); });
      hub.feel('nod'); await t.say('remind'); } },
    timer: { say: 'Set a timer for twenty seconds', alone: true, quick: true, run: async (hub, t) => {
      const ends = Date.now() + 20000;
      hub.timers = [{ due: new Date(ends).toISOString(), label: '' }]; hub.status();
      hub.show('timer', { seconds: 20, label: '', ends });
      hub.doing = { close: () => { hub.face(); } };
      clearTimeout(hub.alarm);
      hub.alarm = setTimeout(() => { if (!hub.timers.length) return; hub.timers = []; hub.status(); hub.tell({ t: 'chime' }); hub.tell({ t: 'toast', title: 'Timer', text: 'Twenty seconds are up.' }); if (hub.last.view?.kind === 'timer') hub.face(); if (!hub.busy() && !hub.isPrivate) hub.act((u) => u.say('timeup')); }, 20000);
      await t.say('timer'); } },
    weather: { say: 'What’s the weather?', quick: true, run: async (hub, t) => {
      hub.show('weather', { place: 'Chicago', now: { temperature: 41, feels_like: 34, sky: 'partly cloudy', icon: 'part' },
        hours: [['12:00', 41, 0], ['15:00', 43, 20], ['18:00', 38, 65], ['21:00', 35, 40], ['00:00', 31, 5]].map(([time, temperature, rain]) => ({ time, temperature, rain })),
        days: [[0, 'part', 43, 31], [1, 'rain', 40, 33], [2, 'cloud', 38, 27], [3, 'snow', 32, 21], [4, 'sun', 36, 19]].map(([n, icon, high, low]) => ({ day: day(n).slice(0, 3), icon, high, low })) });
      await t.say('weather'); } },
    list: { say: 'Add milk and eggs to my shopping list', alone: true, quick: true, run: async (hub, t) => {
      for (const x of ['Milk', 'Eggs']) if (!hub.shopping.includes(x)) hub.shopping.unshift(x);
      hub.show('list', { title: 'Shopping', items: hub.shopping.map((text) => ({ text })) }); await t.say('list'); } },

    mail: { say: 'Any new email?', run: async (hub, t) => {
      hub.show('list', { title: 'New mail', items: MAIL });
      hub.page.replies([['“Read the first one”', () => hub.ask('mailread')], ['“Tell them Monday works”', () => hub.ask('mailreply')]]);
      await t.say('mail'); } },
    mailread: { say: 'Read the first one', run: async (hub, t) => {
      hub.show('text', { title: 'Prof. Laurent', text: '### Essay deadline\n\nHello,\n\nThe essay is now due **Monday at noon** instead of Friday. Does that work for you?\n\nBest,\nM. Laurent' });
      hub.page.replies([['“Tell them Monday works”', () => hub.ask('mailreply')]]);
      await t.say('mailread'); } },
    mailreply: { say: 'Tell them Monday works, and thanks', run: (hub, t) => mailReply(hub)(t) },
    text: { say: 'Text Ana that I’m running ten minutes late', run: async (hub, t) => {
      hub.approve({ title: 'Send this message?', yes: 'Send', hold: false, lines: [['To', 'Ana'], ['With', 'Matrix']], body: 'Running about 10 minutes late, sorry!' },
        async (u) => { hub.face(); hub.feel('nod'); await u.say('sent'); }, async (u) => { hub.face(); await u.say('notsent'); });
      await t.say('text', 'listening'); } },

    shop: { say: 'Find me a USB-C cable under fifteen dollars', run: async (hub, t) => {
      hub.cart = [{ title: 'USB-C cable, 2 m, braided', quantity: 1, limit: 12 }, { title: 'AA batteries, 8 pack', quantity: 1, limit: 9.5 }];
      hub.show('cart', { shop: 'Amazon', items: hub.cart, total: 21.5, left_today: 78.5 });
      hub.page.replies([['“Check out”', () => hub.ask('checkout')]]);
      await t.say('found'); } },
    checkout: { say: 'Check out the cart', run: async (hub, t) => {
      hub.approve({ title: 'Hand this order to your phone?', yes: 'Approve', hold: true, lines: [['1 ×', 'USB-C cable, 2 m, up to $12 each'], ['1 ×', 'AA batteries, up to $9.50 each'], ['Links to', 'www.amazon.com'], ['At most', '$21.50']] },
        async (u) => { hub.face(); hub.page.phone(); hub.feel('nod'); await u.say('phone'); }, async (u) => { hub.face(); await u.say('keep'); });
      await t.say('checkout', 'listening'); } },

    lab: { say: 'How’s the homelab?', run: async (hub, t) => {
      hub.show('text', { title: 'Homelab', text: '| Service | State |\n|---|---|\n| Media server | up 12 days |\n| Files | up 12 days |\n| Home automation | up 4 days |\n| **Backups** | **failed 3:10 am** |' });
      hub.page.replies([['“Ask Claude Code to fix the backup”', () => hub.ask('agent')]]);
      await t.say('lab'); } },
    agent: { say: 'Ask Claude Code to fix the backup', run: async (hub, t) => {
      hub.approve({ title: 'Let this agent change files?', yes: 'Allow', hold: true, lines: [['Agent', 'Claude Code'], ['Folder', 'homelab-docs'], ['Job', 'Find out why last night’s backup failed, and fix the script']] },
        async (u) => {
          hub.face();
          hub.after(9, () => {
            const put = () => {
              if (hub.busy() || hub.isPrivate) { hub.after(4, put); return; }
              hub.reset(); hub.tell({ t: 'chime' });
              hub.show('ask', { title: 'Delete backups older than 60 days?', text: '**Claude Code** asks. The backup disk is full: 31 old copies take up 212 GB.' });
              const answer = (v) => { hub.reset(); hub.face(); if (v === 'yes') hub.after(5, () => { hub.tell({ t: 'toast', title: 'Claude Code', text: 'Finished: backup fixed' }); if (!hub.busy() && !hub.isPrivate) hub.act((w) => w.say('agentdone')); }); hub.act((w) => w.say(v === 'yes' ? 'agentgo' : 'agentleft')); };
              hub.doing = { answer };
              hub.page.replies([['“Yes”', () => { hub.page.you('Yes'); answer('yes'); }], ['“No”', () => { hub.page.you('No'); answer('no'); }]]);
              hub.act((w) => w.say('agentq'));
            };
            put();
          });
          await u.say('agentgo');
        }, async (u) => { hub.face(); await u.say('agentno'); });
      await t.say('agentask', 'listening'); } },
    music: { say: 'Play something quiet', run: async (hub, t) => {
      hub.face(); await t.say('music', 'idle');
      hub.music?.stop(); hub.music = new window.Buddy.Music(hub.sound); hub.music.play(); hub.music.open = true; hub._foldLater(); hub._showMusic(); } },
    nomusic: { say: 'Stop the music', alone: true, quick: true, run: async (hub) => { hub._stopMusic(); hub.face(); hub.tell({ t: 'mode', mode: 'idle' }); } },
    sleep: { say: 'Good night', alone: true, quick: true, run: async (hub, t) => { hub.face(); await t.say('night', 'sleeping'); } },
    hello: { say: 'Hey buddy', alone: true, quick: true, run: async (hub, t) => { hub.face(); hub.feel('perk'); await t.say('ready'); } },
    time: { say: 'What time is it?', alone: true, quick: true, run: async (hub, t) => { hub.face(); await t.tell(`It’s ${new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })}.`); } },
  };

  // Typed or spoken sentences that a rule can answer. Anything else goes to a language model, if the page has one.
  const RULES = [
    [/stop (the )?(music|song)/, 'nomusic'], [/french.*(card|flash)|flash ?cards?|my cards/, 'cards'], [/pop quiz/, 'pop'], [/\bquiz|test me/, 'quiz'],
    [/chain rule|derivative|calculus/, 'chain'], [/check my|look at (my|this)/, 'look'], [/my notes/, 'notes'], [/homework|what.*due/, 'due'],
    [/(speaking|pronunciation|pronounce)/, 'speaking'], [/(talk|speak|chat|practi[sc]e).*french|^french$|parle/, 'french'], [/lighthouse/, 'lighthouse'], [/\bmountain|\blake\b/, 'mountains'],
    [/animal cell|show.*\bcell\b/, 'cell'], [/\b(picture|photo)s?\b/, 'lighthouse'], [/\bvideo|\btides?\b/, 'video'], [/sky blue/, 'sky'], [/invite/, 'invite'],
    [/calendar|on today|today'?s? (plan|calendar)|my day|my schedule/, 'today'], [/\bremind/, 'remind'], [/\btimer\b/, 'timer'], [/weather|\brain\b|jacket/, 'weather'],
    [/shopping list|to my list/, 'list'], [/e-?mails?|inbox/, 'mail'], [/^tell them|^reply/, 'mailreply'], [/^(text|message) |^tell ana/, 'text'], [/check ?out/, 'checkout'],
    [/claude code|codex|\bagents?\b/, 'agent'], [/\bbuy\b|\border (a|some|me)\b|find me|amazon|\bcart\b/, 'shop'], [/homelab|\bservers?\b|\bbackup/, 'lab'],
    [/\bplay\b|\bmusic$/, 'music'], [/good night|go to sleep/, 'sleep'], [/^(hey|hi|hello)( buddy| there)?$/, 'hello'], [/what time/, 'time'],
  ];
  const match = (text) => { const words = text.toLowerCase().replace(/[’]/g, "'").replace(/[.!?]+$/, '').trim(); return RULES.find(([r]) => r.test(words))?.[1]; };

  window.Buddy = Object.assign(window.Buddy ?? {}, { Hub, SCENES, match });
}

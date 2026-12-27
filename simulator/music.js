'use strict';
// A quiet tune made on the spot, so the music card has something to play. On the robot this is your own music server.
{
  const TUNES = [
    { title: 'Slow light', base: 57, chords: [[0, 7, 12, 16], [-4, 3, 8, 12], [-7, 0, 5, 9], [-2, 5, 10, 14]] },
    { title: 'Late desk', base: 53, chords: [[0, 7, 11, 16], [2, 9, 12, 17], [-3, 4, 9, 12], [-5, 2, 7, 11]] },
  ];
  class Music {
    constructor(audible) {
      this.at = 0; this.playing = false; this.open = true; this.seconds = 96; this.audible = audible; this.ducked = false; this.beat = 0; this.done = 0;
    }
    get title() { return TUNES[this.at].title; }
    position() { return Math.min(1, (this.done + (this.playing ? (performance.now() - this.since) / 1000 : 0)) / this.seconds); }
    play() {
      if (this.playing) return;
      this.playing = true; this.since = performance.now();
      try {
        this.ctx ??= new AudioContext();
        this.ctx.resume();
        if (!this.out) { this.out = this.ctx.createGain(); this.out.gain.value = 0; this.out.connect(this.ctx.destination); }
        this._level();
        this.next = this.ctx.currentTime + 0.1;
        this.clock = setInterval(() => this._notes(), 120);
      } catch { /* no sound here: the card still works */ }
    }
    _notes() {
      while (this.next < this.ctx.currentTime + 0.4) {
        const { base, chords } = TUNES[this.at], chord = chords[Math.floor(this.beat / 8) % chords.length], i = this.beat % 8;
        const note = base + chord[[0, 1, 2, 3, 2, 1, 3, 2][i]] + (i === 6 ? 12 : 0), f = 440 * 2 ** ((note - 69) / 12);
        for (const [k, loud] of [[1, 0.16], [2, 0.045], [3, 0.015]]) {
          const o = this.ctx.createOscillator(), g = this.ctx.createGain();
          o.frequency.value = f * k; g.gain.setValueAtTime(0, this.next); g.gain.linearRampToValueAtTime(loud, this.next + 0.012); g.gain.exponentialRampToValueAtTime(0.0004, this.next + 2.4 / k);
          o.connect(g).connect(this.out); o.start(this.next); o.stop(this.next + 2.5);
        }
        this.next += 0.42; this.beat++;
      }
    }
    _level() { this.out?.gain.setTargetAtTime(this.audible ? (this.ducked ? 0.1 : 0.55) : 0, this.ctx.currentTime, 0.15); }
    duck(on) { this.ducked = on; this._level(); }
    mute(on) { this.audible = !on; this._level(); }
    pause() { if (!this.playing) return; this.done += (performance.now() - this.since) / 1000; this.playing = false; clearInterval(this.clock); }
    skip(by) { this.at = (this.at + by + TUNES.length) % TUNES.length; this.done = 0; this.since = performance.now(); this.beat = 0; }
    stop() { this.pause(); this.ctx?.close(); this.ctx = this.out = null; }
  }
  window.Buddy = Object.assign(window.Buddy ?? {}, { Music });
}

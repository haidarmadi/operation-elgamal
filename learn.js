/* Operation ElGamal - the "Learn" section.
 *
 * Four short pages told by Bob, Alice and Eve, nine speech bubbles in all:
 *   1. The big idea and clock math   2. Bob makes his keys
 *   3. Alice locks, Bob unlocks      4. Can Eve break it?
 * The small numbers (p, g, x, m, k) are shared by every page, so what the
 * viewer picks on one page is used on the next. Loaded after app.js; it
 * replaces app.js's placeholder renderLearn().
 */
'use strict';

// ---------------------------------------------------------------------------
// Shared numbers and small-number ElGamal (same formulas as the Python code:
// with p = 23, g = 5, x = 6, m = 9, k = 3 they match encryption.py exactly)
// ---------------------------------------------------------------------------
const LS = { p: 23, g: 5, x: 6, m: 9, k: 3 };
const LEARN_PRIMES = [11, 13, 23, 29];

function modpow(b, e, p) {
  let r = 1; b %= p;
  while (e > 0) { if (e & 1) r = (r * b) % p; b = (b * b) % p; e >>= 1; }
  return r;
}
function generatorsOf(p) {
  const fs = []; let n = p - 1;
  for (let d = 2; d * d <= n; d++) { if (n % d === 0) { fs.push(d); while (n % d === 0) n /= d; } }
  if (n > 1) fs.push(n);
  const out = [];
  for (let g = 2; g < p; g++) if (fs.every((q) => modpow(g, (p - 1) / q, p) !== 1)) out.push(g);
  return out;
}
function inverse(a, p) { for (let i = 1; i < p; i++) if ((a * i) % p === 1) return i; return null; }
function fixLS() {
  const gens = generatorsOf(LS.p);
  if (!gens.includes(LS.g)) LS.g = gens[0];
  LS.x = Math.min(Math.max(LS.x, 1), LS.p - 2);
  LS.k = Math.min(Math.max(LS.k, 1), LS.p - 2);
  LS.m = Math.min(Math.max(LS.m, 1), LS.p - 1);
}
const V = {
  get y() { return modpow(LS.g, LS.x, LS.p); },
  get c1() { return modpow(LS.g, LS.k, LS.p); },
  get Z() { return modpow(V.y, LS.k, LS.p); },
  get c2() { return (LS.m * V.Z) % LS.p; },
  get Zb() { return modpow(V.c1, LS.x, LS.p); },
  get Zinv() { return inverse(V.Zb, LS.p); },
  get read() { return (V.c2 * V.Zinv) % LS.p; },
};
const SUP = { 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
const sup = (n) => String(n).split('').map((d) => SUP[d]).join('');
function powText(b, e, p) {
  /* "5⁶ = 15,625, and that mod 23 = 8" (or just the result if the power is huge) */
  const full = BigInt(b) ** BigInt(e);
  const r = modpow(b, e, p);
  if (full < BigInt(p)) return `${b}${sup(e)} = ${r}`;
  if (full < 10n ** 15n) return `${b}${sup(e)} = ${Number(full).toLocaleString('en-US')}, and that mod ${p} = ${r}`;
  return `${b}${sup(e)} mod ${p} = ${r}`;
}

// ---------------------------------------------------------------------------
// Pages. Each bubble is [who, text], and the text is a function of the
// current numbers, so it always matches what the viewer picked.
// ---------------------------------------------------------------------------
const LEARN = [
  {
    id: 'clock', title: 'The big idea: clock math',
    bubbles: [
      ['bob', () => "Hi, I'm Bob! With ElGamal, anyone can lock a message using my public padlock, but only my private key opens it. Eve can copy everything that is sent, and still can't read it."],
      ['bob', () => `The trick is clock math. On a ${LS.p}-hour clock, press × ${LS.g} and watch the hand jump around. Going forward is easy. But if I only tell you where the hand landed, finding how many presses it took is hard. Try the challenge!`],
    ],
    takeaway: 'Easy forward, hard backward: gˣ mod p is quick to compute, but finding x from the result (the discrete logarithm) is hard. That keeps Bob\'s key safe.',
    render: pageClock,
  },
  {
    id: 'keys', title: 'Bob makes his keys',
    bubbles: [
      ['bob', () => `I pick a secret number x = ${LS.x}: my private key. Then I press × ${LS.g} exactly ${LS.x} times: y = ${LS.g}${sup(LS.x)} mod ${LS.p} = ${V.y}. I publish p, g and y as my padlock. x never leaves my head.`],
    ],
    takeaway: 'Private key: a secret number x. Public key: y = gˣ mod p. Everyone can see p, g and y. Only Bob knows x.',
    render: pageKeys,
  },
  {
    id: 'lock', title: 'Alice locks, Bob unlocks',
    bubbles: [
      ['alice', () => `I'm Alice. My message is the number m = ${LS.m}. I pick a random k = ${LS.k}, just for this letter, and make two numbers: the hint c₁ = gᵏ mod p = ${V.c1}, and a secret mask Z = yᵏ mod p = ${V.Z} from Bob's padlock.`],
      ['alice', () => `I hide my message behind the mask: c₂ = m × Z mod p = ${LS.m} × ${V.Z} mod ${LS.p} = ${V.c2}. I send (c₁, c₂) = (${V.c1}, ${V.c2}) and keep k and Z to myself.`],
      ['bob', () => `I rebuild the mask from the hint with my secret x: Z = c₁ˣ mod p = ${V.c1}${sup(LS.x)} mod ${LS.p} = ${V.Zb}. Same as Alice's, because both are g^(x·k).`],
      ['bob', () => `Then I undo the mask. ${V.Zb} × ${V.Zinv} mod ${LS.p} = 1, so ${V.Zinv} is the undo number Z⁻¹, and m = c₂ × Z⁻¹ mod p = ${V.c2} × ${V.Zinv} mod ${LS.p} = ${V.read}. That's Alice's message!`],
    ],
    takeaway: 'Alice sends c₁ = gᵏ and c₂ = m × yᵏ. Bob uses x to rebuild the mask c₁ˣ = yᵏ and removes it. k, Z and x never travel.',
    render: pageLockUnlock,
  },
  {
    id: 'eve', title: 'Can Eve break it?',
    bubbles: [
      ['eve', () => `I'm Eve. I copied everything: p = ${LS.p}, g = ${LS.g}, y = ${V.y}, c₁ = ${V.c1} and c₂ = ${V.c2}. To read the letter I need Bob's x, so I must solve ${LS.g}ˣ mod ${LS.p} = ${V.y}.`],
      ['eve', () => `On a ${LS.p}-hour clock I can just try every x. But real ElGamal uses a p with 925 digits, and trying every x would take far longer than the age of the universe. Want to see? Play the missions!`],
    ],
    takeaway: 'ElGamal is safe because finding x from y is hopeless when p is huge, while Alice and Bob only ever compute forwards.',
    render: pageEve,
  },
];
const whoSays = (P, s) => P.bubbles[s][0];
const ROLE_LINE = { alice: 'The sender', bob: 'The receiver', eve: 'The attacker' };

// ---------------------------------------------------------------------------
// Page frame: speaker on the left, playground on the right, strip below
// ---------------------------------------------------------------------------
let learnStep = 0;
let learnPage = 0;

renderLearn = function renderLearnPages(view) {   // replaces app.js's placeholder
  const arg = (location.hash.split('/')[2] || '').split('?')[0];
  const n = Math.max(0, Math.min(LEARN.length - 1, (Number(arg) || 1) - 1));
  if (n !== learnPage) learnStep = 0;
  learnPage = n;
  learnStep = Math.min(learnStep, LEARN[n].bubbles.length - 1);
  fixLS();
  const P = LEARN[n];
  view.innerHTML = `
    <div class="page-head learn-head"><div>
        <p class="kicker">Learn ElGamal · Step ${n + 1} of ${LEARN.length}</p><h1>${P.title}</h1>
        <div class="learn-progress">${LEARN.map((p, i) => `<a href="#/learn/${i + 1}" title="${esc(p.title)}" class="${i < n ? 'done' : i === n ? 'now' : ''}"></a>`).join('')}</div>
      </div>
      <div class="head-actions"><a class="btn btn-ghost btn-sm" href="#/missions">Skip to the missions →</a></div></div>
    <div class="learn-grid">
      <section class="card speaker">
        <div class="speaker-who" id="speaker-who"></div>
        <div class="say" id="say"></div>
        <div class="say-foot"><span class="dots" id="say-dots"></span>
          <div class="say-buttons"><button class="btn btn-ghost" id="say-back">← Back</button><button class="btn" id="say-next">Next →</button></div></div>
      </section>
      <section class="card playground" id="play"></section>
    </div>
    <div id="strip-slot"></div>
    <div id="takeaway-slot"></div>`;
  $('#say-back').onclick = () => learnMove(-1);
  $('#say-next').onclick = () => learnMove(1);
  document.onkeydown = (e) => {
    if (!location.hash.startsWith('#/learn') || e.target.tagName === 'INPUT') return;
    if (e.key === 'ArrowRight') learnMove(1);
    if (e.key === 'ArrowLeft') learnMove(-1);
  };
  P.render($('#play'), true);
  learnPaint();
  return { leave: () => { document.onkeydown = null; } };
};

function learnMove(d) {
  const P = LEARN[learnPage];
  const s = learnStep + d;
  if (s < 0) {
    if (learnPage > 0) { learnStep = LEARN[learnPage - 1].bubbles.length - 1; location.hash = `#/learn/${learnPage}`; }
    return;
  }
  if (s >= P.bubbles.length) {
    if (learnPage + 1 < LEARN.length) { learnStep = 0; location.hash = `#/learn/${learnPage + 2}`; }
    else location.hash = '#/missions';
    return;
  }
  learnStep = s;
  learnPaint();
}

function learnPaint() {
  /* Redraw the speaker and bubble, the playground state for this step, the strip and the takeaway. */
  const P = LEARN[learnPage];
  const who = whoSays(P, learnStep);
  const head = $('#speaker-who');
  if (head.dataset.who !== who) {
    head.dataset.who = who;
    head.innerHTML = `${portrait(who, 'happy', 84)}<div><b>${NAMES[who]}</b><span>${ROLE_LINE[who]}</span></div>`;
  }
  const say = $('#say');
  say.className = `say ${who}`;
  say.innerHTML = `<p>${esc(P.bubbles[learnStep][1]())}</p>`;
  void say.offsetWidth; say.classList.add('pop');
  $('#say-dots').innerHTML = P.bubbles.map((_, i) => `<i class="${i === learnStep ? 'on' : i < learnStep ? 'done' : ''}"></i>`).join('');
  $('#say-back').disabled = learnPage === 0 && learnStep === 0;
  const last = learnStep === P.bubbles.length - 1;
  const lastPage = learnPage === LEARN.length - 1;
  const next = $('#say-next');
  next.textContent = !last ? 'Next →' : !lastPage ? `Next: ${LEARN[learnPage + 1].title} →` : 'Play the missions →';
  next.className = `btn ${last && lastPage ? 'btn-good' : ''}`;
  P.render($('#play'), false);
  $('#strip-slot').innerHTML = learnPage >= 1 ? stripHTML() : '';
  $('#takeaway-slot').innerHTML = last && P.takeaway
    ? `<div class="takeaway-card"><span class="tk-label">Key takeaway</span><p>${esc(P.takeaway)}</p></div>` : '';
}

function refreshNumbers() {
  /* After a number changes: redraw everything that depends on it, keep the step. */
  fixLS();
  learnPaint();
}

// ---------------------------------------------------------------------------
// "Who knows what" strip (pages 2 to 4)
// ---------------------------------------------------------------------------
function pill(label, kind) { return `<span class="kp ${kind}">${label}</span>`; }
function stripHTML() {
  const n = learnPage, s = learnStep;
  const pub = [pill(`p = ${LS.p}`, 'public'), pill(`g = ${LS.g}`, 'public'), pill(`y = ${V.y}`, 'public')];
  const alice = [...pub], bob = [...pub, pill(`x = ${LS.x}`, 'secret')];
  let wire = [];
  if (n >= 2) {
    alice.push(pill(`m = ${LS.m}`, 'secret'), pill(`k = ${LS.k}`, 'secret'), pill(`Z = ${V.Z}`, 'secret'));
    if (n > 2 || s >= 1) wire = [pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent')];
    if (n > 2 || s >= 2) bob.push(pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent'), pill(`Z = ${V.Zb}`, 'secret'));
    if (n > 2 || s >= 3) bob.push(pill(`m = ${V.read} ✓`, 'result'));
  }
  const col = (who, items) => `<div class="strip-col ${who}">
      <div class="strip-who">${portrait(who, 'happy', 30)}<b>${NAMES[who]}</b><span>knows</span></div>
      <div class="strip-items">${items.join('')}</div></div>`;
  const middle = n >= 3
    ? col('eve', [...pub, pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent'), pill('x = ?', 'unknown')])
    : `<div class="strip-wire">${wire.length ? `<span class="wire-label">sent →</span>${wire.join('')}` : '<span class="wire-label muted">nothing sent yet</span>'}</div>`;
  return `<div class="card strip"><div class="strip-title">Who knows what
      <span class="legend">${pill('public', 'public')}${pill('secret', 'secret')}${pill('sent', 'sent')}</span></div>
    <div class="strip-row">${col('alice', alice)}${middle}${col('bob', bob)}</div></div>`;
}

// ---------------------------------------------------------------------------
// Reusable pieces: steppers and the clock
// ---------------------------------------------------------------------------
function stepper(id, label, value, color = '') {
  return `<div class="stepper ${color}"><span class="st-label">${label}</span>
    <div class="st-row"><button class="st-btn" data-st="${id}" data-d="-1" aria-label="Decrease ${label}">−</button>
    <span class="st-val" id="st-${id}">${value}</span>
    <button class="st-btn" data-st="${id}" data-d="1" aria-label="Increase ${label}">+</button></div></div>`;
}
function bindSteppers(root, handlers) {
  root.querySelectorAll('.st-btn').forEach((b) => {
    b.onclick = () => handlers[b.dataset.st](Number(b.dataset.d));
  });
}
function cycle(value, d, lo, hi) { return value + d > hi ? lo : value + d < lo ? hi : value + d; }

function clockSVG(p, g, presses, opts = {}) {
  /* A p-hour clock. The hand points at g^presses mod p; visited hours are shaded. */
  const R = 118, cx = 150, cy = 150;
  const visited = new Set();
  for (let e = 1; e <= presses; e++) visited.add(modpow(g, e, p));
  const cur = presses > 0 ? modpow(g, presses, p) : null;
  let s = `<svg viewBox="0 0 300 300" class="clock"><circle cx="${cx}" cy="${cy}" r="${R + 18}" class="clock-face"/>`;
  for (let v = 0; v < p; v++) {
    const a = Math.PI / 2 - (2 * Math.PI * v) / p;
    const x = cx + R * Math.cos(a), y = cy - R * Math.sin(a);
    const cls = v === cur ? 'now' : visited.has(v) ? 'seen' : '';
    if (cls) s += `<circle cx="${x}" cy="${y}" r="${v === cur ? 15 : 12.5}" class="hour-dot ${cls}"/>`;
    s += `<text x="${x}" y="${y}" class="hour ${cls}">${v}</text>`;
  }
  if (cur !== null) {
    const a = Math.PI / 2 - (2 * Math.PI * cur) / p;
    s += `<line x1="${cx}" y1="${cy}" x2="${cx + (R - 24) * Math.cos(a)}" y2="${cy - (R - 24) * Math.sin(a)}" class="hand"/>`;
  }
  s += `<circle cx="${cx}" cy="${cy}" r="6" class="hand-dot"/>`;
  if (opts.label) s += `<text x="${cx}" y="${cy + 34}" class="clock-label">${opts.label}</text>`;
  return `${s}</svg>`;
}

// ---------------------------------------------------------------------------
// Page 1: the big idea, and clock math with a backwards challenge
// ---------------------------------------------------------------------------
let clockPresses = 1, clockChalExp = 6;
function pageClock(el, fresh) {
  const s = learnStep, p = LS.p, g = LS.g;
  if (fresh) { clockPresses = 1; clockChalExp = 6 % (p - 1) || 1; }
  const v = modpow(g, clockPresses, p);
  const prev = modpow(g, clockPresses - 1, p);
  const target = modpow(g, clockChalExp, p);
  const who = (w, text) => `<div class="cm-who">${portrait(w, 'happy', 52)}<b>${NAMES[w]}</b><span>${text}</span></div>`;
  el.innerHTML = `
    <div class="cast-mini">
      ${who('alice', "locks with Bob's public padlock")}
      <div class="cm-wire"><span class="cm-env">${envelopeSVG('normal')}</span>${who('eve', 'copies it, but has no key')}</div>
      ${who('bob', 'opens it with his private key')}
    </div>
    <div class="clock-block reveal ${s >= 1 ? 'in' : ''}">
      <div class="clock-wrap">
        <div class="clock-side">${clockSVG(p, g, clockPresses, { label: `${g}${sup(clockPresses)} mod ${p}` })}</div>
        <div class="clock-ctrl">
          <span class="st-label">Clock size p (a prime)</span>
          <div class="chips">${LEARN_PRIMES.map((q) => `<button class="chip ${q === p ? 'on' : ''}" data-p="${q}">${q}</button>`).join('')}</div>
          ${stepper('g', 'Starting number g', g)}
          <div class="press-row"><button class="btn btn-lg" id="press">× ${g}</button><button class="btn btn-ghost btn-sm" id="press-reset">Start again</button></div>
          <div class="calc"><div>Presses: <b>${clockPresses}</b> → the hand is on <b>${v}</b></div>
            <div class="mono small">${prev} × ${g} = ${prev * g}${prev * g >= p ? ` → mod ${p} = ${v}` : ''}</div></div>
          <div class="challenge in">
            <p class="play-label">Backwards challenge</p>
            <p class="small">The hand is on <b>${target}</b>. How many presses of × ${g} did it take?</p>
            <div class="guess-row"><input type="number" min="1" max="${p - 1}" id="clock-guess" placeholder="1 to ${p - 1}">
              <button class="btn btn-sm" id="clock-check">Check</button><button class="btn btn-ghost btn-sm" id="clock-reveal">Reveal</button></div>
            <div class="chal-res" id="clock-res"></div>
          </div>
        </div>
      </div>
    </div>`;
  el.querySelectorAll('[data-p]').forEach((b) => { b.onclick = () => { LS.p = Number(b.dataset.p); fixLS(); clockPresses = 1; clockChalExp = 6 % (LS.p - 1) || 1; refreshNumbers(); }; });
  bindSteppers(el, { g: (d) => { const gs = generatorsOf(p); LS.g = gs[(gs.indexOf(g) + d + gs.length) % gs.length]; clockPresses = 1; refreshNumbers(); } });
  $('#press', el).onclick = () => { clockPresses = clockPresses % (p - 1) + 1; pageClock(el, false); };
  $('#press-reset', el).onclick = () => { clockPresses = 1; pageClock(el, false); };
  const res = $('#clock-res', el);
  const check = () => {
    const n = Number($('#clock-guess', el).value);
    if (!n || n < 1 || n > p - 1) { res.innerHTML = `<span class="bad-text">Type a number from 1 to ${p - 1}.</span>`; return; }
    res.innerHTML = modpow(g, n, p) === target ? `<span class="good-text">Yes! ${g}${sup(n)} mod ${p} = ${target}. Now imagine a clock with 925 digits…</span>`
      : `<span class="bad-text">${g}${sup(n)} mod ${p} = ${modpow(g, n, p)}, not ${target}. Try again, one by one.</span>`;
  };
  $('#clock-check', el).onclick = check;
  $('#clock-guess', el).onkeydown = (e) => { if (e.key === 'Enter') check(); };
  $('#clock-reveal', el).onclick = () => { res.innerHTML = `<span class="muted">It took <b>${clockChalExp}</b> presses: ${powText(g, clockChalExp, p)}.</span>`; };
}

// ---------------------------------------------------------------------------
// Page 2: Bob makes his keys
// ---------------------------------------------------------------------------
function pageKeys(el) {
  const p = LS.p, g = LS.g, x = LS.x;
  el.innerHTML = `
    <div class="clock-wrap">
      <div class="clock-side">${clockSVG(p, g, x, { label: `y = ${V.y}` })}</div>
      <div class="clock-ctrl">
        <div class="pub-row">${pill(`p = ${p}`, 'public')}${pill(`g = ${g}`, 'public')}<span class="muted small">(change them on step 1)</span></div>
        <div>${stepper('x', "Bob's secret x", x, 'secret')}<button class="btn btn-ghost btn-sm" id="x-rand">Random</button></div>
        <div class="calc"><div class="mono">y = gˣ mod p = ${g}${sup(x)} mod ${p}</div><div class="mono">= ${powText(g, x, p)}</div></div>
        <div class="key-cards in">
          <div class="key-card public"><span>PUBLIC</span><b>p = ${p}, g = ${g}, y = ${V.y}</b><em>Bob's padlock</em></div>
          <div class="key-card secret"><span>SECRET</span><b>x = ${x}</b><em>Bob's key</em></div>
        </div>
        <details class="good-to-know"><summary>Good to know: why this g?</summary>
          <p>g isn't just any number. It is chosen so that its powers visit every hour of the clock (a <b>generator</b>). Otherwise some values of y would be impossible. Here ${g} visits all ${p - 1} non-zero hours.</p></details>
      </div>
    </div>`;
  bindSteppers(el, { x: (d) => { LS.x = cycle(LS.x, d, 1, p - 2); refreshNumbers(); } });
  $('#x-rand', el).onclick = () => { LS.x = 1 + Math.floor(Math.random() * (p - 2)); refreshNumbers(); };
}

// ---------------------------------------------------------------------------
// Page 3: Alice locks, Bob unlocks (side by side)
// ---------------------------------------------------------------------------
let luSent = false;   // has the envelope already flown on this visit?
function pageLockUnlock(el, fresh) {
  const s = learnStep, p = LS.p, g = LS.g;
  if (fresh) luSent = false;
  const fly = s >= 1 && !luSent;
  const step = (i, on, kind, title, formula) => `<div class="lstep ${on ? 'on' : ''} ${kind}"><span class="ln">${i}</span>
      <div><b>${title}</b><div class="mono">${formula}</div></div></div>`;
  el.innerHTML = `
    <div class="lock-top">
      ${stepper('m', 'Message m', LS.m)}${stepper('k', "Alice's random k", LS.k, 'secret')}
      <button class="btn btn-ghost btn-sm" id="k-rand">Random k</button>
      <div class="pub-row">${pill(`Bob's y = ${V.y}`, 'public')}${pill(`Bob's x = ${LS.x}`, 'secret')}</div>
    </div>
    <div class="lu-grid">
      <div class="lu-col alice"><p class="play-label">${portrait('alice', 'happy', 26)} Alice locks</p>
        <div class="lsteps">
          ${step('①', s >= 0, 'sent', 'The hint: c₁ = gᵏ mod p', `${g}${sup(LS.k)} mod ${p} = <b>${V.c1}</b> → sent`)}
          ${step('②', s >= 0, 'secret', 'The mask: Z = yᵏ mod p', `${V.y}${sup(LS.k)} mod ${p} = <b>${V.Z}</b> → kept secret`)}
          ${step('③', s >= 1, 'sent', 'Hide m: c₂ = m × Z mod p', `${LS.m} × ${V.Z} = ${LS.m * V.Z} → mod ${p} = <b>${V.c2}</b> → sent`)}
        </div></div>
      <div class="lu-col bob"><p class="play-label">${portrait('bob', 'happy', 26)} Bob unlocks</p>
        <div class="lsteps">
          ${step('④', s >= 2, 'bob', 'Rebuild the mask: Z = c₁ˣ mod p', `${V.c1}${sup(LS.x)} mod ${p} = <b>${V.Zb}</b> ${V.Zb === V.Z ? '(same as Alice\'s ✓)' : ''}`)}
          ${step('⑤', s >= 3, 'bob', 'Undo number Z⁻¹', `${V.Zb} × ${V.Zinv} = ${V.Zb * V.Zinv} → mod ${p} = 1, so Z⁻¹ = <b>${V.Zinv}</b>`)}
          ${step('⑥', s >= 3, 'bob', 'Remove the mask: m = c₂ × Z⁻¹ mod p', `${V.c2} × ${V.Zinv} = ${V.c2 * V.Zinv} → mod ${p} = <b>${V.read}</b>`)}
        </div></div>
    </div>
    <div class="send-track ${s >= 1 ? 'in' : ''}">
      <div class="end">${portrait('alice', 'happy', 40)}</div>
      <div class="track"><div class="env ${s >= 1 && !fly ? 'go' : ''}">${envelopeSVG('normal')}<span>(${V.c1}, ${V.c2})</span></div></div>
      <div class="end">${portrait('bob', 'happy', 40)}</div>
      <div class="check ${s >= 3 ? 'in' : ''}">${pill(`Alice sent m = ${LS.m}`, 'secret')}<span>→</span>${pill(`Bob read m = ${V.read} ${V.read === LS.m ? '✓' : '✗'}`, 'result')}</div>
    </div>`;
  if (fly) { luSent = true; requestAnimationFrame(() => requestAnimationFrame(() => { const e = $('.env', el); if (e) e.classList.add('go'); })); }
  bindSteppers(el, {
    m: (d) => { LS.m = cycle(LS.m, d, 1, p - 1); refreshNumbers(); },
    k: (d) => { LS.k = cycle(LS.k, d, 1, p - 2); refreshNumbers(); },
  });
  $('#k-rand', el).onclick = () => { LS.k = 1 + Math.floor(Math.random() * (p - 2)); refreshNumbers(); };
}

// ---------------------------------------------------------------------------
// Page 4: can Eve break it?
// ---------------------------------------------------------------------------
function pageEve(el) {
  const s = learnStep;
  el.innerHTML = `
    <div class="eve-cards">
      <div class="eve-card sees"><span>EVE SEES</span><div>${[`p = ${LS.p}`, `g = ${LS.g}`, `y = ${V.y}`, `c₁ = ${V.c1}`, `c₂ = ${V.c2}`].map((t) => pill(t, 'public')).join('')}</div></div>
      <div class="eve-card hidden in"><span>EVE DOESN'T SEE</span><div>${['x', 'k', 'Z'].map((t) => pill(`${t} = ?`, 'unknown')).join('')}</div></div>
    </div>
    <div class="eve-goal in"><div class="mono big-formula">${LS.g}<sup>x</sup> mod ${LS.p} = ${V.y}</div><p class="muted small">Find x. That's all Eve needs.</p></div>
    <div class="eve-scale ${s >= 1 ? 'in' : ''}">
      <div><b>${LS.p}</b><span>this clock</span><em>${String(LS.p).length} digits</em></div>
      <div class="vs-word">vs</div>
      <div><b class="mono huge-p">58096059953699…26747647</b><span>real ElGamal (3072-bit p)</span><em>925 digits</em></div>
    </div>
    <div class="eve-cta ${s >= 1 ? 'in' : ''}">
      <p class="play-label">Now try it yourself</p>
      <div class="cta-row">
        <a class="btn btn-alice" href="#/missions/alice">Lock a message as Alice</a>
        <a class="btn btn-bob" href="#/missions/bob">Make keys as Bob</a>
        <a class="btn btn-eve" href="#/missions/eve">Break it as Eve</a>
      </div>
    </div>`;
}

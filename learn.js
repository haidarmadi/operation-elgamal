/* Operation ElGamal - the "Learn" section.
 *
 * Seven pages, each told by Bob, Alice or Eve in speech bubbles that advance
 * with Next. The small numbers (p, g, x, m, k) are shared by every page, so
 * what the viewer picks on one page is used on the next. Loaded after app.js;
 * it replaces app.js's placeholder renderLearn().
 */
'use strict';

// ---------------------------------------------------------------------------
// Shared numbers and small-number ElGamal (same formulas as the Python code)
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
  /* "5⁶ = 15,625, and 15,625 mod 23 = 8" (or just the result if the power is huge) */
  const full = BigInt(b) ** BigInt(e);
  const r = modpow(b, e, p);
  if (full < BigInt(p)) return `${b}${sup(e)} = ${r}`;
  if (full < 10n ** 15n) return `${b}${sup(e)} = ${Number(full).toLocaleString('en-US')}, and that mod ${p} = ${r}`;
  return `${b}${sup(e)} mod ${p} = ${r}`;
}

// ---------------------------------------------------------------------------
// Pages. Each bubble is a function of the current numbers, so the text always
// matches what the viewer picked.
// ---------------------------------------------------------------------------
const B = (s) => s;   // bubble text helper (reads nicer below)
const LEARN = [
  {
    id: 'welcome', title: 'Welcome', who: 'bob',
    bubbles: [
      () => B("Hi, I'm Bob, and I'll walk you through how ElGamal encryption works."),
      () => B('ElGamal is a public-key encryption scheme. It lets anyone send me secret messages that no one else can read, even people I\'ve never met.'),
      () => B("You'll meet two more people: Alice, who sends me messages, and Eve, who tries to spy on them."),
      () => B("Here's the whole journey. First, I share a padlock with everyone."),
      () => B('Alice locks her message with my padlock.'),
      () => B('The locked box travels over a public channel. Eve makes a copy… but she has no key.'),
      () => B('Only my key opens it. Let\'s see how each step works!'),
    ],
    takeaway: 'Anyone can lock a message with Bob\'s public padlock. Only Bob\'s private key opens it.',
    render: pageWelcome,
  },
  {
    id: 'oneway', title: 'Why can anyone lock, but only Bob unlock?', who: 'bob',
    bubbles: [
      () => B('You might wonder: if everyone has my padlock, why can\'t someone study it and work out my key?'),
      () => B('The trick is a one-way function: something that is easy to do, but practically impossible to undo.'),
      () => B('Think of mixing paint. Mixing yellow with blue takes a second. But give someone a bucket of green and ask exactly which blue went in, and they\'re stuck. Try it on the right!'),
      () => B('In ElGamal, my private key is like my secret colour, and my public padlock is the mixed colour I show everyone. Anyone can see the mix; nobody can un-mix it.'),
      () => B('Of course, ElGamal doesn\'t use paint. It uses numbers and a special kind of math called clock math. Let\'s see how it works.'),
    ],
    takeaway: 'Easy forward, hard backward. ElGamal\'s security rests on a one-way function: anyone can compute the public key from the private key, but nobody can go back.',
    render: pagePaint,
  },
  {
    id: 'clock', title: 'Clock math (mod p)', who: 'bob',
    bubbles: [
      () => B(`ElGamal does all its math on a clock: a clock with p hours, where p is a prime number. Here p = ${LS.p}.`),
      () => B(`On a normal 12-hour clock, 3 hours after 11 o'clock is 2 o'clock: you wrap around. "mod p" means exactly that: divide by p and keep only the remainder. On a ${LS.p}-hour clock, ${LS.p + 2} becomes 2.`),
      () => B(`Now I pick a starting number g = ${LS.g} and keep multiplying by it. Press "× ${LS.g}" and watch where the hand lands.`),
      () => B(`Going forward is easy: ${powText(LS.g, 6 % (LS.p - 1) || 1, LS.p)}. In math: ${LS.g}${sup(6 % (LS.p - 1) || 1)} mod ${LS.p}.`),
      () => B(`Going backward is the hard part. If I tell you the hand is on ${modpow(LS.g, 6 % (LS.p - 1) || 1, LS.p)}, how many presses did it take? The hand jumps around with no pattern, so you have to try them one by one. Try the challenge!`),
      () => B(`You might think: just use a logarithm! With normal numbers, log₅(15,625) = 6. But the clock only shows ${modpow(5, 6, LS.p)}: it threw away how many times it wrapped around, so a log has nothing to work with.`),
      () => B('This is called the discrete logarithm problem, and it is the one-way function from the last page: easy forward, hard backward.'),
    ],
    takeaway: 'y = gˣ mod p is easy to compute. Finding x when you only know y (the discrete logarithm) is hard. That one-way street keeps Bob\'s key safe.',
    render: pageClock,
  },
  {
    id: 'keys', title: 'Bob makes his keys', who: 'bob',
    bubbles: [
      () => B(`Now I can make my keys. First, everyone agrees on two public numbers: the clock size p = ${LS.p} and the starting number g = ${LS.g}.`),
      () => B(`Then I pick a secret number x. That's my private key. Let's say x = ${LS.x}. I never show it to anyone. (Change it on the right if you like.)`),
      () => B(`I press × ${LS.g} exactly ${LS.x} times on the clock. Where the hand lands is y: y = gˣ mod p = ${LS.g}${sup(LS.x)} mod ${LS.p} = ${V.y}. That's my public key, my padlock.`),
      () => B('I publish p, g and y for everyone. Now I\'ll wait for Alice to send me a secret message.'),
    ],
    takeaway: 'Private key: a random secret number x. Public key: y = gˣ mod p. Everyone can see p, g and y. Only Bob knows x.',
    render: pageKeys,
  },
  {
    id: 'lock', title: 'Alice locks a message', who: 'alice',
    bubbles: [
      () => B(`Hi, I'm Alice! I want to send Bob a secret message. In ElGamal it has to be a number, so my message is m = ${LS.m}.`),
      () => B(`First, I pick my own random secret number k, just for this one message. Let's say k = ${LS.k}.`),
      () => B(`With k I make two different things. c₁ = gᵏ mod p = ${LS.g}${sup(LS.k)} mod ${LS.p} = ${V.c1}: a hint for Bob, which I'll send. And Z = yᵏ mod p = ${V.y}${sup(LS.k)} mod ${LS.p} = ${V.Z}: my secret mask, made with Bob's padlock y. I never send Z.`),
      () => B(`I hide my message behind the mask: c₂ = m × Z mod p = ${LS.m} × ${V.Z} mod ${LS.p} = ${V.c2}.`),
      () => B(`Now I send Bob (c₁, c₂) = (${V.c1}, ${V.c2}). Over to you, Bob!`),
    ],
    takeaway: 'Alice sends two numbers: c₁ (a hint, made from g) and c₂ (her message times a secret mask Z, made from Bob\'s y). Z itself never leaves Alice.',
    render: pageLock,
  },
  {
    id: 'unlock', title: 'Bob unlocks it', who: 'bob',
    bubbles: [
      () => B(`Thanks, Alice! I received (c₁, c₂) = (${V.c1}, ${V.c2}). She never sent me the mask Z, but I can rebuild it myself.`),
      () => B(`I take her hint c₁ and apply my secret x: Z = c₁ˣ mod p = ${V.c1}${sup(LS.x)} mod ${LS.p} = ${V.Zb}. That's exactly Alice's mask!`),
      () => B('Why the same number? Alice computed yᵏ = (gˣ)ᵏ. I computed c₁ˣ = (gᵏ)ˣ. Both are g^(x·k), like paint: the same colours mixed in a different order give the same result.'),
      () => B(`Now I remove the mask. On a clock I can't simply divide, so I multiply by an "undo number" Z⁻¹: the number that times Z gives 1 on the clock. ${V.Zb} × ${V.Zinv} = ${V.Zb * V.Zinv}, and that mod ${LS.p} = 1, so Z⁻¹ = ${V.Zinv}.`),
      () => B(`m = c₂ × Z⁻¹ mod p = ${V.c2} × ${V.Zinv} mod ${LS.p} = ${V.read}. That's Alice's message!`),
      () => B('And notice: I never learned Alice\'s k, and she never learned my x. We each kept our secret.'),
    ],
    takeaway: 'Bob rebuilds the same mask from c₁ using x, because both equal g^(x·k). Multiplying by its inverse gives m back. Neither side ever reveals their secret.',
    render: pageUnlock,
  },
  {
    id: 'eve', title: 'Can Eve break it?', who: 'eve',
    bubbles: [
      () => B(`Hi, I'm Eve. I've been listening the whole time. Here's everything I saw go by: p = ${LS.p}, g = ${LS.g}, y = ${V.y}, c₁ = ${V.c1} and c₂ = ${V.c2}.`),
      () => B("What I'm missing is Bob's x, Alice's k or the mask Z. If I get any one of them, I can read the message."),
      () => B(`My plan: find Bob's x. I know y = gˣ mod p = ${V.y}, so I just need the right x…`),
      () => B(`With a ${LS.p}-hour clock, how hard can that be? But real ElGamal uses a p with 925 digits. Could I still do it?`),
      () => B("There's only one way to find out. You be me."),
    ],
    takeaway: null,
    render: pageEve,
  },
];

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
        <div class="speaker-who">${portrait(P.who, 'happy', 84)}<div><b>${NAMES[P.who]}</b><span>${P.who === 'eve' ? 'The attacker' : P.who === 'alice' ? 'The sender' : 'Your guide'}</span></div></div>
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
  /* Redraw the bubble, the playground state for this step, the strip and the takeaway. */
  const P = LEARN[learnPage];
  const say = $('#say');
  say.innerHTML = `<p>${esc(P.bubbles[learnStep]())}</p>`;
  say.classList.remove('pop'); void say.offsetWidth; say.classList.add('pop');
  $('#say-dots').innerHTML = P.bubbles.map((_, i) => `<i class="${i === learnStep ? 'on' : i < learnStep ? 'done' : ''}"></i>`).join('');
  $('#say-back').disabled = learnPage === 0 && learnStep === 0;
  const last = learnStep === P.bubbles.length - 1;
  const next = $('#say-next');
  next.textContent = !last ? 'Next →' : learnPage + 1 < LEARN.length ? `Next: ${LEARN[learnPage + 1].title} →` : 'Play as Eve →';
  next.className = `btn ${last && learnPage === LEARN.length - 1 ? 'btn-eve' : ''}`;
  P.render($('#play'), false);
  $('#strip-slot').innerHTML = learnPage >= 3 ? stripHTML() : '';
  $('#takeaway-slot').innerHTML = last && P.takeaway
    ? `<div class="takeaway-card"><span class="tk-label">Key takeaway</span><p>${esc(P.takeaway)}</p></div>` : '';
}

function refreshNumbers() {
  /* After a number changes: redraw everything that depends on it, keep the step. */
  fixLS();
  learnPaint();
}

// ---------------------------------------------------------------------------
// "Who knows what" strip (pages 4 to 7)
// ---------------------------------------------------------------------------
function pill(label, kind) { return `<span class="kp ${kind}">${label}</span>`; }
function stripHTML() {
  const n = learnPage, s = learnStep;
  const pub = [pill(`p = ${LS.p}`, 'public'), pill(`g = ${LS.g}`, 'public')];
  const yPill = pill(`y = ${V.y}`, 'public');
  const alice = [...pub], bob = [...pub];
  let wire = [];
  const keysDone = n > 3 || s >= 2;
  if (keysDone) { alice.push(yPill); bob.push(yPill); }
  if (n > 3 || s >= 1) bob.push(pill(`x = ${LS.x}`, 'secret'));
  if (n >= 4) {
    alice.push(pill(`m = ${LS.m}`, 'secret'));
    if (n > 4 || s >= 1) alice.push(pill(`k = ${LS.k}`, 'secret'));
    if (n > 4 || s >= 2) alice.push(pill(`Z = ${V.Z}`, 'secret'));
    if (n > 4 || s >= 4) wire = [pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent')];
  }
  if (n >= 5) {
    bob.push(pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent'));
    if (n > 5 || s >= 1) bob.push(pill(`Z = ${V.Zb}`, 'secret'));
    if (n > 5 || s >= 4) bob.push(pill(`m = ${V.read} ✓`, 'result'));
  }
  const col = (who, items, note = '') => `<div class="strip-col ${who}">
      <div class="strip-who">${portrait(who, 'happy', 30)}<b>${NAMES[who]}</b><span>knows</span></div>
      <div class="strip-items">${items.join('')}${note}</div></div>`;
  const eveCol = n >= 6 ? col('eve', [pill(`p = ${LS.p}`, 'public'), pill(`g = ${LS.g}`, 'public'), yPill,
    pill(`c₁ = ${V.c1}`, 'sent'), pill(`c₂ = ${V.c2}`, 'sent'), pill('x = ?', 'unknown')]) : '';
  const middle = n < 6 ? `<div class="strip-wire">${wire.length ? `<span class="wire-label">sent →</span>${wire.join('')}` : '<span class="wire-label muted">nothing sent yet</span>'}</div>` : eveCol;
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
// Page 1: welcome and the four-step overview
// ---------------------------------------------------------------------------
function pageWelcome(el) {
  const s = learnStep;
  const show = (i) => (s >= i ? 'in' : '');
  const cast = (who, i) => `<div class="cast ${s >= i ? 'in' : ''}">${portrait(who, 'happy', 72)}<span class="tag ${who}">${NAMES[who]}</span></div>`;
  const box = (i, who, title, sub, page, icon) => `<div class="ov-box ${who} ${show(i)}">
      <span class="ov-num">${i - 2}</span>${icon}<b>${title}</b><span>${sub}</span>
      <a href="#/learn/${page}">Learn more →</a></div>`;
  const lockIcon = '<svg viewBox="0 0 24 24" class="ov-icon"><path d="M7 10V7a5 5 0 0 1 10 0v3" fill="none" stroke="currentColor" stroke-width="2"/><rect x="4" y="10" width="16" height="11" rx="3" fill="currentColor"/></svg>';
  const keyIcon = '<svg viewBox="0 0 24 24" class="ov-icon"><circle cx="7" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M11 12h10M17 12v4M20 12v3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
  const envIcon = '<svg viewBox="0 0 24 24" class="ov-icon"><rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M3 7l9 6 9-6" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
  el.innerHTML = `
    <div class="cast-row">${cast('alice', 2)}${cast('bob', 0)}${cast('eve', 2)}</div>
    <div class="overview ${s >= 3 ? 'in' : ''}">
      <p class="play-label">The whole journey</p>
      <div class="ov-row">
        ${box(3, 'bob', 'Bob', 'shares his padlock', 4, lockIcon)}<span class="ov-arrow ${show(4)}">→</span>
        ${box(4, 'alice', 'Alice', 'locks her message', 5, lockIcon)}<span class="ov-arrow ${show(5)}">→</span>
        ${box(5, 'wire', 'Public channel', 'the locked box travels', 7, envIcon)}<span class="ov-arrow ${show(6)}">→</span>
        ${box(6, 'bob', 'Bob', 'opens it with his key', 6, keyIcon)}
      </div>
      <div class="ov-eve ${show(5)}"><span class="ov-tap"></span><div class="ov-box eve in"><b>Eve copies it</b><span>…but has no key</span><a href="#/learn/7">Learn more →</a></div></div>
      <div class="ov-legend ${show(6)}">${pill('padlock = public key', 'public')}${pill('key = private key', 'secret')}</div>
    </div>`;
}

// ---------------------------------------------------------------------------
// Page 2: paint mixing as a one-way function
// ---------------------------------------------------------------------------
const PAINT_BASE = '#F2C94C';
const PAINTS = [['Ocean', '#2F6FED'], ['Sky', '#56B4F0'], ['Ruby', '#E0475B'], ['Violet', '#8B5CF6'], ['Forest', '#1F9D57'], ['Ink', '#2E3A59']];
let paintPick = 0, paintMixed = false, paintChallenge = null;
function blend(a, b) {
  const h = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const [x, y] = [h(a), h(b)];
  // paint-style (subtractive) mixing: multiply the colours, then lighten a little,
  // so yellow + blue gives green rather than the grey you get by averaging light
  return `#${x.map((v, i) => Math.round((v * y[i]) / 255 * 0.72 + 255 * 0.28).toString(16).padStart(2, '0')).join('')}`;
}
function pagePaint(el) {
  const s = learnStep;
  const secret = PAINTS[paintPick];
  const mixed = blend(PAINT_BASE, secret[1]);
  el.innerHTML = `
    <p class="play-label">Paint mixer · a one-way function</p>
    <div class="paint">
      <div class="paint-col"><span class="swatch" style="background:${PAINT_BASE}"></span>${pill('public base', 'public')}</div>
      <span class="paint-op">+</span>
      <div class="paint-col"><span class="swatch" style="background:${secret[1]}"></span>${pill(`secret: ${secret[0]}`, 'secret')}</div>
      <span class="paint-op">=</span>
      <div class="paint-col"><span class="swatch big ${paintMixed ? 'mixed' : 'empty'}" style="background:${paintMixed ? mixed : '#F1F2F6'}"></span>${pill(paintMixed ? 'public mix' : 'press Mix', paintMixed ? 'public' : 'unknown')}</div>
    </div>
    <div class="paint-pick"><span class="muted small">Bob's secret colour:</span>
      ${PAINTS.map(([n, c], i) => `<button class="dot-btn ${i === paintPick ? 'on' : ''}" style="background:${c}" data-paint="${i}" aria-label="${n}"></button>`).join('')}
      <button class="btn btn-sm" id="mix-btn">Mix</button></div>
    <div class="paint-map ${s >= 3 ? 'in' : ''}">
      <div>secret colour <b>≈ private key x</b></div><div>mixed colour <b>≈ public key y</b></div></div>
    <div class="challenge ${s >= 2 ? 'in' : ''}">
      <p class="play-label">Eve's challenge</p>
      ${paintChallenge ? challengePaint() : '<button class="btn btn-eve btn-sm" id="paint-chal">Give me a mix to un-mix</button>'}
    </div>`;
  el.querySelectorAll('[data-paint]').forEach((b) => { b.onclick = () => { paintPick = Number(b.dataset.paint); paintMixed = false; pagePaint(el); }; });
  $('#mix-btn', el).onclick = () => { paintMixed = true; pagePaint(el); };
  const chal = $('#paint-chal', el);
  if (chal) chal.onclick = () => {
    const ans = Math.floor(Math.random() * PAINTS.length);
    const opts = [ans, ...PAINTS.map((_, i) => i).filter((i) => i !== ans).sort(() => Math.random() - 0.5).slice(0, 3)].sort(() => Math.random() - 0.5);
    paintChallenge = { ans, opts, picked: null };
    pagePaint(el);
  };
  el.querySelectorAll('[data-guess]').forEach((b) => { b.onclick = () => { paintChallenge.picked = Number(b.dataset.guess); pagePaint(el); }; });
  const again = $('#paint-again', el);
  if (again) again.onclick = () => { paintChallenge = null; pagePaint(el); };
}
function challengePaint() {
  const c = paintChallenge;
  const target = blend(PAINT_BASE, PAINTS[c.ans][1]);
  const res = c.picked === null ? '<span class="muted small">Which secret colour made this mix?</span>'
    : c.picked === c.ans ? '<span class="good-text">Correct, but you needed the options! With no list to pick from, un-mixing is hopeless.</span>'
      : `<span class="bad-text">Not quite: it was ${PAINTS[c.ans][0]}. Going backwards is hard.</span>`;
  return `<div class="chal-row"><span class="swatch" style="background:${target}"></span>
      <div class="chal-opts">${c.opts.map((i) => `<button class="opt ${c.picked === i ? (i === c.ans ? 'right' : 'wrong') : ''}" data-guess="${i}" ${c.picked !== null ? 'disabled' : ''}>
        <span style="background:${PAINTS[i][1]}"></span>${PAINTS[i][0]}</button>`).join('')}</div></div>
    <div class="chal-res">${res} ${c.picked !== null ? '<button class="btn btn-ghost btn-sm" id="paint-again">Try another</button>' : ''}</div>`;
}

// ---------------------------------------------------------------------------
// Page 3: clock math, normal vs clock powers, and a backwards challenge
// ---------------------------------------------------------------------------
let clockPresses = 1, clockGuess = null, clockChalExp = 6;
function pageClock(el, fresh) {
  const s = learnStep, p = LS.p, g = LS.g;
  if (fresh) { clockPresses = 1; clockGuess = null; clockChalExp = 6 % (p - 1) || 1; }
  const v = modpow(g, clockPresses, p);
  const prev = modpow(g, clockPresses - 1, p);
  const target = modpow(g, clockChalExp, p);
  el.innerHTML = `
    <div class="clock-wrap">
      <div class="clock-side">${clockSVG(p, g, clockPresses, { label: `${g}${sup(clockPresses)} mod ${p}` })}</div>
      <div class="clock-ctrl">
        <span class="st-label">Clock size p (a prime)</span>
        <div class="chips">${LEARN_PRIMES.map((q) => `<button class="chip ${q === p ? 'on' : ''}" data-p="${q}">${q}</button>`).join('')}</div>
        ${stepper('g', 'Starting number g', g)}
        <div class="press-row"><button class="btn btn-lg" id="press">× ${g}</button><button class="btn btn-ghost btn-sm" id="press-reset">Start again</button></div>
        <div class="calc"><div>Presses: <b>${clockPresses}</b> → the hand is on <b>${v}</b></div>
          <div class="mono small">${prev} × ${g} = ${prev * g}${prev * g >= p ? ` → mod ${p} = ${v}` : ''}</div></div>
      </div>
    </div>
    <div class="clock-extra">
      <div class="challenge ${s >= 4 ? 'in' : ''}">
        <p class="play-label">Backwards challenge</p>
        <p class="small">The hand is on <b>${target}</b>. How many presses of × ${g} did it take?</p>
        <div class="guess-row"><input type="number" min="1" max="${p - 1}" id="clock-guess" placeholder="1 to ${p - 1}" value="${clockGuess ?? ''}">
          <button class="btn btn-sm" id="clock-check">Check</button><button class="btn btn-ghost btn-sm" id="clock-reveal">Reveal</button></div>
        <div class="chal-res" id="clock-res"></div>
      </div>
      <div class="compare ${s >= 5 ? 'in' : ''}">${compareCharts(p, g)}</div>
    </div>`;
  el.querySelectorAll('[data-p]').forEach((b) => { b.onclick = () => { LS.p = Number(b.dataset.p); fixLS(); clockPresses = 1; clockChalExp = 6 % (LS.p - 1) || 1; refreshNumbers(); }; });
  bindSteppers(el, { g: (d) => { const gs = generatorsOf(p); LS.g = gs[(gs.indexOf(g) + d + gs.length) % gs.length]; clockPresses = 1; refreshNumbers(); } });
  $('#press', el).onclick = () => { clockPresses = clockPresses % (p - 1) + 1; pageClock(el, false); };
  $('#press-reset', el).onclick = () => { clockPresses = 1; pageClock(el, false); };
  const res = $('#clock-res', el);
  $('#clock-check', el).onclick = () => {
    const n = Number($('#clock-guess', el).value);
    clockGuess = n || null;
    if (!n || n < 1 || n > p - 1) { res.innerHTML = `<span class="bad-text">Type a number from 1 to ${p - 1}.</span>`; return; }
    res.innerHTML = modpow(g, n, p) === target ? `<span class="good-text">Yes! ${g}${sup(n)} mod ${p} = ${target}. Now imagine a clock with 925 digits…</span>`
      : `<span class="bad-text">${g}${sup(n)} mod ${p} = ${modpow(g, n, p)}, not ${target}. Try again, one by one.</span>`;
  };
  $('#clock-reveal', el).onclick = () => { res.innerHTML = `<span class="muted">It took <b>${clockChalExp}</b> presses: ${powText(g, clockChalExp, p)}.</span>`; };
}
function compareCharts(p, g) {
  const n = p - 1, W = 250, H = 140, pad = 26;
  const xs = (i) => pad + ((i - 1) / (n - 1)) * (W - pad - 8);
  const maxLog = n * Math.log10(g);
  const left = Array.from({ length: n }, (_, i) => [xs(i + 1), H - pad - ((i + 1) * Math.log10(g) / maxLog) * (H - pad - 10)]);
  const right = Array.from({ length: n }, (_, i) => [xs(i + 1), H - pad - (modpow(g, i + 1, p) / (p - 1)) * (H - pad - 10)]);
  const chart = (pts, title, sub, cls, line) => `<div class="mini-chart"><b>${title}</b><span class="muted small">${sub}</span>
    <svg viewBox="0 0 ${W} ${H}"><line x1="${pad}" y1="${H - pad}" x2="${W - 4}" y2="${H - pad}" class="axis"/><line x1="${pad}" y1="8" x2="${pad}" y2="${H - pad}" class="axis"/>
    ${line ? `<polyline points="${pts.map((q) => q.join(',')).join(' ')}" class="trend ${cls}"/>` : ''}
    ${pts.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.2" class="pt ${cls}"/>`).join('')}
    <text x="${W / 2}" y="${H - 6}" class="axis-label">number of presses →</text></svg></div>`;
  return `<p class="play-label">Normal numbers vs clock numbers</p><div class="charts">
    ${chart(left, `Normal: ${g}¹, ${g}², ${g}³ …`, 'smooth and predictable, so a log can reverse it', 'smooth', true)}
    ${chart(right, `Clock: ${g}ˣ mod ${p}`, 'jumps around, so there is nothing to reverse', 'jumpy', false)}</div>`;
}

// ---------------------------------------------------------------------------
// Page 4: Bob makes his keys
// ---------------------------------------------------------------------------
function pageKeys(el) {
  const s = learnStep, p = LS.p, g = LS.g, x = LS.x;
  el.innerHTML = `
    <div class="clock-wrap">
      <div class="clock-side">${clockSVG(p, g, s >= 2 ? x : 0, { label: s >= 2 ? `y = ${V.y}` : '' })}</div>
      <div class="clock-ctrl">
        <div class="pub-row">${pill(`p = ${p}`, 'public')}${pill(`g = ${g}`, 'public')}<span class="muted small">(change them on page 3)</span></div>
        <div class="${s >= 1 ? '' : 'dim'}">${stepper('x', "Bob's secret x", x, 'secret')}<button class="btn btn-ghost btn-sm" id="x-rand">Random</button></div>
        <div class="calc ${s >= 2 ? '' : 'dim'}"><div class="mono">y = gˣ mod p = ${g}${sup(x)} mod ${p}</div><div class="mono">= ${powText(g, x, p)}</div></div>
        <div class="key-cards ${s >= 2 ? 'in' : ''}">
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
// Page 5: Alice locks a message
// ---------------------------------------------------------------------------
let sentAnim = false;
function pageLock(el, fresh) {
  const s = learnStep, p = LS.p, g = LS.g;
  if (fresh) sentAnim = false;
  const step = (i, on, title, formula, kind) => `<div class="lstep ${on ? 'on' : ''} ${kind}"><span class="ln">${i}</span>
      <div><b>${title}</b><div class="mono">${formula}</div></div></div>`;
  el.innerHTML = `
    <div class="lock-top">
      ${stepper('m', 'Message m', LS.m)}${stepper('k', "Alice's random k", LS.k, 'secret')}
      <button class="btn btn-ghost btn-sm" id="k-rand">Random k</button>
      <div class="pub-row">${pill(`Bob's y = ${V.y}`, 'public')}</div>
    </div>
    <div class="lsteps">
      ${step('①', s >= 2, 'The hint: c₁ = gᵏ mod p', `${g}${sup(LS.k)} mod ${p} = <b>${V.c1}</b> → sent`, 'sent')}
      ${step('②', s >= 2, 'The mask: Z = yᵏ mod p', `${V.y}${sup(LS.k)} mod ${p} = <b>${V.Z}</b> → kept secret`, 'secret')}
      ${step('③', s >= 3, 'Hide the message: c₂ = m × Z mod p', `${LS.m} × ${V.Z} = ${LS.m * V.Z} → mod ${p} = <b>${V.c2}</b> → sent`, 'sent')}
    </div>
    <div class="vs ${s >= 2 ? 'in' : ''}">
      <p class="play-label">Don't mix them up</p>
      <table><tr><th></th><th>c₁ = gᵏ</th><th>Z = yᵏ</th></tr>
        <tr><td>made from</td><td><b>g</b> (public)</td><td>Bob's <b>y</b></td></tr>
        <tr><td>travels?</td><td>${pill('sent to Bob', 'sent')}</td><td>${pill('kept secret', 'secret')}</td></tr>
        <tr><td>job</td><td>a hint</td><td>the mask</td></tr></table>
    </div>
    <div class="send-track ${s >= 4 ? 'in' : ''}">
      <div class="end">${portrait('alice', 'happy', 44)}</div>
      <div class="track"><div class="env ${sentAnim ? 'go' : ''}">${envelopeSVG('normal')}<span>(${V.c1}, ${V.c2})</span></div></div>
      <div class="end">${portrait('bob', 'happy', 44)}</div>
      <button class="btn btn-alice btn-sm" id="send-btn">${sentAnim ? 'Sent ✓' : 'Send to Bob'}</button>
    </div>`;
  bindSteppers(el, {
    m: (d) => { LS.m = cycle(LS.m, d, 1, p - 1); refreshNumbers(); },
    k: (d) => { LS.k = cycle(LS.k, d, 1, p - 2); refreshNumbers(); },
  });
  $('#k-rand', el).onclick = () => { LS.k = 1 + Math.floor(Math.random() * (p - 2)); refreshNumbers(); };
  $('#send-btn', el).onclick = () => { sentAnim = false; pageLock(el, false); requestAnimationFrame(() => requestAnimationFrame(() => { sentAnim = true; const e = $('.env', el); if (e) e.classList.add('go'); $('#send-btn', el).textContent = 'Sent ✓'; })); };
}

// ---------------------------------------------------------------------------
// Page 6: Bob unlocks it
// ---------------------------------------------------------------------------
function pageUnlock(el) {
  const s = learnStep, p = LS.p, g = LS.g;
  const step = (i, on, title, formula) => `<div class="lstep ${on ? 'on' : ''} bob"><span class="ln">${i}</span><div><b>${title}</b><div class="mono">${formula}</div></div></div>`;
  const row = Array.from({ length: p - 1 }, (_, i) => i + 1).map((i) => {
    const r = (V.Zb * i) % p;
    return `<span class="ucell ${r === 1 ? 'hit' : ''}">${V.Zb}×${i}<b>${r}</b></span>`;
  }).join('');
  el.innerHTML = `
    <div class="recv">${pill(`received c₁ = ${V.c1}`, 'sent')}${pill(`received c₂ = ${V.c2}`, 'sent')}${pill(`my x = ${LS.x}`, 'secret')}</div>
    <div class="lsteps">
      ${step('①', s >= 1, 'Rebuild the mask: Z = c₁ˣ mod p', `${V.c1}${sup(LS.x)} mod ${p} = <b>${V.Zb}</b>  (Alice's Z was ${V.Z} ✓)`)}
      ${step('②', s >= 3, 'Find the undo number Z⁻¹', `${V.Zb} × ${V.Zinv} = ${V.Zb * V.Zinv} → mod ${p} = 1, so Z⁻¹ = <b>${V.Zinv}</b>`)}
      ${step('③', s >= 4, 'Remove the mask: m = c₂ × Z⁻¹ mod p', `${V.c2} × ${V.Zinv} = ${V.c2 * V.Zinv} → mod ${p} = <b>${V.read}</b>`)}
    </div>
    <div class="same-z ${s >= 2 ? 'in' : ''}">
      <p class="play-label">Why do Alice and Bob get the same Z?</p>
      <div class="zpath alice"><span class="zn">g = ${g}</span><span class="za">^x (Bob)</span><span class="zn">y = ${V.y}</span><span class="za">^k (Alice)</span><span class="zn z">Z = ${V.Z}</span></div>
      <div class="zpath bob"><span class="zn">g = ${g}</span><span class="za">^k (Alice)</span><span class="zn">c₁ = ${V.c1}</span><span class="za">^x (Bob)</span><span class="zn z">Z = ${V.Zb}</span></div>
      <p class="small muted">Both are g^(x·k) = ${g}^(${LS.x}·${LS.k}) mod ${p} = ${modpow(g, LS.x * LS.k, p)}.</p>
    </div>
    <div class="undo ${s >= 3 ? 'in' : ''}"><p class="play-label">Finding the undo number: ${V.Zb} × ? mod ${p} = 1</p><div class="ucells">${row}</div></div>
    <div class="check ${s >= 4 ? 'in' : ''}">${pill(`Alice sent m = ${LS.m}`, 'secret')}<span>→</span>${pill(`Bob read m = ${V.read} ${V.read === LS.m ? '✓' : '✗'}`, 'result')}</div>`;
}

// ---------------------------------------------------------------------------
// Page 7: Eve's cliffhanger
// ---------------------------------------------------------------------------
function pageEve(el) {
  const s = learnStep;
  el.innerHTML = `
    <div class="eve-cards">
      <div class="eve-card sees"><span>EVE SEES</span><div>${[`p = ${LS.p}`, `g = ${LS.g}`, `y = ${V.y}`, `c₁ = ${V.c1}`, `c₂ = ${V.c2}`].map((t) => pill(t, 'public')).join('')}</div></div>
      <div class="eve-card hidden ${s >= 1 ? 'in' : ''}"><span>EVE DOESN'T SEE</span><div>${['x', 'k', 'Z'].map((t) => pill(`${t} = ?`, 'unknown')).join('')}</div></div>
    </div>
    <div class="eve-goal ${s >= 2 ? 'in' : ''}"><div class="mono big-formula">${LS.g}<sup>x</sup> mod ${LS.p} = ${V.y}</div><p class="muted small">Find x. That's all Eve needs.</p></div>
    <div class="eve-scale ${s >= 3 ? 'in' : ''}">
      <div><b>${LS.p}</b><span>this clock</span><em>${String(LS.p).length} digits</em></div>
      <div class="vs-word">vs</div>
      <div><b class="mono huge-p">58096059953699…26747647</b><span>real ElGamal (3072-bit p)</span><em>925 digits</em></div>
    </div>
    <div class="eve-cta ${s >= 4 ? 'in' : ''}"><a class="btn btn-lg btn-eve" href="#/missions">Play as Eve →</a></div>`;
}

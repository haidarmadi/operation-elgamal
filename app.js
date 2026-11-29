/* Operation ElGamal - web front end.
 *
 * All game rules and all cryptography run in Python: the page starts Pyodide
 * (Python compiled for the browser), loads the group's .py files unchanged and
 * talks to them through bridge.py. This file only draws screens and forwards
 * button presses.
 */
'use strict';

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------
const PYODIDE_VERSION = '314.0.8';
const params = new URLSearchParams(location.search);
const PYODIDE_URL = params.get('pyodide') || `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const PY_FILES = ['key_generation.py', 'encryption.py', 'decryption.py', 'hybrid_encryption.py',
  'hybrid_decryption.py', 'missions.py', 'attacker.py', 'game_engine.py', 'bridge.py'];
const SEARCH_CHUNK = 400;
const SEARCH_CHUNK_VISIBLE = 90;   // Mission 3: keys per animation frame, so the search is watchable
const SEARCH_DELAY_MS = 16;

// Words shown in the missions (same story as the desktop version).
const TITLES = { 1: 'Tiny Numbers', 2: 'Bigger Numbers', 3: 'Computer Power', 4: 'Giant Numbers', 5: 'The Super Lock' };
const BLURBS = {
  1: "Guess Bob's secret from four choices.",
  2: 'Many more secrets. Find a clue!',
  3: 'Let a computer try them all.',
  4: 'Real-size numbers. Can Eve win?',
  5: 'Catch Eve changing a letter.',
};
const LESSONS = {
  1: 'Tiny numbers are easy to guess. There were only 21 secrets to try!',
  2: 'Checking a guess is quick. Finding the right one is hard, unless a clue leaks!',
  3: 'A computer tries 65,061 secrets in a blink. More secrets means more work for Eve.',
  4: 'With giant numbers, Eve would need far longer than the age of the universe. Real ElGamal keeps secrets safe!',
  5: 'The super lock is fast for long letters, and its seal shows when someone changed the letter.',
};
const HINTS = {
  1: ['Find the value 8 (Bob\'s y) in the right-hand side of the table.',
    'The x written next to 8 is Bob\'s private key. Type it in and press Check.',
    'The answer is x = 6.'],
  2: ["Bob's leaked note: \"My secret is a multiple of 7 between 100 and 150.\" Only look at those rows of the table.",
    'You are looking for the row whose value is 66 (Bob\'s y).',
    'It is x = 7 × 18 = 126.'],
  3: ['65,061 numbers is too many for you, but easy for a computer.', 'Press "Let the computer try".'],
  4: ['The lock number has 925 digits. Think how many secrets that makes!',
    'Follow the big button: Bob makes keys, Alice sends, Bob opens, then Eve tries.'],
  5: ['The super lock always uses fresh, giant keys.', 'Change one letter, then let Bob open it. Watch what happens!'],
};
const PLAN = {
  1: ['bob_hello', 'alice_sends', 'eve_guess', 'eve_open'],
  2: ['bob_hello', 'alice_sends', 'eve_guess', 'eve_open'],
  3: ['bob_hello', 'alice_sends', 'eve_search'],
  4: ['bob_keys', 'alice_types', 'alice_sent', 'bob_opens', 'eve_attack'],
  5: ['bob_keys', 'alice_long', 'bob_opens', 'eve_tamper', 'bob_rejects'],
};
const NAMES = { alice: 'Alice', bob: 'Bob', eve: 'Eve' };
const JOBS = { alice: 'Sender', bob: 'Receiver', eve: 'Attacker' };

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------
const $ = (sel, root = document) => root.querySelector(sel);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function fmt(n) {
  /* Big numbers come from Python as strings. */
  if (n === null || n === undefined) return '–';
  const s = String(n);
  if (s.length <= 9) return Number(s).toLocaleString('en-US');
  if (s.length <= 20) return s;
  return `${s.slice(0, 8)}…${s.slice(-8)} (${s.length} digits)`;
}

const SUPS = '⁰¹²³⁴⁵⁶⁷⁸⁹';
function supNum(n) { return String(n).replace(/[0-9]/g, (d) => SUPS[d]).replace('-', '⁻'); }
function modPowNum(b, e, m) {
  let r = 1n, base = BigInt(b) % BigInt(m), ex = BigInt(e); const M = BigInt(m);
  while (ex > 0n) { if (ex & 1n) r = (r * base) % M; base = (base * base) % M; ex >>= 1n; }
  return Number(r);
}

function starsFor(points) {
  if (points === null || points === undefined) return 3;
  return points >= 100 ? 3 : points >= 80 ? 2 : 1;
}

function starsSVG(got, total = 3) {
  const star = (on) => `<svg viewBox="0 0 24 24"><path d="M12 2.6l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4l-5.8 3.1 1.1-6.5L2.6 9.4l6.5-.9z"
    fill="${on ? '#F59E0B' : '#EEF0F4'}" stroke="${on ? '#D97706' : '#C4C8D4'}" stroke-width="1.2" stroke-linejoin="round"/></svg>`;
  return `<span class="stars">${Array.from({ length: total }, (_, i) => star(i < got)).join('')}</span>`;
}

function toast(text, ms = 3500) {
  const t = $('#toast');
  t.textContent = text;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { t.hidden = true; }, ms);
}

// ---------------------------------------------------------------------------
// Portraits of Alice, Bob and Eve (vector, so they stay sharp on any screen)
// ---------------------------------------------------------------------------
const LOOK = {
  alice: { skin: '#EBC3A0', hair: '#4A2E22', top: '#2563EB', ring: '#2563EB', tint: '#DDE8FD' },
  bob: { skin: '#B97E5A', hair: '#1F2430', top: '#4C3A8F', ring: '#7C3AED', tint: '#EDE5FD' },
  eve: { skin: '#E2B48F', hair: '#2A2522', top: '#2B3445', ring: '#EA580C', tint: '#FCE7DB' },
};
let portraitId = 0;

function chord(x1, y1, x2, y2, a0, a1) {
  /* Closed slice of an ellipse between two angles (degrees, clockwise from 3 o'clock). */
  const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2, rx = (x2 - x1) / 2, ry = (y2 - y1) / 2;
  const pt = (a) => [cx + rx * Math.cos(a * Math.PI / 180), cy + ry * Math.sin(a * Math.PI / 180)];
  const [sx, sy] = pt(a0), [ex, ey] = pt(a1);
  const large = (a1 - a0) % 360 > 180 ? 1 : 0;
  return `M${sx},${sy} A${rx},${ry} 0 ${large} 1 ${ex},${ey}`;
}

function portrait(who, mood = 'happy', size = 128) {
  const L = LOOK[who];
  const id = `pc${++portraitId}`;
  const ink = '#1F2433';
  const parts = [];
  if (who === 'alice') parts.push(`<rect x="29" y="20" width="42" height="60" rx="20" fill="${L.hair}"/>`);
  if (who === 'eve') parts.push(`<ellipse cx="50" cy="43.5" rx="26" ry="30.5" fill="${L.top}"/><ellipse cx="50" cy="45" rx="20" ry="25" fill="#1A202C"/>`);
  parts.push(`<ellipse cx="50" cy="105" rx="40" ry="35" fill="${L.top}"/>`);
  if (who === 'bob') parts.push('<path d="M43,70 L57,70 L50,80 Z" fill="#fff"/>');
  if (who === 'alice') parts.push(`<rect x="27" y="48" width="9" height="34" rx="5" fill="${L.hair}"/><rect x="64" y="48" width="9" height="34" rx="5" fill="${L.hair}"/>`);
  if (who === 'eve') parts.push(`<path d="M45,74 V86 M55,74 V86" stroke="#EA580C" stroke-width="1.3" stroke-linecap="round"/>`);
  parts.push(`<rect x="44.5" y="56" width="11" height="16" fill="${L.skin}"/>`);
  parts.push(`<ellipse cx="50" cy="44" rx="16.5" ry="20" fill="${L.skin}"/>`);
  if (who === 'alice') {
    parts.push(`<path d="${chord(32, 20, 68, 50, 180, 360)} Z" fill="${L.hair}"/>`);
    parts.push(`<path d="M30,34 A13,14 0 0 1 49,21 L43,34 Z" fill="${L.hair}"/>`);
  } else if (who === 'bob') {
    parts.push(`<path d="${chord(33, 21, 67, 47, 180, 360)} Z" fill="${L.hair}"/>`);
    parts.push(`<path d="${chord(35.5, 43, 64.5, 64.5, 10, 170)} Z" fill="#8F6448"/>`);
  } else {
    parts.push(`<path d="${chord(33.5, 22, 66.5, 44, 185, 355)} Z" fill="${L.hair}"/>`);
  }
  const brow = 39.5 - (mood === 'surprised' ? 1.5 : 0);
  const lift = mood === 'sad' ? 1.2 : 0;
  parts.push(`<path d="M41,${brow} L47,${brow - lift} M53,${brow - lift} L59,${brow}" stroke="${L.hair}" stroke-width="1.2" stroke-linecap="round"/>`);
  parts.push(`<ellipse cx="44" cy="44" rx="1.4" ry="1.7" fill="${ink}"/><ellipse cx="56" cy="44" rx="1.4" ry="1.7" fill="${ink}"/>`);
  if (who === 'eve') {
    parts.push(`<rect x="39.2" y="40.8" width="9.6" height="6.4" rx="1.8" fill="none" stroke="${ink}" stroke-width="1.1"/>
      <rect x="51.2" y="40.8" width="9.6" height="6.4" rx="1.8" fill="none" stroke="${ink}" stroke-width="1.1"/>
      <path d="M48.8,43.2 H51.2" stroke="${ink}" stroke-width="1"/>`);
  }
  if (mood === 'surprised') parts.push(`<ellipse cx="50" cy="55.5" rx="1.6" ry="2" fill="${ink}"/>`);
  else if (mood === 'sad') parts.push(`<path d="${chord(46, 55, 54, 61, 200, 340)}" fill="none" stroke="${ink}" stroke-width="1.1" stroke-linecap="round"/>`);
  else parts.push(`<path d="${chord(45.5, 49, 54.5, 56, 25, 155)}" fill="none" stroke="${ink}" stroke-width="1.1" stroke-linecap="round"/>`);
  return `<svg class="portrait" width="${size}" height="${size}" viewBox="0 0 100 100" aria-label="${NAMES[who]}">
    <defs><clipPath id="${id}"><circle cx="50" cy="50" r="50"/></clipPath></defs>
    <circle cx="50" cy="50" r="50" fill="${L.tint}"/>
    <g clip-path="url(#${id})">${parts.join('')}</g>
    <circle cx="50" cy="50" r="48.75" fill="none" stroke="${L.ring}" stroke-width="2.5"/></svg>`;
}

function envelopeSVG(kind = 'normal') {
  const edge = { normal: '#2563EB', super: '#D97706', tamper: '#E11D48' }[kind];
  const body = { normal: '#FFFFFF', super: '#FFFBEB', tamper: '#FFF1F2' }[kind];
  const alert = kind === 'tamper'
    ? '<circle cx="54" cy="5" r="6" fill="#E11D48"/><path d="M54 2v4M54 8v.1" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>' : '';
  return `<svg viewBox="-2 -4 64 48" width="58" height="40"><rect x="1" y="1" width="56" height="38" rx="5" fill="${body}" stroke="${edge}" stroke-width="1.6"/>
    <path d="M4,4 L29,22 L54,4" fill="none" stroke="${edge}" stroke-width="1.6" stroke-linejoin="round"/>
    <path d="M25.5,26 v-3 a3.5,3.5 0 0 1 7,0 v3" fill="none" stroke="${edge}" stroke-width="1.6"/>
    <rect x="23.5" y="26" width="11" height="8" rx="2" fill="${edge}"/>${alert}</svg>`;
}

// ---------------------------------------------------------------------------
// Python (Pyodide) and the bridge
// ---------------------------------------------------------------------------
let py = null;
let bridge = null;
let S = null;                 // latest game state from Python
let presenter = params.has('teacher') || params.has('presenter');

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src; s.onload = resolve; s.onerror = () => reject(new Error(`Could not load ${src}`));
    document.head.appendChild(s);
  });
}

function setLoader(fraction, text) {
  $('#loader-bar').style.width = `${Math.round(fraction * 100)}%`;
  if (text) $('#loader-step').textContent = text;
}

async function boot() {
  try {
    setLoader(0.08, 'Downloading the Python runtime…');
    await loadScript(`${PYODIDE_URL}pyodide.js`);
    py = await window.loadPyodide({ indexURL: PYODIDE_URL });
    setLoader(0.55, 'Loading the cryptography package (AES-GCM)…');
    try { await py.loadPackage('cryptography'); } catch (err) { console.warn('cryptography not available', err); }
    setLoader(0.8, "Loading your group's Python code…");
    for (const name of PY_FILES) {
      const res = await fetch(name, { cache: 'no-cache' });
      if (!res.ok) throw new Error(`Could not load ${name}`);
      py.FS.writeFile(name, await res.text());
    }
    py.runPython("import sys, os; sys.path.insert(0, os.getcwd())");
    bridge = py.pyimport('bridge');
    S = JSON.parse(bridge.state_json());
    if (presenter) call('unlock_all');
    setLoader(1, 'Ready');
    await sleep(250);
    $('#loader').classList.add('done');
    paintPresenter();
    route();
  } catch (err) {
    console.error(err);
    $('#loader-step').innerHTML = `<span class="loader-error">Could not start: ${esc(err.message)}</span>`;
    $('.loader-note').textContent = 'Check your internet connection and reload the page.';
  }
}

function call(action, ...args) {
  /* Run one game action in Python. Returns {ok, outcome, error, state}. */
  const reply = JSON.parse(bridge.call(action, ...args));
  S = reply.state;
  return reply;
}

// ---------------------------------------------------------------------------
// Routing
// ---------------------------------------------------------------------------
let current = null;           // the screen object being shown

function route() {
  if (!bridge) return;
  if (current && current.leave) current.leave();
  current = null;
  const hash = location.hash || '#/home';
  const [, page, arg] = hash.split('/');
  document.querySelectorAll('#nav a').forEach((a) => a.classList.toggle('active',
    a.dataset.nav === (page === 'mission' ? 'missions' : page)));
  const view = $('#view');
  view.style.animation = 'none'; void view.offsetWidth; view.style.animation = '';
  window.scrollTo(0, 0);
  if (page === 'learn') current = renderLearn(view);
  else if (page === 'missions') current = renderMap(view);
  else if (page === 'mission') current = new MissionScreen(view, Number(arg));
  else if (page === 'results') current = renderResults(view);
  else current = renderHome(view);
}
window.addEventListener('hashchange', route);

// ---------------------------------------------------------------------------
// Home
// ---------------------------------------------------------------------------
function renderHome(view) {
  view.innerHTML = `
    <section class="hero">
      <p class="kicker">EECE 455 · Group project</p>
      <h1>Operation ElGamal</h1>
      <p class="lead">An interactive lab on public-key encryption and the discrete-log problem.
        Alice sends Bob a secret message. You play Eve, the attacker in the middle.</p>
      <div class="hero-scene" id="hero-scene"></div>
      <div class="hero-actions">
        <a class="btn btn-lg" href="#/learn">Learn how ElGamal works</a>
        <a class="btn btn-lg btn-ghost" href="#/missions">Play the missions →</a>
      </div>
    </section>
    <div class="feature-row">
      <div class="card feature"><div class="num">1</div><h3>Learn it</h3><p>Follow Alice, Bob and Eve through key generation, encryption and decryption with numbers you can change.</p></div>
      <div class="card feature"><div class="num">2</div><h3>Break it</h3><p>As Eve, recover Bob's private key. Easy with a 5-bit prime, hopeless with the real 3072-bit one.</p></div>
      <div class="card feature"><div class="num">3</div><h3>Use it for real</h3><p>See hybrid ElGamal with HKDF and AES-GCM, and watch the seal catch Eve's tampering.</p></div>
    </div>
    <div class="powered"><span>All cryptography runs in Python, inside your browser (Pyodide)</span></div>`;
  const scene = $('#hero-scene');
  const draw = () => {
    const w = scene.clientWidth, h = scene.clientHeight;
    const d = Math.min(132, w * 0.2), cy = d / 2 + 10;
    const xs = { alice: w * 0.15, eve: w * 0.5, bob: w * 0.85 };
    scene.innerHTML = `<svg class="channel" style="position:absolute;inset:0;width:100%;height:100%">
        <path class="channel-path" d="M${xs.alice + d / 2 + 8},${cy} L${xs.bob - d / 2 - 8},${cy}"/>
        <path class="channel-flow" d="M${xs.alice + d / 2 + 8},${cy} L${xs.bob - d / 2 - 8},${cy}"/></svg>` +
      ['alice', 'eve', 'bob'].map((who) => `<div class="actor" style="left:${xs[who]}px;top:10px">
        ${portrait(who, 'happy', d)}<span class="tag ${who}">${NAMES[who]} · ${who === 'eve' ? 'you' : JOBS[who].toLowerCase()}</span></div>`).join('');
  };
  draw();
  const ro = new ResizeObserver(draw); ro.observe(scene);
  return { leave: () => ro.disconnect() };
}

// ---------------------------------------------------------------------------
// Learn (being redesigned)
// ---------------------------------------------------------------------------
function renderLearn(view) {
  const topics = [
    ['The big idea', 'A public lock everyone can use and a private key only Bob keeps.'],
    ['Clock math', 'Arithmetic mod p, and why going backwards is hard.'],
    ['Bob makes his keys', 'Pick x, publish y = gˣ mod p.'],
    ['Alice locks a message', 'Random k, the hint c₁ and the masked message c₂.'],
    ['Bob unlocks it', 'Rebuild the mask with x and remove it.'],
    ['Can Eve break it?', 'Brute force on a tiny clock vs. a 3072-bit prime.'],
    ['Hybrid ElGamal', 'ElGamal + HKDF + AES-GCM, and why the seal matters.'],
  ];
  view.innerHTML = `<div class="page-head"><div><p class="kicker">Learn</p><h1>How ElGamal works</h1></div>
      <div class="head-actions"><a class="btn btn-ghost" href="#/missions">Play the missions →</a></div></div>
    <div class="notice">This section is being redesigned with clearer, step-by-step explanations. The topics below are coming next.</div>
    <div class="learn-list">${topics.map(([t, d], i) => `<div class="card learn-item"><div class="num">${i + 1}</div><div><h3>${t}</h3><p>${d}</p></div></div>`).join('')}</div>`;
  return null;
}

// ---------------------------------------------------------------------------
// Mission map
// ---------------------------------------------------------------------------
function renderMap(view) {
  const total = Object.values(S.records).reduce((n, r) => n + (r ? starsFor(r.points) : 0), 0);
  const bits = { 1: '5-bit prime', 2: '9-bit prime', 3: '16-bit prime', 4: '3072-bit prime', 5: '3072-bit + AES-GCM' };
  const cards = [1, 2, 3, 4, 5].map((n) => {
    const unlocked = S.unlocked.includes(n) && !(n === 5 && !S.have_hybrid);
    const won = S.won.includes(n);
    const rec = S.records[n];
    const cls = ['card', 'mission-card', n === 5 ? 'bonus' : '', won ? 'won' : '', unlocked ? '' : 'locked'].join(' ');
    const foot = unlocked
      ? `${starsSVG(won ? starsFor(rec.points) : 0)}<span class="play">${won ? 'Play again' : 'Play'} →</span>`
      : `<span class="muted small">${n === 5 && !S.have_hybrid ? 'Needs the cryptography package' : 'Win the mission before'}</span>`;
    return `<div class="${cls}" data-n="${n}" tabindex="${unlocked ? 0 : -1}">
      <div class="mission-num">${n === 5 ? '★' : n}</div>
      <p class="kicker">${n === 5 ? 'Bonus' : `Mission ${n}`}</p>
      <h3>${TITLES[n]}</h3><p>${BLURBS[n]}</p><span class="bits">${bits[n]}</span>
      <div class="foot">${foot}</div></div>`;
  }).join('');
  view.innerHTML = `<div class="page-head"><div><p class="kicker">Play</p><h1>Choose a mission</h1>
      <div class="score-line">Stars collected: ${total} of 15</div></div>
      <div class="head-actions"><a class="btn btn-ghost" href="#/learn">Learn ElGamal</a></div></div>
    <div class="map-grid">${cards}</div>
    <div class="map-foot"><a class="btn btn-amber" href="#/results">See your results</a></div>`;
  view.querySelectorAll('.mission-card:not(.locked)').forEach((c) => {
    const go = () => { location.hash = `#/mission/${c.dataset.n}`; };
    c.addEventListener('click', go);
    c.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
  });
  return null;
}

// ---------------------------------------------------------------------------
// A mission: a short story, one speech bubble and one main action at a time
// ---------------------------------------------------------------------------
class MissionScreen {
  constructor(view, n) {
    this.view = view;
    this.n = n;
    this.alive = true;
    this.moods = { alice: 'happy', bob: 'happy', eve: 'happy' };
    this.bubble = null;
    const r = call('start_level', n);
    if (!r.ok) {
      toast(r.error);
      location.hash = '#/missions';
      this.alive = false;
      return;
    }
    this.L = S.level;
    this.plan = PLAN[n];
    this.build();
    this.go(0);
  }

  leave() {
    this.alive = false;
    if (this.ro) this.ro.disconnect();
  }

  // ---- layout ----------------------------------------------------------
  build() {
    const n = this.n;
    this.view.innerHTML = `
      <div class="page-head">
        <div><p class="kicker">${n === 5 ? 'Bonus mission' : `Mission ${n} of 4`}</p><h1>${TITLES[n]}</h1></div>
        <div class="head-actions">
          <span class="stars-now" id="stars-now"></span>
          <button class="btn btn-sm btn-amber" id="hint-btn"></button>
          <button class="btn btn-sm btn-ghost" id="restart-btn">Start over</button>
          <a class="btn btn-sm btn-ghost head-missions" href="#/missions">Missions</a>
        </div>
      </div>
      <div class="mission-layout" id="layout">
        <div class="card stage" id="stage">
          <svg class="channel" id="channel"></svg>
          <div id="actors"></div>
          <div id="bubble-slot"></div>
          <div id="counter-slot"></div>
          <div id="fx"></div>
          <div id="win-slot"></div>
        </div>
        <div id="info-slot" class="info-slot"></div>
      </div>
      <div class="action-bar">
        <div id="hint-slot"></div>
        <div id="extra-slot" class="extra-slot"></div>
        <div class="actions" id="actions"></div>
      </div>`;
    $('#hint-btn').onclick = () => this.useHint();
    $('#restart-btn').onclick = () => { route(); };
    this.stage = $('#stage');
    this.ro = new ResizeObserver(() => this.layoutStage());
    this.ro.observe(this.stage);
    this.refresh();
  }

  geo() {
    const w = this.stage.clientWidth, h = this.stage.clientHeight;
    const d = Math.max(76, Math.min(150, h * 0.27, w * 0.2));
    const top = h - 22 - (d + 30);
    const cy = top + d / 2;
    const xs = { alice: w * 0.13, eve: w * 0.5, bob: w * 0.87 };
    const peak = Math.max(70, h * 0.3);
    const p0 = [xs.alice + d / 2 + 6, cy], p2 = [xs.bob - d / 2 - 6, cy], p1 = [xs.eve, 2 * peak - cy];
    return { w, h, d, top, cy, xs, peak, p0, p1, p2 };
  }

  point(t) {
    const { p0, p1, p2 } = this.g;
    const u = 1 - t;
    return [u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]];
  }

  layoutStage() {
    if (!this.alive) return;
    this.g = this.geo();
    const { w, h, top, xs, peak, p0, p1, p2 } = this.g;
    $('#channel').setAttribute('viewBox', `0 0 ${w} ${h}`);
    $('#channel').innerHTML = `
      <path class="channel-path" d="M${p0} Q${p1} ${p2}"/>
      <path class="channel-flow" d="M${p0} Q${p1} ${p2}"/>
      <path class="tap-line" d="M${xs.eve},${top - 6} L${xs.eve},${peak + 8}"/>
      <text class="channel-label" x="${xs.eve}" y="${peak - 12}" text-anchor="middle">public channel</text>`;
    this.drawActors();
    this.drawBubble(false);
  }

  drawActors() {
    const { d, top, xs } = this.g;
    const eveTag = this.L.player_runs_setup ? 'Eve' : 'Eve · you';
    $('#actors').innerHTML = ['alice', 'eve', 'bob'].map((who) => `
      <div class="actor ${this.bubble && this.bubble.who === who ? 'speaking' : ''}" style="left:${xs[who]}px;top:${top}px">
        ${portrait(who, this.moods[who], who === 'eve' ? d * 0.95 : d)}
        <span class="tag ${who}">${who === 'eve' ? eveTag : NAMES[who]}</span></div>`).join('');
  }

  // ---- speech ----------------------------------------------------------
  say(who, text, mood = 'happy', tone = '') {
    this.moods[who] = mood;
    this.bubble = { who, text, tone };
    if (this.g) { this.drawActors(); this.drawBubble(true); }
  }

  drawBubble(animate) {
    const slot = $('#bubble-slot');
    if (!slot) return;
    if (!this.bubble) { slot.innerHTML = ''; return; }
    const { who, text, tone } = this.bubble;
    const { w, h, top, xs } = this.g;
    const tail = { alice: 'tail-left', bob: 'tail-right', eve: 'tail-mid' }[who];
    let pos = `bottom:${h - top + 16}px;`;
    if (who === 'alice') pos += `left:${Math.max(12, xs.alice - 40)}px;`;
    else if (who === 'bob') pos += `right:${Math.max(12, w - xs.bob - 40)}px;`;
    else pos += `left:50%;transform:translateX(-50%);`;
    slot.innerHTML = `<div class="bubble ${who} ${tail} ${tone}" style="${pos}${animate ? '' : 'animation:none'}">
      <span class="who">${NAMES[who]}</span>${esc(text)}</div>`;
    this.fitStage();
  }

  fitStage() {
    /* Phones: grow the stage so the speech bubble never runs off the top. */
    if (!window.matchMedia('(max-width: 680px)').matches) { this.stage.style.height = ''; return; }
    const bub = $('#bubble-slot .bubble');
    if (!bub) return;
    const need = Math.ceil(bub.offsetHeight + (this.g.h - this.g.top) + 30);
    const want = Math.max(300, need);
    if (Math.abs(this.stage.clientHeight - want) > 4) this.stage.style.height = `${want}px`;
  }

  // ---- actions ---------------------------------------------------------
  actions(buttons = [], input = null) {
    const box = $('#actions');
    box.innerHTML = '';
    this.input = null;
    if (input !== null) {
      this.input = document.createElement('input');
      this.input.value = input;
      this.input.maxLength = 120;
      box.appendChild(this.input);
    }
    if (!buttons.length && S.level.won && !this.won) {
      buttons = [['Finish the mission ★', () => this.celebrate(), 'good']];
    }
    this.buttons = buttons.map(([text, fn, kind]) => {
      const b = document.createElement('button');
      b.className = `btn btn-lg btn-${kind || 'primary'}`;
      b.textContent = text;
      b.onclick = () => { if (!b.disabled) fn(b); };
      box.appendChild(b);
      return b;
    });
  }

  busy(on) { (this.buttons || []).forEach((b) => { b.disabled = on; }); }

  act(action, args = [], speaker = 'eve') {
    const r = call(action, ...args);
    if (!r.ok) {
      this.say(speaker, `Oops! ${r.error}`, 'sad', 'oops');
      return null;
    }
    this.refresh();
    return r.outcome;
  }

  go(i) { this.beat = i; $('#hint-slot').innerHTML = ''; $('#extra-slot').innerHTML = ''; this[`beat_${this.plan[i]}`](); }

  info(title, rows) {
    /* A small card of numbers in the top-left corner of the stage. rows: [label, value, kind] */
    $('#info-slot').innerHTML = `<div class="info-card"><p class="kicker">${esc(title)}</p>${rows.map(([l, v, k]) =>
      `<div class="info-row"><span>${esc(l)}</span><b class="${k || ''}">${esc(v)}</b></div>`).join('')}</div>`;
  }
  next() { if (this.beat + 1 < this.plan.length) this.go(this.beat + 1); }

  // Number cards shared by the small-number missions (1-3).
  cardKeys() {
    const G = this.L.group;
    this.info("Bob's keys", [['p · prime', fmt(G.p), 'public'], ['g · generator', String(G.g), 'public'],
      ['y = gˣ mod p', fmt(this.L.y), 'public'], ['x · private key', 'hidden', 'secret'],
      ['possible x', (Number(G.order) - 1).toLocaleString(), '']]);
  }
  firstBlock() { const ct = S.level.ciphertext; return ct && ct.blocks ? ct.blocks[0] : null; }
  cardSent() {
    const ct = S.level.ciphertext, b = this.firstBlock();
    if (!b) return;
    this.info("Alice's ciphertext", [['k · random', 'kept secret', 'secret'], ['c₁ = gᵏ mod p', fmt(b[0]), 'sent'],
      ['Z = yᵏ mod p · mask', 'kept secret', 'secret'], ['c₂ = m·Z mod p', fmt(b[1]), 'sent'],
      ['pairs sent', `${ct.count} × (c₁, c₂)`, 'sent']]);
  }
  cardEveSees() {
    const G = this.L.group, b = this.firstBlock();
    this.info('What Eve sees', [['p', fmt(G.p), 'public'], ['g', String(G.g), 'public'], ['y', fmt(this.L.y), 'public'],
      ['(c₁, c₂)', b ? `(${fmt(b[0])}, ${fmt(b[1])})` : '–', 'sent'], ['x', '? find it', 'secret']]);
  }
  cardEveDecrypts(x, text, extra = []) {
    const G = this.L.group, p = Number(G.p), b = this.firstBlock();
    const rows = [...extra, ['x · found', fmt(x), 'secret'],
      ['check gˣ mod p', `${G.g}${supNum(x)} mod ${p} = ${fmt(this.L.y)} ✓`, 'public']];
    if (b) {
      const c1 = Number(b[0]), c2 = Number(b[1]), Z = modPowNum(c1, x, p), Zi = modPowNum(Z, p - 2, p);
      rows.push(['Z = c₁ˣ mod p', `${c1}${supNum(x)} mod ${p} = ${Z}`, 'secret'], ['Z⁻¹ mod p', String(Zi), 'secret'],
        ['m = c₂·Z⁻¹ mod p', `${c2}·${Zi} mod ${p} = ${Number((BigInt(c2) * BigInt(Zi)) % BigInt(p))}`, 'result']);
    }
    if (text !== undefined) rows.push(['message', `"${text}"`, 'result']);
    this.info('Eve opens the letter', rows);
  }

  // ---- header, hints, math panel ---------------------------------------
  refresh() {
    const L = S.level;
    this.L = L;
    const stars = L.won ? starsFor(L.points) : starsFor(L.potential_points);
    $('#stars-now').innerHTML = starsSVG(stars);
    const hb = $('#hint-btn');
    hb.textContent = `Hint (${L.hints_left} left)`;
    hb.disabled = !L.hints_left || L.won;
  }

  useHint() {
    const r = call('use_hint');
    if (!r.ok || !r.outcome.ok) return;
    const i = S.level.hints_used - 1;
    const text = (HINTS[this.n] || [])[i] || r.outcome.message;
    $('#hint-slot').innerHTML = `<div class="hint-banner">Hint: ${esc(text)} <span class="muted">(costs a star)</span></div>`;
    this.refresh();
  }

  // ---- animations ------------------------------------------------------
  async fly(kind) {
    this.bubble = null;
    this.drawBubble(false);
    const fx = $('#fx');
    const env = document.createElement('div');
    env.className = 'envelope';
    env.innerHTML = envelopeSVG(kind);
    fx.appendChild(env);
    const dur = 1300;
    const start = performance.now();
    const evePos = [this.g.xs.eve, this.g.top - 10];
    let copied = false;
    await new Promise((resolve) => {
      const frame = (now) => {
        if (!this.alive) return resolve();
        const t = ease(Math.min(1, (now - start) / dur));
        let x, y;
        if (kind === 'tamper') {
          const mid = this.point(0.5);
          if (t < 0.35) { const f = t / 0.35; x = evePos[0] + (mid[0] - evePos[0]) * f; y = evePos[1] + (mid[1] - evePos[1]) * f; }
          else [x, y] = this.point(0.5 + ((t - 0.35) / 0.65) * 0.5);
        } else [x, y] = this.point(t);
        env.style.left = `${x}px`; env.style.top = `${y}px`;
        if (kind !== 'tamper' && t >= 0.5 && !copied) { copied = true; this.copyToEve(kind); }
        if (t < 1) requestAnimationFrame(frame); else { env.remove(); resolve(); }
      };
      requestAnimationFrame(frame);
    });
  }

  copyToEve(kind) {
    const fx = $('#fx');
    const copy = document.createElement('div');
    copy.className = 'envelope';
    copy.innerHTML = envelopeSVG(kind);
    copy.style.transform = 'scale(.7)';
    fx.appendChild(copy);
    const [sx, sy] = this.point(0.5);
    const ex = this.g.xs.eve + this.g.d * 0.45, ey = this.g.top + 8;
    const start = performance.now();
    const frame = (now) => {
      const t = ease(Math.min(1, (now - start) / 500));
      copy.style.left = `${sx + (ex - sx) * t}px`; copy.style.top = `${sy + (ey - sy) * t}px`;
      if (t < 1) requestAnimationFrame(frame);
      else {
        copy.remove();
        const tag = document.createElement('div');
        tag.className = 'copied'; tag.textContent = 'Eve copied it';
        tag.style.left = `${ex + 12}px`; tag.style.top = `${ey - 14}px`;
        fx.appendChild(tag);
        setTimeout(() => tag.remove(), 1200);
      }
    };
    requestAnimationFrame(frame);
  }

  setCounter(main, sub, progress, ticker = '') {
    $('#counter-slot').innerHTML = `<div class="counter" style="animation:none"><div class="big">${esc(main)}</div>
      <div class="sub">${esc(sub)}</div><div class="bar"><div style="width:${Math.max(progress > 0 ? 1 : 0.4, progress * 100)}%"></div></div>
      ${ticker ? `<div class="ticker">${ticker}</div>` : ''}</div>`;
  }

  // ---- the story beats ---------------------------------------------------
  beat_bob_hello() {
    const y = fmt(this.L.y), p = fmt(this.L.group.p);
    const text = {
      1: `Hi, I'm Bob! I picked a secret number and used it to make my lock number: ${y}. Everyone can see ${y}. My secret number stays with me!`,
      2: `I made my numbers bigger! My clock now has ${p} hours and my lock number is ${y}. That means 465 possible secret numbers!`,
      3: `Now my clock has ${p} hours, and my secret is brand-new and random. That makes 65,061 possible secrets, and no clues this time!`,
    }[this.n];
    this.say('bob', text);
    this.cardKeys();
    this.actions([['Next →', () => this.next(), 'bob']]);
  }

  beat_alice_sends() {
    this.say('alice', "I'm Alice! I wrote Bob a secret message. I'll lock it with Bob's lock number and send it.");
    this.actions([['Send it →', async () => { this.busy(true); await this.fly('normal'); this.cardSent(); await sleep(this.firstBlock() ? 1600 : 0); this.next(); }, 'alice']]);
  }

  beat_eve_guess() {
    const G = this.L.group, y = this.L.y;
    this.say('eve', this.n === 1
      ? `I copied the locked letter. To open it I need Bob's private key x. I know y = ${y}, so I need the x where ${G.g}ˣ mod ${G.p} = ${y}. The table below lists every x. Find ${y}!`
      : `Now the table has ${(Number(G.order) - 1).toLocaleString()} rows. Find the x where ${G.g}ˣ mod ${G.p} = ${y}. Too many to scan? Press Hint to read a note Bob left lying around.`);
    this.cardEveSees();
    this.powerTable();
    const buttons = [['Check x →', () => this.guess(this.input.value), 'eve']];
    if (this.n === 2) buttons.push(['Let the computer search', () => this.tableSearch(), 'ghost']);
    this.actions(buttons, '');
    this.input.placeholder = 'x = ?';
    this.input.type = 'number';
    this.input.classList.add('x-input');
    this.input.onkeydown = (e) => { if (e.key === 'Enter') this.guess(this.input.value); };
  }

  powerTable() {
    /* Every x with g^x mod p. Clicking a cell copies its x into the box. */
    const G = this.L.group, p = Number(G.p), g = Number(G.g), n = Number(G.order) - 1;
    let v = 1, cells = '';
    for (let x = 1; x <= n; x++) {
      v = (v * g) % p;
      cells += `<button class="pcell" data-x="${x}"><span>x = ${x}</span><b>${v}</b></button>`;
    }
    $('#extra-slot').innerHTML = `<div class="card ptable"><div class="ptable-head"><b>Power table: ${g}ˣ mod ${p}</b>
      <span class="muted small">Look for y = ${this.L.y} on the right of a cell. Click a cell to use its x.</span></div>
      <div class="pgrid ${n > 100 ? 'big' : ''}">${cells}</div></div>`;
    $('#extra-slot').querySelectorAll('.pcell').forEach((c) => {
      c.onclick = () => { if (this.input) { this.input.value = c.dataset.x; this.input.focus(); } };
    });
  }

  guess(value) {
    if (String(value).trim() === '') { this.say('eve', 'Type a value of x first.', 'sad', 'oops'); return; }
    const o = this.act('eve_check_key', [String(value)]);
    if (!o) return;
    if (o.ok) { this.go(this.plan.indexOf('eve_open')); return; }
    const G = this.L.group;
    const cell = $(`.pcell[data-x="${o.value.x}"]`);
    if (cell) cell.classList.add('tried');
    this.say('eve', `Not that one: ${G.g}${supNum(o.value.x)} mod ${G.p} = ${o.value.computed_y}, not ${fmt(this.L.y)}. Look again!`, 'sad', 'oops');
  }

  async tableSearch() {
    /* Optional in Mission 2: walk the power table row by row until g^x = y. */
    const G = this.L.group, p = Number(G.p), g = Number(G.g), y = Number(this.L.y), n = Number(G.order) - 1;
    this.busy(true);
    if (this.input) this.input.disabled = true;
    this.bubble = null; this.drawBubble(false);
    const t0 = performance.now();
    let v = 1, x = 0, prev = null;
    for (x = 1; x <= n; x++) {
      if (!this.alive) return;
      v = (v * g) % p;
      const cell = $(`.pcell[data-x="${x}"]`);
      if (prev) prev.classList.remove('scan');
      if (cell) {
        cell.classList.add('scan'); prev = cell;
        const grid = cell.parentElement;   // scroll inside the table only, never the page
        if (cell.offsetTop + cell.offsetHeight > grid.scrollTop + grid.clientHeight) grid.scrollTop = cell.offsetTop - grid.clientHeight / 2;
      }
      this.setCounter(`Testing x = ${x}`, `of ${n} rows · looking for y = ${y}`, x / n,
        `${g}${supNum(x)} mod ${p} = ${v} ${v === y ? '<b class="hit">✓ match!</b>' : '<span class="miss">✗</span>'}`);
      if (v === y) break;
      await sleep(28);
    }
    const secs = ((performance.now() - t0) / 1000).toFixed(1);
    if (prev) { prev.classList.remove('scan'); prev.classList.add('found'); }
    await sleep(900);
    $('#counter-slot').innerHTML = '';
    if (this.input) { this.input.disabled = false; this.input.value = x; }
    this.searched = { x, secs };
    this.guess(x);
  }

  beat_eve_open() {
    const viaSearch = this.searched ? [['rows tested', `${this.searched.x} in ${this.searched.secs} s`, '']] : [];
    this.say('eve', this.searched
      ? `My computer checked ${this.searched.x} rows in ${this.searched.secs} seconds and found it: x = ${this.L.eve_x}. Now I can open the letter!`
      : `Yes! ${this.L.eve_x} makes the lock number ${fmt(this.L.y)}. So Bob's secret number is ${this.L.eve_x}. Now I can open the letter!`, 'happy', 'good');
    this.cardEveDecrypts(Number(this.L.eve_x), undefined, viaSearch);
    this.actions([['Open the letter →', () => {
      const o = this.act('eve_decrypt');
      if (o && o.ok) {
        this.moods.alice = 'surprised'; this.moods.bob = 'surprised';
        this.cardEveDecrypts(Number(this.L.eve_x), o.value, viaSearch);
        this.say('eve', `I opened it! It says:\n"${o.value}"`, 'happy', 'good');
        this.actions();
      }
    }, 'eve']]);
  }

  beat_eve_search() {
    this.cardEveSees();
    this.say('eve', '65,061 numbers is way too many to test by hand. But my computer can test them all, one after another!');
    this.actions([['Let the computer try →', () => this.search(), 'eve']]);
  }

  async search() {
    const r = JSON.parse(bridge.search_start(SEARCH_CHUNK_VISIBLE));
    if (!r.ok) { this.say('eve', `Oops! ${r.error}`, 'sad', 'oops'); return; }
    this.busy(true);
    this.bubble = null; this.drawBubble(false);
    this.moods.eve = 'surprised'; this.drawActors();
    const total = Number(this.L.group.order) - 1;
    const G = this.L.group, p = Number(G.p), g = Number(G.g), y = Number(this.L.y);
    let step;
    for (;;) {
      if (!this.alive) return;
      step = JSON.parse(bridge.search_step());
      const res = step.result;
      const x = res.found ? Number(res.x) : res.attempts;
      const val = modPowNum(g, x, p);
      const tick = `x = ${x.toLocaleString()} → ${g}${supNum(x)} mod ${p.toLocaleString()} = ${val.toLocaleString()} ${val === y ? '<b class="hit">✓ match!</b>' : '<span class="miss">✗</span>'}`;
      this.setCounter(`Testing key ${res.attempts.toLocaleString()}`, `of ${total.toLocaleString()} possible keys · looking for y = ${y.toLocaleString()}`, res.attempts / total, tick);
      if (step.done) break;
      await sleep(SEARCH_DELAY_MS);
    }
    await sleep(900);
    S = JSON.parse(bridge.state_json());
    const res = step.result;
    const found = this.act('eve_decrypt');
    await sleep(400);
    $('#counter-slot').innerHTML = '';
    this.cardEveDecrypts(Number(res.x), found ? found.value : undefined,
      [['keys tested', res.attempts.toLocaleString(), ''], ['time', res.elapsed_text, ''],
        ...(res.rate ? [['speed', `${Math.round(res.rate).toLocaleString()} keys/s`, '']] : [])]);
    this.say('eve', `Found it! Bob's secret is ${fmt(res.x)}. My computer tested ${res.attempts.toLocaleString()} numbers in just ${res.elapsed_text}.\nThe letter says: "${found ? found.value : '?'}"`, 'happy', 'good');
    this.actions();
  }

  beat_bob_keys() {
    if (this.n !== 4) {
      this.say('bob', 'Bonus mission: the super lock! It mixes ElGamal with AES, a very fast lock for long letters. First, I need fresh keys.');
      this.actions([["Make Bob's keys →", () => {
        const o = this.act('generate_keys', [], 'bob');
        if (!o) return;
        const G5 = this.L.group;
        this.info("Bob's keys", [['p', `${G5.bits.toLocaleString()}-bit prime`, 'public'], ['g', String(G5.g), 'public'],
          ['y = gˣ mod p', fmt(S.level.y), 'public'], ['x · private key', 'hidden', 'secret']]);
        this.say('bob', `Done! My public key is now ${S.level.y_digits} digits long. It is in the card on the left.`, 'happy', 'good');
        this.actions([['Next →', () => this.next(), 'bob']]);
      }, 'bob']]);
      return;
    }
    const G = this.L.group;
    this.info('Real-world parameters', [['p', `${G.bits.toLocaleString()}-bit prime`, 'public'], ['p has', `${G.digits} digits`, 'public'], ['g', String(G.g), 'public'], ['standard', 'RFC 7919 (ffdhe3072)', '']]);
    this.say('bob', `Now we use real-world numbers. p is a ${G.bits.toLocaleString()}-bit prime with ${G.digits} digits, and g = ${G.g}. I'll pick a random private key x of about ${G.bits - 1} bits and compute y = ${G.g}ˣ mod p.`);
    this.actions([["Make Bob's keys →", () => {
      const t0 = performance.now();
      const o = this.act('generate_keys', [], 'bob');
      const ms = performance.now() - t0;
      if (!o) return;
      const L = S.level;
      this.info("Bob's keys", [['p', fmt(G.p), 'public'], ['g', String(G.g), 'public'], ['y = gˣ mod p', fmt(L.y), 'public'], ['x', 'hidden (about 3071 bits)', 'secret'], ['time to make', `${ms.toFixed(0)} ms`, '']]);
      this.say('bob', `Done in ${ms.toFixed(0)} milliseconds. My public key y has ${L.y_digits} digits. Even with numbers this big, computing gˣ mod p is fast for me, because I know x.`, 'happy', 'good');
      this.actions([['Next →', () => this.next(), 'bob']]);
    }, 'bob']]);
  }

  beat_alice_sent() {
    const ct = S.level.ciphertext;
    const [c1, c2] = ct.blocks[0];
    this.info("Alice's ciphertext", [['blocks', `${ct.count} × (c₁, c₂)`, 'sent'], ['c₁ = gᵏ mod p', fmt(c1), 'sent'], ['c₂ = m·yᵏ mod p', fmt(c2), 'sent'], ['k and the mask Z', 'kept secret', 'secret']]);
    this.say('alice', `Sent! I picked a fresh random k and turned my message into ${ct.count === 1 ? 'one pair' : `${ct.count} pairs`} (c₁, c₂). Each number is about ${String(c1).length} digits long. Without Bob's x, it's just noise.`);
    this.actions([['Next →', () => this.next(), 'alice']]);
  }

  beat_alice_types() {
    this.say('alice', "Write a secret message for Bob. I'll lock it with his giant lock and send it!");
    this.actions([['Lock & send →', async () => {
      const o = this.act('alice_encrypt', [this.input.value], 'alice');
      if (!o) return;
      this.busy(true); await this.fly('normal'); this.next();
    }, 'alice']], this.L.secret_message);
  }

  beat_alice_long() {
    const letter = Array.from({ length: 10 }, (_, i) => `Day ${i + 1}: ${this.L.secret_message}`).join('\n\n');
    this.say('alice', `This time I'm sending a long letter: ${letter.length.toLocaleString()} characters! The super lock handles that easily.`);
    this.actions([['Lock & send the letter →', async () => {
      const o = this.act('alice_encrypt', [letter], 'alice');
      if (!o) return;
      this.busy(true); await this.fly('super');
      const ct = S.level.ciphertext;
      this.info('Super-lock ciphertext', [['c₁ = gᵏ mod p', fmt(ct.c1), 'sent'], ['Z = yᵏ mod p', 'kept secret', 'secret'],
        ['AES key = HKDF(Z)', '256 bits, secret', 'secret'], ['cipher', 'AES-256-GCM', ''],
        ['ciphertext', `${ct.length.toLocaleString()} bytes`, 'sent'], ['seal (GCM tag)', '16 bytes', 'sent']]);
      await sleep(1600);
      this.next();
    }, 'alice']]);
  }

  beat_bob_opens() {
    this.say('bob', this.n === 4
      ? 'A message for me! I rebuild the mask with my private key, Z = c₁ˣ mod p, then remove it: m = c₂ × Z⁻¹ mod p.'
      : "A letter for me! I'll open it with my secret number.");
    this.actions([['Bob opens it →', () => {
      const t0 = performance.now();
      const o = this.act('bob_decrypt', [], 'bob');
      const ms = performance.now() - t0;
      if (!o) return;
      let first = (o.value || '').split('\n')[0];
      if (first.length > 60) first = `${first.slice(0, 60)}…`;
      if (this.n === 5) this.info('Bob opens the super lock', [['Z = c₁ˣ mod p', 'rebuilt with x', 'secret'],
        ['AES key = HKDF(Z)', 'same key as Alice', 'secret'], ['seal check', 'valid ✓', 'result'], ['message', `"${first}"`, 'result']]);
      if (this.n === 4) this.info('Bob decrypts', [['Z = c₁ˣ mod p', 'rebuilt with x', 'secret'], ['m = c₂·Z⁻¹ mod p', `"${first}"`, 'result'], ['time', `${ms.toFixed(0)} ms`, '']]);
      this.say('bob', this.n === 4 ? `It took me ${ms.toFixed(0)} milliseconds. The message is:\n"${first}"` : `I can read it:\n"${first}"`, 'happy', 'good');
      this.actions([['Next →', () => this.next(), 'bob']]);
    }, 'bob']]);
  }

  beat_eve_attack() {
    this.say('eve', `Same attack as in Computer Power: try x = 1, 2, 3, … until ${this.L.group.g}ˣ mod p equals Bob's y. Let's see how far my computer gets.`);
    this.actions([['Start the brute force →', () => this.bigSearch(), 'eve']]);
  }

  async bigSearch() {
    /* A real brute force on the 3072-bit group, run in this browser for a few
       seconds to measure Eve's speed. Then the engine turns that speed into
       an estimate for the whole key space. */
    this.busy(true);
    this.bubble = null; this.drawBubble(false);
    this.moods.eve = 'surprised'; this.drawActors();
    const G = this.L.group, p = BigInt(G.p), g = BigInt(G.g), y = BigInt(S.level.y);
    let cur = 1n, x = 0;
    const t0 = performance.now(), RUN_MS = 7000;
    while (performance.now() - t0 < RUN_MS) {
      if (!this.alive) return;
      const sliceEnd = performance.now() + 30;
      while (performance.now() < sliceEnd) {
        for (let i = 0; i < 200; i++) { x += 1; cur = (cur * g) % p; if (cur === y) break; }
      }
      const secs = (performance.now() - t0) / 1000;
      const digits = String(cur);
      this.setCounter(`Tried ${x.toLocaleString()} keys`, `in ${secs.toFixed(1)} s · out of about 10⁹²⁴ possible keys`, 0,
        `x = ${x.toLocaleString()} → ${digits.slice(0, 10)}…${digits.slice(-10)} <span class="miss">✗ not y</span>`);
      await sleep(0);
    }
    const secs = (performance.now() - t0) / 1000;
    const rate = x / secs;
    const o = this.act('show_estimate', [rate]);
    await sleep(600);
    $('#counter-slot').innerHTML = '';
    if (!o) return;
    const est = o.value;
    const fraction = Math.log10(x) - est.log10_seconds - Math.log10(rate);
    this.info("Eve's attack", [['keys tried', x.toLocaleString(), ''], ['speed', `${Math.round(rate).toLocaleString()} keys/s`, ''], ['keys to try', est.keys, 'secret'], ['time needed', est.duration, 'secret'], ['share checked', `about 10${supNum(Math.round(fraction))}`, '']]);
    this.say('eve', `I tried ${x.toLocaleString()} keys in ${secs.toFixed(0)} seconds, about ${Math.round(rate).toLocaleString()} per second. At this speed, trying them all would take ${est.duration}. The universe is only about 14 billion years old. Brute force is hopeless.`, 'surprised', 'oops');
    this.actions();
  }

  beat_eve_estimate() {
    this.say('eve', 'Can my computer test every secret number, like in Computer Power?');
    this.actions([['Let the computer try →', () => {
      const o = this.act('show_estimate');
      if (!o) return;
      const est = o.value;
      this.say('eve', `No way! There are about ${est.keys} secret numbers. Even testing a trillion every second would take ${est.duration}. The universe is only about 14 billion years old!`, 'surprised', 'oops');
      this.actions();
    }, 'eve']]);
  }

  beat_eve_tamper() {
    this.say('eve', "I can't open the super lock... but I can sneak in and change one letter while it travels. Hehe!");
    this.actions([['Change one letter →', async () => {
      const o = this.act('tamper', [0]);
      if (!o) return;
      this.busy(true); await this.fly('tamper');
      const ct = S.level.ciphertext;
      this.info('Eve changes the letter', [['first bytes', ct.bytes.slice(0, 6).join(' '), 'sent'],
        ['changed byte', `#${(ct.changed[0] ?? 0) + 1}`, 'secret'], ['c₁', 'untouched', 'sent'], ['seal (GCM tag)', 'not updated', 'secret']]);
      await sleep(1400);
      this.next();
    }, 'eve']]);
  }

  beat_bob_rejects() {
    this.say('bob', 'Another letter for me? Let me open it.');
    this.actions([['Bob opens it →', () => {
      const o = this.act('bob_decrypt', [], 'bob');
      if (!o) return;
      if (o.ok) { this.say('bob', `I can read it: "${o.value.slice(0, 60)}"`, 'happy', 'good'); this.actions(); return; }
      this.moods.eve = 'sad';
      this.info('Bob checks the seal', [['AES key = HKDF(c₁ˣ)', 'rebuilt', 'secret'], ['GCM tag', 'does not match ✗', 'secret'],
        ['result', 'letter rejected', 'secret']]);
      this.say('bob', 'Someone changed this letter! The seal is broken, so I will not trust it. Nice try, Eve!', 'sad', 'oops');
      this.actions();
    }, 'bob']]);
  }

  // ---- winning -----------------------------------------------------------
  celebrate() {
    if (this.won) return;
    this.won = true;
    const n = this.n;
    const nextN = n < 5 ? n + 1 : null;
    const canNext = nextN && S.unlocked.includes(nextN) && !(nextN === 5 && !S.have_hybrid);
    const stars = starsFor(S.level.points);
    $('#win-slot').innerHTML = `<div class="win-overlay"><div class="win-card">
      <div class="win-check"><svg width="28" height="28" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#059669" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
      <h2>Mission complete</h2>${starsSVG(stars)}<p>${esc(LESSONS[n])}</p>
      <div class="row">${canNext ? `<a class="btn btn-good" href="#/mission/${nextN}">${nextN === 5 ? 'Bonus mission' : 'Next mission'} →</a>`
        : '<a class="btn btn-good" href="#/results">See your results →</a>'}
        <a class="btn btn-ghost" href="#/missions">Missions</a></div></div></div>`;
    this.actions([]);
    $('#actions').innerHTML = '';
  }
}

// ---------------------------------------------------------------------------
// Results: stars and a key size vs. time chart
// ---------------------------------------------------------------------------
function renderResults(view) {
  const data = JSON.parse(bridge.summary());
  const total = Object.values(S.records).reduce((n, r) => n + (r ? starsFor(r.points) : 0), 0);
  const rate = data.rate;
  const rateText = rate >= 1e12 ? 'a trillion' : rate >= 1e6 ? `${(rate / 1e6).toFixed(1)} million` : Math.round(rate).toLocaleString();
  view.innerHTML = `<div class="page-head"><div><p class="kicker">Your results</p><h1>You collected ${total} of 15 stars</h1></div>
      <div class="head-actions"><a class="btn btn-ghost" href="#/missions">Missions</a><button class="btn btn-ghost" id="play-again">Play again</button></div></div>
    <div class="results-grid">
      <div class="card"><h3>How long would Eve need to try every key?</h3>
        <p class="muted small">At ${rateText} tries per second${data.measured ? ', the speed this browser measured in Mission 3' : ', much faster than a laptop'}. The time axis is a log scale.</p>
        <div class="chart" id="chart"></div></div>
      <div class="card"><h3>What Eve learned</h3><div id="takeaways"></div></div>
    </div>`;
  $('#takeaways').innerHTML = [1, 2, 3, 4, 5].map((n) => {
    const r = S.records[n];
    return `<div class="takeaway">${starsSVG(r ? starsFor(r.points) : 0)}<div><h4>${TITLES[n]}</h4><p>${LESSONS[n]}</p></div></div>`;
  }).join('');
  $('#play-again').onclick = () => { call('reset_game'); if (presenter) call('unlock_all'); location.hash = '#/missions'; };
  drawChart($('#chart'), data);
  return null;
}

function drawChart(box, data) {
  const rows = data.rows.slice(0, 4);
  const W = 760, H = 380, left = 150, right = 24, top = 34, bottom = 40;
  const vals = rows.map((r) => r.estimate.log10_seconds);
  const lo = Math.min(-1, Math.floor(Math.min(...vals.slice(0, 3))) - 1);
  const age = data.age_universe_log10_seconds, hi = age + 2.5;
  const sx = (v) => left + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (W - left - right);
  const ticks = [[-9, '1 ns'], [-6, '1 µs'], [-3, '1 ms'], [0, '1 s'], [Math.log10(3600), '1 hour'],
    [Math.log10(31557600), '1 year'], [Math.log10(31557600e6), '1M years']];
  const band = (H - top - bottom) / rows.length, thick = Math.min(24, band * 0.42);
  const nice = (v) => {
    if (v < -9) return 'under 1 ns';
    if (v < -6) return `${Math.round(10 ** (v + 9))} ns`;
    if (v < -3) return `${Math.round(10 ** (v + 6))} µs`;
    if (v < 0) return `${(10 ** (v + 3)).toFixed(1)} ms`;
    return null;
  };
  let svg = `<svg viewBox="0 0 ${W} ${H}" font-family="Inter, Segoe UI, sans-serif">`;
  ticks.forEach(([v, t]) => {
    if (v < lo || v > hi) return;
    svg += `<line x1="${sx(v)}" x2="${sx(v)}" y1="${top}" y2="${H - bottom}" stroke="#EEF0F4"/>
      <text x="${sx(v)}" y="${H - bottom + 18}" font-size="11" fill="#6B7285" text-anchor="middle">${t}</text>`;
  });
  const xa = sx(age);
  svg += `<line x1="${xa}" x2="${xa}" y1="${top - 10}" y2="${H - bottom}" stroke="#D97706" stroke-width="1.5" stroke-dasharray="5 4"/>
    <text x="${xa - 6}" y="${top - 14}" font-size="11" fill="#D97706" text-anchor="end">age of the universe</text>`;
  rows.forEach((r, i) => {
    const yc = top + band * (i + 0.5), v = vals[i], broken = v > hi;
    const end = broken ? W - right : Math.max(sx(v), left + 8);
    svg += `<text x="${left - 12}" y="${yc - 3}" font-size="13" font-weight="600" fill="#1F2433" text-anchor="end">${TITLES[r.number]}</text>
      <text x="${left - 12}" y="${yc + 13}" font-size="11" fill="#6B7285" text-anchor="end">${r.bits.toLocaleString()}-bit prime</text>
      <rect x="${left}" y="${yc - thick / 2}" width="0" height="${thick}" rx="6" fill="${broken ? '#E11D48' : '#4F46E5'}">
        <animate attributeName="width" from="0" to="${end - left}" dur="${0.6 + i * 0.15}s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1"/></rect>`;
    const label = nice(v) || r.estimate.duration;
    if (broken) {
      svg += `<path d="M${W - right - 40},${yc + thick / 2 + 3} l9,${-thick - 6} M${W - right - 30},${yc + thick / 2 + 3} l9,${-thick - 6}" stroke="#fff" stroke-width="4"/>
        <text x="${W - right}" y="${yc - thick / 2 - 8}" font-size="13" font-weight="700" fill="#1F2433" text-anchor="end">${esc(label)} (bar cut off)</text>`;
    } else {
      svg += `<text x="${end + 8}" y="${yc + 4}" font-size="13" fill="#1F2433">${esc(label)}</text>`;
    }
  });
  box.innerHTML = `${svg}</svg>`;
}

// ---------------------------------------------------------------------------
// Share (QR code) and presenter mode
// ---------------------------------------------------------------------------
function shareURL() { return `${location.origin}${location.pathname}`; }

function openShare() {
  const url = shareURL();
  const qr = window.qrcode(0, 'M');
  qr.addData(url);
  qr.make();
  $('#qr').innerHTML = qr.createSvgTag({ cellSize: 8, margin: 0, scalable: true });
  $('#share-url').textContent = url;
  $('#share-modal').hidden = false;
}

function paintPresenter() {
  const b = $('#presenter-toggle');
  b.classList.toggle('on', presenter);
  b.textContent = presenter ? 'Presenter mode: on' : 'Presenter mode';
}

$('#share-btn').addEventListener('click', openShare);
$('#share-modal').addEventListener('click', (e) => {
  if (e.target.id === 'share-modal' || e.target.hasAttribute('data-close')) $('#share-modal').hidden = true;
});
$('#copy-url').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(shareURL()); toast('Link copied'); } catch { toast(shareURL()); }
});
$('#presenter-toggle').addEventListener('click', () => {
  if (!bridge) return;
  presenter = !presenter;
  if (presenter) call('unlock_all'); else call('reset_game');
  paintPresenter();
  toast(presenter ? 'Presenter mode: every mission is unlocked' : 'Presenter mode off: progress reset');
  route();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') $('#share-modal').hidden = true;
});

boot();

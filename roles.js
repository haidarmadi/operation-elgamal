/* Operation ElGamal - Alice's and Bob's missions.
 *
 * Loaded after app.js. Each mission is a short story on the same stage as
 * Eve's missions: one speech bubble and one set of buttons at a time. On the
 * small clock (p = 23, g = 5) the player works out each step by picking one of
 * four answers; a wrong answer explains the mistake, and "Show me how" works
 * the step out (it costs a star). The right answers come from the group's
 * Python code through role_bridge.py, so the page never does the cryptography
 * itself.
 */
'use strict';

const TOY = { p: 23, g: 5 };
const CODE_BOOK = { 3: 'Meet at the park', 9: 'Meet at 9pm', 12: 'Bring snacks', 15: 'The password is TACO' };
const REAL_LETTERS = ['See you at the demo!', 'The cake is in the fridge.', 'Operation ElGamal is go.'];

const ROLE_MISSIONS = {
  alice: [
    { title: 'Lock a message', blurb: "Lock a secret for Bob with his public key, step by step.", tag: 'p = 23 clock',
      plan: ['a_pick', 'a_c1', 'a_z', 'a_c2', 'a_send', 'a_read'],
      lesson: "You locked a message with Bob's public key: c₁ = gᵏ and c₂ = m × yᵏ. Only Bob's private key rebuilds the mask, so Eve's copy is just two numbers." },
    { title: 'Never the same twice', blurb: 'Send the same message twice. Why does it look different?', tag: 'p = 23 clock',
      plan: ['t_first', 't_second', 't_why', 't_open'],
      lesson: 'ElGamal picks a fresh random k for every letter, so the same message never looks the same twice. Eve cannot even spot repeats.' },
    { title: 'A real letter', blurb: "Type any message and lock it with Bob's real 3072-bit key.", tag: '3072-bit prime',
      plan: ['r_type', 'r_open'],
      lesson: 'Real ElGamal works exactly like the small clock, only with 925-digit numbers. Locking and opening take a moment; breaking it would take forever.' },
  ],
  bob: [
    { title: 'Make your keys', blurb: 'Pick a private key x and work out your public key y.', tag: 'p = 23 clock',
      plan: ['k_pick', 'k_y', 'k_publish'],
      lesson: 'Your private key x is a secret number and your public key is y = gˣ mod p. Going from x to y is easy; going back from y to x is the hard part.' },
    { title: 'Open a letter', blurb: "Unlock Alice's letter with your private key, step by step.", tag: 'p = 23 clock',
      plan: ['o_recv', 'o_z', 'o_inv', 'o_m', 'o_read'],
      lesson: 'You rebuilt the mask with Z = c₁ˣ and removed it with Z⁻¹. Alice never sent Z, and you never learned her k.' },
    { title: 'Real-size keys', blurb: 'Make real 3072-bit keys and open a letter with them.', tag: '3072-bit prime',
      plan: ['b_keys', 'b_recv', 'b_open'],
      lesson: 'With real 3072-bit keys, making keys and opening letters still takes only a moment, because you know x. Eve, who does not, has no chance.' },
  ],
};

const roleProgress = { alice: {}, bob: {} };   // best stars per mission (this visit only, like Eve's)
const bobKeys = { x: 6, y: 8 };                // Bob's small-clock keys; "Make your keys" changes them

function resetRoleProgress() {
  roleProgress.alice = {};
  roleProgress.bob = {};
  bobKeys.x = 6; bobKeys.y = 8;
}

function roleUnlocked(role, n) {
  const list = ROLE_MISSIONS[role];
  if (!list || !(n >= 1 && n <= list.length)) return false;
  return presenter || n === 1 || roleProgress[role][n - 1] !== undefined;
}

function roleMissionList(role) {
  /* Cards for the mission map (same shape as Eve's, see missionList in app.js). */
  return ROLE_MISSIONS[role].map((M, i) => {
    const n = i + 1, got = roleProgress[role][n];
    return { num: String(n), kicker: `Mission ${n}`, title: M.title, blurb: M.blurb, tag: M.tag,
      unlocked: roleUnlocked(role, n), won: got !== undefined, stars: got || 0,
      href: `#/play/${role}/${n}`, locked: 'Win the mission before' };
  });
}

function roleTakeaways(role) {
  return ROLE_MISSIONS[role].map((M, i) => ({ stars: roleProgress[role][i + 1] || 0, title: M.title, lesson: M.lesson }));
}

// ---------------------------------------------------------------------------
// Small helpers
// ---------------------------------------------------------------------------
function rb(fn, ...args) {
  /* Call role_bridge.py. Returns its JSON answer as an object. */
  return JSON.parse(roleBridge[fn](...args));
}
const randInt = (lo, hi) => lo + Math.floor(Math.random() * (hi - lo + 1));
const pickOne = (list) => list[Math.floor(Math.random() * list.length)];
function shuffle(list) {
  const a = [...list];
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

const shortNum = (s) => (String(s).length > 14 ? `${String(s).slice(0, 6)}…${String(s).slice(-6)}` : String(s));

function powWork(b, e, p) {
  /* "5¹ = 5 · 5² = 5 × 5 = 25 → 2 · 5³ = 2 × 5 = 10": one press at a time, keeping the remainder. */
  const parts = [`${b}¹ = ${b % p}`];
  let r = b % p;
  for (let i = 2; i <= e; i++) {
    const prod = r * b;
    parts.push(`${b}${supNum(i)} = ${r} × ${b} = ${prod}${prod >= p ? ` → ${prod % p}` : ''}`);
    r = prod % p;
  }
  return `${parts.join(' · ')}. (→ means "mod ${p}": divide by ${p} and keep the remainder.)`;
}

function mulWork(a, b, p) {
  const prod = a * b;
  return prod < p ? `${a} × ${b} = ${prod}.`
    : `${a} × ${b} = ${prod}, and ${prod} = ${Math.floor(prod / p)} × ${p} + ${prod % p}, so ${prod} mod ${p} = ${prod % p}.`;
}

function inverseWork(z, p) {
  const parts = [];
  for (let i = 1; i < p; i++) {
    const r = (z * i) % p;
    parts.push(`${z} × ${i} → ${r}${r === 1 ? ' ✓' : ''}`);
    if (r === 1) break;
  }
  return `Try ${z} × 1, ${z} × 2, … until the clock shows 1: ${parts.join(' · ')}.`;
}

// ---------------------------------------------------------------------------
// One of Alice's or Bob's missions
// ---------------------------------------------------------------------------
class RoleScreen extends StageScreen {
  constructor(view, role, n) {
    super(view);
    this.role = role;
    this.n = n;
    this.M = ROLE_MISSIONS[role][n - 1];
    this.plan = this.M.plan;
    this.helps = 0;        // "Show me how" presses; each costs a star
    this.how = null;       // worked answer for the question on screen
    this.done = false;
    this.v = {};           // this mission's numbers
    const count = ROLE_MISSIONS[role].length;
    this.buildStage(`${NAMES[role]} · Mission ${n} of ${count}`, this.M.title, `#/missions/${role}`);
    $('#layout').classList.add('side');      // number card beside the stage, so long questions never cover it
    $('#hint-btn').onclick = () => this.showHow();
    this.refresh();
    this.go(0);
  }

  tagFor(who) { return who === this.role ? `${NAMES[who]} · you` : NAMES[who]; }
  finished() { return this.done; }
  stars() { return Math.max(1, 3 - this.helps); }

  refresh() {
    $('#stars-now').innerHTML = starsSVG(this.stars());
    const hb = $('#hint-btn');
    hb.textContent = 'Show me how';
    hb.title = 'Works out this step for you (costs a star)';
    hb.hidden = !this.how;
  }

  go(i) { this.how = null; super.go(i); this.refresh(); }

  finish(who, text, mood = 'happy', tone = 'good') {
    /* Last bubble of the mission; the main button becomes "Finish the mission". */
    this.done = true;
    this.how = null;
    this.say(who, text, mood, tone);
    this.actions();
    this.refresh();
  }

  async working(button, label) {
    /* Python runs on the page's own thread: show a label and let the browser paint first. */
    this.busy(true);
    if (button) button.textContent = label;
    await sleep(40);
  }

  // ---- questions -----------------------------------------------------
  showHow() {
    if (!this.how) return;
    if (!this.howUsed) { this.howUsed = true; this.helps += 1; }
    $('#hint-slot').innerHTML = `<div class="hint-banner">How: ${esc(this.how)} <span class="muted">(costs a star)</span></div>`;
    this.refresh();
  }

  ask({ who, text, q, choices, how, right }) {
    /* choices: [{label, ok, why}]. Shows the question in the bubble and the choices as buttons. */
    this.how = how;
    this.howUsed = false;
    this.say(who, text);
    this.actions(shuffle(choices).map((c) => [c.label, (b) => {
      if (c.ok) {
        this.how = null;
        $('#hint-slot').innerHTML = '';
        this.buttons.forEach((x) => { x.disabled = x !== b; });
        b.classList.add('right');
        this.say(who, right, 'happy', 'good');
        this.refresh();
        setTimeout(() => { if (this.alive) this.actions([['Next →', () => this.next(), this.role]]); }, 700);
      } else {
        b.disabled = true;
        b.classList.add('tried');
        const lead = /^\d+$/.test(c.label) ? `Not ${c.label}.` : 'Not quite.';
        this.say(who, `${lead} ${c.why}\n\nTry again: ${q}`, 'sad', 'oops');
      }
    }, `${this.role} choice${/^\d+$/.test(c.label) ? ' num' : ''}`]), null, 'wrap');
  }

  askNumber({ answer, traps, other, ...rest }) {
    /* Four numbers: the answer, then the most useful "classic mistakes", then near misses. */
    const choices = [{ label: String(answer), ok: true }];
    const seen = new Set([answer]);
    const add = (v, why) => {
      if (choices.length >= 4 || !Number.isInteger(v) || v < 0 || seen.has(v)) return;
      seen.add(v);
      choices.push({ label: String(v), ok: false, why: why || other(v) });
    };
    traps.forEach(([v, why]) => add(v, why));
    for (let d = 1; choices.length < 4; d++) { add(answer + d); add(answer - d); }
    this.ask({ ...rest, choices });
  }

  // ---- the number card ---------------------------------------------
  card(title, rows) {
    /* rows: [label, value or undefined, kind]. Unknown values show as "?". */
    this.info(title, rows.map(([l, v, k]) => [l, v === undefined || v === null ? '?' : String(v), v === undefined ? '' : k]));
  }

  cardAlice() {
    const v = this.v;
    this.card("Alice's numbers", [['p · clock size', TOY.p, 'public'], ['g', TOY.g, 'public'], ["y · Bob's padlock", v.y, 'public'],
      ['m · message', v.m === undefined ? undefined : `${v.m} (${CODE_BOOK[v.m]})`, 'secret'], ['k · random', v.k, 'secret'],
      ['c₁ = gᵏ mod p', v.c1Shown ? v.c1 : undefined, 'sent'], ['Z = yᵏ mod p · mask', v.zShown ? v.z : undefined, 'secret'],
      ['c₂ = m·Z mod p', v.c2Shown ? v.c2 : undefined, 'sent']]);
  }

  cardBob() {
    const v = this.v;
    this.card("Bob's numbers", [['p · clock size', TOY.p, 'public'], ['g', TOY.g, 'public'], ['x · private key', v.x, 'secret'],
      ['y = gˣ mod p', v.yShown ? v.y : undefined, 'public'],
      ...(this.n === 2 ? [['c₁ · received', v.arrived ? v.c1 : undefined, 'sent'], ['c₂ · received', v.arrived ? v.c2 : undefined, 'sent'],
        ['Z = c₁ˣ mod p', v.zShown ? v.z : undefined, 'secret'], ['Z⁻¹ · undo number', v.invShown ? v.zInv : undefined, 'secret'],
        ['m = c₂·Z⁻¹ mod p', v.mShown ? `${v.m} (${CODE_BOOK[v.m]})` : undefined, 'result']] : [])]);
  }

  cardReal(extra = []) {
    const K = this.v.keys;
    this.card("Bob's real keys", [['p · prime', `${K.bits.toLocaleString()} bits`, 'public'], ['p has', `${K.p_digits} digits`, 'public'],
      ['g', K.g, 'public'], [`y · ${K.y_digits} digits`, shortNum(K.y), 'public'], ['x · private key', 'secret', 'secret'], ...extra]);
  }

  // ======================================================================
  // Alice 1: Lock a message
  // ======================================================================
  beat_a_pick() {
    this.v = { y: bobKeys.y };
    this.cardAlice();
    this.say('alice', `Hi, I'm Alice! Bob's padlock is public: p = 23, g = 5 and y = ${bobKeys.y}. In ElGamal a message is a number, so Bob and I share a code book. Which message should I lock for him?`);
    this.actions(Object.entries(CODE_BOOK).map(([m, text]) => [`${m} · ${text}`, () => {
      const v = this.v;
      v.m = Number(m);
      v.k = randInt(2, 9);
      Object.assign(v, rb('toy_encrypt', v.y, v.m, v.k));             // c1, c2 from encryption.py
      v.z = rb('toy_decrypt', bobKeys.x, v.c1, v.c2).z;               // the mask, from key_generation.py
      this.next();
    }, 'alice']), null, 'wrap');
  }

  beat_a_c1() {
    const { g, p } = TOY, { k, y, c1 } = this.v;
    this.cardAlice();
    this.askNumber({
      who: 'alice', answer: c1,
      text: `I'll lock m = ${this.v.m}. First I roll a secret random number, just for this letter: k = ${k}.\nNow the hint for Bob: c₁ = gᵏ mod p = ${g}${supNum(k)} mod ${p}. What is c₁?`,
      q: `c₁ = ${g}${supNum(k)} mod ${p} = ?`,
      traps: [[modPowNum(y, k, p), `That's yᵏ, the secret mask. The hint c₁ uses g = ${g}, not Bob's y.`],
        [g ** k >= p ? g ** k : -1, `That's ${g}${supNum(k)} before the mod. On a ${p}-hour clock, keep only the remainder after dividing by ${p}.`],
        [(g * k) % p, `That's g × k. ElGamal uses a power: multiply ${g} by itself ${k} times.`],
        [modPowNum(k, g, p), `That's k to the power g. It goes the other way: g to the power k.`]],
      other: (v) => `${g}${supNum(k)} mod ${p} is not ${v}. Work it out one press at a time.`,
      how: `${powWork(g, k, p)} So c₁ = ${c1}.`,
      right: `Yes! c₁ = ${c1}. That's the hint I'll send to Bob.`,
    });
  }

  beat_a_z() {
    const { p } = TOY, { k, y, z, c1 } = this.v;
    this.v.c1Shown = true;
    this.cardAlice();
    this.askNumber({
      who: 'alice', answer: z,
      text: `Next, my secret mask, made with Bob's padlock: Z = yᵏ mod p = ${y}${supNum(k)} mod ${p}. I will never send Z. What is it?`,
      q: `Z = ${y}${supNum(k)} mod ${p} = ?`,
      traps: [[c1, `That's gᵏ, the hint c₁. The mask uses Bob's y = ${y} instead of g.`],
        [y ** k >= p && y ** k < 1e9 ? y ** k : -1, `That's ${y}${supNum(k)} before the mod. Keep only the remainder after dividing by ${p}.`],
        [(y * k) % p, `That's y × k. Raise y to the power k instead.`]],
      other: (v) => `${y}${supNum(k)} mod ${p} is not ${v}. Work it out one step at a time.`,
      how: `${powWork(y, k, p)} So Z = ${z}.`,
      right: `Yes! Z = ${z}. Only Bob can rebuild this mask, with his private key.`,
    });
  }

  beat_a_c2() {
    const { p } = TOY, { m, z, c1, c2 } = this.v;
    this.v.zShown = true;
    this.cardAlice();
    this.askNumber({
      who: 'alice', answer: c2,
      text: `Now I hide my message behind the mask: c₂ = m × Z mod p = ${m} × ${z} mod ${p}. What is c₂?`,
      q: `c₂ = ${m} × ${z} mod ${p} = ?`,
      traps: [[m, `That's m itself, not locked at all. Anyone could read it!`],
        [(m + z) % p, `That's m + Z. Alice multiplies by the mask.`],
        [m * z >= p ? m * z : -1, `That's ${m} × ${z} before the mod. Keep only the remainder after dividing by ${p}.`],
        [(m * c1) % p, `That uses the hint c₁. The message hides behind the mask Z.`]],
      other: (v) => `${m} × ${z} mod ${p} is not ${v}.`,
      how: `${mulWork(m, z, p)} So c₂ = ${c2}.`,
      right: `Yes! c₂ = ${c2}. My message is locked.`,
    });
  }

  beat_a_send() {
    const { c1, c2 } = this.v;
    this.v.c2Shown = true;
    this.cardAlice();
    this.say('alice', `My letter is (c₁, c₂) = (${c1}, ${c2}). k and Z stay with me. Off it goes!`);
    this.actions([['Send it to Bob →', async () => { this.busy(true); await this.fly('normal'); this.next(); }, 'alice']]);
  }

  beat_a_read() {
    const { c1, c2 } = this.v;
    const d = rb('toy_decrypt', bobKeys.x, c1, c2);                  // Bob opens it with decryption.py
    this.moods.eve = 'sad';
    this.finish('bob', `Got it! I rebuilt your mask with my private key and found m = ${d.m}: "${CODE_BOOK[d.m]}". Thanks, Alice! Eve only copied (${c1}, ${c2}), two numbers she can't open.`);
  }

  // ======================================================================
  // Alice 2: Never the same twice
  // ======================================================================
  sendSame(k) {
    const e = rb('toy_encrypt', bobKeys.y, 9, k);
    return { k, c1: e.c1, c2: e.c2 };
  }

  cardTwice() {
    const [a, b] = [this.v.first, this.v.second];
    this.card('Two letters, same message', [["y · Bob's padlock", bobKeys.y, 'public'], ['m · message', '9 (Meet at 9pm)', 'secret'],
      ['letter 1: k', a && a.k, 'secret'], ['letter 1: (c₁, c₂)', a && `(${a.c1}, ${a.c2})`, 'sent'],
      ['letter 2: k', b && b.k, 'secret'], ['letter 2: (c₁, c₂)', b && `(${b.c1}, ${b.c2})`, 'sent']]);
  }

  beat_t_first() {
    this.v = {};
    this.cardTwice();
    this.say('alice', `Let's try something. I'll send Bob the same message twice: m = 9, "Meet at 9pm". This time the computer does the math for me.`);
    this.actions([['Lock & send it →', async () => {
      this.v.first = this.sendSame(randInt(2, 9));
      this.busy(true); await this.fly('normal'); this.cardTwice(); this.next();
    }, 'alice']]);
  }

  beat_t_second() {
    const a = this.v.first;
    this.say('alice', `Letter 1 was (${a.c1}, ${a.c2}). Now the very same message again.`);
    this.actions([['Lock & send it again →', async () => {
      let k;
      do { k = randInt(2, 9); } while (k === a.k);
      this.v.second = this.sendSame(k);
      this.busy(true); await this.fly('normal'); this.cardTwice(); this.next();
    }, 'alice']]);
  }

  beat_t_why() {
    const a = this.v.first, b = this.v.second;
    this.moods.eve = 'surprised';
    this.ask({
      who: 'eve',
      text: `Huh? I copied (${a.c1}, ${a.c2}) and then (${b.c1}, ${b.c2}). If it's the same message, why do the two letters look different?`,
      q: 'why do the two letters look different?',
      choices: [{ label: 'Alice rolled a new random k', ok: true },
        { label: 'Bob changed his keys', why: `Bob's padlock was y = ${bobKeys.y} both times.` },
        { label: 'Alice changed the message', why: 'Both letters say m = 9. Bob can check.' },
        { label: "Eve's copy is broken", why: "Eve's copies are perfect. Something in Alice's recipe changed." }],
      how: `c₁ = gᵏ and c₂ = m × yᵏ both depend on k. Letter 1 used k = ${a.k} and letter 2 used k = ${b.k}, so both numbers changed even though m stayed 9.`,
      right: `Right: a fresh random k every time (k = ${a.k}, then k = ${b.k}). That's why ElGamal is called randomized.`,
    });
  }

  beat_t_open() {
    const a = this.v.first, b = this.v.second;
    const m1 = rb('toy_decrypt', bobKeys.x, a.c1, a.c2).m, m2 = rb('toy_decrypt', bobKeys.x, b.c1, b.c2).m;
    this.moods.eve = 'sad';
    this.card('Bob opens both letters', [['letter 1', `(${a.c1}, ${a.c2}) → m = ${m1}`, 'result'], ['letter 2', `(${b.c1}, ${b.c2}) → m = ${m2}`, 'result']]);
    this.finish('bob', `Both letters open to m = ${m1} for me: "${CODE_BOOK[m1]}". Eve can't even tell that they say the same thing.`);
  }

  // ======================================================================
  // Alice 3: A real letter
  // ======================================================================
  beat_r_type() {
    this.v = { keys: rb('real_keys') };                              // Bob's real key pair
    const K = this.v.keys;
    this.cardReal();
    this.say('alice', `Bob now uses a real-size key: p is a ${K.bits.toLocaleString()}-bit prime with ${K.p_digits} digits, and his padlock y is just as long. Type any message and I'll lock it with the group's encryption code.`);
    this.actions([['Lock & send →', async (b) => {
      const text = this.input.value.trim();
      if (!text) { this.say('alice', 'Type a message first!', 'sad', 'oops'); return; }
      await this.working(b, 'Locking…');
      const e = rb('real_encrypt', text);
      this.v.sent = e;
      this.cardReal([['pairs (c₁, c₂)', e.count, 'sent'], [`c₁ · ${e.digits} digits`, shortNum(e.c1), 'sent'], ['time to lock', `${Math.round(e.ms)} ms`, '']]);
      await this.fly('normal');
      this.next();
    }, 'alice']], pickOne(REAL_LETTERS));
  }

  beat_r_open() {
    const e = this.v.sent;
    this.say('bob', `A letter for me: ${e.count === 1 ? 'one pair' : `${e.count} pairs`} (c₁, c₂) of ${e.digits}-digit numbers. Let me open it with my private key.`);
    this.actions([['Bob opens it →', async (b) => {
      await this.working(b, 'Opening…');
      const d = rb('real_decrypt');
      this.moods.eve = 'sad';
      this.cardReal([['message', `"${d.text}"`, 'result'], ['time to open', `${Math.round(d.ms)} ms`, '']]);
      this.finish('bob', `It says: "${d.text}". Opening it took ${Math.round(d.ms)} ms, because I know x. Eve would need longer than the age of the universe.`);
    }, 'bob']]);
  }

  // ======================================================================
  // Bob 1: Make your keys
  // ======================================================================
  beat_k_pick() {
    this.v = {};
    this.cardBob();
    this.say('bob', "Hi, I'm Bob! Everyone shares the same clock: p = 23 and g = 5. First I need my private key x: a secret number only I know. Pick one for me!");
    const pick = (x) => { this.v.x = x; this.v.y = rb('toy_keys', x).y; this.next(); };   // y from key_generation.py
    this.actions([...[2, 3, 4, 5, 6, 7, 8, 9].map((x) => [`x = ${x}`, () => pick(x), 'bob choice']),
      ['Surprise me', () => pick(randInt(2, 9)), 'ghost']], null, 'wrap');
  }

  beat_k_y() {
    const { g, p } = TOY, { x, y } = this.v;
    this.cardBob();
    this.askNumber({
      who: 'bob', answer: y,
      text: `x = ${x}, and I'll never tell anyone. Now my public key: y = gˣ mod p = ${g}${supNum(x)} mod ${p}. What is y?`,
      q: `y = ${g}${supNum(x)} mod ${p} = ?`,
      traps: [[x, `That's x, your secret! Publishing it would give your key away.`],
        [g ** x >= p ? g ** x : -1, `That's ${g}${supNum(x)} before the mod. Keep only the remainder after dividing by ${p}.`],
        [(g * x) % p, `That's g × x. Raise g to the power x instead.`],
        [modPowNum(x, g, p), `That's x to the power g. It goes the other way: g to the power x.`]],
      other: (v) => `${g}${supNum(x)} mod ${p} is not ${v}. Work it out one press at a time.`,
      how: `${powWork(g, x, p)} So y = ${y}.`,
      right: `Yes! y = ${y}. That's my public key, my padlock.`,
    });
  }

  beat_k_publish() {
    const { x, y } = this.v;
    this.v.yShown = true;
    this.cardBob();
    this.say('bob', `I'll publish p = 23, g = 5 and y = ${y} for everyone, Eve too. x = ${x} stays in my head.`);
    this.actions([['Publish my padlock →', () => {
      bobKeys.x = x; bobKeys.y = y;                                  // Alice's missions and "Open a letter" use these keys
      this.moods.eve = 'surprised';
      this.finish('eve', `I can see y = ${y}. But which x makes 5ˣ mod 23 = ${y}? I'd have to try x = 1, 2, 3, … one by one.`, 'surprised', '');
    }, 'bob']]);
  }

  // ======================================================================
  // Bob 2: Open a letter
  // ======================================================================
  beat_o_recv() {
    const v = this.v = { x: bobKeys.x, y: bobKeys.y, yShown: true };
    v.m = pickOne(Object.keys(CODE_BOOK).map(Number));
    Object.assign(v, rb('toy_encrypt', v.y, v.m, randInt(2, 9)));    // Alice's letter, from encryption.py
    const d = rb('toy_decrypt', v.x, v.c1, v.c2);                    // the right answers, from decryption.py
    v.z = d.z; v.zInv = d.z_inv;
    this.cardBob();
    this.say('alice', `Bob, I picked a message from our code book and locked it with your padlock y = ${v.y}. Here it comes!`);
    this.actions([["Get Alice's letter →", async () => {
      this.busy(true); await this.fly('normal'); v.arrived = true; this.next();
    }, 'bob']]);
  }

  beat_o_z() {
    const { p, g } = TOY, { x, y, c1, c2, z } = this.v;
    this.cardBob();
    this.askNumber({
      who: 'bob', answer: z,
      text: `I got (c₁, c₂) = (${c1}, ${c2}). Step 1: rebuild Alice's mask with my private key x = ${x}: Z = c₁ˣ mod p = ${c1}${supNum(x)} mod ${p}. What is Z?`,
      q: `Z = ${c1}${supNum(x)} mod ${p} = ?`,
      traps: [[modPowNum(c2, x, p), `That uses c₂. The mask comes from Alice's hint c₁.`],
        [y, `That's ${g}${supNum(x)}, your public key y. Start from Alice's hint c₁ = ${c1} instead of g.`],
        [(c1 * x) % p, `That's c₁ × x. Raise c₁ to the power x instead.`]],
      other: (v) => `${c1}${supNum(x)} mod ${p} is not ${v}. Work it out one step at a time.`,
      how: `${powWork(c1, x, p)} So Z = ${z}.`,
      right: `Yes! Z = ${z}, the same mask Alice made, because both are g^(x·k).`,
    });
  }

  beat_o_inv() {
    const { p } = TOY, { z, zInv } = this.v;
    this.v.zShown = true;
    this.cardBob();
    const check = (v) => `${z} × ${v} = ${z * v}, and that mod ${p} = ${(z * v) % p}, not 1.`;
    this.askNumber({
      who: 'bob', answer: zInv,
      text: `Step 2: on a clock I can't divide by Z = ${z}. Instead I find the undo number Z⁻¹: the number that times ${z} gives 1 on the clock. What is Z⁻¹?`,
      q: `${z} × ? mod ${p} = 1`,
      traps: [[p - z, `${check(p - z)} ${p} − Z undoes adding, not multiplying.`], [z, check(z)], [1, check(1)]],
      other: check,
      how: `${inverseWork(z, p)} So Z⁻¹ = ${zInv}.`,
      right: `Yes! ${z} × ${zInv} = ${z * zInv}, and that mod ${p} = 1. So Z⁻¹ = ${zInv}.`,
    });
  }

  beat_o_m() {
    const { p } = TOY, { c2, z, zInv, m } = this.v;
    this.v.invShown = true;
    this.cardBob();
    this.askNumber({
      who: 'bob', answer: m,
      text: `Step 3: remove the mask: m = c₂ × Z⁻¹ mod p = ${c2} × ${zInv} mod ${p}. What is m?`,
      q: `m = ${c2} × ${zInv} mod ${p} = ?`,
      traps: [[c2, `That's c₂, still locked.`],
        [(c2 * z) % p, `That multiplies by the mask Z again. Use the undo number Z⁻¹ = ${zInv}.`],
        [c2 * zInv >= p ? c2 * zInv : -1, `That's ${c2} × ${zInv} before the mod. Keep only the remainder after dividing by ${p}.`]],
      other: (v) => `${c2} × ${zInv} mod ${p} is not ${v}.`,
      how: `${mulWork(c2, zInv, p)} So m = ${m}.`,
      right: `Yes! m = ${m}.`,
    });
  }

  beat_o_read() {
    const { m } = this.v;
    this.v.mShown = true;
    this.cardBob();
    this.moods.eve = 'sad';
    this.finish('bob', `m = ${m}, and the code book says: "${CODE_BOOK[m]}". Message received! Alice never sent the mask, and I never learned her k.`);
  }

  // ======================================================================
  // Bob 3: Real-size keys
  // ======================================================================
  beat_b_keys() {
    this.v = {};
    this.info('Real-world numbers', [['p', '3072-bit prime', 'public'], ['p has', '925 digits', 'public'], ['g', '2', 'public'],
      ['standard', 'RFC 7919 (ffdhe3072)', '']]);
    this.say('bob', 'Real-world numbers now: p is a 3072-bit prime with 925 digits. Same recipe as the small clock: I pick a secret x and publish y = gˣ mod p. Let\'s make my keys.');
    this.actions([['Make my keys →', async (b) => {
      await this.working(b, 'Making keys…');
      this.v.keys = rb('real_keys');
      this.cardReal([['time to make', `${Math.round(this.v.keys.ms)} ms`, '']]);
      this.next();
    }, 'bob']]);
  }

  beat_b_recv() {
    const K = this.v.keys;
    this.say('alice', `Got your padlock, Bob: y has ${K.y_digits} digits! I'm sending you a letter.`);
    this.actions([["Get Alice's letter →", async (b) => {
      await this.working(b, 'Alice is locking it…');
      this.v.sent = rb('real_encrypt', pickOne(REAL_LETTERS));
      const e = this.v.sent;
      this.cardReal([['pairs (c₁, c₂)', e.count, 'sent'], ['c₁ · sent', shortNum(e.c1), 'sent'], ['c₂ · sent', shortNum(e.c2), 'sent']]);
      await this.fly('normal');
      this.next();
    }, 'bob']]);
  }

  beat_b_open() {
    const e = this.v.sent;
    this.say('bob', `I got ${e.count === 1 ? 'one pair' : `${e.count} pairs`} (c₁, c₂) of ${e.digits}-digit numbers. Only my private key can open it.`);
    this.actions([['Open it with my private key →', async (b) => {
      await this.working(b, 'Opening…');
      const d = rb('real_decrypt');
      this.moods.eve = 'sad';
      this.cardReal([['message', `"${d.text}"`, 'result'], ['time to open', `${Math.round(d.ms)} ms`, '']]);
      this.finish('bob', `It says: "${d.text}". That took ${Math.round(d.ms)} ms. Eve copied the same two numbers, but without x they're just noise.`);
    }, 'bob']]);
  }

  // ---- winning -----------------------------------------------------------
  celebrate() {
    if (this.won) return;
    this.won = true;
    const { role, n } = this;
    const stars = this.stars();
    roleProgress[role][n] = Math.max(roleProgress[role][n] || 0, stars);
    const nextN = n < ROLE_MISSIONS[role].length ? n + 1 : null;
    $('#win-slot').innerHTML = `<div class="win-overlay"><div class="win-card">
      <div class="win-check"><svg width="28" height="28" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#059669" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
      <h2>Mission complete</h2>${starsSVG(stars)}<p>${esc(this.M.lesson)}</p>
      <div class="row">${nextN ? `<a class="btn btn-good" href="#/play/${role}/${nextN}">Next mission →</a>`
        : '<a class="btn btn-good" href="#/missions">Play another character →</a>'}
        <a class="btn btn-ghost" href="#/missions/${role}">Missions</a></div></div></div>`;
    this.how = null;
    this.refresh();
    $('#actions').innerHTML = '';
  }
}

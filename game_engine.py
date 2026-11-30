"""Operation ElGamal: the game engine.

Keeps the state of one game: which mission is running, Bob's keys, Alice's
ciphertext, what is on the wire, what Eve has found, hints, score, and which
missions are unlocked. It has no GUI code. gui.py calls the action methods
and redraws its panels from ``engine.level``.

    engine = GameEngine()                    # starts Level 1
    engine.add_listener(on_outcome)          # optional: e.g. Eve's notebook

    outcome = engine.eve_check_key(6)        # a button press
    status.set(outcome.message)
    if outcome.level_won:
        show_lesson(engine.mission.lesson)   # then engine.next_level()

Who does what
    Levels 1-3: the player is Eve. The engine plays Bob and Alice on start:
    Bob publishes his key and Alice sends her secret message.
    Level 4 and the bonus: the player also presses Alice's and Bob's
    buttons (generate keys, encrypt, decrypt), as the win conditions need.

Errors
    Actions raise GameError (a ValueError) for bad input or an action that
    does not fit the current state, e.g. decrypting before anything was sent.
    The message is written for the player, so the GUI can show it as is.
    Gameplay results, including a wrong guess and Bob rejecting a tampered
    packet, are not errors: they come back as an Outcome with ok=False.

Level 3 brute force in Tkinter (keeps the window responsive)
    run = engine.start_search(chunk=500)
    def tick():
        result = run.step()
        if run.cancelled:                    # the level was reset or changed
            return
        counter.set(f'{result.attempts:,} keys tried')
        if run.done:
            status.set(run.outcome.message)  # also sent to listeners
        else:
            root.after(15, tick)
    tick()
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import attacker
import missions
from decryption import decrypt_text
from encryption import encrypt_text
from key_generation import Group, PrivateKey, PublicKey, generate_keys

try:  # the hybrid bonus needs the `cryptography` package; Levels 1-4 do not
    from cryptography.exceptions import InvalidTag
    from hybrid_decryption import hybrid_decrypt_text
    from hybrid_encryption import HybridCiphertext, hybrid_encrypt
    HAVE_HYBRID = True
except ImportError:  # pragma: no cover - depends on the machine
    InvalidTag = HybridCiphertext = None
    HAVE_HYBRID = False

# Roles. GAME is the narrator: level starts and wins.
ALICE = 'alice'
BOB = 'bob'
EVE = 'eve'
GAME = 'game'
ROLES = (ALICE, BOB, EVE)

# Outcome.action values, one per kind of button press.
START = 'start'
HINT = 'hint'
KEYS = 'keys'
ENCRYPT = 'encrypt'
BOB_DECRYPT = 'bob_decrypt'
GUESS = 'guess'
EVE_DECRYPT = 'eve_decrypt'
SEARCH = 'search'
ESTIMATE = 'estimate'
TAMPER = 'tamper'
WON = 'won'

# Longest message Alice may type. Classical text is split into one block
# per group element (about 2 blocks per character in Level 1), so it stays
# short. The hybrid bonus is about long messages.
MAX_CLASSICAL_CHARS = 500
MAX_HYBRID_CHARS = 10_000

AUTH_FAILED = 'Authentication failed'


class GameError(ValueError):
    """An action that is not possible right now, or invalid input."""


# ---------------------------------------------------------------------------
# Small helpers for display
# ---------------------------------------------------------------------------
def short_number(value: int, edge: int = 8) -> str:
    """'8' or '65,063' for small numbers, '24103124…63786723 (925 digits)' for big ones."""
    text = str(value)
    if len(text) <= 2 * edge + 4:
        return f'{value:,}' if len(text) <= 9 else text
    return f'{text[:edge]}…{text[-edge:]} ({len(text)} digits)'


def format_seconds(seconds: float) -> str:
    """Short elapsed time for a search: 'under 0.1 ms', '12.5 ms', '1.30 s'."""
    if seconds < 0.0001:
        return 'under 0.1 ms'
    if seconds < 1:
        return f'{seconds * 1000:.1f} ms'
    return f'{seconds:.2f} s'


def _quote(text: str, limit: int = 60) -> str:
    """Quote a message in a status line, or give its length if it is long."""
    if len(text) <= limit:
        return f'"{text}"'
    return f'a {len(text):,}-character message'


# ---------------------------------------------------------------------------
# Data handed to the GUI
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Outcome:
    """What one action did. Every action returns one and sends it to listeners."""
    action: str           # one of the action constants above
    role: str             # ALICE, BOB, EVE or GAME
    ok: bool              # False for a wrong guess, rejected packet, etc.
    message: str          # one line for the "what just happened" area
    mission: int          # mission number the action belongs to
    value: object = None  # e.g. GuessResult, SearchResult, Estimate, text
    new_steps: frozenset = frozenset()  # mission steps this action recorded
    level_won: bool = False             # True on the action that won the level


@dataclass(frozen=True)
class ChannelView:
    """Everything on the wire, which is everything Eve can see. Never x."""
    group: Group
    y: int | None
    ciphertext: object    # tuple of (c1, c2) blocks, or a HybridCiphertext
    tampered: bool

    @property
    def p(self) -> int:
        return self.group.p

    @property
    def g(self) -> int:
        return self.group.g

    def lines(self, max_blocks: int = 3) -> list:
        """Text lines for the animated wire panel."""
        out = [f'p = {short_number(self.p)}', f'g = {self.g}']
        out.append('y = (no key yet)' if self.y is None else f'y = {short_number(self.y)}')
        ct = self.ciphertext
        if ct is None:
            out.append('(nothing sent yet)')
        elif HAVE_HYBRID and isinstance(ct, HybridCiphertext):
            body = len(ct.ciphertext) - 16
            out.append(f'c1 = {short_number(ct.c1)}')
            out.append(f'nonce = {ct.nonce.hex()}')
            preview = ct.ciphertext[:16].hex()
            more = '…' if len(ct.ciphertext) > 16 else ''
            out.append(f'AES-GCM = {preview}{more} ({body:,} bytes + 16-byte tag)')
        else:
            for c1, c2 in ct[:max_blocks]:
                out.append(f'(c1, c2) = ({short_number(c1)}, {short_number(c2)})')
            if len(ct) > max_blocks:
                out.append(f'… {len(ct) - max_blocks:,} more blocks ({len(ct):,} in all)')
        if self.tampered:
            out.append('Changed in transit by Eve')
        return out


@dataclass(eq=False)
class LevelState:
    """State of the mission being played. Read it; change it only through
    GameEngine's methods."""
    mission: missions.Mission
    started_at: float
    public_key: PublicKey | None = None
    private_key: PrivateKey | None = field(default=None, repr=False)  # Bob only
    plaintext: str | None = None       # what Alice sent
    sent: object = None                # Alice's ciphertext as she sent it
    in_transit: object = None          # what Bob receives (Eve may change it)
    tampered: bool = False
    bob_plaintext: str | None = None   # what Bob read
    eve_x: int | None = None           # key Eve recovered and verified
    eve_plaintext: str | None = None   # Alice's message, read by Eve
    guesses: list = field(default_factory=list)  # attacker.GuessResult, in order
    search: attacker.SearchResult | None = None  # latest brute-force progress
    estimate: attacker.Estimate | None = None
    steps: set = field(default_factory=set)      # recorded missions.* steps
    hints_used: int = 0
    won: bool = False
    finished_at: float | None = None
    points: int | None = None          # points earned for this play
    log: list = field(default_factory=list)      # Outcomes of this play

    @property
    def group(self) -> Group:
        return self.mission.group

    @property
    def is_hybrid(self) -> bool:
        return self.mission.is_bonus

    @property
    def hints_shown(self) -> tuple:
        return self.mission.hints[:self.hints_used]

    @property
    def hints_left(self) -> int:
        return len(self.mission.hints) - self.hints_used

    @property
    def missing_steps(self) -> frozenset:
        return missions.missing_steps(self.mission, self.steps)


@dataclass(frozen=True)
class MissionRecord:
    """Best result for a won mission."""
    points: int | None
    hints_used: int
    seconds: float


@dataclass(frozen=True)
class SummaryRow:
    """One line of the summary screen and the key size vs. time chart."""
    number: int
    title: str
    group_name: str
    bits: int                 # size of p
    keyspace: int             # possible private keys
    won: bool
    points: int | None
    hints_used: int | None
    estimate: attacker.Estimate   # time to try every key


class SearchRun:
    """A Level 3 brute force that advances one chunk per step() call.

    Created by GameEngine.start_search(). When the search finishes, the
    engine records the result and ``outcome`` is set. If the level is reset
    or changed first, the run is cancelled and ``outcome`` stays None.
    """

    def __init__(self, engine: GameEngine, level: LevelState, steps):
        self._engine = engine
        self._steps = steps
        self.level = level
        self.result: attacker.SearchResult | None = None
        self.outcome: Outcome | None = None
        self.cancelled = False

    @property
    def done(self) -> bool:
        return self.cancelled or self.outcome is not None

    def step(self) -> attacker.SearchResult | None:
        """Try the next chunk of keys and return the progress so far."""
        if self.level is not self._engine.level:
            self.cancel()
        if self.done:
            return self.result
        self.result = next(self._steps)
        self.level.search = self.result
        if self.result.done:
            self.outcome = self._engine._finish_search(self)
        return self.result

    def run_to_end(self) -> Outcome | None:
        while not self.done:
            self.step()
        return self.outcome

    def cancel(self) -> None:
        if not self.done:
            self.cancelled = True
            self._steps.close()


# ---------------------------------------------------------------------------
# The engine
# ---------------------------------------------------------------------------
class GameEngine:
    """One game of Operation ElGamal, from Level 1 to the hybrid bonus."""

    def __init__(self, *, scoring: bool = True, clock=time.monotonic, listener=None):
        """scoring=False turns points off (hints are then free).
        clock is for tests. listener, if given, is added before Level 1 starts."""
        self.scoring = scoring
        self._clock = clock
        self._listeners = [listener] if listener else []
        self.reset_game()

    # -- listeners ----------------------------------------------------------
    def add_listener(self, callback) -> None:
        """callback(outcome) runs after every action, e.g. to log it."""
        self._listeners.append(callback)

    def remove_listener(self, callback) -> None:
        self._listeners.remove(callback)

    # -- game and level lifecycle ------------------------------------------
    def reset_game(self) -> Outcome:
        """Start over: lock everything again, clear scores and start Level 1."""
        self._won = set()
        self._records = {}
        self._unlock_all = False
        self._search = None
        self.level = None
        self.log = []                 # every Outcome of the whole game
        self.measured_rate = None     # guesses/s from the last Level 3 search
        return self.start_level(1)

    def start_level(self, number: int) -> Outcome:
        """Start (or replay) a mission with fresh keys and no hints used."""
        try:
            mission = missions.get_mission(number)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        if not self.is_unlocked(number):
            before = missions.get_mission(self._prerequisite(mission))
            raise GameError(f'{mission.title} is locked. Win {before.title} first.')
        if mission.is_bonus and not HAVE_HYBRID:
            raise GameError('The hybrid bonus needs the cryptography package '
                            '(pip install cryptography).')
        if self._search is not None:
            self._search.cancel()
            self._search = None
        self.level = LevelState(mission, started_at=self._clock())
        outcome = self._finish(START, GAME, True, mission.briefing,
                               value=self.level)
        if not self.player_runs_setup:
            self._bob_generate()
            self._alice_send(mission.secret_message)
        return outcome

    def reset_level(self) -> Outcome:
        """Replay the current mission from the start."""
        return self.start_level(self.mission.number)

    def next_level(self) -> Outcome:
        """Go on to the next mission once it is unlocked."""
        upcoming = missions.next_mission(self.mission)
        if upcoming is None:
            raise GameError('That was the last mission.')
        if not self.is_unlocked(upcoming.number):
            raise GameError(f'Win {self.mission.title} to unlock {upcoming.title}.')
        return self.start_level(upcoming.number)

    def unlock_all(self) -> None:
        """Presenter mode: every mission can be started in any order."""
        self._unlock_all = True

    # -- progress -----------------------------------------------------------
    @property
    def mission(self) -> missions.Mission:
        return self.level.mission

    @property
    def player_runs_setup(self) -> bool:
        """True when the player presses Alice's and Bob's buttons too."""
        return missions.KEYS_GENERATED in self.mission.required_steps

    @property
    def player_roles(self) -> tuple:
        """Roles whose buttons the player uses in this mission."""
        return ROLES if self.player_runs_setup else (EVE,)

    @staticmethod
    def _prerequisite(mission) -> int | None:
        if mission.unlocked_by is not None:
            return mission.unlocked_by
        return mission.number - 1 if mission.number > 1 else None

    def is_unlocked(self, number: int) -> bool:
        mission = missions.get_mission(number)
        before = self._prerequisite(mission)
        return self._unlock_all or before is None or before in self._won

    def is_won(self, number: int) -> bool:
        return number in self._won

    @property
    def unlocked(self) -> frozenset:
        return frozenset(m.number for m in missions.ALL_MISSIONS
                         if self.is_unlocked(m.number))

    @property
    def won(self) -> frozenset:
        return frozenset(self._won)

    @property
    def bonus_unlocked(self) -> bool:
        return self.is_unlocked(missions.BONUS.number)

    @property
    def all_levels_won(self) -> bool:
        return all(m.number in self._won for m in missions.LEVELS)

    def record(self, number: int) -> MissionRecord | None:
        """Best result for a mission, or None if it was never won."""
        return self._records.get(number)

    @property
    def total_score(self) -> int:
        return sum(r.points or 0 for r in self._records.values())

    @property
    def potential_points(self) -> int | None:
        """Points the current mission is still worth (None if scoring is off)."""
        if not self.scoring:
            return None
        return missions.score(self.mission, self.level.hints_used)

    @property
    def elapsed_seconds(self) -> float:
        """Time spent on the current mission; stops when it is won."""
        end = self.level.finished_at
        return (self._clock() if end is None else end) - self.level.started_at

    def notebook(self, role: str = EVE) -> tuple:
        """This mission's outcomes for one role, oldest first (Eve's notebook)."""
        return tuple(o for o in self.level.log if o.role == role)

    def channel(self) -> ChannelView:
        """What travels between Alice and Bob, as Eve sees it."""
        level = self.level
        y = level.public_key.y if level.public_key else None
        return ChannelView(level.group, y, level.in_transit, level.tampered)

    def summary(self, guesses_per_second=None) -> tuple:
        """Rows for the summary screen: one per mission, bonus last."""
        rows = []
        for m in missions.ALL_MISSIONS:
            record = self._records.get(m.number)
            est = attacker.estimate(m.group, guesses_per_second)
            rows.append(SummaryRow(
                m.number, m.title, m.group.name, m.group.p.bit_length(),
                est.keyspace, record is not None,
                record.points if record else None,
                record.hints_used if record else None, est))
        return tuple(rows)

    # -- hints --------------------------------------------------------------
    def use_hint(self) -> Outcome:
        """Reveal the next hint. Each one lowers the points for this mission."""
        level = self.level
        if level.hints_left == 0:
            return self._finish(HINT, GAME, False, 'No more hints for this level.')
        hint = level.mission.hints[level.hints_used]
        level.hints_used += 1
        return self._finish(HINT, GAME, True, hint, value=hint)

    # -- Bob ----------------------------------------------------------------
    def generate_keys(self) -> Outcome:
        """Bob makes a new key pair. Anything already sent is cleared.

        In Levels 1-3 Alice then sends her message again under the new key.
        """
        outcome = self._bob_generate()
        if not self.player_runs_setup:
            self._alice_send(self.mission.secret_message)
        return outcome

    def bob_decrypt(self) -> Outcome:
        """Bob decrypts whatever reached him, using his private key."""
        level = self._need_ciphertext()
        if level.is_hybrid:
            try:
                text = hybrid_decrypt_text(level.in_transit, level.private_key)
            except InvalidTag:
                level.bob_plaintext = None
                steps = {missions.TAMPER_REJECTED} if level.tampered else set()
                return self._finish(
                    BOB_DECRYPT, BOB, False,
                    f'{AUTH_FAILED}. The AES-GCM tag does not match, so Bob '
                    'knows the message was changed and rejects it.', steps=steps)
        else:
            try:
                text = decrypt_text(level.in_transit, level.private_key)
            except ValueError:
                level.bob_plaintext = None
                return self._finish(BOB_DECRYPT, BOB, False,
                                    'Bob could not decode the message.')
        level.bob_plaintext = text
        return self._finish(BOB_DECRYPT, BOB, True,
                            f'Bob decrypted {_quote(text)} with his private key.',
                            value=text, steps={missions.BOB_DECRYPTED})

    def _bob_generate(self) -> Outcome:
        level = self.level
        public, private = generate_keys(level.group, x=level.mission.answer_x)
        level.public_key, level.private_key = public, private
        level.plaintext = level.sent = level.in_transit = None
        level.bob_plaintext = level.eve_plaintext = level.eve_x = None
        level.tampered = False
        level.guesses.clear()
        level.search = None
        if level.group.toy:
            text = f'Bob chose a private key and published y = {public.y:,}.'
        else:
            text = (f'Bob generated a {level.group.p.bit_length()}-bit key pair '
                    f'and published y ({len(str(public.y))} digits).')
        return self._finish(KEYS, BOB, True, text, value=public,
                            steps={missions.KEYS_GENERATED})

    # -- Alice --------------------------------------------------------------
    def alice_encrypt(self, text: str | None = None) -> Outcome:
        """Alice encrypts a message for Bob (the mission's default if None)."""
        return self._alice_send(self.mission.secret_message if text is None else text)

    def _alice_send(self, text) -> Outcome:
        level = self.level
        if level.public_key is None:
            raise GameError('Bob has not published a public key yet. '
                            'Generate keys first.')
        if not isinstance(text, str) or not text.strip():
            raise GameError('Type a message for Alice to send.')
        limit = MAX_HYBRID_CHARS if level.is_hybrid else MAX_CLASSICAL_CHARS
        if len(text) > limit:
            raise GameError(f'Keep the message under {limit:,} characters.')
        if level.is_hybrid:
            sent = hybrid_encrypt(text, level.public_key)
            message = (f'Alice encrypted {_quote(text)} with AES-GCM '
                       f'({len(sent.ciphertext) - 16:,} bytes plus a 16-byte tag). '
                       'The ElGamal value c1 lets Bob derive the same AES key.')
        else:
            sent = encrypt_text(text, level.public_key)
            blocks = 'block' if len(sent) == 1 else 'blocks'
            message = (f'Alice encrypted {_quote(text)} into {len(sent):,} '
                       f'(c1, c2) {blocks} and sent it to Bob.')
        level.plaintext, level.sent, level.in_transit = text, sent, sent
        level.tampered = False
        level.bob_plaintext = level.eve_plaintext = None
        return self._finish(ENCRYPT, ALICE, True, message, value=sent,
                            steps={missions.MESSAGE_ENCRYPTED})

    # -- Eve ----------------------------------------------------------------
    def eve_check_key(self, guess) -> Outcome:
        """Eve tests a guess for x by checking g^x mod p against y.

        Accepts an int or typed text such as '126'.
        """
        level = self._need_classical('Eve cannot find the key in the bonus. '
                                     'Try tampering with the message instead.')
        if level.public_key is None:
            raise GameError('There is no public key to attack yet.')
        try:
            result = attacker.check_guess(level.public_key, guess)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        level.guesses.append(result)
        if not result.correct:
            return self._finish(GUESS, EVE, False, result.explanation, value=result)
        level.eve_x = result.x
        return self._finish(GUESS, EVE, True,
                            f"{result.explanation} Eve found Bob's private key, x = {result.x:,}.",
                            value=result, steps={missions.KEY_RECOVERED})

    def eve_decrypt(self, x=None) -> Outcome:
        """Eve decrypts the intercepted message with x (her recovered key if None)."""
        level = self._need_classical('In the bonus Eve cannot read the message.')
        self._need_ciphertext()
        if x is None:
            x = level.eve_x
            if x is None:
                raise GameError("Eve has not found Bob's private key yet.")
        try:
            x = attacker.parse_exponent(x, level.group)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        try:
            text = attacker.eve_decrypt_text(level.in_transit, level.group, x)
        except ValueError:
            return self._finish(EVE_DECRYPT, EVE, False,
                                f'With x = {x:,} the result is not readable text. '
                                'Wrong key.')
        if text != level.plaintext:
            return self._finish(EVE_DECRYPT, EVE, False,
                                f'With x = {x:,} Eve gets {text!r}, which is '
                                "not Alice's message. Wrong key.", value=text)
        level.eve_plaintext = text
        return self._finish(EVE_DECRYPT, EVE, True,
                            f"Eve read Alice's secret message: {_quote(text)}",
                            value=text, steps={missions.MESSAGE_DECRYPTED})

    def start_search(self, chunk: int = 1000, limit: int | None = None) -> SearchRun:
        """Start Level 3's brute force. Call step() on the result repeatedly."""
        level = self.level
        if not level.mission.allows_search:
            if level.mission.allows_estimate:
                raise GameError(f'Brute force is infeasible in {level.group.name}. '
                                'Press Estimate to see how long it would take.')
            raise GameError('Brute force is not part of this level.')
        if level.public_key is None:
            raise GameError('There is no public key to attack yet.')
        if self._search is not None and not self._search.done:
            raise GameError('A search is already running.')
        if type(chunk) is not int or chunk < 1:
            raise GameError('chunk must be a positive whole number.')
        try:
            attacker.search_limit(level.group, limit)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        steps = attacker.brute_force_steps(level.public_key, limit=limit, chunk=chunk)
        self._search = SearchRun(self, level, steps)
        return self._search

    def run_search(self, limit: int | None = None) -> Outcome:
        """Run the whole search at once (no animation) and return the outcome."""
        return self.start_search(chunk=attacker.MAX_SEARCH_ATTEMPTS,
                                 limit=limit).run_to_end()

    def _finish_search(self, run: SearchRun) -> Outcome:
        level, result = run.level, run.result
        took = format_seconds(result.elapsed)
        if not result.found:
            return self._finish(SEARCH, EVE, False,
                                f'No key found in the first {result.attempts:,} '
                                f'attempts ({took}).', value=result,
                                steps={missions.SEARCH_RUN})
        level.eve_x = result.x
        if result.rate is not None:
            self.measured_rate = result.rate
        return self._finish(SEARCH, EVE, True,
                            f'Found x = {result.x:,} after {result.attempts:,} '
                            f'attempts in {took}.', value=result,
                            steps={missions.SEARCH_RUN, missions.KEY_RECOVERED})

    def show_estimate(self, guesses_per_second=None, *,
                      use_measured_rate: bool = False) -> Outcome:
        """How long brute force would take in this level's group.

        Uses guesses_per_second if given, else the speed of the last Level 3
        search if use_measured_rate is set and one ran, else
        attacker.DEFAULT_GUESSES_PER_SECOND. Never searches.
        """
        level = self.level
        rate = guesses_per_second
        if rate is None and use_measured_rate:
            rate = self.measured_rate
        try:
            est = attacker.estimate(level.group, rate)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        level.estimate = est
        return self._finish(ESTIMATE, EVE, True, est.summary(), value=est,
                            steps={missions.ESTIMATE_SHOWN})

    def tamper(self, index: int = 0, mask: int = 0x01) -> Outcome:
        """Bonus only: Eve changes one byte of the packet on its way to Bob.

        Always starts from Alice's original packet, so pressing it twice is
        harmless. Alice sending again puts a clean packet on the wire.
        """
        level = self.level
        if not level.is_hybrid:
            raise GameError('Tampering is part of the hybrid bonus.')
        self._need_ciphertext()
        try:
            changed = attacker.tamper_packet(level.sent, index, mask)
        except ValueError as exc:
            raise GameError(str(exc)) from exc
        level.in_transit, level.tampered = changed, True
        level.bob_plaintext = None
        return self._finish(TAMPER, EVE, True,
                            f'Eve changed byte {index} of the ciphertext on its '
                            'way to Bob.', value=changed)

    # -- internals ----------------------------------------------------------
    def _need_classical(self, message: str) -> LevelState:
        if self.level.is_hybrid:
            raise GameError(message)
        return self.level

    def _need_ciphertext(self) -> LevelState:
        level = self.level
        if level.in_transit is None:
            if level.public_key is None:
                raise GameError('Generate keys first, then let Alice encrypt.')
            raise GameError('Alice has not sent anything yet.')
        return level

    def _finish(self, action, role, ok, message, *, value=None, steps=()) -> Outcome:
        """Record steps, check the win condition, log and notify listeners."""
        level = self.level
        new_steps = frozenset(steps) - level.steps
        level.steps |= new_steps
        won_now = not level.won and missions.is_complete(level.mission, level.steps)
        if won_now:
            self._award(level)
        outcome = Outcome(action, role, ok, message, level.mission.number,
                          value, new_steps, won_now)
        self._emit(outcome)
        if won_now:
            m = level.mission
            text = f'{m.title} complete!'
            if level.points is not None:
                text += f' +{level.points} points.'
            self._emit(Outcome(WON, GAME, True, text, m.number, level.points))
        return outcome

    def _award(self, level: LevelState) -> None:
        mission = level.mission
        level.won = True
        level.finished_at = self._clock()
        if self.scoring:
            level.points = missions.score(mission, level.hints_used)
        record = MissionRecord(level.points, level.hints_used,
                               level.finished_at - level.started_at)
        best = self._records.get(mission.number)
        if best is None or (record.points or 0, -record.seconds) > \
                (best.points or 0, -best.seconds):
            self._records[mission.number] = record
        self._won.add(mission.number)

    def _emit(self, outcome: Outcome) -> None:
        self.level.log.append(outcome)
        self.log.append(outcome)
        for callback in list(self._listeners):
            callback(outcome)

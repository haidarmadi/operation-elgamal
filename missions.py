"""Operation ElGamal: level definitions, hints, demo answers and win conditions.

This module is plain data plus two small helpers. It has no GUI code, so
game_engine.py and gui.py can both import it.

Setting up a level's keys works the same way for every mission:

    from key_generation import generate_keys
    public, private = generate_keys(mission.group, x=mission.answer_x)

answer_x is the fixed demo key for Levels 1 and 2 and None everywhere else,
so Level 3 gets a fresh random key on every run and Level 4 and the bonus
use the standardized group with random keys.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from key_generation import ADVANCED, BEGINNER, FFDHE3072, INTERMEDIATE, Group

# ---------------------------------------------------------------------------
# How Eve (the player) interacts with each level.
# ---------------------------------------------------------------------------
MODE_CHOOSE = 'choose'          # Level 1: pick x from four candidates
MODE_VERIFY = 'verify'          # Level 2: use a hint, verify candidates
MODE_SEARCH = 'search'          # Level 3: run the bounded brute-force search
MODE_INFEASIBLE = 'infeasible'  # Level 4: show the estimate, never search
MODE_HYBRID = 'hybrid'          # Bonus: hybrid encryption and tampering

# ---------------------------------------------------------------------------
# Steps the game engine records as the player completes them. A mission is
# won once every step in its required_steps set has been recorded.
# ---------------------------------------------------------------------------
KEYS_GENERATED = 'keys_generated'        # Bob generated a key pair
MESSAGE_ENCRYPTED = 'message_encrypted'  # Alice encrypted her message
BOB_DECRYPTED = 'bob_decrypted'          # Bob read it with his private key
KEY_RECOVERED = 'key_recovered'          # Eve found the correct x
MESSAGE_DECRYPTED = 'message_decrypted'  # Eve read Alice's message with it
SEARCH_RUN = 'search_run'                # Brute force ran; attempts/time shown
ESTIMATE_SHOWN = 'estimate_shown'        # Infeasibility estimate displayed
TAMPER_REJECTED = 'tamper_rejected'      # Bob rejected a tampered packet

ALL_STEPS = frozenset({
    KEYS_GENERATED, MESSAGE_ENCRYPTED, BOB_DECRYPTED, KEY_RECOVERED,
    MESSAGE_DECRYPTED, SEARCH_RUN, ESTIMATE_SHOWN, TAMPER_REJECTED,
})

# Scoring is optional in the guide. These are defaults the engine can use.
DEFAULT_POINTS = 100
DEFAULT_HINT_COST = 20


@dataclass(frozen=True)
class Mission:
    number: int                 # 1 to 4 for the levels, 5 for the bonus
    code: str                   # short id, e.g. 'rookie'
    title: str                  # display name, e.g. 'Rookie'
    group: Group                # group from key_generation.py
    mode: str                   # one of the MODE_* constants
    briefing: str               # story text shown when the level starts
    objective: str              # what the player has to do
    win_condition: str          # the same rule, written for the player
    required_steps: frozenset   # step constants needed to win
    lesson: str                 # "what just happened" text after winning
    secret_message: str         # Alice's default message for the demo
    hints: tuple = ()           # ordered hints, cheapest first
    candidates: tuple = ()      # possible x values shown to Eve (Levels 1-2)
    answer_x: int | None = None     # fixed demo private key (Levels 1-2)
    expected_y: int | None = None   # public key that answer_x produces
    demo_seconds: int = 30      # time budget from the team guide
    points: int = DEFAULT_POINTS
    hint_cost: int = DEFAULT_HINT_COST
    unlocked_by: int | None = None  # level that must be won first
    allows_search: bool = False     # show the Brute force button
    allows_estimate: bool = False   # show the Estimate button

    @property
    def is_bonus(self) -> bool:
        return self.mode == MODE_HYBRID


ROOKIE = Mission(
    number=1,
    code='rookie',
    title='Rookie',
    group=BEGINNER,
    mode=MODE_CHOOSE,
    briefing=('Alice is sending Bob a secret meeting time. Their numbers are '
              'tiny: p = 23 and g = 5. Bob published y = 8. Can you find his '
              'private key x?'),
    objective='Pick the private key x from four candidates, then decrypt the message.',
    win_condition='Choose the x where 5^x mod 23 = 8, then read the secret message.',
    required_steps=frozenset({KEY_RECOVERED, MESSAGE_DECRYPTED}),
    lesson=('With a group this small there are only 21 possible keys, so Eve '
            'can simply try them. Small keys are guessable.'),
    secret_message='MEET AT 9PM',
    hints=(
        'Each candidate is a guess for x. The right one turns g into y.',
        'Compute 5^x mod 23 for each candidate and look for 8.',
        '5^6 = 15625, and 15625 mod 23 = 8.',
    ),
    candidates=(4, 6, 11, 17),
    answer_x=6,
    expected_y=8,
    demo_seconds=30,
)

AGENT = Mission(
    number=2,
    code='agent',
    title='Agent',
    group=INTERMEDIATE,
    mode=MODE_VERIFY,
    briefing=('Bob upgraded to p = 467 and g = 2. His public key is y = 66. '
              'There are now 465 possible keys, but you intercepted a note '
              'about how he chose his.'),
    objective='Use the hint to narrow the candidates, verify one, then decrypt.',
    win_condition='Verify the x where 2^x mod 467 = 66, then read the secret message.',
    required_steps=frozenset({KEY_RECOVERED, MESSAGE_DECRYPTED}),
    lesson=('Checking a guess takes one calculation, but finding the right '
            'guess gets harder as the group grows. Here a leaked hint did most '
            'of the work for Eve.'),
    secret_message='DROP AT PIER 4',
    hints=(
        "Intercepted note: Bob's private key is a multiple of 7 between 100 and 150.",
        'Verify each candidate by computing 2^x mod 467 and comparing it with 66.',
        'The key is 7 times 18.',
    ),
    candidates=(112, 119, 126, 140),
    answer_x=126,
    expected_y=66,
    demo_seconds=30,
)

SPECIALIST = Mission(
    number=3,
    code='specialist',
    title='Specialist',
    group=ADVANCED,
    mode=MODE_SEARCH,
    briefing=('Bob now uses p = 65,063 and g = 5, with a random key. There are '
              '65,061 possible keys and no hints. Time to let the computer do '
              'the guessing.'),
    objective='Run the brute-force search and recover the private key.',
    win_condition='Run the search until it finds x, and show the attempts and time.',
    required_steps=frozenset({SEARCH_RUN, KEY_RECOVERED}),
    lesson=('A computer tries tens of thousands of keys in a blink, so Eve still '
            'wins. The work grows with the size of the group, and that is the '
            'whole idea behind larger keys.'),
    secret_message='THE EAGLE LANDS AT DAWN',
    hints=(
        'There are only 65,061 possible keys. A computer can try every one.',
        'Press Brute force. Eve computes 5^1, 5^2, 5^3 ... mod 65,063 until one equals y.',
    ),
    demo_seconds=30,
    allows_search=True,
)

MASTER = Mission(
    number=4,
    code='master',
    title='Master',
    group=FFDHE3072,
    mode=MODE_INFEASIBLE,
    briefing=('Alice and Bob switch to a standardized 3072-bit group (RFC 7919, '
              'ffdhe3072). Same algorithm, much bigger numbers. Can Eve keep up?'),
    objective=('Generate keys, let Alice encrypt and Bob decrypt, then see why '
               'brute force cannot work.'),
    win_condition=('Bob decrypts Alice\'s message, and you view the brute-force '
                   'estimate. The search itself never runs.'),
    required_steps=frozenset({KEYS_GENERATED, MESSAGE_ENCRYPTED, BOB_DECRYPTED,
                              ESTIMATE_SHOWN}),
    lesson=('Alice and Bob still communicate instantly, but trying every key '
            'would take longer than the age of the universe many times over. '
            'Real parameters defeat brute force.'),
    secret_message='OPERATION ELGAMAL IS GO',
    hints=(
        'Count the keys: the group order has 3071 bits.',
        'Press Estimate to see how long trying every key would take.',
    ),
    demo_seconds=40,
    allows_estimate=True,
)

HYBRID_BONUS = Mission(
    number=5,
    code='hybrid',
    title='Hybrid Bonus',
    group=FFDHE3072,
    mode=MODE_HYBRID,
    briefing=('Bonus unlocked. Alice needs to send a long report. ElGamal sets '
              'up a shared secret, HKDF turns it into an AES key, and AES-GCM '
              'encrypts the text. Eve can no longer read it, so she tries to '
              'change it instead.'),
    objective=('Generate fresh keys, send a long message, then tamper with it '
               'in transit.'),
    win_condition=('Bob decrypts the original message and rejects the tampered '
                   'one with "Authentication failed".'),
    required_steps=frozenset({KEYS_GENERATED, MESSAGE_ENCRYPTED, BOB_DECRYPTED,
                              TAMPER_REJECTED}),
    lesson=('Hybrid encryption does not make the key harder to break. It is '
            'faster for long messages, and AES-GCM detects tampering. Plain '
            'ElGamal is malleable: a ciphertext can be changed without Bob '
            'noticing.'),
    secret_message=('Field report: the package moved from the harbour to the '
                    'old station at midnight. Two couriers, one grey van. '
                    'Do not reply on this channel.'),
    hints=(
        'Hybrid mode always uses new FFDHE3072 keys.',
        'Press Tamper to flip one byte of the ciphertext before Bob receives it.',
    ),
    demo_seconds=50,
    unlocked_by=4,
)

LEVELS = (ROOKIE, AGENT, SPECIALIST, MASTER)
BONUS = HYBRID_BONUS
ALL_MISSIONS = LEVELS + (BONUS,)


def get_mission(number: int) -> Mission:
    """Return the mission with this number (1 to 5)."""
    for mission in ALL_MISSIONS:
        if mission.number == number:
            return mission
    raise ValueError(f'No mission number {number}.')


def next_mission(mission: Mission) -> Mission | None:
    """Return the mission after this one, or None after the bonus."""
    index = ALL_MISSIONS.index(mission)
    if index + 1 < len(ALL_MISSIONS):
        return ALL_MISSIONS[index + 1]
    return None


def missing_steps(mission: Mission, completed_steps) -> frozenset:
    """Return the required steps the player has not completed yet."""
    return mission.required_steps - frozenset(completed_steps)


def is_complete(mission: Mission, completed_steps) -> bool:
    """True once every required step for the mission has been recorded."""
    return not missing_steps(mission, completed_steps)


def is_correct_answer(mission: Mission, x) -> bool:
    """True if x is the fixed demo answer. Only Levels 1 and 2 have one.

    For levels with random keys, use attacker.check_guess against the live
    public key instead.
    """
    return mission.answer_x is not None and type(x) is int and x == mission.answer_x


def score(mission: Mission, hints_used: int) -> int:
    """Points for winning after using this many hints. Never below zero."""
    hints_used = max(0, min(hints_used, len(mission.hints)))
    return max(0, mission.points - hints_used * mission.hint_cost)

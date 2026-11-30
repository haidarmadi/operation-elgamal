"""Operation ElGamal: Eve's tools.

- check_guess / check_candidates: test a guessed private key x (Levels 1-2).
- brute_force / brute_force_steps: bounded search in toy groups (Level 3).
- estimate: how long brute force would take, computed with logarithms and
  never by searching (Level 4, and the summary chart).
- eve_decrypt_text: read Alice's message once x is recovered.
- tamper_packet / maul_ciphertext: active attacks for the hybrid bonus.

There is no GUI code here. Every function returns plain values or small
frozen dataclasses, and raises ValueError with a readable message on bad
input, so gui.py can show the message directly.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace

from decryption import decrypt, decrypt_text
from key_generation import (Group, PrivateKey, PublicKey, validate_element,
                            validate_group)

# Hard cap on any search. Level 3 needs at most 65,061 attempts.
MAX_SEARCH_ATTEMPTS = 100_000

# Generous attacker speed for the Level 4 estimate: a trillion guesses a
# second, far beyond a laptop. Pass a measured rate to estimate() instead
# if you want "at the speed your computer just searched".
DEFAULT_GUESSES_PER_SECOND = 10 ** 12

SECONDS_PER_YEAR = 365.25 * 24 * 3600
AGE_OF_UNIVERSE_YEARS = 1.38e10

# Brute force is the slowest attack. NIST SP 800-57 Part 1 rates 3072-bit
# finite-field groups at 128-bit security against the best known attacks.
BEST_KNOWN_ATTACK_BITS = {'ffdhe3072': 128}

_SUPERSCRIPT = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')


# ---------------------------------------------------------------------------
# Input handling
# ---------------------------------------------------------------------------
def parse_exponent(value, group: Group) -> int:
    """Turn a typed or chosen x into an int in the valid range 1 .. order-1.

    Accepts an int or a string such as ' 126 ' or '65,000'.
    """
    validate_group(group)
    if isinstance(value, str):
        text = value.strip().replace(',', '').replace('_', '')
        if not (text.isascii() and text.isdigit()):
            raise ValueError('Enter a whole number for x.')
        value = int(text)
    if type(value) is not int:
        raise ValueError('Enter a whole number for x.')
    if not 1 <= value < group.order:
        if group.toy:
            raise ValueError(f'x must be between 1 and {group.order - 1:,}.')
        raise ValueError('x must be a positive number smaller than the group order.')
    return value


def _check_public_key(public_key) -> Group:
    if not isinstance(public_key, PublicKey):
        raise TypeError('Expected PublicKey.')
    validate_element(public_key.group, public_key.y)
    return public_key.group


# ---------------------------------------------------------------------------
# Levels 1-2: checking guesses
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GuessResult:
    group: Group
    x: int
    computed_y: int   # g^x mod p
    expected_y: int   # Bob's public key y
    correct: bool

    @property
    def explanation(self) -> str:
        """One line for Eve's notebook, e.g. '5^6 mod 23 = 8. Match!'"""
        g = self.group
        if not g.toy:
            return 'Match!' if self.correct else 'No match.'
        line = f'{g.g}^{self.x} mod {g.p} = {self.computed_y}'
        if self.correct:
            return f'{line}. Match!'
        return f'{line}, not {self.expected_y}.'


def check_guess(public_key: PublicKey, guess) -> GuessResult:
    """Check whether g^guess mod p equals Bob's public key y. One pow call."""
    group = _check_public_key(public_key)
    x = parse_exponent(guess, group)
    computed = pow(group.g, x, group.p)
    return GuessResult(group, x, computed, public_key.y, computed == public_key.y)


def check_candidates(public_key: PublicKey, candidates) -> tuple:
    """Check every candidate in order and return their GuessResults."""
    return tuple(check_guess(public_key, c) for c in candidates)


# ---------------------------------------------------------------------------
# Level 3: bounded brute force (toy groups only)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SearchResult:
    group: Group
    x: int | None     # recovered key, or None if not (yet) found
    attempts: int     # keys tried so far
    elapsed: float    # seconds spent computing (pauses between steps excluded)
    limit: int        # most attempts this search will make
    done: bool        # True on the last result of a search

    @property
    def found(self) -> bool:
        return self.x is not None

    @property
    def rate(self) -> float | None:
        """Guesses per second, or None if too fast to measure."""
        if self.attempts == 0 or self.elapsed <= 0:
            return None
        return self.attempts / self.elapsed

    @property
    def progress(self) -> float:
        """Fraction of the bound searched, from 0.0 to 1.0."""
        return 1.0 if self.found else self.attempts / self.limit


def search_limit(group: Group, limit=None) -> int:
    """Return the bound a search in this group will use.

    Refuses non-toy groups (FFDHE3072) outright. The bound is the smallest of
    the requested limit, the number of possible keys and MAX_SEARCH_ATTEMPTS.
    """
    validate_group(group)
    if not group.toy:
        raise ValueError(f'Refusing to search {group.name}: brute force is '
                         'infeasible here. Use estimate() instead.')
    space = group.order - 1
    if limit is None:
        limit = space
    if type(limit) is not int or limit < 1:
        raise ValueError('Search limit must be a positive whole number.')
    return min(limit, space, MAX_SEARCH_ATTEMPTS)


def brute_force_steps(public_key: PublicKey, *, limit=None, chunk: int = 1000):
    """Search x = 1, 2, 3, ... and yield a SearchResult every `chunk` attempts.

    Built for Tkinter: call next() on the generator from root.after() to
    update an attempts counter without freezing the window. The final
    result has done=True and found=True if the key was recovered.
    """
    group = _check_public_key(public_key)
    bound = search_limit(group, limit)
    if type(chunk) is not int or chunk < 1:
        raise ValueError('chunk must be a positive whole number.')
    g, p, y = group.g, group.p, public_key.y
    value, attempts, elapsed = 1, 0, 0.0
    while attempts < bound:
        start = time.perf_counter()
        stop = min(bound, attempts + chunk)
        found = None
        while attempts < stop:
            attempts += 1
            value = value * g % p      # value == g^attempts mod p
            if value == y:
                found = attempts
                break
        elapsed += time.perf_counter() - start
        if found is not None:
            yield SearchResult(group, found, attempts, elapsed, bound, True)
            return
        if attempts < bound:
            yield SearchResult(group, None, attempts, elapsed, bound, False)
    yield SearchResult(group, None, attempts, elapsed, bound, True)


def brute_force(public_key: PublicKey, *, limit=None) -> SearchResult:
    """Run the whole bounded search at once and return the final result."""
    result = None
    for result in brute_force_steps(public_key, limit=limit,
                                    chunk=MAX_SEARCH_ATTEMPTS):
        pass
    return result


# ---------------------------------------------------------------------------
# Level 4: infeasibility estimate (pure arithmetic, never a search)
# ---------------------------------------------------------------------------
def power_of_ten(exponent: int, *, unicode: bool = True) -> str:
    """'10⁹⁰⁵' (or '10^905' with unicode=False)."""
    if unicode:
        return '10' + str(exponent).translate(_SUPERSCRIPT)
    return f'10^{exponent}'


def _big_number(value, log10_value: float, unicode: bool) -> str:
    if log10_value < 7:
        return f'{round(value):,}'
    return power_of_ten(round(log10_value), unicode=unicode)


def format_duration(log10_seconds: float, *, unicode: bool = True) -> str:
    """Readable time from log10(seconds): '65 milliseconds', '10⁹⁰⁵ years'."""
    if log10_seconds < -3:
        return 'under a millisecond'
    log10_years = log10_seconds - math.log10(SECONDS_PER_YEAR)
    if log10_years >= 6:
        return f'about {power_of_ten(round(log10_years), unicode=unicode)} years'
    seconds = 10 ** log10_seconds
    for size, name in ((SECONDS_PER_YEAR, 'years'), (86400, 'days'),
                       (3600, 'hours'), (60, 'minutes')):
        if seconds >= size:
            return f'{seconds / size:,.1f} {name}'
    if seconds >= 1:
        return f'{seconds:.1f} seconds'
    return f'{seconds * 1000:.0f} milliseconds'


@dataclass(frozen=True)
class Estimate:
    group_name: str
    bits: int                  # bit length of p
    keyspace: int              # number of possible private keys
    guesses_per_second: float
    log10_keyspace: float
    log10_seconds: float       # time to try every key
    log10_years: float
    best_known_bits: int | None = None

    @property
    def seconds(self) -> float | None:
        """Time in seconds, or None if too large for a float."""
        return 10 ** self.log10_seconds if self.log10_seconds < 300 else None

    def duration_text(self, *, unicode: bool = True) -> str:
        return format_duration(self.log10_seconds, unicode=unicode)

    def summary(self, *, unicode: bool = True) -> str:
        keys = _big_number(self.keyspace, self.log10_keyspace, unicode)
        rate = _big_number(self.guesses_per_second,
                           math.log10(self.guesses_per_second), unicode)
        text = (f'Eve would have to try up to {keys} keys. At {rate} guesses '
                f'per second, that takes {self.duration_text(unicode=unicode)}.')
        ratio = round(self.log10_years - math.log10(AGE_OF_UNIVERSE_YEARS))
        if ratio >= 1:
            text += (f' That is about {power_of_ten(ratio, unicode=unicode)} '
                     'times the age of the universe.')
        if self.best_known_bits:
            two = f'2{str(self.best_known_bits).translate(_SUPERSCRIPT)}' \
                if unicode else f'2^{self.best_known_bits}'
            text += (f' Smarter attacks than brute force exist, but even the '
                     f'best known one still needs about {two} operations.')
        return text


def estimate(group: Group, guesses_per_second=None) -> Estimate:
    """Estimate the time to brute-force every key in the group.

    Works for every group (handy for a key size vs. time chart) and only
    uses logarithms, so it returns instantly even for FFDHE3072.
    """
    validate_group(group)
    rate = DEFAULT_GUESSES_PER_SECOND if guesses_per_second is None else guesses_per_second
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) \
            or not math.isfinite(rate) or rate <= 0:
        raise ValueError('guesses_per_second must be a positive number.')
    keyspace = group.order - 1
    log10_keyspace = math.log10(keyspace)
    log10_seconds = log10_keyspace - math.log10(rate)
    log10_years = log10_seconds - math.log10(SECONDS_PER_YEAR)
    return Estimate(group.name, group.p.bit_length(), keyspace, float(rate),
                    log10_keyspace, log10_seconds, log10_years,
                    BEST_KNOWN_ATTACK_BITS.get(group.name))


# ---------------------------------------------------------------------------
# Using a recovered key
# ---------------------------------------------------------------------------
def eve_decrypt_text(ciphertext, group: Group, x) -> str:
    """Read Alice's text with Eve's recovered x.

    A wrong x usually raises ValueError (invalid encoding or bad UTF-8). In
    rare cases it returns garbled text, so compare with what Alice sent.
    """
    x = parse_exponent(x, group)
    return decrypt_text(ciphertext, PrivateKey(group, x))


def eve_decrypt(ciphertext, group: Group, x) -> int:
    """Numeric version: decrypt one (c1, c2) pair with Eve's recovered x."""
    x = parse_exponent(x, group)
    return decrypt(ciphertext, PrivateKey(group, x))


# ---------------------------------------------------------------------------
# Hybrid bonus: active attacks
# ---------------------------------------------------------------------------
def tamper_packet(packet, index: int = 0, mask: int = 0x01):
    """Return a copy of a HybridCiphertext with one ciphertext byte flipped.

    Bob's hybrid_decrypt() then raises cryptography.exceptions.InvalidTag.
    """
    from hybrid_encryption import HybridCiphertext  # needs `cryptography`
    if not isinstance(packet, HybridCiphertext):
        raise TypeError('Expected HybridCiphertext.')
    data = bytearray(packet.ciphertext)
    if type(index) is not int or not -len(data) <= index < len(data):
        raise ValueError(f'index must be between 0 and {len(data) - 1}.')
    if type(mask) is not int or not 1 <= mask <= 255:
        raise ValueError('mask must be between 1 and 255.')
    data[index] ^= mask
    return replace(packet, ciphertext=bytes(data))


def maul_ciphertext(block, factor: int, group: Group):
    """Classical ElGamal is malleable: return (c1, c2 * factor mod p).

    Bob decrypts it to factor * m mod p and nothing warns him. Compare with
    tamper_packet, which AES-GCM detects.
    """
    c1, c2 = block
    validate_element(group, factor, allow_identity=True)
    return c1, c2 * factor % group.p

"""Operation ElGamal: bridge between the web page (index.html) and the game.

The web page runs this file with Pyodide (Python in the browser). It does no
cryptography itself: every action is forwarded to game_engine.GameEngine,
and the result is returned as a JSON string the JavaScript side can read.
Big numbers are sent as strings, because JavaScript numbers lose precision
beyond 2^53.

    call('eve_check_key', 6)  ->  '{"ok": true, "outcome": {...}, "state": {...}}'
"""
import json
import math

import attacker
import game_engine as ge
import missions
from game_engine import ALICE, BOB, EVE, GameEngine, GameError

engine = GameEngine()
_search = None


def _int(n):
    return None if n is None else str(n)


def _group(g):
    return {'name': g.name, 'p': str(g.p), 'g': g.g, 'order': str(g.order),
            'bits': g.p.bit_length(), 'toy': g.toy, 'digits': len(str(g.p))}


def _estimate(est):
    if est is None:
        return None
    return {'duration': est.duration_text(), 'summary': est.summary(),
            'keys': (f'{est.keyspace:,}' if est.log10_keyspace < 7
                     else attacker.power_of_ten(round(est.log10_keyspace))),
            'log10_seconds': est.log10_seconds, 'bits': est.bits}


def _search_result(r):
    if r is None:
        return None
    return {'attempts': r.attempts, 'x': _int(r.x), 'found': r.found, 'done': r.done,
            'elapsed': r.elapsed, 'elapsed_text': ge.format_seconds(r.elapsed),
            'rate': r.rate, 'limit': r.limit, 'progress': r.progress}


def _value(v):
    """Make an Outcome.value readable by JavaScript."""
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, int):
        return str(v)
    if isinstance(v, attacker.GuessResult):
        return {'x': _int(v.x), 'computed_y': _int(v.computed_y),
                'expected_y': _int(v.expected_y), 'correct': v.correct}
    if isinstance(v, attacker.SearchResult):
        return _search_result(v)
    if isinstance(v, attacker.Estimate):
        return _estimate(v)
    return None


def _outcome(o):
    if o is None:
        return None
    return {'action': o.action, 'role': o.role, 'ok': o.ok, 'message': o.message,
            'mission': o.mission, 'value': _value(o.value), 'level_won': o.level_won}


def _ciphertext(level):
    """What is on the wire, shortened for display."""
    ct = level.in_transit
    if ct is None:
        return None
    if level.is_hybrid:
        original = level.sent.ciphertext
        return {'kind': 'hybrid', 'c1': str(ct.c1), 'nonce': ct.nonce.hex(),
                'bytes': [f'{b:02x}' for b in ct.ciphertext[:12]],
                'changed': [i for i, b in enumerate(ct.ciphertext[:12]) if b != original[i]],
                'length': len(ct.ciphertext) - 16}
    return {'kind': 'classical', 'count': len(ct),
            'blocks': [[str(c1), str(c2)] for c1, c2 in ct[:4]]}


def state():
    """Everything the page needs to draw the current screen."""
    level = engine.level
    m = level.mission
    records = {}
    for mission in missions.ALL_MISSIONS:
        r = engine.record(mission.number)
        records[mission.number] = None if r is None else {
            'points': r.points, 'hints_used': r.hints_used, 'seconds': r.seconds}
    return {
        'have_hybrid': ge.HAVE_HYBRID,
        'unlocked': sorted(engine.unlocked),
        'won': sorted(engine.won),
        'records': records,
        'total_score': engine.total_score,
        'measured_rate': engine.measured_rate,
        'level': {
            'mission': m.number, 'title': m.title, 'code': m.code,
            'is_bonus': m.is_bonus, 'mode': m.mode,
            'briefing': m.briefing, 'objective': m.objective, 'lesson': m.lesson,
            'secret_message': m.secret_message, 'candidates': list(m.candidates),
            'group': _group(level.group),
            'player_runs_setup': engine.player_runs_setup,
            'y': _int(level.public_key.y if level.public_key else None),
            'y_digits': len(str(level.public_key.y)) if level.public_key else 0,
            'plaintext': level.plaintext, 'bob_plaintext': level.bob_plaintext,
            'eve_plaintext': level.eve_plaintext, 'eve_x': _int(level.eve_x),
            'ciphertext': _ciphertext(level), 'tampered': level.tampered,
            'search': _search_result(level.search), 'estimate': _estimate(level.estimate),
            'hints_used': level.hints_used, 'hints_left': level.hints_left,
            'hints_shown': list(level.hints_shown), 'won': level.won,
            'points': level.points, 'potential_points': engine.potential_points,
            'notebook': [{'ok': o.ok, 'message': o.message} for o in engine.notebook(EVE)],
        },
    }


def _reply(ok, outcome=None, error=None, extra=None):
    data = {'ok': ok, 'outcome': _outcome(outcome), 'error': error, 'state': state()}
    if extra:
        data.update(extra)
    return json.dumps(data)


def call(action, *args):
    """Run one engine action by name, e.g. call('eve_check_key', 6)."""
    allowed = {'start_level', 'use_hint', 'generate_keys', 'alice_encrypt', 'bob_decrypt',
               'eve_check_key', 'eve_decrypt', 'show_estimate', 'tamper', 'unlock_all',
               'reset_game'}
    if action not in allowed:
        return _reply(False, error=f'Unknown action {action!r}.')
    try:
        outcome = getattr(engine, action)(*args)
    except GameError as exc:
        return _reply(False, error=str(exc))
    if not isinstance(outcome, ge.Outcome):
        outcome = None
    return _reply(True, outcome)


def search_start(chunk=400):
    global _search
    try:
        _search = engine.start_search(chunk=int(chunk))
    except GameError as exc:
        return _reply(False, error=str(exc))
    return _reply(True)


def search_step():
    """Try the next chunk of keys. Returns progress, and the outcome when done."""
    if _search is None:
        return _reply(False, error='No search is running.')
    result = _search.step()
    return json.dumps({'ok': not _search.cancelled, 'result': _search_result(result),
                       'done': _search.done, 'outcome': _outcome(_search.outcome)})


def summary():
    """Rows for the results chart, at the speed measured in Mission 3 if any."""
    rate = engine.measured_rate or attacker.DEFAULT_GUESSES_PER_SECOND
    rows = [{'number': r.number, 'title': r.title, 'bits': r.bits, 'won': r.won,
             'points': r.points, 'estimate': _estimate(r.estimate)}
            for r in engine.summary(rate)]
    return json.dumps({'rate': rate, 'measured': engine.measured_rate is not None,
                       'age_universe_log10_seconds': math.log10(
                           attacker.AGE_OF_UNIVERSE_YEARS * attacker.SECONDS_PER_YEAR),
                       'rows': rows})


def state_json():
    return json.dumps(state())

"""Tests for game_engine.py. Run: python -m unittest -v test_game_engine.py"""
import unittest

import attacker
import missions
from game_engine import (ALICE, BOB, EVE, GAME, MAX_CLASSICAL_CHARS, WON,
                         GameEngine, GameError, HAVE_HYBRID, format_seconds,
                         short_number)
from key_generation import ADVANCED, BEGINNER, FFDHE3072


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def win_level_1(engine):
    engine.eve_check_key(6)
    return engine.eve_decrypt()


def win_level_2(engine):
    engine.eve_check_key(126)
    return engine.eve_decrypt()


def win_level_3(engine):
    return engine.run_search()


def win_level_4(engine):
    engine.generate_keys()
    engine.alice_encrypt()
    engine.bob_decrypt()
    return engine.show_estimate()


class TestStart(unittest.TestCase):
    def test_new_game_starts_level_1_with_bob_and_alice_ready(self):
        engine = GameEngine()
        self.assertIs(engine.mission, missions.ROOKIE)
        self.assertEqual(engine.unlocked, {1})
        self.assertFalse(engine.bonus_unlocked)
        self.assertEqual(engine.player_roles, (EVE,))
        level = engine.level
        self.assertEqual(level.public_key.y, 8)
        self.assertEqual(level.plaintext, missions.ROOKIE.secret_message)
        self.assertIs(level.in_transit, level.sent)
        self.assertEqual([o.role for o in engine.log], [GAME, BOB, ALICE])
        self.assertEqual(engine.log[0].message, missions.ROOKIE.briefing)
        self.assertFalse(level.won)
        self.assertEqual(level.missing_steps,
                         {missions.KEY_RECOVERED, missions.MESSAGE_DECRYPTED})

    def test_listener_passed_to_constructor_sees_level_1_start(self):
        seen = []
        GameEngine(listener=seen.append)
        self.assertEqual([o.role for o in seen], [GAME, BOB, ALICE])

    def test_channel_never_shows_x(self):
        engine = GameEngine()
        view = engine.channel()
        self.assertEqual((view.p, view.g, view.y), (23, 5, 8))
        self.assertIs(view.ciphertext, engine.level.in_transit)
        self.assertFalse(view.tampered)
        self.assertFalse(hasattr(view, 'x'))
        self.assertNotIn('PrivateKey', repr(view))
        self.assertNotIn('PrivateKey', repr(engine.level))
        self.assertEqual(view.lines()[:3], ['p = 23', 'g = 5', 'y = 8'])
        self.assertIn('more blocks', view.lines()[-1])


class TestLevel1And2(unittest.TestCase):
    def setUp(self):
        self.engine = GameEngine()

    def test_wrong_then_right_guess(self):
        miss = self.engine.eve_check_key(4)
        self.assertFalse(miss.ok)
        self.assertEqual(miss.message, '5^4 mod 23 = 4, not 8.')
        self.assertIsNone(self.engine.level.eve_x)
        hit = self.engine.eve_check_key('6')
        self.assertTrue(hit.ok)
        self.assertEqual(hit.new_steps, {missions.KEY_RECOVERED})
        self.assertEqual(self.engine.level.eve_x, 6)
        self.assertFalse(hit.level_won)
        self.assertEqual([g.x for g in self.engine.level.guesses], [4, 6])

    def test_decrypt_wins_level_and_unlocks_level_2(self):
        with self.assertRaises(GameError):
            self.engine.eve_decrypt()          # no key recovered yet
        outcome = win_level_1(self.engine)
        self.assertTrue(outcome.ok and outcome.level_won)
        self.assertEqual(outcome.value, 'MEET AT 9PM')
        self.assertEqual(self.engine.level.points, 100)
        self.assertEqual(self.engine.total_score, 100)
        self.assertTrue(self.engine.is_won(1))
        self.assertEqual(self.engine.unlocked, {1, 2})
        self.assertEqual(self.engine.log[-1].action, WON)
        self.engine.next_level()
        self.assertIs(self.engine.mission, missions.AGENT)
        self.assertEqual(self.engine.level.public_key.y, 66)

    def test_wrong_key_does_not_read_the_message(self):
        for x in (4, 11, 17):
            outcome = self.engine.eve_decrypt(x)
            self.assertFalse(outcome.ok, x)
            self.assertIn('Wrong key', outcome.message)
        self.assertNotIn(missions.MESSAGE_DECRYPTED, self.engine.level.steps)

    def test_bad_input_is_a_readable_game_error(self):
        for bad in ('abc', '', '0', '22', None, 6.5):
            with self.assertRaises(GameError, msg=repr(bad)):
                self.engine.eve_check_key(bad)
        with self.assertRaises(ValueError):    # GameError is a ValueError
            self.engine.eve_check_key('-1')
        self.assertEqual(self.engine.level.guesses, [])

    def test_hints_lower_the_score(self):
        win_level_1(self.engine)
        self.engine.next_level()
        self.assertEqual(self.engine.potential_points, 100)
        first = self.engine.use_hint()
        self.assertIn('multiple of 7', first.message)
        self.engine.use_hint()
        self.assertEqual(self.engine.potential_points, 60)
        self.assertEqual(self.engine.level.hints_left, 1)
        self.engine.use_hint()
        self.assertFalse(self.engine.use_hint().ok)   # none left
        self.assertEqual(self.engine.level.hints_used, 3)
        win_level_2(self.engine)
        self.assertEqual(self.engine.level.points, 40)
        self.assertEqual(self.engine.total_score, 140)

    def test_alice_can_send_her_own_message(self):
        sent = self.engine.alice_encrypt('HELLO BOB')
        self.assertEqual(sent.role, ALICE)
        self.assertEqual(self.engine.bob_decrypt().value, 'HELLO BOB')
        win = win_level_1(self.engine)
        self.assertEqual(win.value, 'HELLO BOB')
        for bad in ('', '   ', 'x' * (MAX_CLASSICAL_CHARS + 1), 42):
            with self.assertRaises(GameError, msg=repr(bad)[:20]):
                self.engine.alice_encrypt(bad)

    def test_tools_that_do_not_belong_to_level_1(self):
        with self.assertRaises(GameError):
            self.engine.start_search()
        with self.assertRaises(GameError):
            self.engine.tamper()


class TestLocksAndProgression(unittest.TestCase):
    def test_locked_levels(self):
        engine = GameEngine()
        for number in (2, 3, 4, 5):
            with self.assertRaises(GameError):
                engine.start_level(number)
        with self.assertRaises(GameError):
            engine.next_level()
        with self.assertRaises(GameError):
            engine.start_level(9)

    def test_presenter_mode_unlocks_everything(self):
        engine = GameEngine()
        engine.unlock_all()
        self.assertEqual(engine.unlocked, {1, 2, 3, 4, 5})
        engine.start_level(3)
        self.assertIs(engine.mission, missions.SPECIALIST)

    def test_reset_level_gives_a_fresh_start(self):
        engine = GameEngine()
        engine.use_hint()
        engine.eve_check_key(6)
        engine.reset_level()
        self.assertIs(engine.mission, missions.ROOKIE)
        self.assertEqual(engine.level.hints_used, 0)
        self.assertIsNone(engine.level.eve_x)
        self.assertNotIn(missions.KEY_RECOVERED, engine.level.steps)
        self.assertEqual(len(engine.notebook(EVE)), 0)

    def test_replay_keeps_the_best_score(self):
        engine = GameEngine()
        win_level_1(engine)
        engine.reset_level()
        engine.use_hint()
        engine.use_hint()
        win_level_1(engine)
        self.assertEqual(engine.level.points, 60)
        self.assertEqual(engine.record(1).points, 100)
        self.assertEqual(engine.total_score, 100)

    def test_reset_game(self):
        engine = GameEngine()
        win_level_1(engine)
        engine.next_level()
        engine.reset_game()
        self.assertIs(engine.mission, missions.ROOKIE)
        self.assertEqual(engine.unlocked, {1})
        self.assertEqual(engine.total_score, 0)
        self.assertEqual(len(engine.log), 3)

    def test_scoring_can_be_turned_off(self):
        engine = GameEngine(scoring=False)
        engine.use_hint()
        self.assertIsNone(engine.potential_points)
        win_level_1(engine)
        self.assertIsNone(engine.level.points)
        self.assertEqual(engine.total_score, 0)
        self.assertTrue(engine.is_won(1))

    def test_timer_stops_when_the_level_is_won(self):
        clock = FakeClock()
        engine = GameEngine(clock=clock)
        clock.now += 12
        self.assertEqual(engine.elapsed_seconds, 12)
        win_level_1(engine)
        clock.now += 50
        self.assertEqual(engine.elapsed_seconds, 12)
        self.assertEqual(engine.record(1).seconds, 12)

    def test_listeners_and_eves_notebook(self):
        engine = GameEngine()
        seen = []
        engine.add_listener(seen.append)
        engine.eve_check_key(4)
        engine.use_hint()
        engine.eve_check_key(6)
        self.assertEqual([o.role for o in seen], [EVE, GAME, EVE])
        notes = engine.notebook(EVE)
        self.assertEqual([o.ok for o in notes], [False, True])
        engine.remove_listener(seen.append)
        engine.eve_decrypt()
        self.assertEqual(len(seen), 3)


class TestLevel3Search(unittest.TestCase):
    def setUp(self):
        self.engine = GameEngine()
        self.engine.unlock_all()
        self.engine.start_level(3)

    def test_step_by_step_search_like_a_tkinter_loop(self):
        level = self.engine.level
        self.assertTrue(level.public_key.group is ADVANCED)
        run = self.engine.start_search(chunk=500)
        counts = []
        while not run.done:
            counts.append(run.step().attempts)
            self.assertIs(level.search, run.result)
        self.assertEqual(counts, sorted(counts))
        self.assertEqual(run.result.x, level.private_key.x)
        self.assertTrue(run.outcome.ok and run.outcome.level_won)
        self.assertEqual(run.outcome.new_steps,
                         {missions.SEARCH_RUN, missions.KEY_RECOVERED})
        self.assertEqual(level.eve_x, level.private_key.x)
        self.assertTrue(self.engine.eve_decrypt().ok)
        self.assertEqual(run.step(), run.result)   # finished runs do nothing

    def test_one_search_at_a_time(self):
        while self.engine.level.private_key.x < 3:
            self.engine.generate_keys()
        run = self.engine.start_search(chunk=1)
        run.step()
        with self.assertRaises(GameError):
            self.engine.start_search()
        run.run_to_end()
        self.engine.start_search()                 # fine once it is done

    def test_reset_cancels_a_running_search(self):
        self.engine.generate_keys()                # fresh random key
        while self.engine.level.private_key.x < 3:
            self.engine.generate_keys()
        run = self.engine.start_search(chunk=1)
        run.step()
        self.engine.reset_level()
        self.assertTrue(run.cancelled and run.done)
        run.step()
        self.assertIsNone(run.outcome)
        self.assertNotIn(missions.SEARCH_RUN, self.engine.level.steps)
        self.assertIsNone(self.engine.level.search)

    def test_limited_search_can_fail(self):
        engine = self.engine
        while engine.level.private_key.x <= 10:
            engine.generate_keys()
        outcome = engine.run_search(limit=10)
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.new_steps, {missions.SEARCH_RUN})
        self.assertFalse(engine.level.won)

    def test_new_key_also_resends_alices_message(self):
        before = self.engine.level.sent
        self.engine.generate_keys()
        self.assertIsNot(self.engine.level.sent, before)
        self.assertEqual(self.engine.bob_decrypt().value,
                         missions.SPECIALIST.secret_message)

    def test_bad_search_arguments(self):
        for kwargs in ({'chunk': 0}, {'chunk': 'big'}, {'limit': 0}):
            with self.assertRaises(GameError, msg=kwargs):
                self.engine.start_search(**kwargs)


class TestLevel4(unittest.TestCase):
    def test_master_flow(self):
        engine = GameEngine()
        for win in (win_level_1, win_level_2, win_level_3):
            win(engine)
            engine.next_level()
        self.assertIs(engine.mission, missions.MASTER)
        self.assertEqual(engine.player_roles, (ALICE, BOB, EVE))
        self.assertIsNone(engine.level.public_key)    # the player does this
        with self.assertRaises(GameError):
            engine.alice_encrypt()
        with self.assertRaises(GameError):
            engine.bob_decrypt()
        keys = engine.generate_keys()
        self.assertEqual(keys.role, BOB)
        self.assertIn('3072-bit', keys.message)
        self.assertIn('digits', engine.channel().lines()[2])
        with self.assertRaises(GameError):
            engine.bob_decrypt()                      # nothing sent yet
        engine.alice_encrypt()
        self.assertEqual(engine.bob_decrypt().value, missions.MASTER.secret_message)
        with self.assertRaises(GameError) as caught:
            engine.start_search()
        self.assertIn('Estimate', str(caught.exception))
        self.assertFalse(engine.level.won)
        outcome = engine.show_estimate(use_measured_rate=True)
        self.assertTrue(outcome.level_won)
        self.assertGreater(outcome.value.log10_years, 900)
        self.assertEqual(outcome.value.guesses_per_second, engine.measured_rate)
        self.assertTrue(engine.all_levels_won)
        self.assertTrue(engine.bonus_unlocked)
        self.assertEqual(engine.total_score, 400)


@unittest.skipUnless(HAVE_HYBRID, 'cryptography not installed')
class TestHybridBonus(unittest.TestCase):
    def setUp(self):
        self.engine = GameEngine()
        self.engine.unlock_all()

    def test_bonus_needs_level_4(self):
        engine = GameEngine()
        with self.assertRaises(GameError):
            engine.start_level(5)

    def test_tamper_is_rejected_and_wins_the_bonus(self):
        engine = self.engine
        engine.start_level(4)
        engine.generate_keys()
        master_y = engine.level.public_key.y
        engine.start_level(5)
        self.assertTrue(engine.level.is_hybrid)
        with self.assertRaises(GameError):
            engine.tamper()                           # nothing sent yet
        engine.generate_keys()
        self.assertNotEqual(engine.level.public_key.y, master_y)
        self.assertIs(engine.level.public_key.group, FFDHE3072)
        engine.alice_encrypt()
        self.assertIn('AES-GCM', engine.channel().lines()[-1])
        self.assertEqual(engine.bob_decrypt().value, missions.BONUS.secret_message)
        engine.tamper()
        engine.tamper()                    # twice still means one change
        self.assertTrue(engine.channel().tampered)
        rejected = engine.bob_decrypt()
        self.assertFalse(rejected.ok)
        self.assertIn('Authentication failed', rejected.message)
        self.assertEqual(rejected.new_steps, {missions.TAMPER_REJECTED})
        self.assertTrue(rejected.level_won)
        self.assertIsNone(engine.level.bob_plaintext)
        engine.alice_encrypt('Resent, clean copy.')   # a fresh packet gets through
        self.assertFalse(engine.channel().tampered)
        self.assertEqual(engine.bob_decrypt().value, 'Resent, clean copy.')

    def test_tamper_before_bob_reads_it(self):
        engine = self.engine
        engine.start_level(5)
        engine.generate_keys()
        engine.alice_encrypt()
        engine.tamper(index=-1, mask=0x80)            # last byte of the tag
        self.assertFalse(engine.bob_decrypt().ok)
        self.assertFalse(engine.level.won)            # Bob never read it
        engine.alice_encrypt()
        self.assertTrue(engine.bob_decrypt().level_won)
        with self.assertRaises(GameError):
            engine.tamper(index=10 ** 6)

    def test_eve_cannot_attack_the_key_in_the_bonus(self):
        engine = self.engine
        engine.start_level(5)
        engine.generate_keys()
        engine.alice_encrypt()
        for action in (lambda: engine.eve_check_key(5), engine.eve_decrypt,
                       engine.start_search):
            with self.assertRaises(GameError):
                action()

    def test_full_game_and_summary(self):
        engine = GameEngine()
        for win in (win_level_1, win_level_2, win_level_3, win_level_4):
            self.assertTrue(win(engine).level_won)
            engine.next_level()
        self.assertIs(engine.mission, missions.BONUS)
        engine.generate_keys()
        engine.alice_encrypt()
        engine.bob_decrypt()
        engine.tamper()
        self.assertTrue(engine.bob_decrypt().level_won)
        self.assertEqual(engine.won, {1, 2, 3, 4, 5})
        self.assertEqual(engine.total_score, 500)
        with self.assertRaises(GameError):
            engine.next_level()
        rows = engine.summary()
        self.assertEqual([r.number for r in rows], [1, 2, 3, 4, 5])
        self.assertTrue(all(r.won for r in rows))
        self.assertEqual([r.bits for r in rows], [5, 9, 16, 3072, 3072])
        years = [r.estimate.log10_years for r in rows]
        self.assertEqual(years[:4], sorted(years[:4]))
        self.assertGreater(years[3], 900)


class TestHelpers(unittest.TestCase):
    def test_short_number(self):
        self.assertEqual(short_number(8), '8')
        self.assertEqual(short_number(65063), '65,063')
        big = short_number(FFDHE3072.p)
        self.assertIn('…', big)
        self.assertTrue(big.endswith('(925 digits)'))

    def test_format_seconds(self):
        self.assertEqual(format_seconds(0.00001), 'under 0.1 ms')
        self.assertEqual(format_seconds(0.0125), '12.5 ms')
        self.assertEqual(format_seconds(1.3), '1.30 s')

    def test_estimate_works_in_every_level(self):
        engine = GameEngine()
        outcome = engine.show_estimate(guesses_per_second=10 ** 6)
        self.assertEqual(outcome.value.keyspace, BEGINNER.order - 1)
        with self.assertRaises(GameError):
            engine.show_estimate(guesses_per_second=0)
        self.assertEqual(attacker.estimate(ADVANCED).keyspace, 65061)


if __name__ == '__main__':
    unittest.main()

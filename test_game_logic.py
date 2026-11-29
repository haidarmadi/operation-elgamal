"""Tests for missions.py and attacker.py. Run: python -m unittest -v test_game_logic.py"""
import time
import unittest

import attacker
import missions
from decryption import decrypt
from encryption import encrypt, encrypt_text
from key_generation import (ADVANCED, BEGINNER, FFDHE3072, INTERMEDIATE,
                            generate_keys)

try:
    from cryptography.exceptions import InvalidTag
    from hybrid_decryption import hybrid_decrypt_text
    from hybrid_encryption import hybrid_encrypt
    HAVE_CRYPTOGRAPHY = True
except ImportError:
    HAVE_CRYPTOGRAPHY = False


class TestGuideNumbers(unittest.TestCase):
    def test_level1_numbers(self):
        self.assertEqual((BEGINNER.p, BEGINNER.g), (23, 5))
        self.assertEqual(pow(5, 6, 23), 8)
        self.assertEqual((missions.ROOKIE.answer_x, missions.ROOKIE.expected_y), (6, 8))

    def test_level2_numbers(self):
        self.assertEqual((INTERMEDIATE.p, INTERMEDIATE.g), (467, 2))
        self.assertEqual(pow(2, 126, 467), 66)
        self.assertEqual((missions.AGENT.answer_x, missions.AGENT.expected_y), (126, 66))

    def test_level3_and_4_groups(self):
        self.assertEqual((ADVANCED.p, ADVANCED.g), (65063, 5))
        self.assertIs(missions.SPECIALIST.group, ADVANCED)
        self.assertIs(missions.MASTER.group, FFDHE3072)
        self.assertIs(missions.HYBRID_BONUS.group, FFDHE3072)

    def test_answers_are_the_only_solutions(self):
        for m in (missions.ROOKIE, missions.AGENT):
            g = m.group
            solutions = [x for x in range(1, g.order) if pow(g.g, x, g.p) == m.expected_y]
            self.assertEqual(solutions, [m.answer_x], m.title)


class TestMissions(unittest.TestCase):
    def test_order_and_lookup(self):
        self.assertEqual([m.number for m in missions.ALL_MISSIONS], [1, 2, 3, 4, 5])
        self.assertIs(missions.get_mission(3), missions.SPECIALIST)
        self.assertIs(missions.next_mission(missions.MASTER), missions.BONUS)
        self.assertIsNone(missions.next_mission(missions.BONUS))
        self.assertEqual(missions.BONUS.unlocked_by, 4)
        with self.assertRaises(ValueError):
            missions.get_mission(9)

    def test_candidates(self):
        for m in (missions.ROOKIE, missions.AGENT):
            self.assertEqual(len(set(m.candidates)), 4)
            self.assertIn(m.answer_x, m.candidates)
            public, _ = generate_keys(m.group, x=m.answer_x)
            results = attacker.check_candidates(public, m.candidates)
            self.assertEqual([r.x for r in results if r.correct], [m.answer_x])

    def test_level2_candidates_fit_the_hint(self):
        for x in missions.AGENT.candidates:
            self.assertTrue(100 <= x <= 150 and x % 7 == 0, x)

    def test_fields_are_consistent(self):
        for m in missions.ALL_MISSIONS:
            self.assertTrue(m.required_steps <= missions.ALL_STEPS, m.title)
            self.assertTrue(m.hints and m.secret_message and m.lesson, m.title)
            if m.answer_x is not None:
                self.assertTrue(m.group.toy, m.title)
        self.assertEqual([m.allows_search for m in missions.LEVELS],
                         [False, False, True, False])
        self.assertTrue(missions.MASTER.allows_estimate)

    def test_secret_messages_fit_each_group(self):
        for m in missions.LEVELS[:3]:
            public, private = generate_keys(m.group, x=m.answer_x)
            ct = encrypt_text(m.secret_message, public)
            self.assertEqual(attacker.eve_decrypt_text(ct, m.group, private.x),
                             m.secret_message)

    def test_win_conditions(self):
        m = missions.ROOKIE
        self.assertFalse(missions.is_complete(m, set()))
        self.assertFalse(missions.is_complete(m, {missions.KEY_RECOVERED}))
        self.assertEqual(missions.missing_steps(m, {missions.KEY_RECOVERED}),
                         {missions.MESSAGE_DECRYPTED})
        self.assertTrue(missions.is_complete(
            m, [missions.KEY_RECOVERED, missions.MESSAGE_DECRYPTED, missions.SEARCH_RUN]))
        self.assertFalse(missions.is_complete(missions.MASTER, {missions.BOB_DECRYPTED}))
        self.assertIn(missions.TAMPER_REJECTED, missions.BONUS.required_steps)

    def test_answer_and_score(self):
        self.assertTrue(missions.is_correct_answer(missions.ROOKIE, 6))
        self.assertFalse(missions.is_correct_answer(missions.ROOKIE, 4))
        self.assertFalse(missions.is_correct_answer(missions.SPECIALIST, 6))
        self.assertEqual(missions.score(missions.AGENT, 0), 100)
        self.assertEqual(missions.score(missions.AGENT, 2), 60)
        self.assertEqual(missions.score(missions.AGENT, 99), 40)


class TestGuessing(unittest.TestCase):
    def setUp(self):
        self.public, _ = generate_keys(BEGINNER, x=6)

    def test_correct_and_wrong_guess(self):
        hit = attacker.check_guess(self.public, 6)
        self.assertTrue(hit.correct)
        self.assertEqual(hit.explanation, '5^6 mod 23 = 8. Match!')
        miss = attacker.check_guess(self.public, '4')
        self.assertFalse(miss.correct)
        self.assertEqual(miss.explanation, '5^4 mod 23 = 4, not 8.')

    def test_parsing_and_bad_input(self):
        self.assertEqual(attacker.parse_exponent(' 65,000 ', ADVANCED), 65000)
        for bad in ('', 'abc', '-3', '0', '22', '6.0', '²', 6.0, True, None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                attacker.check_guess(self.public, bad)

    def test_wrong_key_does_not_reveal_message(self):
        public, _ = generate_keys(BEGINNER, x=6)
        ct = encrypt_text('MEET AT 9PM', public)
        for wrong in (4, 11):
            try:
                text = attacker.eve_decrypt_text(ct, BEGINNER, wrong)
            except ValueError:
                continue
            self.assertNotEqual(text, 'MEET AT 9PM')


class TestBruteForce(unittest.TestCase):
    def test_recovers_random_level3_keys(self):
        for _ in range(3):
            public, private = generate_keys(ADVANCED)
            result = attacker.brute_force(public)
            self.assertTrue(result.found and result.done)
            self.assertEqual(result.x, private.x)
            self.assertEqual(result.attempts, private.x)
            self.assertLessEqual(result.attempts, ADVANCED.order - 1)
            self.assertGreaterEqual(result.elapsed, 0)

    def test_worst_case_key(self):
        public, _ = generate_keys(ADVANCED, x=ADVANCED.order - 1)
        result = attacker.brute_force(public)
        self.assertEqual((result.x, result.attempts), (65061, 65061))

    def test_limit_is_respected(self):
        public, _ = generate_keys(ADVANCED, x=50000)
        result = attacker.brute_force(public, limit=1000)
        self.assertFalse(result.found)
        self.assertTrue(result.done)
        self.assertEqual(result.attempts, 1000)
        with self.assertRaises(ValueError):
            attacker.brute_force(public, limit=0)

    def test_steps_for_a_tkinter_counter(self):
        public, private = generate_keys(ADVANCED, x=4321)
        steps = list(attacker.brute_force_steps(public, chunk=1000))
        self.assertEqual([s.attempts for s in steps[:-1]], [1000, 2000, 3000, 4000])
        self.assertFalse(any(s.done for s in steps[:-1]))
        self.assertEqual((steps[-1].x, steps[-1].done), (4321, True))
        elapsed = [s.elapsed for s in steps]
        self.assertEqual(elapsed, sorted(elapsed))

    def test_never_searches_ffdhe3072(self):
        public, _ = generate_keys(FFDHE3072)
        start = time.perf_counter()
        with self.assertRaises(ValueError):
            attacker.brute_force(public)
        with self.assertRaises(ValueError):
            next(attacker.brute_force_steps(public))
        self.assertLess(time.perf_counter() - start, 1.0)


class TestEstimate(unittest.TestCase):
    def test_ffdhe3072_is_infeasible(self):
        start = time.perf_counter()
        est = attacker.estimate(FFDHE3072)
        self.assertLess(time.perf_counter() - start, 0.1)
        self.assertEqual(est.bits, 3072)
        self.assertGreater(est.log10_keyspace, 924)
        self.assertGreater(est.log10_years, 900)
        self.assertIsNone(est.seconds)
        self.assertEqual(est.best_known_bits, 128)
        summary = est.summary(unicode=False)
        self.assertIn('10^924 keys', summary)
        self.assertIn('10^905 years', summary)
        self.assertIn('2^128', summary)
        self.assertIn('10⁹⁰⁵ years', est.summary())

    def test_toy_groups_are_quick(self):
        est = attacker.estimate(ADVANCED, guesses_per_second=1_000_000)
        self.assertEqual(est.keyspace, 65061)
        self.assertAlmostEqual(est.seconds, 0.065061, places=6)
        self.assertEqual(est.duration_text(), '65 milliseconds')
        self.assertIn('65,061 keys', est.summary())

    def test_rate_from_a_search(self):
        public, _ = generate_keys(ADVANCED, x=60000)
        rate = attacker.brute_force(public).rate
        self.assertGreater(attacker.estimate(FFDHE3072, rate).log10_years, 900)
        for bad in (0, -5, float('inf'), 'fast', True):
            with self.assertRaises(ValueError, msg=repr(bad)):
                attacker.estimate(FFDHE3072, bad)

    def test_durations(self):
        self.assertEqual(attacker.format_duration(-5), 'under a millisecond')
        self.assertEqual(attacker.format_duration(1), '10.0 seconds')
        self.assertEqual(attacker.format_duration(4), '2.8 hours')
        self.assertEqual(attacker.power_of_ten(905), '10⁹⁰⁵')


class TestActiveAttacks(unittest.TestCase):
    def test_classical_elgamal_is_malleable(self):
        public, private = generate_keys(INTERMEDIATE, x=126)
        block = encrypt(100, public)
        mauled = attacker.maul_ciphertext(block, 2, INTERMEDIATE)
        self.assertEqual(decrypt(mauled, private), 200)

    @unittest.skipUnless(HAVE_CRYPTOGRAPHY, 'cryptography not installed')
    def test_hybrid_tamper_is_rejected(self):
        public, private = generate_keys(FFDHE3072)
        message = missions.BONUS.secret_message
        packet = hybrid_encrypt(message, public)
        self.assertEqual(hybrid_decrypt_text(packet, private), message)
        for index in (0, -1):  # first ciphertext byte, last tag byte
            bad = attacker.tamper_packet(packet, index)
            self.assertNotEqual(bad.ciphertext, packet.ciphertext)
            with self.assertRaises(InvalidTag):
                hybrid_decrypt_text(bad, private)
        with self.assertRaises(ValueError):
            attacker.tamper_packet(packet, len(packet.ciphertext))


if __name__ == '__main__':
    unittest.main()

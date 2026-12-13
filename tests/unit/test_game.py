"""Unit tests for guessing_game.game and the module entry point."""

import datetime
import os
import random
import sys
import unittest
from unittest import mock

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from guessing_game import game  # noqa: E402
from guessing_game import __main__ as entry  # noqa: E402


def scripted(lines):
    """Return (input_fn, outputs, queue); input_fn replays lines then raises EOFError."""
    queue = list(lines)
    outputs = []

    def input_fn(prompt=""):
        if not queue:
            raise EOFError
        return queue.pop(0)

    return input_fn, outputs, queue


# A date on which the guesses 1, 2, 5 and 9 used by PlayTests are not golden,
# so output line positions do not depend on the day the tests run.
PLAIN_DAY = datetime.date(2026, 1, 7)


def run(secret, lines, **kwargs):
    kwargs.setdefault("date", PLAIN_DAY)
    input_fn, outputs, queue = scripted(lines)
    result = game.play(secret, input_fn=input_fn, output_fn=outputs.append, **kwargs)
    return result, outputs, queue


class GenerateSecretTests(unittest.TestCase):
    def test_uses_given_rng(self):
        rng = mock.Mock()
        rng.randint.return_value = 17
        self.assertEqual(game.generate_secret(1, 100, rng=rng), 17)
        rng.randint.assert_called_once_with(1, 100)

    def test_single_value_range(self):
        self.assertEqual(game.generate_secret(3, 3), 3)

    def test_seeded_rng_is_reproducible(self):
        self.assertEqual(game.generate_secret(rng=random.Random(9)),
                         game.generate_secret(rng=random.Random(9)))


class ParseGuessTests(unittest.TestCase):
    def test_accepts_plain_and_padded_integers(self):
        self.assertEqual(game.parse_guess("7"), 7)
        self.assertEqual(game.parse_guess(" 7\n"), 7)
        self.assertEqual(game.parse_guess("+7"), 7)
        self.assertEqual(game.parse_guess("007"), 7)

    def test_rejects_non_integers(self):
        for text in ("", " ", "seven", "7.0", "7,0", "1_0", "--7", "+", "٧"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    game.parse_guess(text)

    def test_rejects_out_of_range(self):
        for text in ("0", "101", "-3", "+0"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    game.parse_guess(text)

    def test_very_long_number_is_rejected_without_echo(self):
        text = "1" * 10000
        with self.assertRaises(ValueError) as ctx:
            game.parse_guess(text)
        self.assertNotIn("1111", str(ctx.exception))

    def test_message_mentions_range(self):
        with self.assertRaises(ValueError) as ctx:
            game.parse_guess("x", low=5, high=9)
        self.assertIn("5", str(ctx.exception))
        self.assertIn("9", str(ctx.exception))


class CheckGuessTests(unittest.TestCase):
    def test_results(self):
        self.assertEqual(game.check_guess(10, 5), "higher")
        self.assertEqual(game.check_guess(10, 15), "lower")
        self.assertEqual(game.check_guess(10, 10), "correct")


class PlayTests(unittest.TestCase):
    def test_win_on_first_guess(self):
        result, outputs, _ = run(5, ["5"])
        self.assertTrue(result)
        self.assertIn("1 guess.", outputs[-1])

    def test_hint_on_every_wrong_guess_including_last(self):
        result, outputs, _ = run(5, ["1", "9"], max_attempts=2)
        self.assertFalse(result)
        self.assertIn("higher", outputs[1])
        self.assertIn("lower", outputs[2])
        self.assertIn("5", outputs[-1])

    def test_remaining_count_decreases(self):
        _, outputs, _ = run(5, ["1", "2"])
        self.assertIn("6 guesses left", outputs[1])
        self.assertIn("5 guesses left", outputs[2])

    def test_invalid_input_does_not_count(self):
        result, _, queue = run(5, ["x", "1", "y", "5"], max_attempts=2)
        self.assertTrue(result)
        self.assertEqual(queue, [])

    def test_eof_returns_false(self):
        result, _, _ = run(5, [])
        self.assertFalse(result)

    def test_stops_reading_after_loss(self):
        result, _, queue = run(5, ["1", "5"], max_attempts=1)
        self.assertFalse(result)
        self.assertEqual(queue, ["5"])


class GoldenNumbersTests(unittest.TestCase):
    def test_fifty_distinct_numbers_in_range(self):
        golden = game.golden_numbers(datetime.date(2026, 12, 13))
        self.assertEqual(len(golden), 50)
        self.assertTrue(golden <= set(range(1, 101)))

    def test_same_date_same_set(self):
        self.assertEqual(game.golden_numbers(datetime.date(2026, 12, 13)),
                         game.golden_numbers(datetime.date(2026, 12, 13)))

    def test_seed_is_yyyymmdd(self):
        expected = frozenset(random.Random(20261213).sample(range(1, 101), 50))
        self.assertEqual(game.golden_numbers(datetime.date(2026, 12, 13)), expected)

    def test_not_affected_by_global_random_state(self):
        day = datetime.date(2026, 12, 13)
        first = game.golden_numbers(day)
        random.seed(1)
        random.random()
        self.assertEqual(game.golden_numbers(day), first)

    def test_plain_day_fixture_has_no_golden_test_guesses(self):
        self.assertFalse(game.golden_numbers(PLAIN_DAY) & {1, 2, 5, 9})


class PlayGoldenTests(unittest.TestCase):
    def setUp(self):
        golden = game.golden_numbers(PLAIN_DAY)
        self.golden = sorted(golden)
        self.plain = sorted(set(range(1, 101)) - golden)

    def test_golden_guess_prints_message_after_feedback(self):
        guess = self.golden[0]
        _, outputs, _ = run(100 if guess != 100 else 1, [str(guess)])
        self.assertIn("Go ", outputs[1])
        self.assertEqual(outputs[2], game.GOLDEN_MESSAGE)

    def test_golden_winning_guess_prints_message_after_win(self):
        guess = self.golden[0]
        result, outputs, _ = run(guess, [str(guess)])
        self.assertTrue(result)
        self.assertIn("Correct!", outputs[1])
        self.assertEqual(outputs[2], game.GOLDEN_MESSAGE)
        self.assertEqual(len(outputs), 3)

    def test_golden_last_guess_prints_message_before_loss(self):
        guess = self.golden[0]
        result, outputs, _ = run(self.plain[0], [str(guess)], max_attempts=1)
        self.assertFalse(result)
        self.assertEqual(outputs[2], game.GOLDEN_MESSAGE)
        self.assertIn("Out of guesses", outputs[3])

    def test_plain_guess_prints_no_message(self):
        _, outputs, _ = run(self.plain[-1], [str(self.plain[0])])
        self.assertNotIn(game.GOLDEN_MESSAGE, outputs)

    def test_invalid_input_prints_no_message(self):
        guess = self.golden[0]
        _, outputs, _ = run(42, ["%d.0" % guess, "0", "101", ""])
        self.assertNotIn(game.GOLDEN_MESSAGE, outputs)

    def test_default_date_is_today(self):
        today = datetime.date.today()
        with mock.patch.object(game, "golden_numbers", wraps=game.golden_numbers) as gn:
            input_fn, outputs, _ = scripted(["42"])
            game.play(42, input_fn=input_fn, output_fn=outputs.append)
        gn.assert_called_once_with(today)


class MainTests(unittest.TestCase):
    def test_main_returns_zero_and_uses_generate_secret(self):
        with mock.patch.object(game, "generate_secret", return_value=4) as gen, \
                mock.patch.object(game, "play", return_value=False) as play:
            self.assertEqual(entry.main(), 0)
        gen.assert_called_once_with()
        play.assert_called_once_with(4)


if __name__ == "__main__":
    unittest.main()

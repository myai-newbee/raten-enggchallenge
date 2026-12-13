"""QA acceptance tests for issue #6 (daily golden numbers).

Derived only from work/6/requirements.md. Test methods are named
test_AC<n>_<behaviour>; the AC<n>_<behaviour> part maps each test to its
acceptance criterion.

Interface assumptions (the requirements do not name them):
- game.golden_numbers(date) returns a collection of ints for a datetime.date.
- game.play(..., date=<datetime.date>) uses the supplied date for the golden set.
Several tests derive the golden set only from play() output, so they do not
depend on the golden_numbers name.
"""

import datetime
import os
import subprocess
import sys
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from guessing_game import game  # noqa: E402  (module under test)

GOLDEN_MESSAGE = "By the way, you have chosen one of the golden numbers! It's your luck day"
SUBPROCESS_TIMEOUT = 60

DAY = datetime.date(2026, 12, 13)
OTHER_DAY = datetime.date(2026, 12, 14)
FAR_DATES = [
    datetime.date(1, 1, 1),
    datetime.date(1970, 1, 1),
    datetime.date(2000, 2, 29),
    datetime.date(2026, 12, 31),
    datetime.date(2027, 1, 1),
    datetime.date(9999, 12, 31),
]


class ScriptedSession:
    """Fake terminal: feeds scripted lines and records output per input line."""

    def __init__(self, lines):
        self._lines = list(lines)
        self.events = []

    def input_fn(self, *args, **kwargs):
        if not self._lines:
            raise EOFError
        line = self._lines.pop(0)
        self.events.append(("in", line))
        return line

    def output_fn(self, *args, **kwargs):
        self.events.append(("out", " ".join(str(a) for a in args)))

    @property
    def remaining(self):
        return len(self._lines)

    def all_output(self):
        return "\n".join(t for kind, t in self.events if kind == "out")

    def responses(self):
        """Output lines (as a list) produced after each consumed input line."""
        result = []
        current = None
        for kind, text in self.events:
            if kind == "in":
                if current is not None:
                    result.append(current)
                current = []
            elif kind == "out" and current is not None:
                current.append(text)
        if current is not None:
            result.append(current)
        return result


def run_play(secret, lines, date=DAY, **kwargs):
    session = ScriptedSession(lines)
    result = game.play(secret, input_fn=session.input_fn, output_fn=session.output_fn,
                       date=date, **kwargs)
    return result, session


def golden_set(date):
    return set(game.golden_numbers(date))


def golden_set_via_play(date):
    """Find the golden set using only play() output: one guess per game."""
    found = set()
    for n in range(1, 101):
        secret = 50 if n != 50 else 51
        _, s = run_play(secret, [str(n)], date=date)
        if GOLDEN_MESSAGE in s.all_output():
            found.add(n)
    return found


def pick(date, golden=True):
    """Return a sorted list of golden (or non-golden) numbers for a date."""
    g = golden_set(date)
    return sorted(g) if golden else sorted(set(range(1, 101)) - g)


class AC1FiftyGoldenNumbers(unittest.TestCase):
    def test_AC1_exactly_50_distinct_numbers_in_range(self):
        result = list(game.golden_numbers(DAY))
        self.assertEqual(len(result), 50)
        self.assertEqual(len(set(result)), 50, "golden numbers contain duplicates")
        for n in result:
            self.assertIsInstance(n, int)
            self.assertNotIsInstance(n, bool)
            self.assertIn(n, range(1, 101))

    def test_AC1_fifty_numbers_for_far_apart_dates(self):
        for d in FAR_DATES:
            with self.subTest(date=d.isoformat()):
                result = list(game.golden_numbers(d))
                self.assertEqual(len(result), 50)
                self.assertTrue(set(result) <= set(range(1, 101)))
                self.assertEqual(len(set(result)), 50)

    def test_AC1_fifty_numbers_every_day_of_a_year(self):
        start = datetime.date(2026, 1, 1)
        for i in range(366):
            d = start + datetime.timedelta(days=i)
            g = golden_set(d)
            self.assertEqual(len(g), 50, d.isoformat())
            self.assertTrue(g <= set(range(1, 101)), d.isoformat())

    def test_AC1_play_shows_message_for_exactly_50_guesses(self):
        self.assertEqual(len(golden_set_via_play(DAY)), 50)

    def test_AC1_boundaries_1_and_100_can_be_golden(self):
        seen = set()
        start = datetime.date(2026, 1, 1)
        for i in range(366):
            seen |= golden_set(start + datetime.timedelta(days=i))
        self.assertIn(1, seen, "1 is never golden across a year")
        self.assertIn(100, seen, "100 is never golden across a year")


class AC2SeededByDate(unittest.TestCase):
    def test_AC2_same_date_same_set(self):
        self.assertEqual(golden_set(DAY), golden_set(DAY))
        self.assertEqual(golden_set(DAY), golden_set(datetime.date(2026, 12, 13)))

    def test_AC2_same_date_same_set_for_far_dates(self):
        for d in FAR_DATES:
            with self.subTest(date=d.isoformat()):
                self.assertEqual(golden_set(d), golden_set(datetime.date(d.year, d.month, d.day)))

    def test_AC2_call_order_does_not_change_set(self):
        first = golden_set(DAY)
        for d in FAR_DATES:
            golden_set(d)
        game.generate_secret()
        self.assertEqual(golden_set(DAY), first)

    def test_AC2_different_dates_can_differ(self):
        start = datetime.date(2026, 1, 1)
        sets = {frozenset(golden_set(start + datetime.timedelta(days=i))) for i in range(30)}
        self.assertGreater(len(sets), 1, "every date gives the same golden set")

    def test_AC2_far_apart_dates_not_all_identical(self):
        sets = {frozenset(golden_set(d)) for d in FAR_DATES}
        self.assertGreater(len(sets), 1)

    def test_AC2_play_agrees_with_golden_set(self):
        self.assertEqual(golden_set_via_play(DAY), golden_set(DAY))

    def test_AC2_same_set_across_processes_and_hash_seeds(self):
        code = (
            "import datetime, sys\n"
            "sys.path.insert(0, %r)\n"
            "from guessing_game import game\n"
            "print(sorted(game.golden_numbers(datetime.date(2026, 12, 13))))\n" % REPO_ROOT
        )
        outputs = set()
        for hash_seed in ("0", "1", "12345"):
            env = dict(os.environ)
            env["PYTHONHASHSEED"] = hash_seed
            proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                                  cwd=REPO_ROOT, env=env, timeout=SUBPROCESS_TIMEOUT)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            outputs.add(proc.stdout.strip())
        self.assertEqual(len(outputs), 1, "golden set depends on process or hash seed")
        self.assertEqual(outputs.pop(), str(sorted(golden_set(DAY))))


class AC3GoldenMessage(unittest.TestCase):
    def test_AC3_message_after_higher_feedback(self):
        g = [n for n in pick(DAY) if n < 100]
        guess = g[0]
        _, s = run_play(100 if guess != 100 else 99, [str(guess)])
        lines = s.responses()[0]
        self.assertIn(GOLDEN_MESSAGE, lines)
        idx = lines.index(GOLDEN_MESSAGE)
        self.assertTrue(any("higher" in l.lower() for l in lines[:idx]),
                        "normal feedback missing or not before golden message: %r" % lines)

    def test_AC3_message_after_lower_feedback(self):
        guess = [n for n in pick(DAY) if n > 1][-1]
        _, s = run_play(1, [str(guess)])
        lines = s.responses()[0]
        self.assertIn(GOLDEN_MESSAGE, lines)
        idx = lines.index(GOLDEN_MESSAGE)
        self.assertTrue(any("lower" in l.lower() for l in lines[:idx]), lines)

    def test_AC3_message_with_winning_guess(self):
        guess = pick(DAY)[0]
        result, s = run_play(guess, ["%d" % guess])
        self.assertIs(result, True)
        lines = s.responses()[0]
        self.assertIn(GOLDEN_MESSAGE, lines)
        idx = lines.index(GOLDEN_MESSAGE)
        self.assertTrue(any("correct" in l.lower() or "won" in l.lower() for l in lines[:idx]),
                        "win feedback missing or not before golden message: %r" % lines)

    def test_AC3_winning_golden_guess_still_ends_game(self):
        guess = pick(DAY)[0]
        result, s = run_play(guess, [str(guess), "1", "2"])
        self.assertIs(result, True)
        self.assertEqual(s.remaining, 2)

    def test_AC3_message_exact_text_once_per_golden_guess(self):
        g = pick(DAY)
        secret = pick(DAY, golden=False)[0]
        lines = [str(n) for n in g[:3]]
        _, s = run_play(secret, lines)
        for i, resp in enumerate(s.responses()[:3]):
            self.assertEqual(resp.count(GOLDEN_MESSAGE), 1, "guess %d: %r" % (i, resp))

    def test_AC3_message_for_every_golden_number(self):
        for n in pick(DAY):
            with self.subTest(guess=n):
                secret = 50 if n != 50 else 51
                _, s = run_play(secret, [str(n)])
                self.assertIn(GOLDEN_MESSAGE, s.responses()[0])

    def test_AC3_boundary_guesses_1_and_100(self):
        start = datetime.date(2026, 1, 1)
        for bound in (1, 100):
            for i in range(366):
                d = start + datetime.timedelta(days=i)
                if bound in golden_set(d):
                    break
            else:
                self.fail("%d is never golden" % bound)
            with self.subTest(bound=bound, date=d.isoformat()):
                _, s = run_play(50, [str(bound)], date=d)
                self.assertIn(GOLDEN_MESSAGE, s.responses()[0])

    def test_AC3_whitespace_padded_valid_guess_triggers_message(self):
        guess = pick(DAY)[0]
        secret = 50 if guess != 50 else 51
        _, s = run_play(secret, ["  %d  " % guess])
        self.assertIn(GOLDEN_MESSAGE, s.responses()[0])

    def test_AC3_golden_guess_on_last_attempt_before_loss(self):
        non = pick(DAY, golden=False)
        g = pick(DAY)
        secret = non[-1]
        lines = [str(n) for n in non[:6]] + [str(g[0])]
        result, s = run_play(secret, lines)
        self.assertIs(result, False)
        self.assertIn(GOLDEN_MESSAGE, s.responses()[6])


class AC4NoMessageForNonGolden(unittest.TestCase):
    def test_AC4_no_message_for_non_golden_guess(self):
        guess = pick(DAY, golden=False)[0]
        secret = 50 if guess != 50 else 51
        _, s = run_play(secret, [str(guess)])
        self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC4_no_message_for_any_non_golden_number(self):
        for n in pick(DAY, golden=False):
            with self.subTest(guess=n):
                secret = 50 if n != 50 else 51
                _, s = run_play(secret, [str(n)])
                self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC4_no_message_on_non_golden_winning_guess(self):
        guess = pick(DAY, golden=False)[0]
        result, s = run_play(guess, [str(guess)])
        self.assertIs(result, True)
        self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC4_mixed_guesses_message_only_on_golden(self):
        g = pick(DAY)
        non = pick(DAY, golden=False)
        secret = non[-1]
        lines = [str(non[0]), str(g[0]), str(non[1]), str(g[1])]
        _, s = run_play(secret, lines)
        r = s.responses()
        self.assertNotIn(GOLDEN_MESSAGE, r[0])
        self.assertIn(GOLDEN_MESSAGE, r[1])
        self.assertNotIn(GOLDEN_MESSAGE, r[2])
        self.assertIn(GOLDEN_MESSAGE, r[3])

    def test_AC4_no_message_in_banner_or_end_of_input(self):
        _, s = run_play(42, [])
        self.assertNotIn(GOLDEN_MESSAGE, s.all_output())


class AC5InvalidInput(unittest.TestCase):
    BAD = ["", "   ", "abc", "4.5", "50.0", "1e2", "0x10", "0", "101", "-1",
           "1000", "1 2", "a" * 10000, "9" * 5000]

    def test_AC5_invalid_input_never_triggers_message(self):
        for text in self.BAD:
            with self.subTest(text=text[:20]):
                _, s = run_play(42, [text])
                self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC5_malformed_golden_lookalikes_do_not_trigger(self):
        for n in pick(DAY)[:10]:
            for text in ("%d.0" % n, "%dabc" % n, "%d %d" % (n, n), "%d.5" % n):
                with self.subTest(text=text):
                    _, s = run_play(42, [text])
                    self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC5_out_of_range_never_triggers_across_dates(self):
        for d in FAR_DATES:
            for text in ("0", "101", "-50", "100000"):
                with self.subTest(date=d.isoformat(), text=text):
                    _, s = run_play(42, [text], date=d)
                    self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC5_invalid_input_does_not_use_a_guess(self):
        non = [n for n in pick(DAY, golden=False)]
        secret = non[-1]
        lines = []
        for wrong in non[:6]:
            lines += ["", "abc", "4.5", "0", "101", str(wrong)]
        lines.append(str(secret))  # 7th valid guess
        result, s = run_play(secret, lines)
        self.assertIs(result, True)
        self.assertNotIn(GOLDEN_MESSAGE, s.all_output())

    def test_AC5_invalid_input_between_golden_guesses_does_not_use_a_guess(self):
        g = pick(DAY)
        secret = pick(DAY, golden=False)[0]
        lines = []
        for n in g[:6]:
            lines += ["xyz", "", str(n)]
        lines.append(str(secret))
        result, s = run_play(secret, lines)
        self.assertIs(result, True)
        self.assertEqual(s.all_output().count(GOLDEN_MESSAGE), 6)


class AC6DateSuppliedByTests(unittest.TestCase):
    def _date_with_number(self, n, golden):
        start = datetime.date(2026, 1, 1)
        for i in range(366):
            d = start + datetime.timedelta(days=i)
            if (n in golden_set(d)) == golden:
                return d
        self.fail("no date found where %d golden=%s" % (n, golden))

    def test_AC6_play_accepts_date_keyword(self):
        result, _ = run_play(42, ["42"], date=DAY)
        self.assertIs(result, True)

    def test_AC6_supplied_date_controls_message(self):
        n = 37
        d_yes = self._date_with_number(n, True)
        d_no = self._date_with_number(n, False)
        _, s_yes = run_play(1, [str(n)], date=d_yes)
        _, s_no = run_play(1, [str(n)], date=d_no)
        self.assertIn(GOLDEN_MESSAGE, s_yes.all_output())
        self.assertNotIn(GOLDEN_MESSAGE, s_no.all_output())

    def test_AC6_supplied_dates_far_apart_match_golden_numbers(self):
        for d in FAR_DATES:
            with self.subTest(date=d.isoformat()):
                self.assertEqual(golden_set_via_play(d), golden_set(d))

    def test_AC6_golden_numbers_accepts_date_argument(self):
        self.assertEqual(golden_set(OTHER_DAY), set(game.golden_numbers(OTHER_DAY)))

    def test_AC6_play_without_date_still_works(self):
        session = ScriptedSession(["abc", "42"])
        result = game.play(42, input_fn=session.input_fn, output_fn=session.output_fn)
        self.assertIs(result, True)
        self.assertNotIn("Traceback", session.all_output())

    def test_AC6_cli_runs_and_exits_zero(self):
        code = (
            "import runpy, guessing_game.game as g\n"
            "g.generate_secret = lambda *a, **k: 42\n"
            "runpy.run_module('guessing_game', run_name='__main__', alter_sys=True)\n"
        )
        proc = subprocess.run([sys.executable, "-c", code], input="".join(
            "%d\n" % n for n in range(1, 8)), capture_output=True, text=True,
            cwd=REPO_ROOT, timeout=SUBPROCESS_TIMEOUT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr + proc.stdout)

    def test_AC6_cli_uses_todays_golden_set(self):
        before = datetime.date.today()
        today_set = golden_set(before)
        guesses = list(range(1, 8))
        code = (
            "import runpy, guessing_game.game as g\n"
            "g.generate_secret = lambda *a, **k: 99\n"
            "runpy.run_module('guessing_game', run_name='__main__', alter_sys=True)\n"
        )
        proc = subprocess.run([sys.executable, "-c", code],
                              input="".join("%d\n" % n for n in guesses),
                              capture_output=True, text=True, cwd=REPO_ROOT,
                              timeout=SUBPROCESS_TIMEOUT)
        if datetime.date.today() != before:
            self.skipTest("date changed during the test")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        expected = sum(1 for n in guesses if n in today_set)
        self.assertEqual(proc.stdout.count(GOLDEN_MESSAGE), expected, proc.stdout)


class AC7Readme(unittest.TestCase):
    def test_AC7_readme_documents_golden_numbers(self):
        path = os.path.join(REPO_ROOT, "README.md")
        with open(path, encoding="utf-8") as fh:
            text = fh.read().lower()
        self.assertIn("golden", text, "README does not mention golden numbers")
        self.assertRegex(text, r"\b(day|daily|date)\b")


if __name__ == "__main__":
    unittest.main()

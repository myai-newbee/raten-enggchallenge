"""QA acceptance tests for issue #1 (number guessing game).

Derived only from work/1/requirements.md. Test methods are named
test_AC<n>_<behaviour> so unittest discovery picks them up; the AC<n>_<behaviour>
part maps each test to its acceptance criterion.

No real stdin is read: play() is driven by scripted input_fn lists and a fake
output collector. The CLI is exercised in a subprocess with piped stdin.
"""

import ast
import os
import random
import re
import socket
import subprocess
import sys
import unittest
from unittest import mock

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from guessing_game import game  # noqa: E402  (module under test)

PACKAGE_DIR = os.path.join(REPO_ROOT, "guessing_game")
SUBPROCESS_TIMEOUT = 30


class ScriptedSession:
    """Fake terminal: feeds scripted lines to input_fn and records all output.

    When the script runs out, input_fn raises EOFError (like Ctrl-D / Ctrl-Z).
    """

    def __init__(self, lines):
        self._lines = list(lines)
        self.events = []  # ("in", text) or ("out", text)
        self.input_calls = 0

    def input_fn(self, *args, **kwargs):
        self.input_calls += 1
        if args:
            self.events.append(("prompt", " ".join(str(a) for a in args)))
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
        """List of output text produced after each consumed input line."""
        result = []
        current = None
        for kind, text in self.events:
            if kind == "in":
                if current is not None:
                    result.append(current)
                current = ""
            elif kind == "out" and current is not None:
                current += text + "\n"
        if current is not None:
            result.append(current)
        return result


def run_play(secret, lines, **kwargs):
    session = ScriptedSession(lines)
    result = game.play(secret, input_fn=session.input_fn, output_fn=session.output_fn, **kwargs)
    return result, session


def has_win_wording(text):
    return re.search(r"win|won|correct|congrat|got it", text, re.IGNORECASE) is not None


def run_cli(stdin_text, secret=None):
    """Run the game as a process. If secret is given, generate_secret is patched."""
    if secret is None:
        cmd = [sys.executable, "-m", "guessing_game"]
    else:
        code = (
            "import runpy, guessing_game.game as g\n"
            "g.generate_secret = lambda *a, **k: %d\n"
            "runpy.run_module('guessing_game', run_name='__main__', alter_sys=True)\n" % secret
        )
        cmd = [sys.executable, "-c", code]
    return subprocess.run(
        cmd,
        input=stdin_text,
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
        timeout=SUBPROCESS_TIMEOUT,
    )


class AC1SecretGeneration(unittest.TestCase):
    def test_AC1_secret_in_range(self):
        for seed in range(500):
            secret = game.generate_secret(rng=random.Random(seed))
            self.assertIsInstance(secret, int)
            self.assertNotIsInstance(secret, bool)
            self.assertGreaterEqual(secret, 1)
            self.assertLessEqual(secret, 100)

    def test_AC1_secret_covers_both_inclusive_bounds(self):
        rng = random.Random(1234)
        seen = {game.generate_secret(rng=rng) for _ in range(5000)}
        self.assertIn(1, seen)
        self.assertIn(100, seen)
        self.assertTrue(seen <= set(range(1, 101)))

    def test_AC1_secret_deterministic_with_seeded_rng(self):
        a = [game.generate_secret(rng=random.Random(7)) for _ in range(3)]
        b = [game.generate_secret(rng=random.Random(7)) for _ in range(3)]
        self.assertEqual(a, b)

    def test_AC1_secret_without_rng_still_in_range(self):
        for _ in range(200):
            secret = game.generate_secret()
            self.assertIn(secret, range(1, 101))

    def test_AC1_secret_respects_custom_range(self):
        self.assertEqual(game.generate_secret(5, 5, rng=random.Random(0)), 5)
        for seed in range(100):
            self.assertIn(game.generate_secret(10, 12, rng=random.Random(seed)), (10, 11, 12))


class AC2Hints(unittest.TestCase):
    def test_AC2_check_guess_higher_when_secret_above(self):
        self.assertEqual(game.check_guess(50, 30), "higher")
        self.assertEqual(game.check_guess(100, 99), "higher")
        self.assertEqual(game.check_guess(2, 1), "higher")

    def test_AC2_check_guess_lower_when_secret_below(self):
        self.assertEqual(game.check_guess(50, 70), "lower")
        self.assertEqual(game.check_guess(1, 2), "lower")
        self.assertEqual(game.check_guess(99, 100), "lower")

    def test_AC2_play_prints_higher_hint(self):
        _, s = run_play(60, ["30", "60"])
        first = s.responses()[0].lower()
        self.assertIn("higher", first)
        self.assertNotIn("lower", first)

    def test_AC2_play_prints_lower_hint(self):
        _, s = run_play(20, ["90", "20"])
        first = s.responses()[0].lower()
        self.assertIn("lower", first)
        self.assertNotIn("higher", first)

    def test_AC2_invalid_input_gets_no_hint(self):
        _, s = run_play(50, ["abc", "50"])
        first = s.responses()[0].lower()
        self.assertNotIn("higher", first)
        self.assertNotIn("lower", first)


class AC3Win(unittest.TestCase):
    def test_AC3_correct_guess_wins_with_message(self):
        result, s = run_play(42, ["42"])
        self.assertIs(result, True)
        self.assertTrue(has_win_wording(s.responses()[-1]), s.all_output())

    def test_AC3_check_guess_correct(self):
        self.assertEqual(game.check_guess(42, 42), "correct")
        self.assertEqual(game.check_guess(1, 1), "correct")
        self.assertEqual(game.check_guess(100, 100), "correct")

    def test_AC3_win_ends_game_without_further_input(self):
        result, s = run_play(42, ["10", "42", "50", "60"])
        self.assertIs(result, True)
        self.assertEqual(s.remaining, 2, "game kept reading input after a win")

    def test_AC3_wrong_guess_is_not_a_win(self):
        result, s = run_play(42, ["41"])  # then EOF
        self.assertIs(result, False)
        self.assertFalse(has_win_wording(s.responses()[0]))


class AC4Loss(unittest.TestCase):
    WRONG = ["1", "2", "3", "4", "5", "6", "7"]

    def test_AC4_loses_after_seven_wrong_guesses_and_reveals_secret(self):
        result, s = run_play(42, self.WRONG + ["42"])
        self.assertIs(result, False)
        self.assertIn("42", s.responses()[6], "secret not revealed on loss")
        self.assertEqual(s.remaining, 1, "game accepted an 8th guess")

    def test_AC4_win_on_seventh_guess_counts(self):
        result, _ = run_play(42, self.WRONG[:6] + ["42"])
        self.assertIs(result, True)

    def test_AC4_six_wrong_guesses_do_not_lose_early(self):
        result, s = run_play(42, self.WRONG[:6] + ["42"])
        self.assertIs(result, True)
        self.assertNotIn("42", "".join(s.responses()[:6]))

    def test_AC4_max_attempts_parameter_is_honoured(self):
        result, s = run_play(42, ["1", "2", "3", "42"], max_attempts=3)
        self.assertIs(result, False)
        self.assertEqual(s.remaining, 1)
        self.assertIn("42", s.responses()[2])


class AC5InvalidInput(unittest.TestCase):
    BAD = ["", "   ", "\t", "abc", "12abc", "4.5", "50.0", "1e2", "0x10",
           "0", "101", "-1", "-50", "1000", "1 2", "a" * 100000, "9" * 5000]

    def test_AC5_parse_guess_accepts_valid_and_bounds(self):
        self.assertEqual(game.parse_guess("1"), 1)
        self.assertEqual(game.parse_guess("100"), 100)
        self.assertEqual(game.parse_guess("50"), 50)
        self.assertEqual(game.parse_guess("  50  "), 50)
        self.assertEqual(game.parse_guess("50\n"), 50)

    def test_AC5_parse_guess_rejects_bad_input_with_readable_message(self):
        for text in self.BAD:
            with self.subTest(text=text[:20]):
                with self.assertRaises(ValueError) as ctx:
                    game.parse_guess(text)
                message = str(ctx.exception)
                self.assertTrue(message.strip(), "ValueError message is empty")
                self.assertNotIn("Traceback", message)
                self.assertLess(len(message), 500, "message echoes huge input or internals")

    def test_AC5_parse_guess_rejects_just_outside_custom_range(self):
        self.assertEqual(game.parse_guess("10", low=10, high=20), 10)
        self.assertEqual(game.parse_guess("20", low=10, high=20), 20)
        for text in ("9", "21"):
            with self.assertRaises(ValueError):
                game.parse_guess(text, low=10, high=20)

    def test_AC5_invalid_input_prints_message_and_asks_again(self):
        for text in self.BAD:
            with self.subTest(text=text[:20]):
                result, s = run_play(42, [text, "42"])
                self.assertIs(result, True)
                self.assertTrue(s.responses()[0].strip(), "no message after invalid input")
                self.assertNotIn("Traceback", s.all_output())

    def test_AC5_invalid_input_does_not_use_attempt(self):
        lines = []
        for wrong in ["1", "2", "3", "4", "5", "6"]:
            lines += ["", "abc", "4.5", "0", "101", wrong]
        lines.append("42")  # 7th valid guess
        result, _ = run_play(42, lines)
        self.assertIs(result, True)

    def test_AC5_only_invalid_input_never_loses(self):
        lines = ["x"] * 50 + ["42"]
        result, s = run_play(42, lines)
        self.assertIs(result, True)
        self.assertEqual(s.remaining, 0)

    def test_AC5_invalid_after_six_wrong_still_allows_seventh(self):
        lines = ["1", "2", "3", "4", "5", "6", "-1", "4.2", "", "42"]
        result, _ = run_play(42, lines)
        self.assertIs(result, True)

    def test_AC5_play_does_not_crash_on_boundary_guesses(self):
        result, s = run_play(50, ["1", "100", "50"])
        self.assertIs(result, True)
        responses = s.responses()
        self.assertIn("higher", responses[0].lower())
        self.assertIn("lower", responses[1].lower())


class AC6EndOfInput(unittest.TestCase):
    def test_AC6_eof_at_first_prompt_returns_false(self):
        result, _ = run_play(42, [])
        self.assertIs(result, False)

    def test_AC6_eof_mid_game_returns_false(self):
        result, s = run_play(42, ["10", "abc", "90"])
        self.assertIs(result, False)
        self.assertEqual(s.input_calls, 4)

    def test_AC6_eof_after_invalid_input_returns_false(self):
        result, _ = run_play(42, ["", "   "])
        self.assertIs(result, False)

    def test_AC6_cli_eof_exits_cleanly_without_traceback(self):
        proc = run_cli("")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr + proc.stdout)

    def test_AC6_cli_eof_mid_game_without_traceback(self):
        proc = run_cli("50\nabc\n", secret=42)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr + proc.stdout)


class AC7ExitCode(unittest.TestCase):
    def test_AC7_exit_zero_after_win(self):
        proc = run_cli("10\n42\n", secret=42)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertTrue(has_win_wording(proc.stdout), proc.stdout)

    def test_AC7_exit_zero_after_loss(self):
        proc = run_cli("1\n2\n3\n4\n5\n6\n7\n", secret=42)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("42", proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)

    def test_AC7_exit_zero_with_real_entrypoint(self):
        proc = run_cli("50\n25\n75\n12\n88\n6\n94\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)

    def test_AC7_exit_zero_after_garbage_input(self):
        proc = run_cli("\n\nabc\n-5\n3.14\n" + "z" * 10000 + "\n", secret=42)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)


NETWORK_MODULES = {"socket", "urllib", "urllib2", "urllib3", "http", "requests",
                   "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib", "ssl"}

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"(?i)(password|passwd|pwd|api_?key|access_?key|auth_?token|private_?key)"
               r"\s*[:=]\s*['\"][^'\"]+['\"]"),
]


def package_sources():
    paths = []
    for dirpath, _, files in os.walk(PACKAGE_DIR):
        paths += [os.path.join(dirpath, f) for f in files if f.endswith(".py")]
    return paths


class AC8Security(unittest.TestCase):
    def test_AC8_package_has_sources(self):
        names = {os.path.basename(p) for p in package_sources()}
        self.assertIn("game.py", names)
        self.assertIn("__main__.py", names)

    def test_AC8_no_network_imports(self):
        for path in package_sources():
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), filename=path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                elif isinstance(node, ast.Call) and getattr(node.func, "id", "") == "__import__":
                    names = [getattr(a, "value", "") for a in node.args[:1]]
                else:
                    continue
                for name in names:
                    root = str(name).split(".")[0]
                    self.assertNotIn(root, NETWORK_MODULES, "%s imports %s" % (path, name))

    def test_AC8_no_hardcoded_secrets(self):
        for path in package_sources():
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for pattern in SECRET_PATTERNS:
                self.assertIsNone(pattern.search(text), "%s matches %s" % (path, pattern.pattern))

    def test_AC8_no_network_or_env_access_at_runtime(self):
        def blocked(*args, **kwargs):
            raise AssertionError("network access attempted")

        with mock.patch.object(socket, "socket", blocked), \
                mock.patch.object(socket, "create_connection", blocked), \
                mock.patch.object(socket, "getaddrinfo", blocked):
            secret = game.generate_secret(rng=random.Random(3))
            result, _ = run_play(secret, ["abc", str(secret)])
        self.assertIs(result, True)

    def test_AC8_no_secret_env_reads(self):
        for path in package_sources():
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotRegex(text, r"os\.environ|getenv|dotenv|\.env\b")


if __name__ == "__main__":
    unittest.main()

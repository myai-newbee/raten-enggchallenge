"""Game logic for the number guessing game."""

import datetime
import random
import re

_INTEGER_RE = re.compile(r"[+-]?[0-9]+")
_MAX_DIGITS = 20

GOLDEN_COUNT = 50
GOLDEN_MESSAGE = "By the way, you have chosen one of the golden numbers! It's your luck day"


def generate_secret(low=1, high=100, rng=None):
    """Return a random integer in the inclusive range low..high."""
    if rng is None:
        rng = random.Random()
    return rng.randint(low, high)


def parse_guess(text, low=1, high=100):
    """Convert text to an integer guess in low..high.

    Raises ValueError with a short, readable message on bad input.
    The message never echoes the input back.
    """
    stripped = text.strip()
    if not stripped:
        raise ValueError("Please enter a whole number from %d to %d." % (low, high))
    if not _INTEGER_RE.fullmatch(stripped):
        raise ValueError("That is not a whole number. Enter a number from %d to %d." % (low, high))
    if len(stripped.lstrip("+-")) > _MAX_DIGITS:
        raise ValueError("That number is out of range. Enter a number from %d to %d." % (low, high))
    value = int(stripped)
    if value < low or value > high:
        raise ValueError("That number is out of range. Enter a number from %d to %d." % (low, high))
    return value


def golden_numbers(date):
    """Return the frozenset of golden numbers (1..100) for a calendar date.

    The set depends only on the date: the seed is the integer YYYYMMDD,
    so it is the same in every process and ignores PYTHONHASHSEED.
    """
    seed = date.year * 10000 + date.month * 100 + date.day
    return frozenset(random.Random(seed).sample(range(1, 101), GOLDEN_COUNT))


def check_guess(secret, guess):
    """Return "higher", "lower" or "correct" for a guess against the secret."""
    if secret > guess:
        return "higher"
    if secret < guess:
        return "lower"
    return "correct"


def play(secret, input_fn=input, output_fn=print, low=1, high=100, max_attempts=7, date=None):
    """Run one game. Return True on a win, False on a loss or end of input.

    ``date`` picks the day's golden numbers; it defaults to today.
    """
    golden = golden_numbers(datetime.date.today() if date is None else date)
    output_fn("Guess the number from %d to %d. You have %d guesses." % (low, high, max_attempts))
    attempts = 0
    while attempts < max_attempts:
        try:
            text = input_fn("Your guess: ")
        except EOFError:
            output_fn("")
            output_fn("Goodbye. The number was %d." % secret)
            return False
        try:
            guess = parse_guess(text, low, high)
        except ValueError as exc:
            output_fn(str(exc))
            continue
        attempts += 1
        result = check_guess(secret, guess)
        if result == "correct":
            output_fn("Correct! You won in %d guess%s." % (attempts, "" if attempts == 1 else "es"))
        else:
            left = max_attempts - attempts
            output_fn("Go %s. %d guess%s left." % (result, left, "" if left == 1 else "es"))
        if guess in golden:
            output_fn(GOLDEN_MESSAGE)
        if result == "correct":
            return True
    output_fn("Out of guesses. The number was %d." % secret)
    return False

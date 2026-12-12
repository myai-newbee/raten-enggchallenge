"""Entry point for ``python -m guessing_game``."""

import sys

from guessing_game import game


def main():
    """Play one game and return exit code 0 on a win, loss or quit."""
    game.play(game.generate_secret())
    return 0


if __name__ == "__main__":
    sys.exit(main())

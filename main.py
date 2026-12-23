"""Command-line entry point for LineArt Studio."""

import sys

from app.application import run

if __name__ == "__main__":
    sys.exit(run(sys.argv))

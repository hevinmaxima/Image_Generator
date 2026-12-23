"""Entry point: connects the application startup to the main window."""

import sys

from app.application import run
from ui.main_window import MainWindow

if __name__ == "__main__":
    sys.exit(run(sys.argv, MainWindow))

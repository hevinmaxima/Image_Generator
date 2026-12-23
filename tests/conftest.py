"""Shared test configuration."""

import os

# Must be set before Qt starts, so that tests never open real windows.
os.environ["QT_QPA_PLATFORM"] = "offscreen"

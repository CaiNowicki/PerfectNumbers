import sys
from pathlib import Path

# Make the package importable when running plain `pytest` from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes a few seconds (deselect with -m 'not slow')")

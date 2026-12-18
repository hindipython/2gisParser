"""Runners: `run_parsing` coroutine (shared by CLI and GUI) and the blocking CLIRunner.
GUI consumes `run_parsing` directly."""
from .cli import CLIRunner
from .parsing import run_parsing

__all__ = [
    'CLIRunner',
    'run_parsing',
]

"""__init__.py — everything a notebook imports from labkit, in one place.

A notebook's setup cell is one line:

    from labkit import call, stream, run, session, show, load_preset, model_for

Each helper lives in its own small module, named for the one job it does, so
a reader who wants to know what `call` really does opens trace.py and finds
it there (PLAN.md §2: helpers are thin and readable).

Notebooks find this package because labkit puts nothing on sys.path itself:
the setup cell adds the repo root (the folder above notebooks/ or starters/)
to sys.path first. That one line is visible in every notebook rather than
hidden in configuration.
"""

from .client import SDK_VERSION, client, model_for, reset_clients
from .presets import load_preset
from .providers import GuardError, Provider
from .render import show
from .stream import stream
from .trace import call, message_text, run, session
from .usage import format_cost, summarize_usage

__all__ = [
    "SDK_VERSION",
    "GuardError",
    "Provider",
    "call",
    "client",
    "format_cost",
    "load_preset",
    "message_text",
    "model_for",
    "reset_clients",
    "run",
    "session",
    "show",
    "stream",
    "summarize_usage",
]

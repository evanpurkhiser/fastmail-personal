"""Plan and apply Fastmail mailboxes and Sieve rules."""

from .controller import Controller, Plan
from .errors import FastmailError

__all__ = ["Controller", "FastmailError", "Plan"]

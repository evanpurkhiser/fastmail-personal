"""Render the repository sources without requiring a Fastmail session."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

HOST = "example.invalid"
RENT = "rent"
MIDDLE = ("flights", "security", "service", "apple-alerts")
BOTTOM = (
    "notifications",
    "copies/start",
    "orders",
    "reservations",
    "finance/completed",
    "copies/end",
    "finance/banking",
    "finance/capital-one",
    "finance/credit-reports",
    "finance/investments",
    "receipts/purchases",
    "receipts/ride-share",
    "cigna-claims",
    "music",
    "software-releases",
    "usps-informed-delivery",
    "codes",
    "finance/venture-alerts",
)
FILING = re.compile(r'^(\s*fileinto (?::copy )?)"(INBOX\.[^"]+)";', re.MULTILINE)


def variables(host: str, alias: str) -> str:
    label = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"

    if len(host) > 253 or not re.fullmatch(rf"{label}(?:[.]{label})+", host):
        raise ValueError("Expected a domain name for SERVICE_EMAIL_HOST")

    if not re.fullmatch(r"[A-Za-z0-9_+.-]+", alias):
        raise ValueError("Invalid RENT_EMAIL_ALIAS")

    return f'set "host" "{host}";\nset "rentAlias" "{alias}";'


@dataclass(frozen=True, slots=True, repr=False)
class Source:
    middle: str
    bottom: str


def sources(directory: Path, host: str, alias: str) -> Source:
    def assemble(files: tuple[str, ...]) -> str:
        return "\n\n".join(
            (directory / f"{name}.sieve").read_text().strip() for name in files
        )

    return Source(variables(host, alias) + "\n\n" + assemble(MIDDLE), assemble(BOTTOM))


@dataclass(frozen=True, slots=True, repr=False)
class Fragment:
    text: str
    pending: frozenset[str]


def bind_labels(source: str, ids: Mapping[str, str | None]) -> Fragment:
    pending = set[str]()

    def bind(match: re.Match[str]) -> str:
        action, path = match.groups()

        if path not in ids:
            raise ValueError(f"Unknown mailbox: {path}")

        if ids[path] is None:
            pending.add(path)
            return match.group()

        return f'{action}:mailboxid "{ids[path]}" "{path}";'

    text = FILING.sub(bind, source)
    return Fragment(text, frozenset(pending))

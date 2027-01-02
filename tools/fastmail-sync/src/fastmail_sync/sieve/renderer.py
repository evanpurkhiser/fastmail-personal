"""Render the repository sources without requiring a Fastmail session."""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path

from .lexer import Token, literal, tokens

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


def destinations(source: bytes) -> Iterator[Token]:
    """The last argument of fileinto is its mailbox, after any tagged arguments."""
    code = (
        t for t in tokens(source) if t.kind not in {"hash_comment", "bracket_comment"}
    )
    for token in code:
        if token.kind != "identifier" or token.value.lower() != b"fileinto":
            continue

        args = list(takewhile(lambda t: t.kind != "semicolon", code))
        if any(t.value.lower() in {b":mailboxid", b":specialuse"} for t in args):
            continue

        if not args or args[-1].kind != "string":
            raise ValueError("Expected a quoted fileinto destination.")

        yield args[-1]


def bind_labels(source: str, ids: Mapping[str, str | None]) -> Fragment:
    pending = set[str]()
    data = source.encode()
    output = bytearray()
    cursor = 0

    for target in destinations(data):
        path = literal(target.value.decode())
        if not path.startswith("INBOX."):
            continue

        if path not in ids:
            raise ValueError(f"Unknown mailbox: {path}")

        key = ids[path]
        if key is None:
            pending.add(path)
            continue

        output.extend(data[cursor : target.start])
        output.extend(f':mailboxid "{key}" '.encode())
        cursor = target.start

    output.extend(data[cursor:])
    return Fragment(output.decode(), frozenset(pending))

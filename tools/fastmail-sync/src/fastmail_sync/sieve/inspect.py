"""Inspect Sieve actions, including those nested inside conditions."""

import re
from collections.abc import Iterator
from typing import Protocol

from fastmail_sieve.sieve.lint import (  # type: ignore[import-untyped]
    FASTMAIL_REQUIRE,
    parse,
)

from ..errors import ErrorCode, SyncError


class Command(Protocol):
    name: str
    arguments: dict[str, object]
    extra_arguments: dict[str, str]
    children: list[Command]


def actions(text: str) -> Iterator[Command]:
    def walk(commands: list[Command]) -> Iterator[Command]:
        for command in commands:
            yield command
            yield from walk(command.children)

    try:
        yield from walk(parse(FASTMAIL_REQUIRE + text))
    except ValueError:
        raise SyncError(
            ErrorCode.CONFIG, "Cannot inspect the live Sieve script."
        ) from None


def literal(token: object) -> str:
    if (
        not isinstance(token, str)
        or not token.startswith('"')
        or not token.endswith('"')
    ):
        raise SyncError(ErrorCode.CONFIG, "Expected a quoted Sieve literal.")

    return re.sub(r"\\(.)", r"\1", token[1:-1])


def private_values(text: str) -> tuple[str, ...]:
    """Keep the exact quoted tokens so escaping survives comparison."""
    values = []
    for command in actions(text):
        if command.name != "set":
            continue
        name = literal(command.arguments["name"]).casefold()
        if name in {"host", "rentalias"}:
            value = command.arguments["value"]
            if not isinstance(value, str) or not value or value not in text:
                raise SyncError(
                    ErrorCode.CONFIG, "Cannot isolate a private assignment."
                )
            values.append(value)

    return tuple(values)


def check_destinations(text: str, removed: dict[str, str]) -> None:
    if not removed:
        return

    for command in actions(text):
        if command.name not in {"fileinto", "implicit_keep_target", "snooze"}:
            continue

        options = command.extra_arguments
        key = options.get("mailboxid")
        path = options.get("mailbox") or command.arguments.get("mailbox")

        reference = removed.get(literal(key)) if key else None
        if reference is None and path:
            name = literal(path)
            if name in removed.values():
                reference = name

        if reference:
            raise SyncError(ErrorCode.CONFIG, f"Sieve still references {reference}.")

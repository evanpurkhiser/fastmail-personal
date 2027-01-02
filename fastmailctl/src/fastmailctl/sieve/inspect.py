"""Inspect Sieve actions, including those nested inside conditions."""

from collections.abc import Iterator
from typing import Protocol

from fastmail_sieve.sieve.lint import FASTMAIL_REQUIRE, parse

from ..errors import ErrorCode, FastmailError
from .lexer import Token, literal, replace_tokens, tokens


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
        raise FastmailError(
            ErrorCode.CONFIG, "Cannot inspect the live Sieve script."
        ) from None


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
                raise FastmailError(
                    ErrorCode.CONFIG, "Cannot isolate a private assignment."
                )
            values.append(value)

    return tuple(values)


def redact(text: str, private: frozenset[bytes]) -> str:
    data = text.encode()

    def edits() -> Iterator[tuple[Token, bytes]]:
        for token in tokens(data):
            if token.comment:
                # Disabled assignments are absent from the parsed command tree.
                comment = token.value.lower().replace(b"\\", b"")
                if (
                    b'"host"' in comment
                    or b'"rentalias"' in comment
                    or any(value in token.value for value in private)
                ):
                    raise FastmailError(
                        ErrorCode.CONFIG, "Possible private assignment in a comment."
                    )

            if token.value in private:
                yield token, b'"<private>"'

    return replace_tokens(data, edits())


def check_destinations(text: str, removed: dict[str, str]) -> None:
    if not removed:
        return

    for command in actions(text):
        if command.name not in {"fileinto", "implicit_keep_target", "snooze"}:
            continue

        options = command.extra_arguments
        key = options.get("mailboxid")
        path = options.get("mailbox") or command.arguments.get("mailbox")

        mailbox_id = literal(key) if key else ""
        name = literal(path) if path else ""
        if "${" in mailbox_id or "${" in name:
            raise FastmailError(
                ErrorCode.CONFIG,
                "Cannot check a dynamic Sieve destination before deleting labels.",
            )

        reference = removed.get(mailbox_id)
        if reference is None and name in removed.values():
            reference = name

        if reference:
            raise FastmailError(
                ErrorCode.CONFIG, f"Sieve still references {reference}."
            )

"""Source locations for edits that must preserve the original Sieve text."""

import re
from collections.abc import Iterator
from typing import NamedTuple

from sievelib.parser import Lexer, ParseError, Parser  # type: ignore[import-untyped]

from ..errors import ErrorCode, SyncError


class Token(NamedTuple):
    kind: str
    value: bytes
    start: int


def tokens(source: bytes) -> Iterator[Token]:
    # sievelib yields before advancing its byte offset. Slice the same UTF-8 buffer.
    lexer = Lexer(Parser.lrules)
    try:
        for kind, value in lexer.scan(source):
            yield Token(kind, value, lexer.pos)
    except ParseError:
        # The original exception includes source text, potentially private.
        raise ValueError("Invalid Sieve token. Run the local checks.") from None


def literal(token: object) -> str:
    if (
        not isinstance(token, str)
        or not token.startswith('"')
        or not token.endswith('"')
    ):
        raise SyncError(ErrorCode.CONFIG, "Expected a quoted Sieve literal.")

    return re.sub(r"\\(.)", r"\1", token[1:-1])

from dataclasses import dataclass, replace

from fastmail_sieve.fastmail.blocks import RemoteScript  # type: ignore[import-untyped]
from fastmail_sieve.sieve.lint import check_file  # type: ignore[import-untyped]
from fastmail_sieve.sieve.script import (  # type: ignore[import-untyped]
    MARKER_PAIRS,
    mentions_marker,
)

from ..errors import ErrorCode, SyncError
from ..report import Report, compare
from .inspect import private_values, redact
from .lexer import tokens
from .renderer import Fragment, Source, bind_labels

MIGRATION = "Sieve migration required. Review the managed sections in CONTRIBUTING.md."


@dataclass(frozen=True, repr=False)
class Section:
    name: str
    before: str
    desired: Fragment
    block: str
    managed: bool

    def report(self) -> Report:
        title = f"Sieve {self.name}"
        after = self.desired.text + "\n"
        pending = self.desired.pending
        if self.before == after and not pending:
            return Report(title, "unchanged.")

        notes = [f"Bind the assigned ID for {path}." for path in sorted(pending)]
        try:
            old, new = private_values(self.before), private_values(after)
            private = frozenset(value.encode() for value in (*old, *new))
            before, after = redact(self.before, private), redact(after, private)
        except SyncError, ValueError:
            notes.append(
                "Diff hidden because private assignments could not be checked."
            )
            return Report(title, "changed.", warnings=tuple(notes))

        if old != new:
            notes.append("Private variables changed (values hidden).")

        diff = compare(before, after, f"fastmail/{self.name}", f"sieve/{self.name}")
        return Report(title, "changed.", diff, tuple(notes))


@dataclass(frozen=True, repr=False)
class SievePlan:
    live: RemoteScript
    target: RemoteScript
    middle: Section
    bottom: Section

    @property
    def managed(self) -> bool:
        return self.middle.managed and self.bottom.managed

    def reports(self) -> tuple[Report, ...]:
        middle, bottom = self.middle.report(), self.bottom.report()
        if not self.managed:
            bottom = replace(bottom, warnings=(*bottom.warnings, MIGRATION))

        return middle, bottom


def active_markers(block: str) -> tuple[str, ...]:
    """Only standalone, top-level line comments delimit managed Sieve."""
    data = block.encode()
    depth = 0
    markers = []
    for token in tokens(data):
        if token.kind == "left_cbracket":
            depth += 1
        elif token.kind == "right_cbracket":
            depth -= 1

        value = token.value.decode()
        if not mentions_marker(value):
            continue

        at_start = token.start == 0 or data[token.start - 1] == ord("\n")
        if depth or not at_start or token.kind != "hash_comment":
            raise SyncError(ErrorCode.CONFIG, "Inactive Sieve marker.")

        markers.append(value)

    return tuple(markers)


def section(name: str, block: str, desired: Fragment) -> Section:
    if mentions_marker(desired.text) or check_file(name, desired.text):
        raise SyncError(
            ErrorCode.CONFIG, f"Invalid {name} Sieve. Run the local checks."
        )

    if not mentions_marker(block):
        return Section(name, "", desired, block, False)

    markers = active_markers(block)
    if markers not in MARKER_PAIRS:
        raise SyncError(ErrorCode.CONFIG, f"Ambiguous {name} Sieve markers.")

    # Preserve everything outside the markers, including surrounding whitespace.
    start, end = markers
    prefix, _, rest = block.partition(start + "\n")
    before, _, suffix = rest.partition(end)
    updated = prefix + start + "\n" + desired.text + "\n" + end + suffix
    return Section(name, before, desired, updated, True)


def plan(live: RemoteScript, source: Source, ids: dict[str, str | None]) -> SievePlan:
    try:
        middle = section("middle", live.middle, bind_labels(source.middle, ids))
        bottom = section("bottom", live.end, bind_labels(source.bottom, ids))
    except ValueError as error:
        raise SyncError(ErrorCode.CONFIG, str(error)) from None

    target = replace(live, middle=middle.block, end=bottom.block)
    return SievePlan(live, target, middle, bottom)

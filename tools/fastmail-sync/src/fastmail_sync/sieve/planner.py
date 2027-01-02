from dataclasses import dataclass, replace

from fastmail_sieve.fastmail.blocks import RemoteScript  # type: ignore[import-untyped]
from fastmail_sieve.sieve.lint import check_file  # type: ignore[import-untyped]
from fastmail_sieve.sieve.script import (  # type: ignore[import-untyped]
    MARKER_PAIRS,
    mentions_marker,
)

from ..errors import ErrorCode, SyncError
from ..report import Report, compare
from .inspect import private_values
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
        except SyncError:
            notes.append(
                "Diff hidden because private assignments could not be checked."
            )
            return Report(title, "changed.", warnings=tuple(notes))

        if old != new:
            notes.append("Private variables changed (values hidden).")

        # Mask both versions on both sides, including any repeated literals.
        before = self.before
        for token in (*old, *new):
            before = before.replace(token, '"<private>"')
            after = after.replace(token, '"<private>"')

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


def section(name: str, block: str, desired: Fragment) -> Section:
    if mentions_marker(desired.text) or check_file(name, desired.text):
        raise SyncError(
            ErrorCode.CONFIG, f"Invalid {name} Sieve. Run the local checks."
        )

    markers = [line for line in block.split("\n") if mentions_marker(line)]
    if not markers:
        return Section(name, "", desired, block, False)
    if tuple(markers) not in MARKER_PAIRS:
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

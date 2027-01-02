"""Public views shared by the CLI and programmatic callers."""

from collections.abc import Iterable
from dataclasses import dataclass
from difflib import unified_diff


@dataclass(frozen=True, slots=True)
class Report:
    title: str
    summary: str
    diff: str = ""
    warnings: tuple[str, ...] = ()


def compare(before: str, after: str, source: str, destination: str) -> str:
    return "".join(
        unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            fromfile=source,
            tofile=destination,
        )
    )


def format_reports(reports: Iterable[Report], *, brief: bool) -> str:
    lines = []
    for report in reports:
        lines.append(f"{report.title} {report.summary}")
        lines.extend(report.warnings)
        if not brief and report.diff:
            lines.append(report.diff.rstrip("\n"))

    return "\n".join(lines)

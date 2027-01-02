"""Review and apply the repository's labels and Sieve rules together."""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .controller import Controller
from .errors import FastmailError
from .mailboxes import cli as mailboxes
from .report import format_reports


@dataclass(frozen=True, slots=True)
class Options:
    command: str
    allow_empty: bool
    delete_ids: frozenset[str]


def arguments(argv: Sequence[str] | None) -> Options | mailboxes.Options:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (
        ("status", "Summarize changes to labels and Sieve."),
        ("diff", "Show proposed changes to labels and Sieve."),
        ("apply", "Apply and verify changes to labels and Sieve."),
    ):
        command = commands.add_parser(name, help=help_text, allow_abbrev=False)
        mailboxes.add_deletion_options(command, allow_delete=name == "apply")

    labels = commands.add_parser(
        "mailboxes", help="Manage labels alone with an API token.", allow_abbrev=False
    )
    mailboxes.add_arguments(labels)
    args = parser.parse_args(argv)

    if args.command == "mailboxes":
        return mailboxes.options(labels, args)

    return Options(args.command, args.allow_empty, frozenset(args.delete))


def main(argv: Sequence[str] | None = None) -> int:
    logging.disable(logging.CRITICAL)
    options = arguments(argv)

    try:
        if isinstance(options, mailboxes.Options):
            return mailboxes.run(options)

        client = Controller.connect(Path.cwd())
        plan = client.plan(allow_empty=options.allow_empty)
        print(format_reports(plan.reports(), brief=options.command == "status"))

        if options.command == "apply":
            client.apply(plan, delete_ids=options.delete_ids)
            print("Verified mailboxes and Sieve.")
        return 0
    except FastmailError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
    except Exception as error:
        # Remote diagnostics can contain credentials or private script text.
        print(f"fastmailctl failed ({type(error).__name__}).", file=sys.stderr)

    if options.command == "apply":
        print(
            "Review the diff before retrying. Earlier writes may have succeeded.",
            file=sys.stderr,
        )
    return 1

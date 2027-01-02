"""Review and apply the repository's labels and Sieve rules together."""

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from .errors import SyncError
from .mailboxes.cli import add_deletion_options
from .report import format_reports
from .sync import Sync


def main(argv: Sequence[str] | None = None) -> int:
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("command", choices=["status", "diff", "apply"])
    add_deletion_options(parser)
    args = parser.parse_args(argv)

    if args.delete and args.command != "apply":
        parser.error("--delete is only valid with apply")

    try:
        sync = Sync.connect(Path.cwd())
        plan = sync.plan(allow_empty=args.allow_empty)
        print(format_reports(plan.reports(), brief=args.command == "status"))

        if args.command == "apply":
            sync.apply(plan, delete_ids=frozenset(args.delete))
            print("Verified mailboxes and Sieve.")
        return 0
    except SyncError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
    except Exception as error:
        # Remote diagnostics can contain credentials or private script text.
        print(f"Sync failed ({type(error).__name__}).", file=sys.stderr)

    if args.command == "apply":
        print(
            "Review the diff before retrying. Earlier writes may have succeeded.",
            file=sys.stderr,
        )
    return 1

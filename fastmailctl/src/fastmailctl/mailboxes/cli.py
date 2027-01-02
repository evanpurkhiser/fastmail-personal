import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from ..errors import ErrorCode, FastmailError
from ..report import format_reports
from .api import FastmailAPI
from .apply import reconcile
from .config import load, serialize
from .models import Plan
from .planner import export, plan, report


@dataclass(frozen=True, slots=True)
class Options:
    command: str
    file: Path
    write: bool
    allow_empty: bool
    token_stdin: bool
    delete_ids: frozenset[str]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("operation", choices=["export", "status", "plan", "apply"])
    parser.add_argument("--file", type=Path, default=Path("mailboxes.toml"))
    parser.add_argument(
        "--write", action="store_true", help="Save newly assigned IDs during apply."
    )
    parser.add_argument(
        "--token-stdin", action="store_true", help="Read the API token from stdin."
    )
    add_deletion_options(parser, allow_delete=True)


def options(parser: argparse.ArgumentParser, args: argparse.Namespace) -> Options:
    if args.delete and args.operation != "apply":
        parser.error("--delete is only valid with apply")

    if args.write and args.operation != "apply":
        parser.error("--write is only valid with apply")

    return Options(
        args.operation,
        args.file,
        args.write,
        args.allow_empty,
        args.token_stdin,
        frozenset(args.delete),
    )


def add_deletion_options(
    parser: argparse.ArgumentParser, *, allow_delete: bool
) -> None:
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Allow removal of every custom mailbox.",
    )

    if not allow_delete:
        parser.set_defaults(delete=())
        return

    parser.add_argument(
        "--delete",
        action="append",
        default=[],
        metavar="ID",
        help="Delete this label and mail left in no mailbox. Repeat per ID.",
    )


def display(changes: Plan, *, brief: bool = False) -> None:
    print(format_reports([report(changes)], brief=brief))


def run(options: Options) -> int:
    # Fail malformed input before authenticating. Export only reads remote state.
    config = None if options.command == "export" else load(options.file)
    token = (
        sys.stdin.read().strip()
        if options.token_stdin
        else os.environ.get("FASTMAIL_API_TOKEN", "").strip()
    )

    if not token:
        raise FastmailError(
            ErrorCode.CONFIG, "Provide FASTMAIL_API_TOKEN or --token-stdin."
        )

    api = FastmailAPI.from_token(token)
    del token

    try:
        if options.command == "export":
            snapshot = api.get()

            sys.stdout.write(serialize(export(snapshot)))
            return 0

        assert config is not None

        if options.command in {"status", "plan"}:
            changes = plan(api.get(), config.specs, allow_empty=options.allow_empty)
            display(changes, brief=options.command == "status")
            return 0

        outcome = reconcile(
            api,
            config,
            write=options.write,
            allow_empty=options.allow_empty,
            delete_ids=options.delete_ids,
            on_plan=display,
        )
        print(
            f"Verified. Created {len(outcome.result.bindings)}, "
            f"updated {len(outcome.result.updated)}, "
            f"deleted {len(outcome.result.deleted)}."
        )
        return 0
    finally:
        api.close()

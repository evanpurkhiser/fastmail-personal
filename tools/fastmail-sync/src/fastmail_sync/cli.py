import argparse
import logging
import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .api import FastmailAPI
from .config import load, serialize
from .models import ErrorCode, Plan, SyncError
from .planner import deletion_warning, diff, export, plan
from .sync import synchronize


@dataclass(frozen=True, slots=True)
class Options:
    command: str
    file: Path
    write: bool
    allow_empty: bool
    token_stdin: bool
    delete_ids: frozenset[str]


def arguments(argv: Sequence[str] | None = None) -> Options:
    parser = argparse.ArgumentParser(
        description="Reconcile Fastmail mailboxes with TOML.", allow_abbrev=False
    )
    parser.add_argument("command", choices=["export", "status", "plan", "apply"])
    parser.add_argument("--file", type=Path, default=Path("mailboxes.toml"))
    parser.add_argument(
        "--write", action="store_true", help="Save newly assigned IDs during apply."
    )
    parser.add_argument(
        "--token-stdin", action="store_true", help="Read the API token from stdin."
    )
    add_deletion_options(parser)
    args = parser.parse_args(argv)

    if args.delete and args.command != "apply":
        parser.error("--delete is only valid with apply")

    if args.write and args.command != "apply":
        parser.error("--write is only valid with apply")

    return Options(
        args.command,
        args.file,
        args.write,
        args.allow_empty,
        args.token_stdin,
        frozenset(args.delete),
    )


def add_deletion_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--allow-empty",
        action="store_true",
        help="Allow removal of every custom mailbox.",
    )
    parser.add_argument(
        "--delete",
        action="append",
        default=[],
        metavar="ID",
        help="Delete this label and mail left in no mailbox. Repeat per ID.",
    )


def summary(changes: Plan) -> None:
    print(
        f"Create {len(changes.creates)}, update {len(changes.updates)}, "
        f"delete {len(changes.deletes)}, "
        f"recover {len(changes.bindings)} IDs."
    )


def display(changes: Plan) -> None:
    print(diff(changes) or "No mailbox changes.", end="\n")
    print(deletion_warning(changes), end="")

    if changes.bindings:
        print(f"Recover {len(changes.bindings)} existing mailbox IDs into the file.")


def run(options: Options) -> int:
    # Fail malformed input before authenticating. Export only reads remote state.
    config = None if options.command == "export" else load(options.file)
    token = (
        sys.stdin.read().strip()
        if options.token_stdin
        else os.environ.get("FASTMAIL_API_TOKEN", "").strip()
    )

    if not token:
        raise SyncError(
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
            if options.command == "status":
                summary(changes)
            else:
                display(changes)
            return 0

        outcome = synchronize(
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


def main(argv: Sequence[str] | None = None) -> int:
    logging.disable(logging.CRITICAL)
    options = arguments(argv)

    try:
        return run(options)
    except SyncError as error:
        print(f"{error.code}: {error}", file=sys.stderr)
    except Exception as error:
        print(
            f"Sync failed ({type(error).__name__}); no automatic retry.",
            file=sys.stderr,
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

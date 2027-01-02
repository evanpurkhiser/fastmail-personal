"""Review and apply the repository's labels and Sieve rules together."""

import argparse
import logging
import os
import re
import sys
from dataclasses import dataclass, replace
from difflib import unified_diff

from fastmail_sieve.fastmail import blocks
from fastmail_sieve.fastmail.credentials import load_credentials
from fastmail_sieve.sieve.lint import check_file
from fastmail_sieve.sieve.script import MARKER_PAIRS, mentions_marker
from fastmail_sync.api import FastmailAPI, SessionClient
from fastmail_sync.cli import add_deletion_options, display, summary
from fastmail_sync.config import ConfigFile, load
from fastmail_sync.models import ErrorCode, MailboxSpec, Plan, SyncError
from fastmail_sync.planner import plan
from fastmail_sync.sync import apply_plan
from render_sieve import ROOT, bind_labels, mailbox_paths, sources

MIGRATION = "Sieve migration required. Review the managed sections in CONTRIBUTING.md."
PRIVATE = re.compile(r'(?i)\bset\s+"(host|rentAlias)"\s+"(?:[^"\\]|\\.)*"\s*;')


@dataclass(frozen=True, repr=False)
class Section:
    name: str
    before: str
    after: str
    block: str
    managed: bool

    def show(self, *, brief: bool) -> None:
        changed = self.before != self.after
        print(f"Sieve {self.name} {'changed' if changed else 'unchanged'}.")

        if brief or not changed:
            return

        def public(text: str) -> list[str]:
            return PRIVATE.sub(r'set "\1" "<private>";', text).splitlines(True)

        if [m[0] for m in PRIVATE.finditer(self.before)] != [
            m[0] for m in PRIVATE.finditer(self.after)
        ]:
            print("Private variables changed (values hidden).")

        print(
            "".join(
                unified_diff(
                    public(self.before),
                    public(self.after),
                    fromfile=f"fastmail/{self.name}",
                    tofile=f"sieve/{self.name}",
                )
            ),
            end="",
        )


def section(name: str, block: str, desired: str) -> Section:
    if mentions_marker(desired) or check_file(name, desired):
        raise SyncError(
            ErrorCode.CONFIG, f"Invalid {name} Sieve. Run the local checks."
        )

    after = desired + "\n"
    markers = [line for line in block.split("\n") if mentions_marker(line)]

    if not markers:
        return Section(name, "", after, block, False)

    if tuple(markers) not in MARKER_PAIRS:
        raise SyncError(ErrorCode.CONFIG, f"Ambiguous {name} Sieve markers.")

    # Preserve everything outside the markers, including surrounding whitespace.
    start, end = markers
    prefix, _, rest = block.partition(start + "\n")
    before, _, suffix = rest.partition(end)
    return Section(
        name, before, after, prefix + start + "\n" + after + end + suffix, True
    )


def render(
    live: blocks.RemoteScript, source: tuple[str, str], specs: tuple[MailboxSpec, ...]
) -> tuple[Section, Section, blocks.RemoteScript]:
    ids = mailbox_paths((m.name, m.id, m.parent_id) for m in specs)
    middle = section("middle", live.middle, bind_labels(source[0], ids))
    bottom = section("bottom", live.end, bind_labels(source[1], ids))
    return middle, bottom, replace(live, middle=middle.block, end=bottom.block)


def validate(credentials: dict[str, str], candidate: blocks.RemoteScript) -> None:
    if blocks.validate_sieve(credentials, candidate.text) is not None:
        raise SyncError(
            ErrorCode.CONFIG, "Fastmail rejected the assembled Sieve script."
        )


def check_destinations(changes: Plan, target: blocks.RemoteScript) -> None:
    """Unmanaged rules can still file mail into a label slated for deletion."""
    if not changes.deletes:
        return

    paths = mailbox_paths((m.name, m.id, m.parent_id) for m in changes.before)
    removed = {m.id for m in changes.deletes}

    for path, key in paths.items():
        if (
            key is not None
            and key in removed
            and (
                re.search(rf'(?i::mailboxid)\s+"{re.escape(key)}"', target.text)
                or f'"{path}"' in target.text
            )
        ):
            raise SyncError(ErrorCode.CONFIG, f"Sieve still references {path}.")


def read_source() -> tuple[str, str]:
    host = os.environ.get("SERVICE_EMAIL_HOST", "")
    alias = os.environ.get("RENT_EMAIL_ALIAS", "")

    if not host or not alias:
        raise SyncError(
            ErrorCode.CONFIG, "Set SERVICE_EMAIL_HOST and RENT_EMAIL_ALIAS."
        )

    try:
        return sources(host, alias)
    except ValueError as error:
        raise SyncError(ErrorCode.CONFIG, str(error)) from None


def save_rules(
    credentials: dict[str, str], live: blocks.RemoteScript, target: blocks.RemoteScript
) -> None:
    if blocks.get_script(credentials) != live:
        raise SyncError(ErrorCode.CONFLICT, "Fastmail Sieve changed during apply.")

    if target == live:
        return

    blocks.set_blocks(credentials, target)

    if blocks.get_script(credentials) != target:
        raise SyncError(ErrorCode.VERIFICATION, "Fastmail Sieve verification failed.")


def run(args: argparse.Namespace) -> None:
    config = load(ROOT / "mailboxes.toml")
    source = read_source()

    try:
        credentials = load_credentials()
    except RuntimeError:
        raise SyncError(
            ErrorCode.CONFIG, "Check your fastmail-sieve session or credential command."
        ) from None

    api = FastmailAPI(SessionClient.connect(credentials))
    changes = plan(api.get(), config.specs, allow_empty=args.allow_empty)
    live = blocks.get_script(credentials)
    brief = args.command == "status"

    if brief:
        print("Mailboxes", end="  ")
        summary(changes)
    else:
        display(changes)

    try:
        middle, bottom, preview = render(live, source, changes.after)
    except ValueError as error:
        raise SyncError(ErrorCode.CONFIG, str(error)) from None

    if changes.creates:
        print("New labels use paths in the preview. Apply binds their assigned IDs.")

    middle.show(brief=brief)
    bottom.show(brief=brief)

    if not middle.managed or not bottom.managed:
        if args.command == "apply":
            raise SyncError(ErrorCode.CONFIG, MIGRATION)
        print(MIGRATION)
        return

    check_destinations(changes, preview)

    if args.command != "apply":
        return

    if preview != live or changes.creates:
        validate(credentials, preview)

    def sync_rules(saved: ConfigFile) -> None:
        if any(m.id is None for m in saved.specs):
            raise SyncError(ErrorCode.VERIFICATION, "Missing assigned mailbox IDs.")

        _, _, target = render(live, source, saved.specs)

        if target != preview:
            validate(credentials, target)

        if saved.path.read_text() != saved.text or read_source() != source:
            raise SyncError(
                ErrorCode.CONFLICT, "Local configuration changed during apply."
            )

        save_rules(credentials, live, target)

    apply_plan(
        api,
        config,
        changes,
        write=True,
        allow_empty=args.allow_empty,
        delete_ids=frozenset(args.delete),
        sync_rules=sync_rules,
    )
    print("Verified mailboxes and Sieve.")


def main(argv: list[str] | None = None) -> int:
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("command", choices=["status", "diff", "apply"])
    add_deletion_options(parser)
    args = parser.parse_args(argv)

    if args.delete and args.command != "apply":
        parser.error("--delete is only valid with apply")

    try:
        run(args)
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


if __name__ == "__main__":
    raise SystemExit(main())

"""Build Fastmail's middle and bottom custom Sieve sections."""

import argparse
import os
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "fastmail-sync" / "src"))

from fastmail_sync.mailboxes.models import MailboxSpec
from fastmail_sync.mailboxes.paths import mailbox_paths

try:
    from fastmail_sync.sieve.renderer import (
        BOTTOM,
        HOST,
        MIDDLE,
        RENT,
        bind_labels,
        sources,
        variables,
    )
except ModuleNotFoundError as error:
    if __name__ != "__main__" or error.name != "sievelib":
        raise

    project = Path(__file__).resolve().parent / "fastmail-sync"
    os.execvp(
        "uv", ["uv", "run", "--locked", "--project", str(project), "python", *sys.argv]
    )

__all__ = ["BOTTOM", "HOST", "MIDDLE", "SIEVE", "mailbox_ids", "render", "sections"]

ROOT = Path(__file__).resolve().parents[1]
SIEVE = ROOT / "sieve"


def mailbox_ids(path: Path) -> dict[str, str | None]:
    rows = tomllib.loads(path.read_text())["mailboxes"]
    return mailbox_paths(
        tuple(
            MailboxSpec(r["name"], id=r.get("id"), parent_id=r.get("parentId"))
            for r in rows
        )
    )


def sections(host: str = HOST, alias: str = RENT) -> tuple[str, str]:
    ids = mailbox_ids(ROOT / "mailboxes.toml")
    source = sources(SIEVE, host, alias)
    return bind_labels(source.middle, ids).text, bind_labels(source.bottom, ids).text


def render(
    service_email_host: str = HOST, rent_alias: str = RENT, section: str = "both"
) -> str:
    if section == "vars":
        return variables(service_email_host, rent_alias) + "\n"

    middle, bottom = sections(service_email_host, rent_alias)
    parts = {
        "middle": middle,
        "bottom": bottom,
        "both": f"# Middle section\n{middle}\n\n# Bottom section\n{bottom}",
    }
    return parts[section] + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", action="store_true")
    parser.add_argument(
        "--section", choices=["vars", "middle", "bottom", "both"], default="both"
    )
    args = parser.parse_args()
    host, alias = HOST, RENT

    if args.private:
        host = os.environ.get("SERVICE_EMAIL_HOST", "")
        alias = os.environ.get("RENT_EMAIL_ALIAS", "")

        if not host or not alias:
            parser.error("--private requires SERVICE_EMAIL_HOST and RENT_EMAIL_ALIAS")

    try:
        if (
            args.private
            and args.section != "vars"
            and None in mailbox_ids(ROOT / "mailboxes.toml").values()
        ):
            parser.error("Private rendering requires assigned mailbox IDs")

        print(render(host, alias, args.section), end="")
    except ValueError as error:
        parser.error(str(error))

"""Build Fastmail's middle and bottom custom Sieve sections."""

import argparse
import os
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIEVE = ROOT / "sieve"
HOST = "example.invalid"
RENT = "rent"
MIDDLE = ("flights", "security", "service", "apple-alerts")
BOTTOM = (
    "notifications",
    "copies/start",
    "orders",
    "reservations",
    "finance/completed",
    "copies/end",
    "finance/banking",
    "finance/capital-one",
    "finance/credit-reports",
    "finance/investments",
    "receipts/purchases",
    "receipts/ride-share",
    "cigna-claims",
    "music",
    "software-releases",
    "usps-informed-delivery",
    "codes",
    "finance/venture-alerts",
)
FILING = re.compile(r'^(\s*fileinto (?::copy )?)"(INBOX\.[^"]+)";', re.MULTILINE)


def mailbox_ids(path: Path) -> dict[str, str]:
    rows = tomllib.loads(path.read_text())["mailboxes"]
    by_id = {row["id"]: row for row in rows if "id" in row}

    if len(by_id) != len(rows):
        raise ValueError("Rendering requires a unique ID for each label")

    paths = {}

    for label_id, row in by_id.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", label_id):
            raise ValueError("Invalid mailbox ID")

        names = [row["name"]]
        seen = {label_id}

        while parent := row.get("parentId"):
            if parent in seen or parent not in by_id:
                raise ValueError(f"Invalid mailbox hierarchy for {label_id}")

            seen.add(parent)
            row = by_id[parent]
            names.append(row["name"])

        name = "INBOX." + ".".join(reversed(names))

        if name in paths:
            raise ValueError(f"Ambiguous mailbox path: {name}")

        paths[name] = label_id

    return paths


def variables(host: str, alias: str) -> str:
    label = r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"

    if len(host) > 253 or not re.fullmatch(rf"{label}(?:[.]{label})+", host):
        raise ValueError("Expected a domain name for SERVICE_EMAIL_HOST")

    if not re.fullmatch(r"[A-Za-z0-9_+.-]+", alias):
        raise ValueError("Invalid RENT_EMAIL_ALIAS")

    return f'set "host" "{host}";\nset "rentAlias" "{alias}";'


def sections(host: str = HOST, alias: str = RENT) -> tuple[str, str]:
    ids = mailbox_ids(ROOT / "mailboxes.toml")

    def bind(match: re.Match[str]) -> str:
        action, path = match.groups()

        if path not in ids:
            raise ValueError(f"Unknown mailbox: {path}")

        return f'{action}:mailboxid "{ids[path]}" "{path}";'

    def assemble(files: tuple[str, ...]) -> str:
        source = "\n\n".join(
            (SIEVE / f"{name}.sieve").read_text().strip() for name in files
        )
        return FILING.sub(bind, source)

    return variables(host, alias) + "\n\n" + assemble(MIDDLE), assemble(BOTTOM)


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
        print(render(host, alias, args.section), end="")
    except ValueError as error:
        parser.error(str(error))

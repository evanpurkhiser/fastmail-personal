import re

from .models import MailboxSpec, Plan


def mailbox_paths(
    labels: tuple[MailboxSpec, ...], system: tuple[MailboxSpec, ...] = ()
) -> dict[str, str | None]:
    """Include protected ancestors only when resolving a managed label's path."""
    rows = labels + system
    by_id = {row.id: row for row in rows if row.id is not None}

    if len(by_id) != sum(row.id is not None for row in rows):
        raise ValueError("Rendering requires a unique ID for each label")

    paths = {}

    for label in labels:
        key = label.id
        if key is not None and not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise ValueError("Invalid mailbox ID")

        names = [label.name]
        seen = {key}
        parent = label.parent_id

        while parent:
            if parent in seen or parent not in by_id:
                raise ValueError(f"Invalid mailbox hierarchy for {label.name}")

            seen.add(parent)
            names.append(by_id[parent].name)
            parent = by_id[parent].parent_id

        path = "INBOX." + ".".join(reversed(names))

        if path in paths:
            raise ValueError(f"Ambiguous mailbox path: {path}")

        paths[path] = key

    return paths


def removed_paths(changes: Plan) -> dict[str, str]:
    paths = mailbox_paths(changes.before, changes.system)
    removed = {m.id for m in changes.deletes}
    return {
        key: path for path, key in paths.items() if key is not None and key in removed
    }

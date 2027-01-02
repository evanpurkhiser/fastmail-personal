from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter

from ..errors import ErrorCode, FastmailError
from ..report import Report, compare
from .config import serialize
from .models import (
    Binding,
    Creation,
    MailboxPatch,
    MailboxSpec,
    Plan,
    RemoteMailbox,
    Snapshot,
    Update,
)


def project(remote: RemoteMailbox, template: MailboxSpec) -> MailboxSpec:
    return MailboxSpec(
        name=remote.name,
        sort_order=remote.sort_order if template.sort_order is not None else None,
        id=remote.id,
        parent_id=remote.parent_id,
    )


def export(snapshot: Snapshot) -> tuple[MailboxSpec, ...]:
    return tuple(
        MailboxSpec(
            name=mailbox.name,
            sort_order=mailbox.sort_order or None,
            id=mailbox.id,
            parent_id=mailbox.parent_id,
        )
        for mailbox in sorted(snapshot.mailboxes, key=lambda m: (m.name, m.id))
        if not mailbox.protected
    )


def _changes(remote: RemoteMailbox, desired: MailboxSpec) -> MailboxPatch:
    fields: MailboxPatch = {}

    if remote.name != desired.name:
        fields["name"] = desired.name

    if desired.sort_order is not None and remote.sort_order != desired.sort_order:
        fields["sortOrder"] = desired.sort_order

    if remote.parent_id != desired.parent_id:
        fields["parentId"] = desired.parent_id

    return fields


def _adopt(
    spec: MailboxSpec, snapshot: Snapshot, reserved: set[str]
) -> RemoteMailbox | None:
    matches = [
        m
        for m in snapshot.mailboxes
        if m.parent_id == spec.parent_id and m.name == spec.name
    ]

    if not matches:
        return None

    if len(matches) != 1:
        raise FastmailError(ErrorCode.CONFLICT, f"Ambiguous mailbox name: {spec.name}")

    mailbox = matches[0]

    if mailbox.id in reserved or mailbox.protected or _changes(mailbox, spec):
        raise FastmailError(
            ErrorCode.CONFLICT, f"Cannot adopt existing mailbox: {spec.name}"
        )

    return mailbox


def _depth(mailbox: RemoteMailbox, by_id: dict[str, RemoteMailbox]) -> int:
    seen = {mailbox.id}
    current = mailbox

    while current.parent_id is not None:
        if current.parent_id in seen or current.parent_id not in by_id:
            raise FastmailError(ErrorCode.API, "Invalid remote mailbox hierarchy.")

        seen.add(current.parent_id)
        current = by_id[current.parent_id]

    return len(seen)


@dataclass(frozen=True, slots=True)
class Resolved:
    index: int
    spec: MailboxSpec
    remote: RemoteMailbox | None
    fields: MailboxPatch


def _resolve(
    snapshot: Snapshot, specs: tuple[MailboxSpec, ...]
) -> tuple[Resolved, ...]:
    by_id = {m.id: m for m in snapshot.mailboxes}
    reserved = {s.id for s in specs if s.id is not None}

    if len(reserved) != sum(s.id is not None for s in specs):
        raise FastmailError(ErrorCode.CONFIG, "Duplicate mailbox IDs.")

    resolved: list[Resolved] = []
    # System mailboxes remain in place even though the config excludes them.
    destinations = {(m.parent_id, m.name) for m in snapshot.mailboxes if m.protected}

    for index, spec in enumerate(specs):
        remote = by_id.get(spec.id) if spec.id else _adopt(spec, snapshot, reserved)

        if spec.id and remote is None:
            raise FastmailError(ErrorCode.CONFLICT, f"Unknown mailbox ID: {spec.id}")

        if remote and remote.protected:
            raise FastmailError(
                ErrorCode.CONFIG, f"System mailbox is protected: {remote.name}"
            )

        destination = (spec.parent_id, spec.name)

        if destination in destinations:
            raise FastmailError(
                ErrorCode.CONFIG, f"Duplicate sibling name: {spec.name}"
            )

        destinations.add(destination)
        fields: MailboxPatch = _changes(remote, spec) if remote else {}

        if remote:
            reserved.add(remote.id)

            if ("name" in fields or "parentId" in fields) and not remote.may_rename:
                raise FastmailError(
                    ErrorCode.API, f"Cannot rename or move mailbox: {remote.name}"
                )

        resolved.append(Resolved(index, spec, remote, fields))

    return tuple(resolved)


def _validate_hierarchy(snapshot: Snapshot, resolved: tuple[Resolved, ...]) -> None:
    """Check final parent relationships independently of TOML order."""
    by_id = {m.id: m for m in snapshot.mailboxes}
    parents = {m.id: m.parent_id for m in snapshot.mailboxes if m.protected}
    parents.update({r.remote.id: r.spec.parent_id for r in resolved if r.remote})

    for row in resolved:
        parent = row.spec.parent_id
        if parent is None:
            continue

        if parent not in parents:
            raise FastmailError(
                ErrorCode.CONFIG,
                f"Unknown or removed parent for {row.spec.name}: {parent}",
            )

        moving = row.remote is None or "parentId" in row.fields
        if moving and not by_id[parent].may_create_child:
            raise FastmailError(
                ErrorCode.API, f"Cannot add a child to {by_id[parent].name}"
            )

    graph = TopologicalSorter[str]()
    for mailbox_id, parent in parents.items():
        if parent is None:
            continue
        if parent not in parents:
            raise FastmailError(
                ErrorCode.CONFLICT, "Cannot remove a system mailbox's parent."
            )
        graph.add(mailbox_id, parent)

    try:
        graph.prepare()
    except CycleError as error:
        raise FastmailError(ErrorCode.CONFIG, "Cycle in mailbox hierarchy.") from error


def _deletions(
    snapshot: Snapshot, resolved: tuple[Resolved, ...]
) -> tuple[RemoteMailbox, ...]:
    by_id = {m.id: m for m in snapshot.mailboxes}
    kept = {r.remote.id for r in resolved if r.remote}
    deletes = tuple(
        sorted(
            (m for m in snapshot.mailboxes if not m.protected and m.id not in kept),
            key=lambda m: (-_depth(m, by_id), m.id),
        )
    )

    for mailbox in deletes:
        if not mailbox.may_delete:
            raise FastmailError(ErrorCode.API, f"Cannot delete mailbox: {mailbox.name}")

    return deletes


def plan(
    snapshot: Snapshot, specs: tuple[MailboxSpec, ...], *, allow_empty: bool = False
) -> Plan:
    if not specs and not allow_empty:
        raise FastmailError(ErrorCode.CONFIG, "Empty config requires --allow-empty.")

    resolved = _resolve(snapshot, specs)
    _validate_hierarchy(snapshot, resolved)
    deletes = _deletions(snapshot, resolved)
    before = tuple(project(r.remote, r.spec) for r in resolved if r.remote)
    removed = tuple(
        MailboxSpec(m.name, id=m.id, parent_id=m.parent_id) for m in deletes
    )
    after = tuple(
        replace(r.spec, id=r.remote.id) if r.remote else r.spec for r in resolved
    )
    creates = tuple(Creation(r.index, r.spec) for r in resolved if not r.remote)
    updates = tuple(
        Update(r.remote.id, r.fields) for r in resolved if r.remote and r.fields
    )
    bindings = tuple(
        Binding(r.index, r.remote.id)
        for r in resolved
        if r.remote and r.spec.id is None
    )
    return Plan(
        account_id=snapshot.account_id,
        state=snapshot.state,
        system=tuple(
            MailboxSpec(m.name, id=m.id, parent_id=m.parent_id)
            for m in snapshot.mailboxes
            if m.protected
        ),
        before=before + removed,
        after=after,
        creates=creates,
        updates=updates,
        deletes=deletes,
        bindings=bindings,
    )


def diff(changes: Plan) -> str:
    return compare(
        serialize(changes.before),
        serialize(changes.after),
        "fastmail",
        "mailboxes.toml",
    )


def report(changes: Plan) -> Report:
    counts = (
        f"Create {len(changes.creates)}, update {len(changes.updates)}, "
        f"delete {len(changes.deletes)}, recover {len(changes.bindings)} IDs."
    )
    warning = deletion_warning(changes).rstrip()
    return Report("Mailboxes", counts, diff(changes), (warning,) if warning else ())


def deletion_warning(changes: Plan) -> str:
    if not changes.deletes:
        return ""

    lines = ["Deletion removes labels and deletes messages left in no mailbox:"]
    lines.extend(
        f"  {m.name} (ID {m.id}): {m.total_emails} message memberships"
        for m in changes.deletes
    )
    return "\n".join(lines) + "\n"

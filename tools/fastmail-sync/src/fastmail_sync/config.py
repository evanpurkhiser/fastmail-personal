import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import tomlkit
from tomlkit.exceptions import ParseError
from tomlkit.items import AoT, Table

from .models import Binding, ErrorCode, MailboxSpec, SyncError

FIELDS = {"name", "sortOrder", "id", "parentId"}
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,255}\Z")


@dataclass(frozen=True, slots=True)
class ConfigFile:
    path: Path
    text: str
    specs: tuple[MailboxSpec, ...]


def _optional_string(value: object, key: str) -> str | None:
    if value is None:
        return None

    if not isinstance(value, str) or not value.strip():
        raise SyncError(ErrorCode.CONFIG, f"{key} must be a nonempty string.")

    return value


def _spec(row: dict[str, object]) -> MailboxSpec:
    unknown = row.keys() - FIELDS

    if unknown:
        raise SyncError(ErrorCode.CONFIG, f"Unknown mailbox fields: {sorted(unknown)}")

    name = _optional_string(row.get("name"), "name")

    if name is None or any(ord(char) < 32 for char in name):
        raise SyncError(ErrorCode.CONFIG, "Each mailbox needs a valid name.")

    order = row.get("sortOrder")

    if order is not None and (type(order) is not int or not 0 <= order < 2**31):
        raise SyncError(ErrorCode.CONFIG, "sortOrder must be an integer in [0, 2^31).")

    mailbox_id = _optional_string(row.get("id"), "id")

    if mailbox_id is not None and not IDENTIFIER.fullmatch(mailbox_id):
        raise SyncError(ErrorCode.CONFIG, "Invalid mailbox ID.")

    parent_id = _optional_string(row.get("parentId"), "parentId")

    if parent_id and (not mailbox_id or not IDENTIFIER.fullmatch(parent_id)):
        raise SyncError(
            ErrorCode.CONFIG, "A parent requires valid mailbox and parent IDs."
        )

    assert order is None or isinstance(order, int)
    return MailboxSpec(
        name=name,
        sort_order=order,
        id=mailbox_id,
        parent_id=parent_id,
    )


def parse(text: str) -> tuple[MailboxSpec, ...]:
    try:
        document = tomlkit.parse(text)
    except ParseError as error:
        raise SyncError(ErrorCode.CONFIG, "Invalid TOML syntax.") from error

    if set(document) != {"mailboxes"}:
        raise SyncError(ErrorCode.CONFIG, "Expected only [[mailboxes]] tables.")

    rows = document.unwrap()["mailboxes"]

    if not isinstance(rows, list):
        raise SyncError(ErrorCode.CONFIG, "mailboxes must be an array of tables.")

    if rows and not isinstance(document["mailboxes"], AoT):
        raise SyncError(ErrorCode.CONFIG, "Use [[mailboxes]] tables for ID writeback.")

    specs: list[MailboxSpec] = []

    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(k, str) for k in row):
            raise SyncError(ErrorCode.CONFIG, "Each mailbox must be a table.")

        specs.append(_spec(row))

    ids = [spec.id for spec in specs if spec.id is not None]

    if len(ids) != len(set(ids)):
        raise SyncError(ErrorCode.CONFIG, "Duplicate mailbox IDs.")

    return tuple(specs)


def load(path: Path) -> ConfigFile:
    return ConfigFile(path, text := path.read_text(), parse(text))


def serialize(specs: tuple[MailboxSpec, ...]) -> str:
    document = tomlkit.document()

    if not specs:
        document["mailboxes"] = []
        return tomlkit.dumps(document)

    rows = tomlkit.aot()

    for spec in specs:
        row = tomlkit.table()
        row["name"] = spec.name

        if spec.sort_order is not None:
            row["sortOrder"] = spec.sort_order

        if spec.id is not None:
            row["id"] = spec.id

        if spec.parent_id is not None:
            row["parentId"] = spec.parent_id

        rows.append(row)

    document["mailboxes"] = rows
    return tomlkit.dumps(document)


def write_ids(config: ConfigFile, bindings: tuple[Binding, ...]) -> ConfigFile:
    if not bindings:
        return config

    document = tomlkit.parse(config.text)
    rows = document["mailboxes"]

    if not isinstance(rows, AoT):
        raise SyncError(ErrorCode.CONFIG, "ID writeback requires [[mailboxes]] tables.")

    for binding in bindings:
        row = rows[binding.index]
        assert isinstance(row, Table)
        row["id"] = binding.id

    text = tomlkit.dumps(document)
    specs = parse(text)
    atomic_write(config.path, text, expected=config.text)
    return ConfigFile(config.path, text, specs)


def atomic_write(path: Path, text: str, *, expected: str | None = None) -> None:
    if path.is_symlink():
        raise SyncError(ErrorCode.CONFIG, "Refusing to replace a symlink.")

    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)

        try:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())

            if path.exists():
                temporary.chmod(path.stat().st_mode & 0o777)

            if expected is not None and path.read_text() != expected:
                raise SyncError(
                    ErrorCode.CONFLICT, "Config changed during sync; rerun."
                )

            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

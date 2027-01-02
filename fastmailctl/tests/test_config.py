from pathlib import Path

import pytest

from fastmailctl.errors import FastmailError
from fastmailctl.mailboxes.config import load, parse, serialize, write_ids
from fastmailctl.mailboxes.models import Binding, MailboxSpec


def test_id_writeback_preserves_human_document(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    original = (
        "# My labels\n\n[[mailboxes]]\nname = 'Receipts' # Keep this\nsortOrder = 0\n"
    )
    path.write_text(original)
    updated = write_ids(load(path), (Binding(0, "P0gk"),))
    assert path.read_text() == original + 'id = "P0gk"\n'
    assert updated.specs[0].id == "P0gk"


def test_writeback_rejects_concurrent_edit(tmp_path: Path) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text('[[mailboxes]]\nname = "Original"\n')
    config = load(path)
    path.write_text('[[mailboxes]]\nname = "User edit"\n')

    with pytest.raises(FastmailError, match="changed during"):
        write_ids(config, (Binding(0, "id1"),))

    assert "User edit" in path.read_text()
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "mailboxes = 1",
        '[[mailboxes]]\nname = ""',
        '[[mailboxes]]\nname = "A"\nunknown = "value"',
        '[[mailboxes]]\nname = "A"\ncolor = "#123456"',
        '[[mailboxes]]\nname = "A"\nsortOrder = true',
        '[[mailboxes]]\nname = "A"\nsortOrder = -1',
        '[[mailboxes]]\nname = "A"\nsortOrder = 2147483648',
        '[[mailboxes]]\nname = "A"\nid = "bad.id"',
        '[[mailboxes]]\nname = "A"\nid = "one"\n[[mailboxes]]\nname = "B"\nid = "one"',
        "[[mailboxes]",
    ],
)
def test_reject_invalid_config(text: str) -> None:
    with pytest.raises(FastmailError):
        parse(text)


def test_canonical_serialization_roundtrip() -> None:
    specs = (
        MailboxSpec('Quotes " / Unicode ✉', sort_order=0, id="P123"),
        MailboxSpec("Unordered"),
    )
    assert parse(serialize(specs)) == specs
    assert serialize(parse(serialize(specs))) == serialize(specs)
    assert parse("mailboxes = []\n") == ()

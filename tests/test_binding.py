import pytest

from fastmail_sync.sieve.renderer import bind_labels


@pytest.mark.parametrize(
    "action",
    [
        'fileinto  "INBOX.New";',
        'if true { fileinto :copy "INBOX.New"; }',
        'fileinto /* tag */ :copy # reason\n  "INBOX.New" /* mailbox */ ;',
        'fileinto :flags ["x", "y"] "INBOX.New";',
        'FILEINTO\t:COPY\n"INBOX.New";',
    ],
)
def test_bind_only_destination(action: str) -> None:
    preview = bind_labels(action, {"INBOX.New": None})
    assert preview.text == action
    assert preview.pending == {"INBOX.New"}

    bound = bind_labels(action, {"INBOX.New": "id"})
    assert bound.text == action.replace('"INBOX.New"', ':mailboxid "id" "INBOX.New"')
    assert not bound.pending
    assert bind_labels(bound.text, {"INBOX.New": "id"}) == bound

    with pytest.raises(ValueError, match="Unknown mailbox"):
        bind_labels(action, {})


def test_binding_preserves_utf8_offsets_and_escaped_quotes() -> None:
    source = '# Café ☕\nfileinto :copy "INBOX.Café";\nfileinto "INBOX.\\"Travel\\"";'
    bound = bind_labels(source, {"INBOX.Café": "c", 'INBOX."Travel"': "t"})
    assert bound.text == (
        '# Café ☕\nfileinto :copy :mailboxid "c" "INBOX.Café";\n'
        'fileinto :mailboxid "t" "INBOX.\\"Travel\\"";'
    )


def test_non_actions_and_explicit_targets_are_preserved() -> None:
    source = (
        '# fileinto "INBOX.Unknown";\n'
        '/*\nfileinto "INBOX.Unknown";\n*/\n'
        'set "message" text:\nfileinto "INBOX.Unknown";\n.\n;\n'
        'fileinto :specialuse "\\\\Archive" "INBOX.Archive";\n'
        'fileinto :mailboxid "old" "INBOX.Known";\n'
        'fileinto "INBOX";'
    )
    assert bind_labels(source, {}).text == source


def test_lexing_error_keeps_source_private() -> None:
    with pytest.raises(ValueError, match="Invalid Sieve token") as error:
        bind_labels('set "host" "private.example', {})

    assert "private.example" not in str(error.value)

from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from helpers import mailbox, snapshot

from fastmailctl.cli import arguments, main
from fastmailctl.mailboxes.api import FastmailAPI
from fastmailctl.mailboxes.config import parse
from fastmailctl.mailboxes.models import ApplyResult


def test_invalid_config_precedes_authentication(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text("broken TOML")
    assert main(["mailboxes", "apply", "--file", str(path)]) == 1
    assert "Invalid TOML" in capsys.readouterr().err


def test_token_is_never_accepted_as_argument() -> None:
    with pytest.raises(SystemExit):
        main(["mailboxes", "plan", "--token", "example"])


def test_missing_token_has_clear_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("FASTMAIL_API_TOKEN", raising=False)
    assert main(["mailboxes", "export"]) == 1
    assert "Provide FASTMAIL_API_TOKEN" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["status", "--delete", "one"],
        ["diff", "--delete", "one"],
        ["apply", "--write"],
        ["apply", "--token-stdin"],
        ["mailboxes"],
        ["mailboxes", "plan", "--write"],
        ["mailboxes", "plan", "--delete", "one"],
    ],
)
def test_options_are_scoped_to_their_commands(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        arguments(argv)

    assert error.value.code == 2


def test_mailbox_export_with_token_from_stdin(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    api = Mock(spec=FastmailAPI)
    api.get.return_value = snapshot(mailbox())
    from_token = Mock(return_value=api)
    monkeypatch.setattr(FastmailAPI, "from_token", from_token)
    monkeypatch.setattr("sys.stdin", StringIO("test-only\n"))

    assert main(["mailboxes", "export", "--token-stdin"]) == 0
    from_token.assert_called_once_with("test-only")
    (exported,) = parse(capsys.readouterr().out)
    assert exported.id == "one"
    api.close.assert_called_once()


def test_local_commands_require_specific_deletion_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FASTMAIL_API_TOKEN", "test-only")
    api = Mock(spec=FastmailAPI)
    monkeypatch.setattr(FastmailAPI, "from_token", Mock(return_value=api))
    kept = mailbox()
    api.get.return_value = snapshot(
        kept, mailbox("old", "Legacy", total_emails=2), mailbox("tmp", "Temporary")
    )
    Path("mailboxes.toml").write_text('[[mailboxes]]\nname="Receipts"\nid="one"\n')
    assert main(["mailboxes", "status"]) == 0
    assert "delete 2" in capsys.readouterr().out
    assert main(["mailboxes", "plan"]) == 0
    assert "Legacy (ID old): 2 message memberships" in capsys.readouterr().out
    assert main(["mailboxes", "apply", "--write"]) == 1
    assert "--delete ID" in capsys.readouterr().err
    api.apply.assert_not_called()

    api.get.side_effect = [api.get.return_value, snapshot(kept)]
    api.apply.return_value = ApplyResult(deleted=frozenset({"old", "tmp"}))
    assert (
        main(["mailboxes", "apply", "--write", "--delete", "tmp", "--delete", "old"])
        == 0
    )
    assert "deleted 2" in capsys.readouterr().out
    api.apply.assert_called_once()

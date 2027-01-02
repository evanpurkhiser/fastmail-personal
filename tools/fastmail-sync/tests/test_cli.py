from pathlib import Path
from unittest.mock import Mock

import pytest
from helpers import mailbox, snapshot

from fastmail_sync.mailboxes.api import FastmailAPI
from fastmail_sync.mailboxes.cli import arguments, main
from fastmail_sync.mailboxes.models import ApplyResult


def test_invalid_config_precedes_authentication(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "mailboxes.toml"
    path.write_text("broken TOML")
    assert main(["apply", "--file", str(path)]) == 1
    assert "Invalid TOML" in capsys.readouterr().err


def test_token_is_never_accepted_as_argument() -> None:
    with pytest.raises(SystemExit):
        arguments(["plan", "--token", "example"])


def test_missing_token_has_clear_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("FASTMAIL_API_TOKEN", raising=False)
    assert main(["export"]) == 1
    assert "Provide FASTMAIL_API_TOKEN" in capsys.readouterr().err


def test_write_requires_apply() -> None:
    with pytest.raises(SystemExit):
        arguments(["plan", "--write"])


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
    assert main(["status"]) == 0
    assert "delete 2" in capsys.readouterr().out
    assert main(["plan"]) == 0
    assert "Legacy (ID old): 2 message memberships" in capsys.readouterr().out
    assert main(["apply", "--write"]) == 1
    assert "--delete ID" in capsys.readouterr().err
    api.apply.assert_not_called()

    api.get.side_effect = [api.get.return_value, snapshot(kept)]
    api.apply.return_value = ApplyResult(deleted=frozenset({"old", "tmp"}))
    assert main(["apply", "--write", "--delete", "tmp", "--delete", "old"]) == 0
    assert "deleted 2" in capsys.readouterr().out
    api.apply.assert_called_once()


def test_approval_only_applies_to_apply() -> None:
    with pytest.raises(SystemExit):
        arguments(["plan", "--delete", "one"])

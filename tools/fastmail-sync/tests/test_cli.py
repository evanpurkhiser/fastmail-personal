from pathlib import Path

import pytest

from fastmail_sync.cli import arguments, main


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

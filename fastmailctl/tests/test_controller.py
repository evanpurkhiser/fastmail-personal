"""Exercise the combined CLI through the upstream JMAP transport, entirely offline."""

from pathlib import Path
from typing import TypedDict

import pytest
from fastmail_sieve.fastmail import blocks, jmap
from fastmail_sieve.sieve.script import MARKER_START, managed_block
from helpers import ROOT

from fastmailctl import Controller, cli
from fastmailctl.credentials import SessionCredentials
from fastmailctl.errors import FastmailError
from fastmailctl.mailboxes.config import load
from fastmailctl.mailboxes.paths import mailbox_paths
from fastmailctl.report import format_reports
from fastmailctl.sieve import planner, renderer
from fastmailctl.sieve.inspect import actions
from fastmailctl.sieve.lexer import literal

HOST = "secret.example"
ALIAS = "private-alias"
MIDDLE = 'set "host" "old.example";\nset "rentAlias" "old-alias";'
BOTTOM = 'fileinto "INBOX.New";'


class MailboxCreate(TypedDict):
    name: str


class Arguments(TypedDict, total=False):
    accountId: str
    sieve: str
    ifInState: str
    create: dict[str, MailboxCreate]
    update: dict[str, dict[str, str | int | None]]
    destroy: list[str]


class Request(TypedDict):
    methodCalls: list[tuple[str, Arguments, str]]


def mailbox(key: str, name: str) -> dict[str, object]:
    return {
        "id": key,
        "name": name,
        "sortOrder": 0,
        "totalEmails": 0,
        "myRights": {"mayDelete": True, "mayRename": True},
    }


class Server:
    def __init__(self) -> None:
        self.rows: list[dict[str, object]] = []
        self.script = {
            "sieveRequire": "# require",
            "sieveAtStart": "# untouched top",
            "sieveForBlocked": "# blocked",
            "sieveAtMiddle": "  # before\n" + managed_block(MIDDLE) + "# after\n",
            "sieveForRules": "# untouched UI",
            "sieveAtEnd": managed_block('fileinto "INBOX.Old";'),
        }
        self.validated: list[str] = []
        self.writes: list[str] = []
        self.destroy_order: list[str] = []
        self.state = 1
        self.limit = 100
        self.valid = True
        self.ignore_sieve = False

    def request(
        self, url: str, credentials: SessionCredentials, body: Request
    ) -> dict[str, object]:
        assert credentials == {"token": "test", "cookie": "test"}
        ((name, arguments, ref),) = body["methodCalls"]
        assert arguments.pop("accountId") == "account"
        result = self.handle(name, arguments)
        return {"methodResponses": [[name, {"accountId": "account", **result}, ref]]}

    def handle(self, name: str, args: Arguments) -> dict[str, object]:
        if name == "Mailbox/get":
            return {"state": str(self.state), "list": self.rows, "notFound": []}

        if name == "SieveBlocks/get":
            return {"list": [self.script.copy()]}

        if name == "Validate/sieve":
            self.validated.append(args["sieve"])
            return {"isValid": self.valid, "errorDescription": HOST}

        if name == "SieveBlocks/set":
            self.writes.append("rules")
            if not self.ignore_sieve:
                for key, value in args["update"]["singleton"].items():
                    assert isinstance(value, str)
                    self.script[key] = value
            return {"updated": {"singleton": None}}

        assert name == "Mailbox/set"
        assert args["ifInState"] == str(self.state)
        self.state += 1
        result: dict[str, object] = {
            "oldState": args["ifInState"],
            "newState": str(self.state),
            "created": None,
            "updated": None,
            "destroyed": None,
        }

        if args.get("create"):
            self.writes.append("create")
            self.rows.append(mailbox("assigned", args["create"]["new0"]["name"]))
            result["created"] = {"new0": {"id": "assigned"}}

        if args.get("update"):
            self.writes.append("update")
            for row in self.rows:
                key = row["id"]
                assert isinstance(key, str)
                row.update(args["update"].get(key, {}))
            result["updated"] = dict.fromkeys(args["update"])

        if args.get("destroy"):
            self.destroy_order = args["destroy"]
            self.writes.append("delete")
            self.rows = [r for r in self.rows if r["id"] not in args["destroy"]]
            result["destroyed"] = args["destroy"]

        return result


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Server:
    server = Server()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sieve").mkdir()
    monkeypatch.setattr(renderer, "MIDDLE", ())
    monkeypatch.setattr(renderer, "BOTTOM", ("new",))
    (tmp_path / "sieve/new.sieve").write_text(BOTTOM)
    (tmp_path / "mailboxes.toml").write_text('[[mailboxes]]\nname = "New"\n')
    monkeypatch.setenv("SERVICE_EMAIL_HOST", HOST)
    monkeypatch.setenv("RENT_EMAIL_ALIAS", ALIAS)
    monkeypatch.setenv("FASTMAIL_SIEVE_TOKEN", "test")
    monkeypatch.setenv("FASTMAIL_SIEVE_COOKIE", "test")
    monkeypatch.setenv("FASTMAIL_API_TOKEN", "mail-only")
    monkeypatch.setattr(
        jmap,
        "get_session",
        lambda credentials: {
            "primaryAccounts": {jmap.MAIL: "account"},
            "capabilities": {
                "urn:ietf:params:jmap:core": {"maxObjectsInSet": server.limit}
            },
            "apiUrl": "https://example.invalid",
        },
    )
    monkeypatch.setattr(jmap, "jmap", server.request)
    return server


def test_repository_sections_parse_with_planned_ids() -> None:
    ids = mailbox_paths(load(ROOT / "mailboxes.toml").specs)
    live = blocks.RemoteScript.from_json(Server().script)
    source = renderer.sources(ROOT / "sieve", HOST, ALIAS)
    changes = planner.plan(live, source, ids)
    target = changes.target
    assert target.middle == (
        "  # before\n" + managed_block(changes.middle.desired.text) + "# after\n"
    )
    assert target.end == managed_block(changes.bottom.desired.text)

    for section in (target.middle, target.end):
        for action in actions(section):
            if action.name != "fileinto" or "specialuse" in action.extra_arguments:
                continue

            path = literal(action.arguments["mailbox"])
            if ids[path] is not None:
                assert literal(action.extra_arguments["mailboxid"]) == ids[path]


@pytest.mark.parametrize("name", ["SERVICE_EMAIL_HOST", "RENT_EMAIL_ALIAS"])
def test_connection_requires_private_settings(
    server: Server, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.delenv(name)
    with pytest.raises(FastmailError, match=name):
        Controller.connect(Path.cwd())


def test_read_only_preview_and_private_values(
    server: Server, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["status"]) == 0
    status = capsys.readouterr().out
    assert "Create 1" in status and "Sieve bottom changed" in status
    assert cli.main(["diff"]) == 0
    diff = capsys.readouterr().out
    assert '+name = "New"' in diff and "+" + BOTTOM in diff
    assert "Private variables changed" in diff
    for private in (HOST, ALIAS, "old.example", "old-alias", "untouched UI"):
        assert private not in diff
    assert not server.writes


def test_create_bind_verify_delete_and_repeat(server: Server, tmp_path: Path) -> None:
    server.rows.append(mailbox("old", "Old"))
    assert cli.main(["apply"]) == 1
    assert not server.writes
    assert cli.main(["apply", "--delete", "old"]) == 0
    assert server.writes == ["create", "rules", "delete"]
    assert load(tmp_path / "mailboxes.toml").specs[0].id == "assigned"
    assert BOTTOM in server.validated[0]
    bound = 'fileinto :mailboxid "assigned" "INBOX.New";'
    assert bound in server.validated[-1]
    assert server.script["sieveAtEnd"] == managed_block(bound)
    assert server.script["sieveAtMiddle"].startswith("  # before\n")
    assert server.script["sieveAtMiddle"].endswith("# after\n")
    assert server.script["sieveAtStart"] == "# untouched top"
    assert cli.main(["apply"]) == 0
    assert server.writes == ["create", "rules", "delete"]


def test_missing_or_ambiguous_markers_block_all_writes(
    server: Server, capsys: pytest.CaptureFixture[str]
) -> None:
    server.script["sieveAtMiddle"] = "# UI only"
    assert cli.main(["diff"]) == 0
    assert planner.MIGRATION in capsys.readouterr().out
    assert cli.main(["apply"]) == 1
    server.script["sieveAtMiddle"] = MARKER_START + "\n" + managed_block(MIDDLE)
    assert cli.main(["apply"]) == 1
    assert not server.writes


def test_rejected_preview_keeps_diagnostics_private(
    server: Server, capsys: pytest.CaptureFixture[str]
) -> None:
    server.valid = False
    assert cli.main(["apply"]) == 1
    captured = capsys.readouterr()
    assert HOST not in captured.err + captured.out
    assert "Fastmail rejected" in captured.err
    assert not server.writes


def test_concurrent_edit_aborts_after_creation(
    server: Server, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def edit(credentials: SessionCredentials, text: str) -> None:
        server.script["sieveAtStart"] = "# changed"

    monkeypatch.setattr(blocks, "validate_sieve", edit)
    assert cli.main(["apply"]) == 1
    assert server.writes == ["create"]
    assert load(tmp_path / "mailboxes.toml").specs[0].id == "assigned"


def test_failed_verification_preserves_old_destination(server: Server) -> None:
    server.rows.extend([mailbox("old", "Old"), mailbox("known", "New")])
    server.ignore_sieve = True
    assert cli.main(["apply", "--delete", "old"]) == 1
    assert server.writes == ["rules"]
    assert ':mailboxid "known"' in server.validated[-1]


def test_unmanaged_destination_blocks_removal(server: Server) -> None:
    server.rows.append(mailbox("old", "Old"))
    server.script["sieveForRules"] = (
        'if true { fileinto :mailboxid /* comment */ "old" "INBOX.Previous"; }'
    )
    assert cli.main(["apply", "--delete", "old"]) == 1
    assert not server.writes


def test_unknown_local_destination_fails_before_writes(
    server: Server, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "sieve/new.sieve").write_text('fileinto "INBOX.Missing";')
    assert cli.main(["apply"]) == 1
    assert "Unknown mailbox: INBOX.Missing" in capsys.readouterr().err
    assert not server.writes


def test_private_change_alone_updates_only_sieve(
    server: Server, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    server.rows.append(mailbox("known", "New"))
    assert cli.main(["apply"]) == 0
    server.writes.clear()
    capsys.readouterr()
    monkeypatch.setenv("SERVICE_EMAIL_HOST", "updated.example")

    assert cli.main(["apply"]) == 0
    output = capsys.readouterr().out
    assert "Private variables changed" in output
    assert HOST not in output and "updated.example" not in output
    assert server.writes == ["rules"]

    server.rows.append(mailbox("obsolete", "Obsolete"))
    assert cli.main(["apply", "--delete", "obsolete"]) == 0
    assert server.writes == ["rules", "delete"]


def test_pending_binding_is_visible_even_when_text_matches(
    server: Server, tmp_path: Path
) -> None:
    server.script["sieveAtEnd"] = managed_block(BOTTOM)
    client = Controller.connect(tmp_path)
    plan = client.plan()
    report = plan.sieve.bottom.report()
    assert report.summary == "changed."
    assert report.diff == ""
    assert "Bind the assigned ID for INBOX.New" in format_reports(
        plan.reports(), brief=True
    )

    client.apply(plan)
    assert ':mailboxid "assigned"' in server.script["sieveAtEnd"]


def test_moving_an_ancestor_reorders_approved_deletes(
    server: Server, tmp_path: Path
) -> None:
    server.rows = [
        mailbox("p", "Parent"),
        {**mailbox("q", "New"), "parentId": "p"},
        {**mailbox("a", "Old"), "parentId": "p"},
        {**mailbox("z", "Other"), "parentId": "q"},
    ]
    (tmp_path / "mailboxes.toml").write_text(
        '[[mailboxes]]\nname = "Parent"\nid = "p"\n'
        '[[mailboxes]]\nname = "New"\nid = "q"\n'
    )
    client = Controller.connect(tmp_path)
    plan = client.plan()
    assert [m.id for m in plan.mailboxes.deletes] == ["z", "a"]
    client.apply(plan, delete_ids=frozenset({"a", "z"}))
    assert server.writes == ["update", "rules", "delete"]
    assert server.destroy_order == ["a", "z"]


def test_deletion_count_drift_stops_apply(server: Server, tmp_path: Path) -> None:
    server.rows = [mailbox("old", "Old"), mailbox("existing", "New")]
    client = Controller.connect(tmp_path)
    plan = client.plan()
    server.rows[0]["totalEmails"] = 1
    with pytest.raises(FastmailError, match="did not converge"):
        client.apply(plan, delete_ids=frozenset({"old"}))
    assert not server.writes


def test_protected_parent_only_supplies_path_context(
    server: Server, tmp_path: Path
) -> None:
    server.rows = [
        {**mailbox("system", "Inbox"), "role": "inbox"},
        {**mailbox("child", "New"), "parentId": "system"},
    ]
    (tmp_path / "mailboxes.toml").write_text(
        '[[mailboxes]]\nname = "New"\nid = "child"\nparentId = "system"\n'
    )
    (tmp_path / "sieve/new.sieve").write_text('fileinto "INBOX.Inbox.New";')
    client = Controller.connect(tmp_path)
    plan = client.plan()
    assert not plan.mailboxes.has_writes
    assert ':mailboxid "child" "INBOX.Inbox.New"' in plan.sieve.target.end
    client.apply(plan)
    assert server.writes == ["rules"]


def test_subject_text_is_not_a_filing_destination(server: Server) -> None:
    server.rows.append(mailbox("old", "Old"))
    server.script["sieveForRules"] = 'if header :is "Subject" "INBOX.Old" { keep; }'
    assert cli.main(["apply", "--delete", "old"]) == 0
    assert server.writes == ["create", "rules", "delete"]


def test_changed_local_sources_block_planned_writes(
    server: Server, tmp_path: Path
) -> None:
    client = Controller.connect(tmp_path)
    plan = client.plan()
    (tmp_path / "sieve/new.sieve").write_text("discard;")
    with pytest.raises(FastmailError, match="Local configuration changed"):
        client.apply(plan)
    assert not server.writes


def test_stale_plan_cannot_write_recovered_ids(server: Server, tmp_path: Path) -> None:
    server.rows = [mailbox("existing", "New")]
    client = Controller.connect(tmp_path)
    plan = client.plan()
    server.state += 1
    with pytest.raises(FastmailError, match="stale"):
        client.apply(plan)
    assert load(tmp_path / "mailboxes.toml").specs[0].id is None
    assert not server.writes


@pytest.mark.parametrize(
    "wrapper", ["/*\n%s*/", 'set "example" text:\n%s.\n;', "if false {\n%s}"]
)
def test_inactive_markers_block_apply(server: Server, wrapper: str) -> None:
    server.script["sieveAtEnd"] = wrapper % managed_block("keep;")
    assert cli.main(["apply"]) == 1
    assert not server.writes


@pytest.mark.parametrize(
    "action",
    [
        'set "dest" "INBOX.Old"; fileinto "${dest}";',
        'set "id" "old"; fileinto :mailboxid "${id}" "INBOX.Previous";',
        'implicit_keep_target "INBOX.${name}";',
        'snooze :mailbox "${dest}" "12:00:00";',
    ],
)
def test_dynamic_destination_blocks_deletion(
    server: Server, action: str, capsys: pytest.CaptureFixture[str]
) -> None:
    server.rows.append(mailbox("old", "Old"))
    server.script["sieveForRules"] = action

    assert cli.main(["apply", "--delete", "old"]) == 1
    assert "dynamic Sieve destination" in capsys.readouterr().err
    assert not server.writes


def test_mailbox_disappears_during_publication(
    server: Server, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    server.rows.append(mailbox("known", "New"))
    original = blocks.set_blocks

    def publish(credentials: SessionCredentials, script: blocks.RemoteScript) -> None:
        original(credentials, script)
        server.rows.clear()
        server.state += 1

    monkeypatch.setattr(blocks, "set_blocks", publish)
    client = Controller.connect(tmp_path)
    with pytest.raises(FastmailError, match="Unknown mailbox ID"):
        client.apply(client.plan())
    assert server.writes == ["rules"]


def test_oversized_deletion_stops_before_any_write(
    server: Server, tmp_path: Path
) -> None:
    server.limit = 1
    server.rows = [mailbox("a", "Old"), mailbox("b", "Older")]
    client = Controller.connect(tmp_path)
    with pytest.raises(FastmailError, match="batch limit"):
        client.apply(client.plan(), delete_ids=frozenset({"a", "b"}))
    assert not server.writes
    assert load(tmp_path / "mailboxes.toml").specs[0].id is None


def test_batch_limit_applies_to_each_write(server: Server) -> None:
    server.limit = 1
    server.rows = [mailbox("a", "Old")]
    assert cli.main(["apply", "--delete", "a"]) == 0
    assert server.writes == ["create", "rules", "delete"]


@pytest.mark.parametrize("limit", [0, -1, True, "50", None])
def test_invalid_session_limit_prevents_writes(
    server: Server, monkeypatch: pytest.MonkeyPatch, limit: object
) -> None:
    session = {
        "primaryAccounts": {jmap.MAIL: "account"},
        "capabilities": {"urn:ietf:params:jmap:core": {"maxObjectsInSet": limit}},
    }
    monkeypatch.setattr(jmap, "get_session", lambda credentials: session)
    with pytest.raises(FastmailError, match="batch limit"):
        Controller.connect(Path.cwd())
    assert not server.writes


@pytest.mark.parametrize("cookie", [None, "", 42])
def test_connection_rejects_incomplete_session(
    server: Server, monkeypatch: pytest.MonkeyPatch, cookie: object
) -> None:
    monkeypatch.setattr(
        "fastmailctl.credentials.load_credentials",
        lambda: {"token": "test", "cookie": cookie},
    )
    with pytest.raises(FastmailError, match="session token and cookie"):
        Controller.connect(Path.cwd())
    assert not server.writes

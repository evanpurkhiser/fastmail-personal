"""Exercise the combined CLI through the upstream JMAP transport, entirely offline."""

import pytest
import render_sieve
import sync
from fastmail_sieve.fastmail import jmap
from fastmail_sieve.sieve.script import MARKER_START, managed_block
from fastmail_sync.config import load

HOST = "secret.example"
ALIAS = "private-alias"
MIDDLE = 'set "host" "old.example";\nset "rentAlias" "old-alias";'
BOTTOM = 'fileinto "INBOX.New";'


def mailbox(key, name):
    return {
        "id": key,
        "name": name,
        "sortOrder": 0,
        "totalEmails": 0,
        "myRights": {"mayDelete": True, "mayRename": True},
    }


class Server:
    def __init__(self):
        self.rows = []
        self.script = {
            "sieveRequire": "# require",
            "sieveAtStart": "# untouched top",
            "sieveForBlocked": "# blocked",
            "sieveAtMiddle": "  # before\n" + managed_block(MIDDLE) + "# after\n",
            "sieveForRules": "# untouched UI",
            "sieveAtEnd": managed_block('fileinto "INBOX.Old";'),
        }
        self.validated = []
        self.writes = []
        self.state = 1
        self.valid = True
        self.ignore_sieve = False

    def request(self, url, credentials, body):
        assert credentials == {"token": "test", "cookie": "test"}
        ((name, arguments, ref),) = body["methodCalls"]
        assert arguments.pop("accountId") == "account"
        result = self.handle(name, arguments)
        return {"methodResponses": [[name, {"accountId": "account", **result}, ref]]}

    def handle(self, name, args):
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
                self.script.update(args["update"]["singleton"])
            return {"updated": {"singleton": None}}

        assert name == "Mailbox/set"
        assert args["ifInState"] == str(self.state)
        self.state += 1
        result = {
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

        if args.get("destroy"):
            self.writes.append("delete")
            self.rows = [r for r in self.rows if r["id"] not in args["destroy"]]
            result["destroyed"] = args["destroy"]

        return result


@pytest.fixture
def server(tmp_path, monkeypatch):
    server = Server()
    monkeypatch.setattr(sync, "ROOT", tmp_path)
    monkeypatch.setattr(render_sieve, "SIEVE", tmp_path)
    monkeypatch.setattr(render_sieve, "MIDDLE", ())
    monkeypatch.setattr(render_sieve, "BOTTOM", ("new",))
    (tmp_path / "new.sieve").write_text(BOTTOM)
    (tmp_path / "mailboxes.toml").write_text('[[mailboxes]]\nname = "New"\n')
    monkeypatch.setenv("SERVICE_EMAIL_HOST", HOST)
    monkeypatch.setenv("RENT_EMAIL_ALIAS", ALIAS)
    monkeypatch.setattr(
        sync, "load_credentials", lambda: {"token": "test", "cookie": "test"}
    )
    monkeypatch.setattr(
        jmap,
        "get_session",
        lambda credentials: {
            "primaryAccounts": {jmap.MAIL: "account"},
            "capabilities": {"urn:ietf:params:jmap:core": {"maxObjectsInSet": 100}},
            "apiUrl": "https://example.invalid",
        },
    )
    monkeypatch.setattr(jmap, "jmap", server.request)
    return server


def test_repository_sections_parse_with_planned_ids():
    config = load(sync.ROOT / "mailboxes.toml")
    live = sync.blocks.RemoteScript.from_json(Server().script)
    _, _, target = sync.render(live, sync.sources(HOST, ALIAS), config.specs)
    assert (target.middle, target.end) == (
        "  # before\n"
        + managed_block(render_sieve.sections(HOST, ALIAS)[0])
        + "# after\n",
        managed_block(render_sieve.sections(HOST, ALIAS)[1]),
    )


def test_read_only_preview_and_private_values(server, capsys):
    assert sync.main(["status"]) == 0
    status = capsys.readouterr().out
    assert "Create 1" in status and "Sieve bottom changed" in status
    assert sync.main(["diff"]) == 0
    diff = capsys.readouterr().out
    assert '+name = "New"' in diff and "+" + BOTTOM in diff
    assert "Private variables changed" in diff
    for private in (HOST, ALIAS, "old.example", "old-alias", "untouched UI"):
        assert private not in diff
    assert not server.writes


def test_create_bind_verify_delete_and_repeat(server, tmp_path):
    server.rows.append(mailbox("old", "Old"))
    assert sync.main(["apply"]) == 1
    assert not server.writes
    assert sync.main(["apply", "--delete", "old"]) == 0
    assert server.writes == ["create", "rules", "delete"]
    assert load(tmp_path / "mailboxes.toml").specs[0].id == "assigned"
    assert BOTTOM in server.validated[0]
    bound = 'fileinto :mailboxid "assigned" "INBOX.New";'
    assert bound in server.validated[-1]
    assert server.script["sieveAtEnd"] == managed_block(bound)
    assert server.script["sieveAtMiddle"].startswith("  # before\n")
    assert server.script["sieveAtMiddle"].endswith("# after\n")
    assert server.script["sieveAtStart"] == "# untouched top"
    assert sync.main(["apply"]) == 0
    assert server.writes == ["create", "rules", "delete"]


def test_missing_or_ambiguous_markers_block_all_writes(server, capsys):
    server.script["sieveAtMiddle"] = "# UI only"
    assert sync.main(["diff"]) == 0
    assert sync.MIGRATION in capsys.readouterr().out
    assert sync.main(["apply"]) == 1
    server.script["sieveAtMiddle"] = MARKER_START + "\n" + managed_block(MIDDLE)
    assert sync.main(["apply"]) == 1
    assert not server.writes


def test_rejected_preview_keeps_diagnostics_private(server, capsys):
    server.valid = False
    assert sync.main(["apply"]) == 1
    captured = capsys.readouterr()
    assert HOST not in captured.err + captured.out
    assert "Fastmail rejected" in captured.err
    assert not server.writes


def test_concurrent_edit_aborts_after_creation(server, monkeypatch, tmp_path):
    def edit(credentials, text):
        server.script["sieveAtStart"] = "# changed"

    monkeypatch.setattr(sync.blocks, "validate_sieve", edit)
    assert sync.main(["apply"]) == 1
    assert server.writes == ["create"]
    assert load(tmp_path / "mailboxes.toml").specs[0].id == "assigned"


def test_failed_verification_preserves_old_destination(server):
    server.rows.extend([mailbox("old", "Old"), mailbox("known", "New")])
    server.ignore_sieve = True
    assert sync.main(["apply", "--delete", "old"]) == 1
    assert server.writes == ["rules"]
    assert ':mailboxid "known"' in server.validated[-1]


def test_unmanaged_destination_blocks_removal(server):
    server.rows.append(mailbox("old", "Old"))
    server.script["sieveForRules"] = 'fileinto :mailboxid "old" "INBOX.Previous";'
    assert sync.main(["apply", "--delete", "old"]) == 1
    assert not server.writes


def test_unknown_local_destination_fails_before_writes(server, tmp_path, capsys):
    (tmp_path / "new.sieve").write_text('fileinto "INBOX.Missing";')
    assert sync.main(["apply"]) == 1
    assert "Unknown mailbox: INBOX.Missing" in capsys.readouterr().err
    assert not server.writes


def test_private_change_alone_updates_only_sieve(server, monkeypatch, capsys):
    server.rows.append(mailbox("known", "New"))
    assert sync.main(["apply"]) == 0
    server.writes.clear()
    capsys.readouterr()
    monkeypatch.setenv("SERVICE_EMAIL_HOST", "updated.example")

    assert sync.main(["apply"]) == 0
    output = capsys.readouterr().out
    assert "Private variables changed" in output
    assert HOST not in output and "updated.example" not in output
    assert server.writes == ["rules"]

    server.rows.append(mailbox("obsolete", "Obsolete"))
    assert sync.main(["apply", "--delete", "obsolete"]) == 0
    assert server.writes == ["rules", "delete"]

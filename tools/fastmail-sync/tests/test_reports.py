import pytest
from helpers import mailbox, snapshot

from fastmail_sync.mailboxes.models import MailboxSpec
from fastmail_sync.mailboxes.planner import plan, report
from fastmail_sync.report import format_reports
from fastmail_sync.sieve.planner import Section
from fastmail_sync.sieve.renderer import Fragment


@pytest.mark.parametrize(
    "live",
    [
        'set :lower "host" "OLD.example";',
        'set "host" /* comment */ "OLD.example";',
        'if true { set "RentAlias" "OLD.example"; }',
        'set "host" text:\nOLD.example\n.\n;',
    ],
)
def test_reports_mask_parsed_private_assignments(live: str) -> None:
    desired = Fragment('set "host" "new.example";', frozenset())
    section = Section("middle", live + "\n", desired, "", True)
    view = section.report()
    assert "Private variables changed" in format_reports([view], brief=False)
    assert "OLD.example" not in repr(view)
    assert "new.example" not in repr(view)


def test_invalid_private_assignment_hides_the_diff() -> None:
    desired = Fragment('set "host" "new.example";', frozenset())
    view = Section("middle", 'set "host" "old.example" ???', desired, "", True).report()
    assert "Diff hidden" in format_reports([view], brief=False)
    assert view.diff == ""


def test_recovered_id_is_visible_without_a_remote_diff() -> None:
    changes = plan(snapshot(mailbox()), (MailboxSpec("Receipts"),))
    view = report(changes)
    assert view.diff == ""
    assert "recover 1" in format_reports([view], brief=True)

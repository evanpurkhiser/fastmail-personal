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


@pytest.mark.parametrize(
    "comment", ['# set "host" "old.example";', '/* set "rentAlias" "old.example"; */']
)
def test_comment_with_private_assignment_hides_diff(comment: str) -> None:
    view = Section("middle", comment, Fragment("keep;", frozenset()), "", True).report()
    assert view.diff == ""
    assert "Diff hidden" in format_reports([view], brief=False)


def test_multiline_private_value_with_overlapping_tokens_is_masked() -> None:
    live = 'set "rentAlias" "unit";\nset "host" text:\nold.example\n"unit"\n.\n;\n'
    view = Section("middle", live, Fragment("keep;", frozenset()), "", True).report()
    assert "old.example" not in repr(view)
    assert "+keep;" in view.diff

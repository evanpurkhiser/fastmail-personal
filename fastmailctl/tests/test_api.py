import json
from typing import cast
from unittest.mock import Mock

import pytest
from helpers import mailbox, snapshot
from jmapc import Client, Mailbox
from jmapc.api import APIRequest, decode_method_responses
from jmapc.errors import Error
from jmapc.methods import MailboxGetResponse, MailboxSetResponse

from fastmailctl.errors import FastmailError
from fastmailctl.mailboxes.api import FastmailAPI, WireGetResponse, WireMailbox
from fastmailctl.mailboxes.models import MailboxSpec
from fastmailctl.mailboxes.planner import plan


def client_mock() -> Mock:
    client = Mock(spec=Client)
    client.account_id = "account"
    client.jmap_session.capabilities.urns = set()
    client.jmap_session.capabilities.core.max_objects_in_set = 100
    return client


def test_wire_model_preserves_rights() -> None:
    responses = decode_method_responses(
        [
            (
                "Mailbox/get",
                {
                    "accountId": "account",
                    "state": "state1",
                    "notFound": [],
                    "list": [
                        {
                            "id": "one",
                            "name": "Receipts",
                            "sortOrder": 10,
                            "totalEmails": 0,
                            "myRights": {"mayDelete": True},
                        }
                    ],
                },
                "one",
            )
        ]
    )
    response = responses[0].response
    assert isinstance(response, WireGetResponse)
    row = response.data[0]
    assert isinstance(row, WireMailbox)
    assert row.my_rights is not None and row.my_rights["mayDelete"]


def test_get_projects_standard_mailbox_fields() -> None:
    client = client_mock()
    good = WireGetResponse(
        account_id="account",
        not_found=[],
        state="state1",
        data=[
            WireMailbox(
                id="one",
                name="Receipts",
                sort_order=0,
                total_emails=0,
                my_rights={"mayCreateChild": True},
            )
        ],
    )
    client.request.return_value = good
    api = FastmailAPI(cast(Client, client))
    result = api.get()
    assert result.account_id == "account"
    assert result.state == "state1"
    assert result.mailboxes[0].name == "Receipts"
    assert result.mailboxes[0].sort_order == 0
    assert not result.mailboxes[0].may_delete
    assert result.mailboxes[0].may_create_child
    client.request.assert_called_once()
    assert set(client.request.call_args.args[0].properties) == {
        "id",
        "name",
        "parentId",
        "role",
        "sortOrder",
        "totalEmails",
        "myRights",
    }


def test_stale_state_does_not_retry() -> None:
    client = client_mock()
    client.request.return_value = Error(type="stateMismatch")
    api = FastmailAPI(cast(Client, client))

    with pytest.raises(FastmailError, match="stateMismatch"):
        api.apply(plan(snapshot(mailbox()), (MailboxSpec("Renamed", id="one"),)))

    assert client.request.call_count == 1
    assert client.request.call_args.args[0].if_in_state == "state1"


def test_partial_failure_reports_successful_ids() -> None:
    client = client_mock()
    client.request.return_value = MailboxSetResponse.from_dict(
        {
            "accountId": "account",
            "oldState": "state1",
            "newState": "state2",
            "created": {"new0": {"id": "created"}},
            "updated": None,
            "destroyed": None,
            "notCreated": {"new1": {"type": "forbidden"}},
        }
    )
    result = FastmailAPI(cast(Client, client)).apply(
        plan(snapshot(), (MailboxSpec("A"), MailboxSpec("B")))
    )
    assert result.bindings[0].id == "created"
    assert result.failures[0].error_type == "forbidden"


def test_delete_requests_message_removal() -> None:
    client = client_mock()
    client.request.return_value = MailboxSetResponse.from_dict(
        {
            "accountId": "account",
            "oldState": "state1",
            "newState": "state2",
            "created": None,
            "updated": None,
            "destroyed": ["one"],
        }
    )
    FastmailAPI(cast(Client, client)).apply(
        plan(snapshot(mailbox()), (), allow_empty=True)
    )
    assert client.request.call_args.args[0].on_destroy_remove_emails is True


def test_transport_error_does_not_leak_exception_details() -> None:
    client = client_mock()
    client.request.side_effect = RuntimeError("sensitive request contents")

    with pytest.raises(FastmailError) as caught:
        FastmailAPI(cast(Client, client)).get()

    assert "sensitive" not in str(caught.value)


def test_partial_response_keeps_stock_mailbox_contract() -> None:
    response = decode_method_responses(
        [
            (
                "Mailbox/get",
                {
                    "accountId": "account",
                    "state": "state1",
                    "notFound": [],
                    "list": [{"id": "one", "name": "Receipts", "unreadEmails": 3}],
                },
                "one",
            ),
        ]
    )[0].response
    assert isinstance(response, MailboxGetResponse)
    row = response.data[0]
    assert isinstance(row, Mailbox)
    assert row.id == "one"
    assert row.name == "Receipts"
    assert row.unread_emails == 3

    client = client_mock()
    client.request.return_value = response

    with pytest.raises(FastmailError, match="Incomplete Mailbox/get object"):
        FastmailAPI(cast(Client, client)).get()


def test_batch_limit_rejected_before_mutation() -> None:
    client = client_mock()
    client.jmap_session.capabilities.core.max_objects_in_set = 1
    changes = plan(snapshot(), (MailboxSpec("A"), MailboxSpec("B")))

    with pytest.raises(FastmailError, match="batch limit"):
        FastmailAPI(cast(Client, client)).apply(changes)

    client.request.assert_not_called()


def test_mixed_update_and_delete_results() -> None:
    client = client_mock()
    client.request.return_value = MailboxSetResponse.from_dict(
        {
            "accountId": "account",
            "oldState": "state1",
            "newState": "state2",
            "created": None,
            "updated": {"one": None},
            "destroyed": ["three"],
            "notUpdated": {"two": {"type": "forbidden"}},
            "notDestroyed": {"four": {"type": "forbidden"}},
        }
    )
    changes = plan(
        snapshot(
            mailbox(),
            mailbox("two", "Two"),
            mailbox("three", "Three"),
            mailbox("four", "Four"),
        ),
        (MailboxSpec("Renamed", id="one"), MailboxSpec("Also renamed", id="two")),
    )
    result = FastmailAPI(cast(Client, client)).apply(changes)
    assert result.updated == frozenset({"one"})
    assert result.deleted == frozenset({"three"})
    assert {(f.operation, f.reference, f.error_type) for f in result.failures} == {
        ("update", "two", "forbidden"),
        ("delete", "four", "forbidden"),
    }


def test_wire_request_preserves_create_move_and_explicit_root() -> None:
    client = client_mock()
    client.request.return_value = MailboxSetResponse.from_dict(
        {
            "accountId": "account",
            "oldState": "state1",
            "newState": "state2",
            "created": {"new3": {"id": "created"}},
            "updated": {"two": None, "three": None},
            "destroyed": None,
        }
    )
    state = snapshot(
        mailbox(), mailbox("two", "Card", parent_id="one"), mailbox("three", "Bank")
    )
    changes = plan(
        state,
        (
            MailboxSpec("Receipts", id="one"),
            MailboxSpec("Card", id="two"),
            MailboxSpec("Bank", id="three", parent_id="one"),
            MailboxSpec("New", parent_id="one"),
        ),
    )
    FastmailAPI(cast(Client, client)).apply(changes)
    request = APIRequest.from_calls("account", client.request.call_args.args[0])
    payload = json.loads(request.to_json())["methodCalls"][0][1]
    assert payload["create"]["new3"]["parentId"] == "one"
    assert payload["update"] == {
        "two": {"parentId": None},
        "three": {"parentId": "one"},
    }
    assert payload["ifInState"] == "state1"

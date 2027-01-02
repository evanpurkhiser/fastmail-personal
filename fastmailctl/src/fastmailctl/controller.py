"""Plan and apply the repository from a CLI or an importing script."""

import os
from dataclasses import dataclass, replace
from pathlib import Path

from fastmail_sieve.fastmail.blocks import RemoteScript

from .credentials import load_session
from .errors import ErrorCode, FastmailError
from .mailboxes import planner as mailboxes
from .mailboxes.api import FastmailAPI, SessionClient
from .mailboxes.apply import apply_batch, check_approvals, verify
from .mailboxes.config import ConfigFile, load
from .mailboxes.models import MailboxAPI
from .mailboxes.models import Plan as MailboxPlan
from .mailboxes.paths import mailbox_paths, removed_paths
from .report import Report
from .sieve import planner as sieve
from .sieve.api import FastmailSieve, SieveAPI
from .sieve.inspect import check_destinations
from .sieve.publish import publish, verify_source
from .sieve.renderer import Source, sources


@dataclass(frozen=True, slots=True, repr=False)
class Plan:
    config: ConfigFile
    source: Source
    mailboxes: MailboxPlan
    sieve: sieve.SievePlan

    def reports(self) -> tuple[Report, ...]:
        return (mailboxes.report(self.mailboxes), *self.sieve.reports())


def plan_rules(
    live: RemoteScript, source: Source, labels: MailboxPlan
) -> sieve.SievePlan:
    try:
        ids = mailbox_paths(labels.after, labels.system)
        rules = sieve.plan(live, source, ids)

        if rules.managed and labels.deletes:
            check_destinations(rules.target.text, removed_paths(labels))

        return rules
    except ValueError as error:
        raise FastmailError(ErrorCode.CONFIG, str(error)) from None


@dataclass(frozen=True, slots=True, repr=False)
class Controller:
    root: Path
    mailboxes: MailboxAPI
    sieve: SieveAPI
    host: str
    alias: str

    @classmethod
    def connect(cls, root: Path) -> Controller:
        host = os.environ.get("SERVICE_EMAIL_HOST", "")
        alias = os.environ.get("RENT_EMAIL_ALIAS", "")
        if not host or not alias:
            raise FastmailError(
                ErrorCode.CONFIG, "Set SERVICE_EMAIL_HOST and RENT_EMAIL_ALIAS."
            )

        credentials = load_session()
        api = FastmailAPI(SessionClient.connect(credentials))
        return cls(root.resolve(), api, FastmailSieve(credentials), host, alias)

    def read_source(self) -> Source:
        try:
            return sources(self.root / "sieve", self.host, self.alias)
        except ValueError as error:
            raise FastmailError(ErrorCode.CONFIG, str(error)) from None

    def plan(self, *, allow_empty: bool = False) -> Plan:
        config = load(self.root / "mailboxes.toml")
        source = self.read_source()
        labels = mailboxes.plan(
            self.mailboxes.get(), config.specs, allow_empty=allow_empty
        )
        rules = plan_rules(self.sieve.get(), source, labels)
        return Plan(config, source, labels, rules)

    def apply(self, changes: Plan, *, delete_ids: frozenset[str] = frozenset()) -> None:
        labels, rules = changes.mailboxes, changes.sieve
        check_approvals(labels, delete_ids)

        if not rules.managed:
            raise FastmailError(ErrorCode.CONFIG, sieve.MIGRATION)

        if (
            changes.config.path != self.root / "mailboxes.toml"
            or self.read_source() != changes.source
        ):
            raise FastmailError(
                ErrorCode.CONFLICT, "Local configuration changed before apply."
            )

        self.mailboxes.check_batch_size(len(labels.creates) + len(labels.updates))
        self.mailboxes.check_batch_size(len(labels.deletes))

        current = self.mailboxes.get()
        if current.account_id != labels.account_id or current.state != labels.state:
            raise FastmailError(
                ErrorCode.CONFLICT, "Mailbox plan is stale. Review a fresh diff."
            )

        verify_source(self.sieve, rules)

        if rules.target != rules.live or labels.creates:
            self.sieve.validate(rules.target)

        # Keep the old destinations available until the new script is verified.
        batch = apply_batch(self.mailboxes, changes.config, replace(labels, deletes=()))
        remaining = verify(
            self.mailboxes, batch, allow_empty=not labels.after, pending=labels.deletes
        )

        bound = plan_rules(rules.live, changes.source, remaining)

        if bound.target != rules.target:
            self.sieve.validate(bound.target)

        if (
            batch.config.path.read_text() != batch.config.text
            or self.read_source() != changes.source
        ):
            raise FastmailError(
                ErrorCode.CONFLICT, "Local configuration changed during apply."
            )

        publish(self.sieve, bound)

        if remaining.deletes:
            batch = apply_batch(self.mailboxes, batch.config, remaining)

        if remaining.deletes or bound.target != bound.live:
            verify(self.mailboxes, batch, allow_empty=not labels.after)

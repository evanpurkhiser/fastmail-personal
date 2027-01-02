from collections.abc import Callable
from dataclasses import dataclass, replace

from .config import ConfigFile, write_ids
from .models import ApplyResult, ErrorCode, MailboxAPI, Plan, SyncError
from .planner import plan


@dataclass(frozen=True, slots=True)
class SyncResult:
    plan: Plan
    result: ApplyResult
    config: ConfigFile


def synchronize(
    api: MailboxAPI,
    config: ConfigFile,
    *,
    write: bool = False,
    allow_empty: bool = False,
    delete_ids: frozenset[str] = frozenset(),
    on_plan: Callable[[Plan], None] | None = None,
) -> SyncResult:
    """Apply one state-guarded batch and verify the managed fields converge.

    Save recovered IDs before mutation and successful creation IDs before
    reporting partial failures. The remote batch and local file write cannot be
    atomic together; a later run can recover matching ID-less entries.
    """

    changes = plan(api.get(), config.specs, allow_empty=allow_empty)

    if on_plan:
        on_plan(changes)

    return apply_plan(
        api,
        config,
        changes,
        write=write,
        allow_empty=allow_empty,
        delete_ids=delete_ids,
    )


def apply_plan(
    api: MailboxAPI,
    config: ConfigFile,
    changes: Plan,
    *,
    write: bool,
    allow_empty: bool,
    delete_ids: frozenset[str],
    sync_rules: Callable[[ConfigFile], None] | None = None,
) -> SyncResult:
    """When managing rules, keep old destinations until the new script is verified."""
    if delete_ids != {mailbox.id for mailbox in changes.deletes}:
        raise SyncError(
            ErrorCode.CONFIG,
            "Deletion approvals must match the plan. Review it and pass "
            "--delete ID for each label to remove.",
        )

    if (changes.creates or changes.bindings) and not write:
        raise SyncError(ErrorCode.CONFIG, "New or adopted mailboxes require --write.")

    first = replace(changes, deletes=()) if sync_rules else changes
    batch = apply_batch(api, config, first)

    if not first.has_writes and not sync_rules:
        return batch

    def verify(*, pending_deletes: bool = False) -> Plan:
        remaining = plan(api.get(), batch.config.specs, allow_empty=allow_empty)
        expected = changes.deletes if pending_deletes else ()

        if (
            remaining.account_id != changes.account_id
            or remaining.creates
            or remaining.updates
            or remaining.bindings
            or remaining.deletes != expected
        ):
            raise SyncError(
                ErrorCode.VERIFICATION,
                "Remote configuration did not converge. Review the diff.",
            )

        return remaining

    remaining = verify(pending_deletes=sync_rules is not None)

    if sync_rules:
        sync_rules(batch.config)

    if not remaining.deletes:
        return batch

    final = apply_batch(api, batch.config, remaining)
    verify()
    return SyncResult(
        changes, replace(batch.result, deleted=final.result.deleted), batch.config
    )


def apply_batch(api: MailboxAPI, config: ConfigFile, changes: Plan) -> SyncResult:
    if config.path.is_symlink() or config.path.read_text() != config.text:
        raise SyncError(ErrorCode.CONFLICT, "Config changed before apply; rerun.")

    config = write_ids(config, changes.bindings)
    result = api.apply(changes) if changes.has_writes else ApplyResult()
    config = write_ids(config, result.bindings)

    if result.failures:
        details = "; ".join(
            f"{f.operation} {f.reference}: {f.error_type}" for f in result.failures
        )
        raise SyncError(
            ErrorCode.API, f"Partial apply; successful IDs saved. {details}"
        )

    return SyncResult(changes, result, config)

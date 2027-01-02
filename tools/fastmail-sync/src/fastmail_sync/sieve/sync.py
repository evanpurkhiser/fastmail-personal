from ..errors import ErrorCode, SyncError
from .api import SieveAPI
from .planner import SievePlan


def verify_source(api: SieveAPI, changes: SievePlan) -> None:
    if api.get() != changes.live:
        raise SyncError(ErrorCode.CONFLICT, "Fastmail Sieve changed during apply.")


def publish(api: SieveAPI, changes: SievePlan) -> None:
    verify_source(api, changes)

    if changes.target == changes.live:
        return

    api.set(changes.target)
    if api.get() != changes.target:
        raise SyncError(ErrorCode.VERIFICATION, "Fastmail Sieve verification failed.")

from dataclasses import dataclass
from typing import Protocol

from fastmail_sieve.fastmail import blocks  # type: ignore[import-untyped]
from fastmail_sieve.fastmail.blocks import RemoteScript  # type: ignore[import-untyped]

from ..errors import ErrorCode, SyncError


class SieveAPI(Protocol):
    def get(self) -> RemoteScript: ...
    def validate(self, script: RemoteScript) -> None: ...
    def set(self, script: RemoteScript) -> None: ...


@dataclass(frozen=True, repr=False)
class FastmailSieve:
    credentials: dict[str, str]

    def get(self) -> RemoteScript:
        return blocks.get_script(self.credentials)

    def validate(self, script: RemoteScript) -> None:
        if blocks.validate_sieve(self.credentials, script.text) is not None:
            raise SyncError(
                ErrorCode.CONFIG, "Fastmail rejected the assembled Sieve script."
            )

    def set(self, script: RemoteScript) -> None:
        blocks.set_blocks(self.credentials, script)

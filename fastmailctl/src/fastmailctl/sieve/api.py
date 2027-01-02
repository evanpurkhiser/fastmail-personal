from dataclasses import dataclass
from typing import Protocol

from fastmail_sieve.fastmail import blocks
from fastmail_sieve.fastmail.blocks import RemoteScript

from ..credentials import SessionCredentials
from ..errors import ErrorCode, FastmailError


class SieveAPI(Protocol):
    def get(self) -> RemoteScript: ...
    def validate(self, script: RemoteScript) -> None: ...
    def set(self, script: RemoteScript) -> None: ...


@dataclass(frozen=True, repr=False)
class FastmailSieve:
    credentials: SessionCredentials

    def get(self) -> RemoteScript:
        return blocks.get_script(self.credentials)

    def validate(self, script: RemoteScript) -> None:
        if blocks.validate_sieve(self.credentials, script.text) is not None:
            raise FastmailError(
                ErrorCode.CONFIG, "Fastmail rejected the assembled Sieve script."
            )

    def set(self, script: RemoteScript) -> None:
        blocks.set_blocks(self.credentials, script)

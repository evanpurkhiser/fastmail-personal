from enum import StrEnum


class ErrorCode(StrEnum):
    CONFIG = "config"
    CONFLICT = "conflict"
    API = "api"
    VERIFICATION = "verification"


class FastmailError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        super().__init__(message)

from typing import TypedDict

from fastmail_sieve.fastmail.credentials import load_credentials

from .errors import ErrorCode, SyncError


class SessionCredentials(TypedDict):
    token: str
    cookie: str


def load_session() -> SessionCredentials:
    try:
        credentials = load_credentials()
    except RuntimeError:
        raise SyncError(
            ErrorCode.CONFIG, "Check your fastmail-sieve session or credential command."
        ) from None

    match credentials:
        case {"token": str() as token, "cookie": str() as cookie} if token and cookie:
            return {"token": token, "cookie": cookie}

    raise SyncError(ErrorCode.CONFIG, "Expected a session token and cookie.")

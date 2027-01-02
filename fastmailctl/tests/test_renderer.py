import pytest
from helpers import ROOT

from fastmailctl.sieve.renderer import BOTTOM, MIDDLE, sources, variables

SIEVE = ROOT / "sieve"


def test_every_source_runs_once() -> None:
    files = [SIEVE / f"{name}.sieve" for name in MIDDLE + BOTTOM]
    assert sorted(files) == sorted(SIEVE.rglob("*.sieve"))


def test_private_values_are_confined_to_the_preamble() -> None:
    source = sources(SIEVE, "mail.example", "apt")
    other = sources(SIEVE, "example.invalid", "rent")
    preamble = 'set "host" "mail.example";\nset "rentAlias" "apt";'
    assert source.middle.startswith(preamble)
    assert source.middle.removeprefix(preamble) == other.middle.removeprefix(
        variables("example.invalid", "rent")
    )
    assert source.bottom == other.bottom


@pytest.mark.parametrize(
    ("host", "alias", "field"),
    [
        ('mail.example"; stop;', "apt", "SERVICE_EMAIL_HOST"),
        ("mail.example", 'apt"; stop;', "RENT_EMAIL_ALIAS"),
    ],
)
def test_invalid_values_are_kept_out_of_errors(
    host: str, alias: str, field: str
) -> None:
    with pytest.raises(ValueError, match=field) as error:
        variables(host, alias)
    assert host not in str(error.value)
    assert alias not in str(error.value)


def test_service_is_captured_before_alias_rules() -> None:
    middle = sources(SIEVE, "example.invalid", "rent").middle
    delivery = middle.index('header :matches "X-Delivered-To" "*@${host}"')
    fallback = middle.index('elsif address :matches ["To", "Cc", "Bcc"]')
    first_use = middle.index('string :is "${service}"')
    assert delivery < fallback < first_use
    assert middle[delivery:first_use].count('set "service" "${1}";') == 2


def test_delivery_order() -> None:
    bottom = sources(SIEVE, "example.invalid", "rent").bottom
    offsets = [
        bottom.index(part)
        for part in (
            "# GitHub Actions",
            'set "restoreUnread"',
            "# Amazon shipping",
            "# Chase completed",
            'removeflag "\\\\Seen"',
            'fileinto "INBOX.01 Finance.Credit Card.Savor.Transactions";',
            "# Blackbird",
            "# One-time",
            'fileinto "INBOX.01 Finance.Credit Card.Venture X.Virtual Cards";',
            'fileinto "INBOX.01 Finance.Credit Card.Venture X.Transactions";',
        )
    ]
    assert offsets == sorted(offsets)

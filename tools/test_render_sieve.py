import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastmail_sync.sieve.inspect import actions
from fastmail_sync.sieve.lexer import literal
from render_sieve import (
    BOTTOM,
    HOST,
    MIDDLE,
    SIEVE,
    mailbox_ids,
    render,
)

RENDERER = Path(__file__).with_name("render_sieve.py")


class ServiceHostTest(unittest.TestCase):
    def test_normal_preview_keeps_the_host_private(self) -> None:
        result = subprocess.run(
            [sys.executable, RENDERER],
            env={**os.environ, "SERVICE_EMAIL_HOST": "private.example"},
            capture_output=True,
            check=True,
            text=True,
        )
        self.assertIn(f'set "host" "{HOST}";', result.stdout)
        self.assertNotIn("private.example", result.stdout)

    def test_private_values_are_confined_to_the_preamble(self) -> None:
        preamble = render("mail.example", "apt", section="vars")
        self.assertEqual(
            preamble, 'set "host" "mail.example";\nset "rentAlias" "apt";\n'
        )
        middle = render("mail.example", "apt", section="middle")
        self.assertTrue(middle.startswith(preamble))
        self.assertEqual(
            middle.removeprefix(preamble),
            render(section="middle").removeprefix(render(section="vars")),
        )

    def test_private_preview_requires_a_host(self) -> None:
        result = subprocess.run(
            [sys.executable, RENDERER, "--private"],
            env={**os.environ, "SERVICE_EMAIL_HOST": ""},
            check=False,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")

    def test_invalid_host_is_kept_out_of_errors(self) -> None:
        with self.assertRaises(ValueError) as error:
            render('private.example"; stop;')

        self.assertNotIn("private.example", str(error.exception))

    def test_service_is_captured_before_alias_rules(self) -> None:
        script = render()
        delivery = script.index('header :matches "X-Delivered-To" "*@${host}"')
        fallback = script.index('elsif address :matches ["To", "Cc", "Bcc"]')
        first_use = script.index('string :is "${service}"')
        self.assertLess(delivery, fallback)
        self.assertLess(fallback, first_use)
        self.assertEqual(script[delivery:first_use].count('set "service" "${1}";'), 2)

    def test_alias_cannot_inject_sieve(self) -> None:
        with self.assertRaisesRegex(ValueError, "RENT_EMAIL_ALIAS"):
            render("mail.example", 'foo"; stop;')


class RuleTest(unittest.TestCase):
    def test_every_source_runs_once(self) -> None:
        files = [SIEVE / f"{name}.sieve" for name in MIDDLE + BOTTOM]
        self.assertCountEqual(files, SIEVE.rglob("*.sieve"))

    def test_delivery_order(self) -> None:
        bottom = render(section="bottom")
        offsets = [
            bottom.index(part)
            for part in (
                "# GitHub Actions",
                'set "restoreUnread"',
                "# Amazon shipping",
                "# Chase completed",
                'removeflag "\\\\Seen"',
                "# Savor transaction",
                "# Blackbird",
                "# One-time",
                "# Capital One transaction",
            )
        ]
        self.assertEqual(offsets, sorted(offsets))

    def test_ambiguous_or_broken_paths_fail(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "mailboxes.toml"
            path.write_text('mailboxes = [{name="A",id="a",parentId="a"}]')
            with self.assertRaisesRegex(ValueError, "hierarchy"):
                mailbox_ids(path)

            path.write_text('mailboxes = [{name="A",id="a"}, {name="A",id="b"}]')
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                mailbox_ids(path)

    def test_native_actions_and_stable_ids(self) -> None:
        script = render()
        ids = mailbox_ids(SIEVE.parent / "mailboxes.toml")
        for action in actions(script):
            if action.name != "fileinto" or "specialuse" in action.extra_arguments:
                continue
            path = literal(action.arguments["mailbox"])
            if ids[path] is not None:
                self.assertEqual(
                    literal(action.extra_arguments["mailboxid"]), ids[path]
                )


if __name__ == "__main__":
    unittest.main()

import os
import unittest

from base import AddonTestCase
from pages import wait_until

MAJOR_VERSION = int(os.environ["THUNDERBIRD_VERSION"].split(".")[0])


def known_failure_up_to(version):
    return unittest.expectedFailure if MAJOR_VERSION <= version else lambda test: test


class ReplyTest(AddonTestCase):
    def reply(self, *headers, **options):
        with self.open_reply(*headers, **options) as compose:
            wait_until(lambda: compose.mark)
            return compose.send()

    def test_ignores_manipulated_recipients(self):
        for recipient in (
            '"tim+a, evil"@mymail.tld',
            "tim+<script>@mymail.tld",
            "tim+a@evil.tld@mymail.tld",
            "tim+=?utf-8?q?a=0D=0ABcc:_evil=40evil.tld?=@mymail.tld",
        ):
            with self.subTest(recipient):
                self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: " + recipient))

    def test_uses_subaddress_after_background_page_was_stopped(self):
        self.assertEqual("stopped", self.thunderbird.call("stopBackground"))
        self.assertEqual("Tim <tim+list@mymail.tld>", self.reply("To: tim+list@mymail.tld"))

    def test_uses_plus_subaddress(self):
        self.assertEqual("Tim <tim+list@mymail.tld>", self.reply("To: tim+list@mymail.tld"))

    def test_uses_minus_subaddress(self):
        self.assertEqual("Tim <tim-list@mymail.tld>", self.reply("To: tim-list@mymail.tld"))

    def test_ignores_dot_by_default(self):
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: tim.list@mymail.tld"))

    def test_uses_configured_separator(self):
        self.use_separators("+-.")
        self.assertEqual("Tim <tim.list@mymail.tld>", self.reply("To: tim.list@mymail.tld"))

    def test_ignores_removed_separator(self):
        self.use_separators("+")
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: tim-list@mymail.tld"))

    def test_prefers_first_separator(self):
        self.use_separators("+-.")
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply("To: tim.mueller@mymail.tld", "Cc: tim+list@mymail.tld"),
        )

    def test_uses_subaddress_from_cc(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply("To: other@example.org", "Cc: Tim <tim+list@mymail.tld>"),
        )

    def test_uses_subaddress_when_replying_to_all(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply("To: tim+list@mymail.tld, other@example.org", action="ReplyAll"),
        )

    def test_matches_case_insensitively(self):
        self.assertEqual("Tim <Tim+List@MyMail.tld>", self.reply("To: Tim+List@MyMail.tld"))

    def test_skips_undisclosed_recipients(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply("To: undisclosed-recipients:;", "Cc: tim+list@mymail.tld"),
        )

    def test_skips_unparseable_recipient(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply("To: not an address", "Cc: tim+list@mymail.tld"),
        )

    def test_uses_subaddress_with_email_address_as_name(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply('To: "tim+list@mymail.tld" <tim+list@mymail.tld>'),
        )

    def test_uses_subaddress_with_comma_in_name(self):
        self.assertEqual(
            "Tim <tim+list@mymail.tld>",
            self.reply('To: "Doe, Tim" <tim+list@mymail.tld>'),
        )

    def test_quotes_name_with_comma(self):
        self.assertEqual(
            '"Doe, Tim" <tim+list@mymail.tld>',
            self.reply("To: tim+list@mymail.tld", name="Doe, Tim"),
        )

    @known_failure_up_to(128)
    def test_quotes_name_with_angle_brackets(self):
        self.assertEqual(
            '"Tim <x> Doe" <tim+list@mymail.tld>',
            self.reply("To: tim+list@mymail.tld", name="Tim <x> Doe"),
        )

    def test_keeps_name_with_umlauts(self):
        self.assertEqual(
            "Jörg Müller <tim+list@mymail.tld>",
            self.reply("To: tim+list@mymail.tld", name="Jörg Müller"),
        )

    def test_keeps_sender_when_sent_to_primary_address(self):
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: Tim@mymail.tld", "Cc: tim+list@mymail.tld"))

    def test_keeps_sender_for_subaddress_of_other_user(self):
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: joetim+list@mymail.tld"))

    def test_keeps_sender_for_other_domain(self):
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: tim+list@mymail.tld.example.org"))

    def test_keeps_sender_when_forwarding(self):
        with self.open_reply("To: tim+list@mymail.tld", action="ForwardInline") as compose:
            compose.wait_for_addon()
            self.assertEqual("Tim <tim@mymail.tld>", compose.sender)

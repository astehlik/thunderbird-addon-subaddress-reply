import os
import pathlib
import unittest

from thunderbird import Thunderbird

REPLY_SCRIPT = pathlib.Path(__file__).with_name("reply.js").read_text()
OPTIONS_SCRIPT = pathlib.Path(__file__).with_name("options.js").read_text()
SUGGEST_SCRIPT = pathlib.Path(__file__).with_name("suggest.js").read_text()

ADDON_ID = "subaddress-reply@swebhosting.de"

STOP_BACKGROUND_SCRIPT = """async (id) => {
    const { extension } = WebExtensionPolicy.getByID(id);
    await extension.terminateBackground();
    return extension.backgroundState;
}"""

PREFS = {
    "mail.accountmanager.accounts": "account1,account2",
    "mail.accountmanager.defaultaccount": "account1",
    "mail.accountmanager.localfoldersserver": "server2",
    "mail.account.account1.identities": "id1",
    "mail.account.account1.server": "server1",
    "mail.account.account2.server": "server2",
    "mail.identity.id1.fullName": "Tim",
    "mail.identity.id1.useremail": "tim@mymail.tld",
    "mail.identity.id1.smtpServer": "smtp1",
    "mail.identity.id1.compose_html": False,
    "mail.identity.id1.valid": True,
    "mail.server.server1.type": "pop3",
    "mail.server.server1.hostname": "localhost",
    "mail.server.server1.userName": "tim",
    "mail.server.server1.name": "tim@mymail.tld",
    "mail.server.server1.check_new_mail": False,
    "mail.server.server1.login_at_startup": False,
    "mail.server.server2.type": "none",
    "mail.server.server2.hostname": "Local Folders",
    "mail.server.server2.userName": "nobody",
    "mail.server.server2.name": "Local Folders",
    "mail.smtpservers": "smtp1",
    "mail.smtp.defaultserver": "smtp1",
    "mail.smtpserver.smtp1.type": "smtp",
    "mail.smtpserver.smtp1.hostname": "localhost",
    "mail.smtpserver.smtp1.username": "tim",
    "mail.provider.suppress_dialog_on_startup": True,
    "mail.shell.checkDefaultClient": False,
    "mail.spotlight.firstRunDone": True,
    "mail.winsearch.firstRunDone": True,
    "mailnews.start_page.enabled": False,
    "mailnews.start_page_override.mstone": "ignore",
    "app.donation.eoy.version.viewed": 999,
    "app.update.enabled": False,
    "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
}

MAJOR_VERSION = int(os.environ["THUNDERBIRD_VERSION"].split(".")[0])


def known_failure_up_to(version):
    return unittest.expectedFailure if MAJOR_VERSION <= version else lambda test: test


class ReplyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.thunderbird = Thunderbird(PREFS)
        cls.addClassCleanup(cls.thunderbird.close)
        cls.thunderbird.install_addon(os.environ["ADDON"])

    def reply(self, *headers, name="Tim", action="ReplyToSender"):
        return self.thunderbird.run(REPLY_SCRIPT, headers, name, action)

    def change_separators(self, separators):
        return self.thunderbird.run(OPTIONS_SCRIPT, ADDON_ID, separators)

    def use_separators(self, separators):
        self.addCleanup(self.change_separators, "+-")
        self.assertEqual(separators, self.change_separators(separators))

    def suggest(self, *steps, replied_to=None):
        return self.thunderbird.run(SUGGEST_SCRIPT, ADDON_ID, steps, replied_to)

    def test_suggests_subaddress_for_recipient(self):
        self.assertEqual(
            [["tim+a-company@mymail.tld", "Tim <tim+a-company@mymail.tld>"]],
            self.suggest({"to": ["Info <info@A-Company.tld>", "other@example.org"]}),
        )

    def test_uses_edited_suggestion(self):
        self.assertEqual(
            [["tim+gmail@mymail.tld", "Tim <tim+anna@mymail.tld>"]],
            self.suggest({"to": ["anna@gmail.com"], "edit": "tim+anna@mymail.tld"}),
        )

    def test_suggests_new_subaddress_after_changing_recipient(self):
        self.assertEqual(
            [
                ["tim+first@mymail.tld", "Tim <tim+first@mymail.tld>"],
                ["tim+second@mymail.tld", "Tim <tim+second@mymail.tld>"],
            ],
            self.suggest({"to": ["info@first.tld"]}, {"to": ["info@second.tld"]}),
        )

    def test_suggests_subaddress_of_primary_address_in_reply(self):
        self.assertEqual(
            [["tim+sender@mymail.tld", "Tim <tim+sender@mymail.tld>"]],
            self.suggest({}, replied_to="tim+list@mymail.tld"),
        )

    def test_suggests_valid_subaddress_for_unusual_domains(self):
        for domain, suffix in {
            "müller-straße.de": "muller-strasse",
            "пример.рф": "xn--e1afmkfd",
            "xn--mller-kva.de": "xn--mller-kva",
            "a_b!c..d.tld": "a_bc.d",
            "[192.168.1.1]": "192.168.1",
            "localhost": "localhost",
            "x" * 60 + "-" + "y" * 20 + ".tld": "x" * 60,
        }.items():
            with self.subTest(domain):
                address = f"tim+{suffix}@mymail.tld"
                self.assertEqual([[address, f"Tim <{address}>"]], self.suggest({"to": ["info@" + domain]}))

    def test_ignores_manipulated_recipients(self):
        for recipient in (
            '"tim+a, evil"@mymail.tld',
            "tim+<script>@mymail.tld",
            "tim+a@evil.tld@mymail.tld",
            "tim+=?utf-8?q?a=0D=0ABcc:_evil=40evil.tld?=@mymail.tld",
        ):
            with self.subTest(recipient):
                self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: " + recipient))

    def test_suggests_first_separator(self):
        self.use_separators("-+")
        self.assertEqual("tim-example@mymail.tld", self.suggest({"to": ["info@example.org"]})[0][0])

    def test_does_not_suggest_subaddress_without_recipient(self):
        [[message, sender]] = self.suggest({})
        self.assertIn("recipient", message)
        self.assertEqual("Tim <tim@mymail.tld>", sender)

    def test_uses_subaddress_after_background_page_was_stopped(self):
        self.assertEqual("stopped", self.thunderbird.run(STOP_BACKGROUND_SCRIPT, ADDON_ID))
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

    def test_does_not_save_invalid_separators(self):
        for separators in ("", "a", "+ -", "@"):
            with self.subTest(separators):
                self.assertEqual("+-", self.change_separators(separators))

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
        self.assertEqual("Tim <tim@mymail.tld>", self.reply("To: tim+list@mymail.tld", action="ForwardInline"))

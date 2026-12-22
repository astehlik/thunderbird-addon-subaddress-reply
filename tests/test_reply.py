import os
import pathlib
import unittest

from thunderbird import Thunderbird

REPLY_SCRIPT = pathlib.Path(__file__).with_name("reply.js").read_text()
OPTIONS_SCRIPT = pathlib.Path(__file__).with_name("options.js").read_text()
SUGGEST_SCRIPT = pathlib.Path(__file__).with_name("suggest.js").read_text()
REPLACE_CONTACTS_SCRIPT = pathlib.Path(__file__).with_name("contacts.js").read_text()
READ_CONTACTS_SCRIPT = """() => {
    const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
    const book = MailServices.ab.getDirectory("jsaddrbook://abook.sqlite");
    return book.childCards.map((card) => card.getProperty("_vCard", ""));
}"""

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
    "mail.account.account1.identities": "id1,id2",
    "mail.account.account1.server": "server1",
    "mail.account.account2.server": "server2",
    "mail.identity.id1.fullName": "Tim",
    "mail.identity.id1.useremail": "tim@mymail.tld",
    "mail.identity.id1.smtpServer": "smtp1",
    "mail.identity.id1.compose_html": False,
    "mail.identity.id1.valid": True,
    "mail.identity.id2.fullName": "Tim",
    "mail.identity.id2.useremail": "tim@work.tld",
    "mail.identity.id2.smtpServer": "smtp1",
    "mail.identity.id2.compose_html": False,
    "mail.identity.id2.valid": True,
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
    "extensions.webextOptionalPermissionPrompts": False,
    "app.update.enabled": False,
    "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
}

MAJOR_VERSION = int(os.environ["THUNDERBIRD_VERSION"].split(".")[0])


def known_failure_up_to(version):
    return unittest.expectedFailure if MAJOR_VERSION <= version else lambda test: test


def contact(*properties):
    return ["BEGIN:VCARD", "VERSION:4.0", "FN:Company", *properties, "END:VCARD"]


class ReplyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.thunderbird = Thunderbird(PREFS)
        cls.addClassCleanup(cls.thunderbird.close)
        cls.thunderbird.install_addon(os.environ["ADDON"])

    def reply(self, *headers, name="Tim", action="ReplyToSender"):
        return self.thunderbird.run(REPLY_SCRIPT, headers, name, action)

    def change_options(self, **options):
        return self.thunderbird.run(OPTIONS_SCRIPT, ADDON_ID, options)

    def change_separators(self, separators):
        return self.change_options(separators=separators)["separators"]

    def use_contacts(self, *contacts):
        self.addCleanup(self.change_options, useContacts=False)
        self.assertTrue(self.change_options(useContacts=True)["useContacts"])
        self.thunderbird.run(REPLACE_CONTACTS_SCRIPT, ["\r\n".join(lines) + "\r\n" for lines in contacts])

    def read_contacts(self):
        return self.thunderbird.run(READ_CONTACTS_SCRIPT)

    def read_contact(self):
        [vcard] = self.read_contacts()
        return vcard.split("\r\n")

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

    def test_saves_changes_and_removes_subaddress_in_contact(self):
        self.use_contacts(contact("EMAIL;PREF=1:Info@A-Company.tld", "NOTE:Keep this", "X-CUSTOM1:And this"))
        recipient = {"to": ["info@a-company.tld"]}

        self.suggest({**recipient, "edit": "tim+first@mymail.tld", "action": "save"})
        self.assertIn("X-SUBADDRESS:tim+first@mymail.tld", self.read_contact())

        [[suggestion, _]] = self.suggest({**recipient, "edit": "tim+second@mymail.tld", "action": "save"})
        self.assertEqual("tim+first@mymail.tld", suggestion)
        saved = [line for line in self.read_contact() if line.startswith("X-SUBADDRESS")]
        self.assertEqual(["X-SUBADDRESS:tim+second@mymail.tld"], saved)

        [[suggestion, _]] = self.suggest({**recipient, "action": "remove"})
        self.assertEqual("tim+second@mymail.tld", suggestion)
        lines = self.read_contact()
        self.assertFalse([line for line in lines if line.startswith("X-SUBADDRESS")])
        self.assertIn("NOTE:Keep this", lines)
        self.assertIn("X-CUSTOM1:And this", lines)
        self.assertEqual("tim+a-company@mymail.tld", self.suggest(recipient)[0][0])

    def test_does_not_change_contact_when_only_using_subaddress(self):
        self.use_contacts(contact("EMAIL:info@a-company.tld"))
        before = self.read_contact()
        self.suggest({"to": ["info@a-company.tld"], "edit": "tim+once@mymail.tld"})
        self.assertEqual(before, self.read_contact())

    def test_keeps_subaddress_of_other_domain_in_contact(self):
        other = "X-SUBADDRESS:me+a-company@other.tld"
        self.use_contacts(contact("EMAIL:info@a-company.tld", other))
        [[suggestion, _]] = self.suggest({"to": ["info@a-company.tld"], "action": "save"})
        self.assertEqual("tim+a-company@mymail.tld", suggestion)
        lines = self.read_contact()
        self.assertIn(other, lines)
        self.assertIn("X-SUBADDRESS:tim+a-company@mymail.tld", lines)

    def test_removes_wrapped_subaddress_from_contact(self):
        self.use_contacts(contact("EMAIL:info@a-company.tld"))
        recipient = {"to": ["info@a-company.tld"]}
        address = "tim+" + "x" * 60 + "@mymail.tld"
        self.suggest({**recipient, "edit": address, "action": "save"})
        self.assertEqual(address, self.suggest({**recipient, "action": "remove"})[0][0])
        self.assertNotIn("x" * 5, "".join(self.read_contact()))

    def use_saved_subaddresses(self):
        self.use_contacts(
            contact("EMAIL:info@a-company.tld", "X-SUBADDRESS:tim+saved@mymail.tld", "X-SUBADDRESS:tim+saved@work.tld"),
            contact("EMAIL:info@b-company.tld", "X-SUBADDRESS:tim+b@mymail.tld"),
        )

    def test_uses_saved_subaddress_automatically(self):
        self.use_saved_subaddresses()
        self.assertEqual(
            [
                ["Sender changed to tim+saved@mymail.tld", "Tim <tim+saved@mymail.tld>"],
                ["Sender changed to tim+b@mymail.tld", "Tim <tim+b@mymail.tld>"],
                [None, "Tim <tim@mymail.tld>"],
            ],
            self.suggest(
                {"to": ["info@a-company.tld"], "popup": False},
                {"to": ["info@b-company.tld"], "popup": False},
                {"to": ["info@example.org"], "popup": False},
            ),
        )

    def test_restores_primary_address_after_removing_used_subaddress(self):
        self.use_contacts(contact("EMAIL:info@a-company.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
        self.assertEqual(
            [["tim+saved@mymail.tld", "Tim <tim@mymail.tld>"], [None, "Tim <tim@mymail.tld>"]],
            self.suggest({"to": ["info@a-company.tld"], "action": "remove"}, {"popup": False}),
        )

    def test_keeps_other_sender_after_removing_subaddress(self):
        self.use_contacts(contact("EMAIL:info@a-company.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
        [_, [_, sender]] = self.suggest(
            {"from": "Tim <tim+chosen@mymail.tld>", "to": ["info@a-company.tld"], "popup": False}, {"action": "remove"}
        )
        self.assertEqual("Tim <tim+chosen@mymail.tld>", sender)

    def test_uses_saved_subaddress_for_completed_recipient(self):
        for text in ("Comp", "info@a-company.tld"):
            with self.subTest(text):
                self.use_contacts(contact("EMAIL:info@a-company.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
                self.assertEqual(
                    [["Sender changed to tim+saved@mymail.tld", "Tim <tim+saved@mymail.tld>"]],
                    self.suggest({"type": text, "popup": False}),
                )

    def test_removes_subaddresses_from_all_contacts(self):
        self.use_saved_subaddresses()
        before = "Contacts with a saved subaddress: 2"
        contacts = self.read_contacts()
        self.assertEqual([before, before], self.change_options(removal="cancel"))
        self.assertEqual(contacts, self.read_contacts())

        self.assertEqual([before, "Contacts with a saved subaddress: 0"], self.change_options(removal="confirm"))
        contacts = "".join(self.read_contacts())
        self.assertNotIn("X-SUBADDRESS", contacts)
        self.assertIn("info@a-company.tld", contacts)
        self.assertIn("info@b-company.tld", contacts)

    def test_keeps_chosen_subaddress_after_changing_recipient(self):
        self.use_saved_subaddresses()
        [_, result] = self.suggest(
            {"to": ["info@a-company.tld"], "edit": "tim+chosen@mymail.tld", "action": "save"},
            {"to": ["info@b-company.tld"], "popup": False},
        )
        self.assertEqual(["Sender changed to tim+chosen@mymail.tld", "Tim <tim+chosen@mymail.tld>"], result)

    def test_keeps_entered_sender(self):
        self.use_saved_subaddresses()
        step = {"from": "Tim <tim+own@mymail.tld>", "to": ["info@a-company.tld"], "popup": False}
        self.assertEqual([[None, "Tim <tim+own@mymail.tld>"]], self.suggest(step))

    def test_uses_saved_subaddress_of_selected_identity(self):
        self.use_saved_subaddresses()
        self.assertEqual(
            ["Sender changed to tim+saved@work.tld", "Tim <tim+saved@work.tld>"],
            self.suggest(
                {"to": ["info@a-company.tld"], "popup": False},
                {"identity": "work.tld", "to": ["info@a-company.tld"], "popup": False},
            )[1],
        )

    def test_offers_saved_subaddress_in_reply(self):
        self.use_contacts(contact("EMAIL:a@sender.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
        self.assertEqual(
            [["tim+saved@mymail.tld", "Tim <tim+saved@mymail.tld>"]],
            self.suggest({}, replied_to="tim+list@mymail.tld"),
        )

    def test_does_not_use_saved_subaddress_in_reply(self):
        self.use_contacts(contact("EMAIL:a@sender.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
        self.assertEqual(
            [["Sender changed to tim+list@mymail.tld", "Tim <tim+list@mymail.tld>"]],
            self.suggest({"popup": False}, replied_to="tim+list@mymail.tld"),
        )

    def test_ignores_contact_with_similar_address(self):
        self.use_contacts(contact("EMAIL:other-info@a-company.tld", "X-SUBADDRESS:tim+wrong@mymail.tld"))
        self.assertEqual("tim+a-company@mymail.tld", self.suggest({"to": ["info@a-company.tld"]})[0][0])

    def test_ignores_contacts_without_permission(self):
        self.use_contacts(contact("EMAIL:info@a-company.tld", "X-SUBADDRESS:tim+saved@mymail.tld"))
        self.assertEqual("tim+saved@mymail.tld", self.suggest({"to": ["info@a-company.tld"]})[0][0])
        self.assertFalse(self.change_options(useContacts=False)["useContacts"])
        self.assertEqual("tim+a-company@mymail.tld", self.suggest({"to": ["info@a-company.tld"]})[0][0])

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

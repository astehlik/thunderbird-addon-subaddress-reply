import contextlib
import os
import unittest

from pages import ComposeWindow, Settings, wait_until
from thunderbird import Thunderbird

PREFS = {
    "mail.accountmanager.accounts": "account1,account2",
    "mail.accountmanager.defaultaccount": "account1",
    "mail.accountmanager.localfoldersserver": "server2",
    "mail.account.account1.identities": "id1,id2",
    "mail.account.account1.server": "server1",
    "mail.account.account2.server": "server2",
    "mail.identity.id1.fullName": "Tim",
    "mail.identity.id1.useremail": "tim@mymail.example",
    "mail.identity.id1.smtpServer": "smtp1",
    "mail.identity.id1.compose_html": False,
    "mail.identity.id1.valid": True,
    "mail.identity.id2.fullName": "Tim",
    "mail.identity.id2.useremail": "tim@work.example",
    "mail.identity.id2.smtpServer": "smtp1",
    "mail.identity.id2.compose_html": False,
    "mail.identity.id2.valid": True,
    "mail.server.server1.type": "pop3",
    "mail.server.server1.hostname": "localhost",
    "mail.server.server1.userName": "tim",
    "mail.server.server1.name": "tim@mymail.example",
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


class AddonTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.thunderbird = Thunderbird(PREFS)
        cls.addClassCleanup(cls.thunderbird.close)
        cls.thunderbird.install_addon(os.environ["ADDON"])

    def open_message(self):
        return self._open_compose("New", [], "Tim")

    def open_reply(self, *headers, name="Tim", action="ReplyToSender"):
        return self._open_compose(action, headers, name)

    def _open_compose(self, message_type, headers, name):
        return contextlib.closing(ComposeWindow(self.thunderbird, message_type, headers, name))

    def open_settings(self):
        return contextlib.closing(Settings(self.thunderbird))

    def use_separators(self, separators):
        self.addCleanup(self._save_separators, "+-")
        self._save_separators(separators)

    def _save_separators(self, separators):
        with self.open_settings() as settings:
            settings.separators = separators

    def assert_sender(self, compose, address, marked=True):
        expected = (f"Tim <{address}>", f"Sender changed to {address}" if marked else None)
        if marked:
            wait_until(lambda: (compose.sender, compose.mark) == expected)
        else:
            compose.wait_for_addon()
        self.assertEqual(expected, (compose.sender, compose.mark))

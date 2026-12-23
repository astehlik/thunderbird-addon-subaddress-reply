from base import AddonTestCase

SAVED = "X-SUBADDRESS:tim+saved@mymail.example"


def contact(*properties):
    return "\r\n".join(["BEGIN:VCARD", "VERSION:4.0", "FN:Company", *properties, "END:VCARD", ""])


class ContactsTestCase(AddonTestCase):
    def setUp(self):
        self.use_contacts(True)

    def use_contacts(self, active):
        with self.open_settings() as settings:
            settings.use_contacts(active)

    def replace_contacts(self, *contacts):
        self.thunderbird.call("replaceContacts", contacts)

    def read_contacts(self):
        return self.thunderbird.call("readContacts")

    def read_contact(self):
        [vcard] = self.read_contacts()
        return vcard.split("\r\n")


class ContactsTest(ContactsTestCase):
    def submit_popup(self, button, address=None):
        """Writes to the contact, clicks the button in the popup and returns the address that was entered there."""
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            compose.wait_for_addon()
            popup = compose.open_popup()
            suggestion = popup.address
            popup.submit(button, address)
            return suggestion

    def test_saves_changes_and_removes_subaddress_in_contact(self):
        self.replace_contacts(contact("EMAIL;PREF=1:Info@A-Company.example", "NOTE:Keep this", "X-CUSTOM1:And this"))

        self.assertEqual("tim+a-company@mymail.example", self.submit_popup("use-and-save", "tim+first@mymail.example"))
        self.assertIn("X-SUBADDRESS:tim+first@mymail.example", self.read_contact())

        self.assertEqual("tim+first@mymail.example", self.submit_popup("update", "tim+second@mymail.example"))
        saved = [line for line in self.read_contact() if line.startswith("X-SUBADDRESS")]
        self.assertEqual(["X-SUBADDRESS:tim+second@mymail.example"], saved)

        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            popup = compose.open_popup()
            self.assertEqual("tim+second@mymail.example", popup.address)
            popup.click("remove")
            popup.wait_for("saved", visible=False)
            self.assertEqual("tim+a-company@mymail.example", popup.address)
        contact_lines = self.read_contact()
        self.assertNotIn("X-SUBADDRESS", "".join(contact_lines))
        self.assertIn("NOTE:Keep this", contact_lines)
        self.assertIn("X-CUSTOM1:And this", contact_lines)

    def test_does_not_change_contact_when_only_using_subaddress(self):
        self.replace_contacts(contact("EMAIL:info@a-company.example"))
        before = self.read_contact()
        self.submit_popup("use", "tim+once@mymail.example")
        self.assertEqual(before, self.read_contact())

    def test_keeps_subaddress_of_other_domain_in_contact(self):
        other = "X-SUBADDRESS:me+a-company@other.example"
        self.replace_contacts(contact("EMAIL:info@a-company.example", other))
        self.assertEqual("tim+a-company@mymail.example", self.submit_popup("use-and-save"))
        self.assertIn(other, self.read_contact())
        self.assertIn("X-SUBADDRESS:tim+a-company@mymail.example", self.read_contact())

    def test_removes_wrapped_subaddress_from_contact(self):
        self.replace_contacts(contact("EMAIL:info@a-company.example"))
        address = "tim+" + "x" * 60 + "@mymail.example"
        self.submit_popup("use-and-save", address)
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            popup = compose.open_popup()
            self.assertEqual(address, popup.address)
            popup.click("remove")
            popup.wait_for("saved", visible=False)
        self.assertNotIn("x" * 5, "".join(self.read_contact()))

    def test_ignores_contact_with_similar_address(self):
        self.replace_contacts(contact("EMAIL:other-info@a-company.example", SAVED))
        self.assertEqual("tim+a-company@mymail.example", self.submit_popup("use"))

    def test_ignores_contacts_without_permission(self):
        self.replace_contacts(contact("EMAIL:info@a-company.example", SAVED))
        self.use_contacts(False)
        self.assertEqual("tim+a-company@mymail.example", self.submit_popup("use"))

    def test_removes_subaddresses_from_all_contacts(self):
        self.replace_contacts(
            contact("EMAIL:info@a-company.example", SAVED),
            contact("EMAIL:info@b-company.example", SAVED),
        )
        before = self.read_contacts()
        with self.open_settings() as settings:
            settings.wait_for("saved-count", text="Contacts with a saved subaddress: 2")
            settings.click("remove-all")
            settings.click("cancel-removal")
            settings.wait_for("confirmation", visible=False)
            self.assertEqual(before, self.read_contacts())

            settings.click("remove-all")
            settings.click("confirm-removal")
            settings.wait_for("saved-count", text="Contacts with a saved subaddress: 0")
        contacts = "".join(self.read_contacts())
        self.assertNotIn("X-SUBADDRESS", contacts)
        self.assertIn("info@a-company.example", contacts)
        self.assertIn("info@b-company.example", contacts)


class AutomaticSenderTest(ContactsTestCase):
    def setUp(self):
        super().setUp()
        self.replace_contacts(
            contact("EMAIL:info@a-company.example", SAVED, "X-SUBADDRESS:tim+saved@work.example"),
            contact("EMAIL:info@b-company.example", "X-SUBADDRESS:tim+b@mymail.example"),
            contact("EMAIL:sender@example.org", SAVED),
        )

    def test_uses_saved_subaddress_automatically(self):
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+saved@mymail.example")
            compose.set_recipients("info@b-company.example")
            self.assert_sender(compose, "tim+b@mymail.example")
            compose.set_recipients("info@example.org")
            self.assert_sender(compose, "tim@mymail.example", marked=False)

    def test_uses_saved_subaddress_for_completed_recipient(self):
        self.replace_contacts(contact("EMAIL:info@a-company.example", SAVED))
        for text in ("Comp", "info@a-company.example"):
            with self.subTest(text), self.open_message() as compose:
                compose.type_recipient(text)
                self.assert_sender(compose, "tim+saved@mymail.example")

    def test_uses_saved_subaddress_of_selected_identity(self):
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+saved@mymail.example")
            compose.select_identity("work.example")
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+saved@work.example")

    def test_keeps_entered_sender(self):
        with self.open_message() as compose:
            compose.enter_sender("Tim <tim+own@mymail.example>")
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+own@mymail.example", marked=False)

    def test_keeps_chosen_subaddress_after_changing_recipient(self):
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+saved@mymail.example")
            compose.open_popup().submit("update", "tim+chosen@mymail.example")
            compose.set_recipients("info@b-company.example")
            compose.wait_for_addon()
            self.assert_sender(compose, "tim+chosen@mymail.example")

    def test_restores_primary_address_after_removing_used_subaddress(self):
        with self.open_message() as compose:
            compose.set_recipients("info@a-company.example")
            self.assert_sender(compose, "tim+saved@mymail.example")
            popup = compose.open_popup()
            popup.click("remove")
            popup.wait_for("saved", visible=False)
            self.assert_sender(compose, "tim@mymail.example", marked=False)

    def test_keeps_other_sender_after_removing_subaddress(self):
        with self.open_message() as compose:
            compose.enter_sender("Tim <tim+chosen@mymail.example>")
            compose.set_recipients("info@a-company.example")
            popup = compose.open_popup()
            popup.click("remove")
            popup.wait_for("saved", visible=False)
            self.assert_sender(compose, "tim+chosen@mymail.example", marked=False)

    def test_does_not_use_saved_subaddress_in_reply(self):
        with self.open_reply("To: tim+list@mymail.example") as compose:
            compose.wait_for_addon()
            self.assert_sender(compose, "tim+list@mymail.example")

    def test_offers_saved_subaddress_in_reply(self):
        with self.open_reply("To: tim+list@mymail.example") as compose:
            self.assert_sender(compose, "tim+list@mymail.example")
            compose.open_popup().submit("use-saved")
            self.assert_sender(compose, "tim+saved@mymail.example")

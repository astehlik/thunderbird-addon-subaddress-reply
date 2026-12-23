from base import AddonTestCase


class SuggestionTest(AddonTestCase):
    def use_suggestion(self, compose, address=None):
        popup = compose.open_popup()
        suggestion = popup.address
        popup.submit("use", address)
        return suggestion

    def test_suggests_subaddress_for_recipient(self):
        with self.open_message() as compose:
            compose.set_recipients("Info <info@A-Company.example>", "other@example.org")
            self.assertEqual("tim+a-company@mymail.example", self.use_suggestion(compose))
            self.assert_sender(compose, "tim+a-company@mymail.example")

    def test_uses_edited_suggestion(self):
        with self.open_message() as compose:
            compose.set_recipients("anna@freemail.example")
            self.assertEqual("tim+freemail@mymail.example", self.use_suggestion(compose, "tim+anna@mymail.example"))
            self.assert_sender(compose, "tim+anna@mymail.example")

    def test_suggests_new_subaddress_after_changing_recipient(self):
        with self.open_message() as compose:
            for name in ("first", "second"):
                compose.set_recipients(f"info@{name}.example")
                self.assertEqual(f"tim+{name}@mymail.example", self.use_suggestion(compose))
                self.assert_sender(compose, f"tim+{name}@mymail.example")

    def test_suggests_subaddress_of_primary_address_in_reply(self):
        with self.open_reply("To: tim+list@mymail.example") as compose:
            self.assert_sender(compose, "tim+list@mymail.example")
            self.assertEqual("tim+example@mymail.example", self.use_suggestion(compose))
            self.assert_sender(compose, "tim+example@mymail.example")

    def test_suggests_valid_subaddress_for_unusual_domains(self):
        for domain, suffix in {
            "müller-straße.example": "muller-strasse",
            "пример.рф": "xn--e1afmkfd",
            "xn--mller-kva.example": "xn--mller-kva",
            "a_b!c..d.example": "a_bc.d",
            "[192.168.1.1]": "192.168.1",
            "localhost": "localhost",
            "x" * 60 + "-" + "y" * 20 + ".example": "x" * 60,
        }.items():
            with self.subTest(domain), self.open_message() as compose:
                compose.set_recipients("info@" + domain)
                self.assertEqual(f"tim+{suffix}@mymail.example", self.use_suggestion(compose))
                self.assert_sender(compose, f"tim+{suffix}@mymail.example")

    def test_suggests_first_separator(self):
        self.use_separators("-+")
        with self.open_message() as compose:
            compose.set_recipients("info@example.org")
            self.assertEqual("tim-example@mymail.example", compose.open_popup().address)

    def test_does_not_suggest_subaddress_without_recipient(self):
        with self.open_message() as compose:
            message = compose.open_popup().wait_for("recipient-missing", visible=True)
            self.assertIn("recipient", message["text"])
            self.assert_sender(compose, "tim@mymail.example", marked=False)

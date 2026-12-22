from base import AddonTestCase


class SettingsTest(AddonTestCase):
    def test_does_not_save_invalid_separators(self):
        for separators in ("", "a", "+ -", "@"):
            with self.subTest(separators):
                self.use_separators(separators)
                with self.open_settings() as settings:
                    self.assertEqual("+-", settings.separators)

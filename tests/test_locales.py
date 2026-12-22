import json
import os
import pathlib
import re
import unittest
import zipfile

ADDON = pathlib.Path(os.environ["ADDON"])
ROOT = ADDON if ADDON.is_dir() else zipfile.Path(ADDON)


def load_messages(locale):
    return json.loads((ROOT / "_locales" / locale / "messages.json").read_text(encoding="utf-8"))


class LocalesTest(unittest.TestCase):
    def test_all_locales_have_the_same_messages(self):
        expected = load_messages("en").keys()
        for locale in (ROOT / "_locales").iterdir():
            with self.subTest(locale.name):
                messages = load_messages(locale.name)
                self.assertEqual(expected, messages.keys())
                self.assertTrue(all(entry["message"] for entry in messages.values()))

    def test_used_messages_exist(self):
        used = set()
        for name, pattern in {
            "manifest.json": r"__MSG_(\w+)__",
            "options.html": r'data-i18n="(\w+)"',
            "options.js": r'getMessage\("(\w+)"\)',
            "popup.html": r'data-i18n="(\w+)"',
            "sender.js": r'"(senderChanged|suggestTooltip)"',
        }.items():
            found = re.findall(pattern, (ROOT / name).read_text(encoding="utf-8"))
            self.assertTrue(found, name)
            used.update(found)
        self.assertEqual(load_messages("en").keys(), used)

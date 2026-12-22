import time


def wait_until(check, timeout=4):
    end = time.monotonic() + timeout
    while not check() and time.monotonic() < end:
        time.sleep(0.1)


class ComposeWindow:
    def __init__(self, thunderbird, message_type, headers, full_name):
        self._call = thunderbird.call
        self._thunderbird = thunderbird
        self._call("openCompose", message_type, headers, full_name)

    @property
    def sender(self):
        return self._call("getSender")

    @property
    def mark(self):
        """The tooltip of the button if the add-on has marked it."""
        return self._call("getMark")

    def enter_sender(self, sender):
        self._call("enterSender", sender)

    def select_identity(self, address):
        self._call("selectIdentity", address)

    def set_recipients(self, *recipients):
        self._call("setRecipients", recipients)

    def type_recipient(self, text):
        self._call("typeRecipient", text)

    def wait_for_addon(self):
        """There is no event for "the add-on decided to do nothing", so unchanged senders need a fixed wait."""
        time.sleep(1.5)

    def open_popup(self):
        self._call("openPopup")
        return Popup(self._thunderbird)

    def send(self):
        return self._call("sendLater")

    def close(self):
        self._call("closeCompose")


class Page:
    name = None

    def __init__(self, thunderbird):
        self._call = thunderbird.call

    def wait_for(self, element, **expected):
        return self._call("waitForElement", self.name, element, expected)

    def click(self, element):
        self._call("clickElement", self.name, element)

    def fill(self, element, value):
        self._call("fillElement", self.name, element, value)


class Popup(Page):
    name = "popup"

    @property
    def address(self):
        return self.wait_for("subaddress")["value"]

    def submit(self, button, address=None):
        if address is not None:
            self.fill("subaddress", address)
        self.click(button)
        self._call("waitForClosedPopup")


class Settings(Page):
    name = "settings"

    def __init__(self, thunderbird):
        super().__init__(thunderbird)
        self._call("openSettings")

    @property
    def separators(self):
        return self.wait_for("separators")["value"]

    @separators.setter
    def separators(self, separators):
        self.fill("separators", separators)

    def use_contacts(self, active):
        if self.wait_for("use-contacts")["checked"] != active:
            self.click("use-contacts")
        self.wait_for("saved-contacts", visible=active)

    def close(self):
        self._call("closeSettings")

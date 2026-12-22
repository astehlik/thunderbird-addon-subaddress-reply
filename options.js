import { contactsPermission } from "./contacts.js";
import { translatePage } from "./i18n.js";
import { loadSeparators, saveSeparators } from "./settings.js";

translatePage();

const input = document.getElementById("separators");
input.title = messenger.i18n.getMessage("separatorsHint");

input.addEventListener("change", async () => {
    if (input.reportValidity()) {
        await saveSeparators(input.value);
    }
});

const useContacts = document.getElementById("use-contacts");

useContacts.addEventListener("change", async () => {
    if (useContacts.checked) {
        useContacts.checked = await messenger.permissions.request(contactsPermission);
    } else {
        await messenger.permissions.remove(contactsPermission);
    }
});

input.value = await loadSeparators();
useContacts.checked = await messenger.permissions.contains(contactsPermission);

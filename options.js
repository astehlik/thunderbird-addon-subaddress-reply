import { contactsPermission, findSavedContacts, removeAllSubaddresses } from "./contacts.js";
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
const removeAll = document.getElementById("remove-all");
const confirmation = document.getElementById("confirmation");
const confirmRemoval = document.getElementById("confirm-removal");
const failedCount = document.getElementById("failed-count");

async function showSavedContacts() {
    document.getElementById("saved-contacts").hidden = !useContacts.checked;
    confirmation.hidden = true;
    if (useContacts.checked) {
        const { length } = await findSavedContacts();
        document.getElementById("saved-count").textContent = messenger.i18n.getMessage("savedContacts", String(length));
        removeAll.hidden = !length;
    }
}

removeAll.addEventListener("click", () => {
    removeAll.hidden = true;
    failedCount.hidden = true;
    confirmation.hidden = false;
});

document.getElementById("cancel-removal").addEventListener("click", showSavedContacts);

confirmRemoval.addEventListener("click", async () => {
    confirmRemoval.disabled = true;
    try {
        const failed = await removeAllSubaddresses();
        failedCount.textContent = messenger.i18n.getMessage("failedContacts", String(failed));
        failedCount.hidden = !failed;
    } finally {
        confirmRemoval.disabled = false;
        await showSavedContacts();
    }
});

useContacts.addEventListener("change", async () => {
    if (useContacts.checked) {
        useContacts.checked = await messenger.permissions.request(contactsPermission);
    } else {
        await messenger.permissions.remove(contactsPermission);
    }
    await showSavedContacts();
});

input.value = await loadSeparators();
useContacts.checked = await messenger.permissions.contains(contactsPermission);
await showSavedContacts();

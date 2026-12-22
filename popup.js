import { findRecipientAddress, suggestSubaddress } from "./addresses.js";
import { findContact, readSubaddress, saveSubaddress } from "./contacts.js";
import { translatePage } from "./i18n.js";
import { loadSender, useSubaddress } from "./sender.js";
import { loadSeparators } from "./settings.js";

translatePage();

const [tab] = await messenger.tabs.query({ active: true, currentWindow: true });
const composeDetails = await messenger.compose.getComposeDetails(tab.id);
const sender = await loadSender(tab.id, composeDetails.from);
const recipientAddress = await findRecipientAddress(composeDetails.to);

if (sender && recipientAddress) {
    const form = document.getElementById("suggestion");
    const input = document.getElementById("subaddress");
    const useAndSave = document.getElementById("use-and-save");
    const update = document.getElementById("update");
    const [separator] = await loadSeparators();
    const suggestion = suggestSubaddress(sender.primaryAddress, recipientAddress, separator);
    const contact = await findContact(recipientAddress);
    let savedSubaddress;

    const showContact = () => {
        savedSubaddress = contact && readSubaddress(contact, sender.primaryAddress);
        input.value = savedSubaddress || suggestion;
        document.getElementById("saved").hidden = !savedSubaddress;
        document.getElementById("saved-subaddress").textContent = savedSubaddress;
        document.getElementById("use-saved").hidden = sender.address === savedSubaddress;
        document.getElementById("use").hidden = Boolean(savedSubaddress);
        useAndSave.hidden = !contact || Boolean(savedSubaddress);
        update.hidden = !savedSubaddress;
        update.disabled = true;
    };
    const changeContact = async (subaddress) => {
        try {
            await saveSubaddress(contact, sender.primaryAddress, subaddress);
            return true;
        } catch (error) {
            console.error(error);
            document.getElementById("contact-not-changed").hidden = false;
            return false;
        }
    };

    showContact();
    input.addEventListener("input", () => {
        update.disabled = input.value === savedSubaddress;
    });
    document.getElementById("use-saved").addEventListener("click", async () => {
        await useSubaddress(tab.id, sender, savedSubaddress);
        window.close();
    });
    document.getElementById("remove").addEventListener("click", async () => {
        if (!(await changeContact(null))) {
            return;
        }
        const { from } = await messenger.compose.getComposeDetails(tab.id);
        const currentSender = await loadSender(tab.id, from);
        if (currentSender?.address === savedSubaddress) {
            await useSubaddress(tab.id, currentSender, currentSender.primaryAddress);
        }
        showContact();
    });
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const subaddress = input.value;
        const isSaving = savedSubaddress ? subaddress !== savedSubaddress : event.submitter === useAndSave;
        await useSubaddress(tab.id, sender, subaddress);
        if (!isSaving || (await changeContact(subaddress))) {
            window.close();
        }
    });
    form.hidden = false;
    input.focus();
} else {
    document.getElementById("recipient-missing").hidden = false;
}

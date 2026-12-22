import { extractAddressPartsFromHeader, suggestSubaddress } from "./addresses.js";
import { translatePage } from "./i18n.js";
import { loadSender, useSubaddress } from "./sender.js";
import { loadSeparators } from "./settings.js";

async function findRecipientAddress(recipients) {
    for (const recipient of [recipients].flat()) {
        const parts = await extractAddressPartsFromHeader(recipient);
        if (parts?.address.includes("@")) {
            return parts.address;
        }
    }
    return null;
}

translatePage();

const [tab] = await messenger.tabs.query({ active: true, currentWindow: true });
const composeDetails = await messenger.compose.getComposeDetails(tab.id);
const sender = await loadSender(tab.id, composeDetails.from);
const recipientAddress = await findRecipientAddress(composeDetails.to);

if (sender && recipientAddress) {
    const form = document.getElementById("suggestion");
    const input = document.getElementById("subaddress");
    const [separator] = await loadSeparators();
    input.value = suggestSubaddress(sender.primaryAddress, recipientAddress, separator);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        await useSubaddress(tab.id, sender, input.value);
        window.close();
    });
    form.hidden = false;
    input.focus();
} else {
    document.getElementById("recipient-missing").hidden = false;
}

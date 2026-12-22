import { detectSubaddress, extractAddressPartsFromHeader } from "./addresses.js";
import { isRecipientComplete, useSavedSubaddress, useSubaddress } from "./sender.js";
import { loadSeparators } from "./settings.js";

async function extractRecipientMailAddresses(message) {
    const allRecipients = [...(message.recipients || []), ...(message.ccList || []), ...(message.bccList || [])];
    const allMailAddresses = [];
    for (const recipient of allRecipients) {
        const addressParts = await extractAddressPartsFromHeader(recipient);
        if (!addressParts || !addressParts.address) {
            continue;
        }
        allMailAddresses.push(addressParts.address);
    }
    return allMailAddresses;
}

async function handleTabCreation(tab) {
    if (tab.type !== "messageCompose") {
        return;
    }

    const composeDetails = await messenger.compose.getComposeDetails(tab.id);
    if (composeDetails.type !== "reply") {
        return;
    }
    if (composeDetails.relatedMessageId == null) {
        return;
    }

    const originalFrom = await extractAddressPartsFromHeader(composeDetails.from);
    if (!originalFrom || !originalFrom.address) {
        return;
    }

    const relatedMessage = await messenger.messages.get(composeDetails.relatedMessageId);
    if (!relatedMessage) {
        return;
    }

    const relatedRecipients = await extractRecipientMailAddresses(relatedMessage);

    // If message was sent to original mail address we do not need to look for subaddresses.
    const originalAddress = originalFrom.address.toLowerCase();
    if (relatedRecipients.some((address) => address.toLowerCase() === originalAddress)) {
        return;
    }

    const matchingSubaddress = detectSubaddress(originalFrom.address, relatedRecipients, await loadSeparators());
    if (!matchingSubaddress) {
        return;
    }

    const sender = { name: originalFrom.name, primaryAddress: originalFrom.address };
    await useSubaddress(tab.id, sender, matchingSubaddress);
}

browser.tabs.onCreated.addListener((tab) => {
    handleTabCreation(tab).catch(console.error);
});

const latestChanges = new Map();
let lastUpdate = Promise.resolve();

async function handleStateChange(tab, { canSendLater }) {
    const change = {};
    latestChanges.set(tab.id, change);
    // Thunderbird already reports a sendable message while the address is only a suggestion in the input.
    while (canSendLater && !(await isRecipientComplete(tab.id))) {
        await new Promise((resolve) => setTimeout(resolve, 300));
        if (latestChanges.get(tab.id) !== change) {
            return;
        }
    }
    lastUpdate = lastUpdate.then(() => useSavedSubaddress(tab.id)).catch(console.error);
    await lastUpdate;
}

// Thunderbird has no event for changed recipients, but the state changes when the first one is added or the last one removed.
messenger.compose.onComposeStateChanged.addListener((tab, state) => handleStateChange(tab, state).catch(console.error));

messenger.tabs.onRemoved.addListener((tabId) => {
    latestChanges.delete(tabId);
});

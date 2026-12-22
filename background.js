import { extractAddressPartsFromHeader } from "./addresses.js";
import { useSubaddress } from "./sender.js";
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

function detectSubaddress(identityMail, relatedRecipients, separators) {
    const identitySeparatorIndex = identityMail.lastIndexOf("@");
    if (identitySeparatorIndex < 1) {
        return undefined;
    }

    const identityLocal = identityMail.slice(0, identitySeparatorIndex).toLowerCase();
    const identityDomain = identityMail.slice(identitySeparatorIndex).toLowerCase();

    for (const separator of separators) {
        const prefix = identityLocal + separator;
        const subaddress = relatedRecipients.find((recipient) => {
            const candidate = recipient.toLowerCase();
            return (
                candidate.startsWith(prefix) &&
                candidate.endsWith(identityDomain) &&
                candidate.length > prefix.length + identityDomain.length
            );
        });
        if (subaddress) {
            return subaddress;
        }
    }
    return undefined;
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

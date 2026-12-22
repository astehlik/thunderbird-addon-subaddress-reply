function buildNewFrom(address, name) {
    if (!name) {
        return address;
    }
    const needsQuoting = /[()<>[\]:;@\\,."]/.test(name) || /^\s|\s$/.test(name);
    const displayName = needsQuoting ? '"' + name.replace(/([\\"])/g, "\\$1") + '"' : name;
    return displayName + " <" + address + ">";
}

async function extractAddressPartsFromHeader(header) {
    if (typeof header !== "string") {
        return null;
    }
    const addresses = await messenger.messengerUtilities.parseMailboxString(header);
    if (!addresses || !addresses.length) {
        return null;
    }
    const addressParts = addresses.find((part) => part.email);
    if (!addressParts) {
        return null;
    }
    return {
        name: addressParts.name,
        address: addressParts.email,
    };
}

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

function detectSubaddress(identityMail, relatedRecipients) {
    const identitySeparatorIndex = identityMail.lastIndexOf("@");
    if (identitySeparatorIndex < 1) {
        return undefined;
    }

    const identityLocal = identityMail.slice(0, identitySeparatorIndex).toLowerCase();
    const identityDomain = identityMail.slice(identitySeparatorIndex + 1).toLowerCase();

    return relatedRecipients.find((possibleSubaddress) => {
        const candidateSeparatorIndex = possibleSubaddress.lastIndexOf("@");
        if (candidateSeparatorIndex < 1) {
            return false;
        }

        const candidateLocal = possibleSubaddress.slice(0, candidateSeparatorIndex).toLowerCase();
        const candidateDomain = possibleSubaddress.slice(candidateSeparatorIndex + 1).toLowerCase();
        if (candidateDomain !== identityDomain) {
            return false;
        }

        return ["+", "-"].some((delimiter) => {
            const prefix = identityLocal + delimiter;
            return candidateLocal.startsWith(prefix) && candidateLocal.length > prefix.length;
        });
    });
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

    const matchingSubaddress = detectSubaddress(originalFrom.address, relatedRecipients);
    if (!matchingSubaddress) {
        return;
    }

    const newFrom = buildNewFrom(matchingSubaddress, originalFrom.name);
    await messenger.compose.setComposeDetails(tab.id, { from: newFrom });
}

browser.tabs.onCreated.addListener((tab) => {
    handleTabCreation(tab).catch(console.error);
});

function buildNewFrom(address, name) {
    if (!name) {
        return address;
    }
    const needsQuoting = /[()<>[\]:;@\\,."]/.test(name) || /^\s|\s$/.test(name);
    const displayName = needsQuoting ? '"' + name.replace(/([\\"])/g, "\\$1") + '"' : name;
    return displayName + " <" + address + ">";
}

function extractAddressPartsFromHeader(header) {
    // Thunderbird 115 and older provide display names without the quotes that "@" and "," require.
    const addresses = emailAddresses.parseAddressList({
        input: header,
        atInDisplayName: true,
        commaInDisplayName: true,
    });
    if (!addresses || !addresses.length) {
        return null;
    }
    return addresses[0];
}

function extractRecipientMailAddresses(message) {
    const allRecipients = [...message.recipients, ...message.ccList, ...message.bccList];
    const allMailAddresses = [];
    for (let recipient of allRecipients) {
        const addressParts = extractAddressPartsFromHeader(recipient);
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

    const originalFrom = extractAddressPartsFromHeader(composeDetails.from);
    if (!originalFrom || !originalFrom.address) {
        return;
    }

    const relatedMessage = await messenger.messages.get(composeDetails.relatedMessageId);
    if (!relatedMessage) {
        return;
    }

    const relatedRecipients = extractRecipientMailAddresses(relatedMessage);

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

export function buildNewFrom(address, name) {
    if (!name) {
        return address;
    }
    const needsQuoting = /[()<>[\]:;@\\,."]/.test(name) || /^\s|\s$/.test(name);
    const displayName = needsQuoting ? '"' + name.replace(/([\\"])/g, "\\$1") + '"' : name;
    return displayName + " <" + address + ">";
}

export async function extractAddressPartsFromHeader(header) {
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

/** Longest part before the "@" that RFC 5321 allows. */
const MAX_LOCAL_LENGTH = 64;

function buildSuffix(domain, maxLength) {
    let name = domain
        .toLowerCase()
        .replace(/\.[^.]*$/, "")
        .replaceAll("ß", "ss")
        .normalize("NFD")
        .replace(/[^\p{L}\p{N}._-]/gu, "")
        .replace(/\.{2,}/g, ".");
    // Many mail servers only accept ASCII characters before the "@".
    if (/[^a-z0-9._-]/.test(name)) {
        name = URL.parse("https://" + name)?.hostname ?? "";
    }
    return name.slice(0, maxLength).replace(/^[.-]+|[.-]+$/g, "");
}

export function suggestSubaddress(primaryAddress, recipientAddress, separator) {
    const separatorIndex = primaryAddress.lastIndexOf("@");
    const prefix = primaryAddress.slice(0, separatorIndex) + separator;
    const recipientDomain = recipientAddress.slice(recipientAddress.lastIndexOf("@") + 1);
    const suffix = buildSuffix(recipientDomain, Math.max(0, MAX_LOCAL_LENGTH - prefix.length));
    return prefix + suffix + primaryAddress.slice(separatorIndex);
}

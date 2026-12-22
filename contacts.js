export const contactsPermission = { permissions: ["addressBooks"] };

const FIELD = "X-SUBADDRESS";

function readValues(vCard, property) {
    const pattern = new RegExp(`^(?:[\\w-]+\\.)?${property}(?:;(?:"[^"]*"|[^":])*)?:(.*)$`, "gim");
    const unfolded = vCard.replace(/\r?\n[ \t]/g, "");
    return [...unfolded.matchAll(pattern)].map(([, value]) => value.trim());
}

function hasSameDomain(address, otherAddress) {
    const [domain, otherDomain] = [address, otherAddress].map((a) => a.slice(a.lastIndexOf("@")).toLowerCase());
    return domain === otherDomain;
}

/** Returns the subaddress for the domain of the primary address, because a contact can be used with several accounts. */
export function readSubaddress(contact, primaryAddress) {
    return readValues(contact.vCard, FIELD).find((address) => hasSameDomain(address, primaryAddress));
}

export async function findContact(address) {
    if (!(await messenger.permissions.contains(contactsPermission))) {
        return null;
    }
    const contacts = await messenger.addressBooks.contacts.query({ searchString: address, includeReadOnly: false });
    const matches = contacts.filter(({ vCard }) =>
        readValues(vCard, "EMAIL").some((email) => email.toLowerCase() === address.toLowerCase()),
    );
    return matches.find(({ vCard }) => readValues(vCard, FIELD).length) ?? matches[0] ?? null;
}

async function replaceSubaddresses(contact, subaddresses) {
    const fields = subaddresses.map((address) => `${FIELD}:${address}\r\n`).join("");
    const vCard = contact.vCard
        .replace(new RegExp(`^(?:[\\w-]+\\.)?${FIELD}[;:].*\\r?\\n(?:[ \\t].*\\r?\\n)*`, "gim"), "")
        .replace(/^END:VCARD/im, () => fields + "END:VCARD");
    await messenger.addressBooks.contacts.update(contact.id, vCard);
    contact.vCard = vCard;
}

/** Replaces the subaddress for the domain of the primary address, null removes it. */
export async function saveSubaddress(contact, primaryAddress, subaddress) {
    const subaddresses = readValues(contact.vCard, FIELD).filter((address) => !hasSameDomain(address, primaryAddress));
    if (subaddress) {
        subaddresses.push(subaddress);
    }
    await replaceSubaddresses(contact, subaddresses);
}

export async function findSavedContacts() {
    const addressBooks = await messenger.addressBooks.list();
    const contacts = await Promise.all(
        // A query without a search term does not find any contacts.
        addressBooks.filter(({ readOnly }) => !readOnly).map(({ id }) => messenger.addressBooks.contacts.list(id)),
    );
    return contacts.flat().filter(({ vCard }) => readValues(vCard, FIELD).length);
}

/** Returns the number of contacts that could not be changed. */
export async function removeAllSubaddresses() {
    let failed = 0;
    for (const contact of await findSavedContacts()) {
        try {
            await replaceSubaddresses(contact, []);
        } catch (error) {
            console.error(error);
            failed++;
        }
    }
    return failed;
}

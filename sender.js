import { buildNewFrom, extractAddressPartsFromHeader } from "./addresses.js";

const storageKey = (tabId) => "sender" + tabId;

export async function loadSender(tabId, from) {
    const sender = await extractAddressPartsFromHeader(from);
    if (!sender) {
        return null;
    }
    const { [storageKey(tabId)]: saved } = await messenger.storage.session.get(storageKey(tabId));
    const primaryAddress = saved?.subaddress === sender.address ? saved.primaryAddress : sender.address;
    return { name: sender.name, primaryAddress };
}

export async function useSubaddress(tabId, { name, primaryAddress }, subaddress) {
    await messenger.storage.session.set({ [storageKey(tabId)]: { primaryAddress, subaddress } });
    await messenger.compose.setComposeDetails(tabId, { from: buildNewFrom(subaddress, name) });
}

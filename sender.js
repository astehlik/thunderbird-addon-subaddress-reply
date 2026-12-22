import { buildNewFrom, detectSubaddress, extractAddressPartsFromHeader, findRecipientAddress } from "./addresses.js";
import { findContact, readSubaddress } from "./contacts.js";
import { loadSeparators } from "./settings.js";

const storageKey = (tabId) => "sender" + tabId;

async function loadState(tabId) {
    const { [storageKey(tabId)]: state } = await messenger.storage.session.get(storageKey(tabId));
    return state;
}

async function saveState(tabId, state) {
    await messenger.storage.session.set({ [storageKey(tabId)]: state });
}

async function markSender(tabId, address) {
    await messenger.composeAction.setBadgeBackgroundColor({ tabId, color: "#0060df" });
    await messenger.composeAction.setBadgeText({ tabId, text: address ? "✓" : "" });
    await messenger.composeAction.setTitle({
        tabId,
        title: messenger.i18n.getMessage(address ? "senderChanged" : "suggestTooltip", address),
    });
}

export async function loadSender(tabId, from) {
    const sender = await extractAddressPartsFromHeader(from);
    if (!sender) {
        return null;
    }
    const state = await loadState(tabId);
    const primaryAddress = state?.subaddress === sender.address ? state.primaryAddress : sender.address;
    return { ...sender, primaryAddress };
}

export async function useSubaddress(tabId, { name, primaryAddress }, subaddress) {
    await saveState(tabId, { ...(await loadState(tabId)), primaryAddress, subaddress, automatic: false });
    await messenger.compose.setComposeDetails(tabId, { from: buildNewFrom(subaddress, name) });
    await markSender(tabId, subaddress === primaryAddress ? null : subaddress);
}

/** Returns true for other types than new messages as well, because their recipients do not matter. */
export async function isRecipientComplete(tabId) {
    const { type, to, cc, bcc } = await messenger.compose.getComposeDetails(tabId);
    return type !== "new" || [to, cc, bcc].flat().some(Boolean);
}

/** Uses the subaddress saved in the contact of the recipient, unless the user has chosen another sender. */
export async function useSavedSubaddress(tabId) {
    const { type, from, to } = await messenger.compose.getComposeDetails(tabId);
    const sender = await extractAddressPartsFromHeader(from);
    if (type !== "new" || !sender) {
        return;
    }

    const recipientAddress = await findRecipientAddress(to);
    const state = (await loadState(tabId)) ?? { primaryAddress: sender.address };
    if (state.recipientAddress === recipientAddress) {
        return;
    }

    const isAutomatic = state.automatic && sender.address === state.subaddress;
    const primaryAddress = isAutomatic ? state.primaryAddress : sender.address;
    const contact = recipientAddress && (await findContact(recipientAddress));
    const subaddress = (contact && readSubaddress(contact, primaryAddress)) || null;
    const isPrimary =
        primaryAddress === state.primaryAddress ||
        (subaddress && detectSubaddress(primaryAddress, [subaddress], await loadSeparators()));
    if (!isPrimary) {
        await saveState(tabId, { ...state, recipientAddress });
        await markSender(tabId, sender.address === state.subaddress ? sender.address : null);
        return;
    }

    const newAddress = subaddress ?? primaryAddress;
    await saveState(tabId, { primaryAddress, recipientAddress, subaddress, automatic: true });
    if (newAddress !== sender.address) {
        await messenger.compose.setComposeDetails(tabId, { from: buildNewFrom(newAddress, sender.name) });
    }
    await markSender(tabId, subaddress);
}

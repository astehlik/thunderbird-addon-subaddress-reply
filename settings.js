export async function loadSeparators() {
    const { separators } = await messenger.storage.local.get({ separators: "+-" });
    return separators;
}

export async function saveSeparators(separators) {
    await messenger.storage.local.set({ separators });
}

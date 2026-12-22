import { loadSeparators, saveSeparators } from "./settings.js";

for (const element of document.querySelectorAll("[data-i18n]")) {
    element.textContent = messenger.i18n.getMessage(element.dataset.i18n);
}

const input = document.getElementById("separators");
input.title = messenger.i18n.getMessage("separatorsHint");

input.addEventListener("change", async () => {
    if (input.reportValidity()) {
        await saveSeparators(input.value);
    }
});

input.value = await loadSeparators();

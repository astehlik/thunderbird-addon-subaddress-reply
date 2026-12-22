import { loadSeparators, saveSeparators } from "./settings.js";

const input = document.getElementById("separators");

input.addEventListener("change", async () => {
    if (input.reportValidity()) {
        await saveSeparators(input.value);
    }
});

input.value = await loadSeparators();

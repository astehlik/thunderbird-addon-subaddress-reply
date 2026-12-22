export function translatePage() {
    for (const element of document.querySelectorAll("[data-i18n]")) {
        element.textContent = messenger.i18n.getMessage(element.dataset.i18n);
    }
}

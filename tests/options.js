/* exported changeOptions */
/**
 * Changes the settings on the real settings page and returns their values after opening it again. With the removal
 * "confirm" or "cancel" it clicks "Remove from all contacts" and returns the number of contacts before and after that.
 */
async function changeOptions(addonId, { separators, useContacts, removal }) {
    const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));
    const { extension } = WebExtensionPolicy.getByID(addonId);
    const url = extension.manifest.options_ui.page;
    const tabmail = window.document.getElementById("tabmail");

    const inOptionsPage = async (expression) => {
        const tab = tabmail.openTab("contentTab", {
            url,
            linkHandler: "single-page",
            initialBrowsingContextGroupId: extension.policy.browsingContextGroupId,
            triggeringPrincipal: extension.principal,
        });
        const evaluate = () =>
            new Promise((resolve) => {
                const manager = tab.browser.messageManager;
                const listener = ({ data }) => {
                    manager.removeMessageListener("options", listener);
                    resolve(data);
                };
                manager.addMessageListener("options", listener);
                const script = `{
                    const input = content.document.getElementById("separators");
                    sendAsyncMessage("options", input?.value ? ${expression} : null);
                }`;
                manager.loadFrameScript("data:," + encodeURIComponent(script), false);
            });
        try {
            for (let attempt = 0; attempt < 100; attempt++) {
                await sleep(100);
                const result = tab.browser.currentURI?.spec === url && (await evaluate());
                if (result) {
                    return result;
                }
            }
            throw new Error("Timeout: options page");
        } finally {
            // Saving is asynchronous and has no visible result.
            await sleep(300);
            tabmail.closeTab(tab);
        }
    };

    if (separators !== undefined) {
        const value = JSON.stringify(separators);
        await inOptionsPage(`(input.value = ${value}, input.dispatchEvent(new content.Event("change")), true)`);
    }
    if (useContacts !== undefined) {
        // Thunderbird only allows to request permissions while it handles a user input.
        await inOptionsPage(`(() => {
            const checkbox = content.document.getElementById("use-contacts");
            const userInput = content.windowUtils.setHandlingUserInput(true);
            if (checkbox.checked !== ${useContacts}) {
                checkbox.click();
            }
            userInput.destruct();
            return true;
        })()`);
    }
    if (removal) {
        return await inOptionsPage(`(() => {
            const get = (id) => content.document.getElementById(id);
            const isVisible = (id) => get(id).getClientRects().length > 0;
            if (!content.removalStarted) {
                if (!isVisible("remove-all")) {
                    return null;
                }
                content.removalStarted = true;
                content.countBefore = get("saved-count").textContent;
                get("remove-all").click();
                if (!isVisible("confirm-removal")) {
                    return "no confirmation";
                }
                get("${removal}-removal").click();
                return null;
            }
            return isVisible("confirmation") ? null : [content.countBefore, get("saved-count").textContent];
        })()`);
    }
    return await inOptionsPage(
        '({ separators: input.value, useContacts: content.document.getElementById("use-contacts").checked })',
    );
}

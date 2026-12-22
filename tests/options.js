/* exported changeSeparators */
async function changeSeparators(addonId, separators) {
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

    const value = JSON.stringify(separators);
    await inOptionsPage(`(input.value = ${value}, input.dispatchEvent(new content.Event("change")), true)`);
    return await inOptionsPage("input.value");
}

/* exported suggest */
/**
 * Runs the steps in one compose window and returns the suggestion and the sender after each of them.
 * A step enters the recipients "to", opens the popup and clicks "Use", after changing the suggestion to "edit".
 */
async function suggest(addonId, steps, repliedTo) {
    const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
    const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));
    const waitFor = async (what, check) => {
        for (let attempt = 0; attempt < 150; attempt++) {
            const result = await check();
            if (result) {
                return result;
            }
            await sleep(100);
        }
        throw new Error("Timeout: " + what);
    };

    const root = MailServices.accounts.defaultAccount.incomingServer.rootFolder;
    const localRoot = root.QueryInterface(Ci.nsIMsgLocalMailFolder);
    const folder = localRoot.createLocalSubfolder("suggest" + Date.now()).QueryInterface(Ci.nsIMsgLocalMailFolder);
    if (repliedTo) {
        const message = ["From - Tue Dec 22 12:00:00 2026", "From: a@sender.tld", "To: " + repliedTo, "", "Hello", ""];
        const uri = folder.getUriForMsg(folder.addMessage(message.join("\n")));
        window.ComposeMessage(Ci.nsIMsgCompType.ReplyToSender, Ci.nsIMsgCompFormat.Default, folder, [uri]);
    } else {
        window.ComposeMessage(Ci.nsIMsgCompType.New, Ci.nsIMsgCompFormat.Default, folder, []);
    }
    const compose = await waitFor("compose window", () => {
        const candidate = Services.wm.getMostRecentWindow("msgcompose");
        return candidate?.composeEditorReady && candidate;
    });
    try {
        const from = compose.document.getElementById("msgIdentity");
        await waitFor("sender", () => from.value && (!repliedTo || from.value.includes(repliedTo)));

        const buttonId = addonId.replace(/[^a-z0-9_-]/g, "_") + "-composeAction-toolbarbutton";
        const button = await waitFor("button", () => compose.document.getElementById(buttonId));
        const findPopup = () => compose.document.querySelector(".webextension-popup-browser:not([src='about:blank'])");

        const inPopup = (browser, expression) =>
            new Promise((resolve) => {
                const listener = ({ data }) => {
                    browser.messageManager.removeMessageListener("suggest", listener);
                    resolve(data);
                };
                browser.messageManager.addMessageListener("suggest", listener);
                const script = `{
                const form = content.document.getElementById("suggestion");
                const missing = content.document.getElementById("recipient-missing");
                const input = content.document.getElementById("subaddress");
                sendAsyncMessage("suggest", form && (!form.hidden || !missing.hidden) ? ${expression} : null);
            }`;
                browser.messageManager.loadFrameScript("data:;charset=utf-8," + encodeURIComponent(script), false);
                window.setTimeout(resolve, 1000, null);
            });

        const results = [];
        for (const { to, edit } of steps) {
            if (to) {
                compose.document
                    .querySelectorAll("#toAddrContainer mail-address-pill")
                    .forEach((pill) => pill.remove());
                const input = compose.document.getElementById("toAddrInput");
                input.value = to.join(", ");
                compose.recipientAddPills(input);
            }
            button.click();
            const popup = await waitFor("popup", findPopup);
            const suggestion = await waitFor("suggestion", () =>
                inPopup(popup, "form.hidden ? { missing: missing.textContent } : { value: input.value }"),
            );
            if (suggestion.missing) {
                results.push([suggestion.missing, from.value]);
                continue;
            }
            const value = JSON.stringify(edit ?? suggestion.value);
            await inPopup(popup, `(input.value = ${value}, form.querySelector("button").click(), true)`);
            await waitFor("closed popup", () => !findPopup());
            results.push([suggestion.value, from.value]);
        }
        return results;
    } finally {
        compose.gContentChanged = false;
        compose.close();
        await waitFor("closed compose window", () => !Services.wm.getMostRecentWindow("msgcompose"));
    }
}

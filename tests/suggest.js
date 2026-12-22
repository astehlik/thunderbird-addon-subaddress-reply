/* exported suggest */
/**
 * Runs the steps in one compose window and returns the suggestion and the sender after each of them.
 * A step enters the recipients "to", opens the popup, changes the suggestion to "edit" and clicks "Use", if there is such a
 * button. With the action "save" it saves the subaddress in the contact, with "remove" it only removes the saved one. Steps
 * with "popup: false" return the tooltip of the marked button instead of the suggestion. "from" and "identity" change the
 * sender before that, "type" enters the start of a contact with the keyboard and accepts the completion.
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

    MailServices.accounts.defaultAccount.defaultIdentity.fullName = "Tim";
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
        for (const { to, edit, action, popup: usePopup = true, from: newFrom, identity, type } of steps) {
            if (identity) {
                from.selectedItem = [...compose.document.querySelectorAll("#msgIdentityPopup menuitem")].find((item) =>
                    item.getAttribute("value")?.includes(identity),
                );
                compose.LoadIdentity(false);
            }
            if (newFrom) {
                compose.MakeFromFieldEditable(true);
                from.value = newFrom;
            }
            if (to) {
                compose.document
                    .querySelectorAll("#toAddrContainer mail-address-pill")
                    .forEach((pill) => pill.remove());
                compose.onRecipientsChanged();
                await sleep(500);
                const input = compose.document.getElementById("toAddrInput");
                input.value = to.join(", ");
                compose.recipientAddPills(input);
            }
            if (type) {
                const processor = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
                processor.beginInputTransactionForTests(compose);
                const press = (key, keyCode = 0) => {
                    const event = new compose.KeyboardEvent("", { key, keyCode });
                    processor.keydown(event);
                    processor.keyup(event);
                };
                const input = compose.document.getElementById("toAddrInput");
                input.focus();
                for (const character of type) {
                    press(character);
                    await sleep(50);
                }
                await waitFor("completed address", () => input.value.length > type.length);
                await sleep(1000);
                press("Enter", 13);
            }
            if (!usePopup) {
                // There is no event for "the add-on decided to do nothing".
                await sleep(1500);
                results.push([button.getAttribute("badge") ? button.getAttribute("tooltiptext") : null, from.value]);
                continue;
            }
            button.click();
            const popup = await waitFor("popup", findPopup);
            const suggestion = await waitFor("suggestion", () =>
                inPopup(
                    popup,
                    "form.hidden ? { missing: missing.textContent } : { value: input.value, saved: !content.document.getElementById('saved').hidden }",
                ),
            );
            if (suggestion.missing) {
                results.push([suggestion.missing, from.value]);
                continue;
            }
            const value = JSON.stringify(edit ?? suggestion.value);
            if (action === "remove") {
                await inPopup(popup, '(content.document.getElementById("remove").click(), true)');
                await waitFor("removed subaddress", () =>
                    inPopup(popup, 'content.document.getElementById("saved").hidden'),
                );
                popup.closest("panel").hidePopup();
                await waitFor("closed popup", () => !findPopup());
                results.push([suggestion.value, from.value]);
                continue;
            }
            const selector = (
                action === "save" ? ["#use-and-save", "#update"] : ["#use", "#saved:not([hidden]) #use-saved"]
            )
                .map((id) => id + ":not([hidden])")
                .join();
            const hasButton = await inPopup(
                popup,
                `(input.value = ${value}, input.dispatchEvent(new content.Event("input")), { found: Boolean(content.document.querySelector("${selector}")) })`,
            );
            if (hasButton.found) {
                await inPopup(popup, `(content.document.querySelector("${selector}").click(), true)`);
            } else {
                popup.closest("panel").hidePopup();
            }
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

/** Functions that the tests call by name from Python. They run with chrome privileges in the main window. */

const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
const { VCardUtils } = ChromeUtils.importESModule("resource:///modules/VCardUtils.sys.mjs");

const ADDON_ID = "subaddress-reply@swebhosting.de";

const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));

async function waitFor(what, check) {
    const end = Date.now() + 15000;
    while (Date.now() < end) {
        const result = await check();
        if (result) {
            return result;
        }
        await sleep(100);
    }
    throw new Error("Timeout: " + what);
}

function isAddonRunning() {
    return Boolean(WebExtensionPolicy.getByID(ADDON_ID));
}

const getExtension = () => WebExtensionPolicy.getByID(ADDON_ID).extension;

async function stopBackground() {
    await getExtension().terminateBackground();
    return getExtension().backgroundState;
}

// Contacts

const getAddressBook = () => MailServices.ab.getDirectory("jsaddrbook://abook.sqlite");

function replaceContacts(vCards) {
    const book = getAddressBook();
    book.deleteCards(book.childCards);
    vCards.forEach((vCard) => book.addCard(VCardUtils.vCardToAbCard(vCard)));
}

function readContacts() {
    return getAddressBook().childCards.map((card) => card.getProperty("_vCard", ""));
}

// Compose window

const getCompose = () => Services.wm.getMostRecentWindow("msgcompose");
const getComposeElement = (id) => getCompose().document.getElementById(id);
const getAddonButton = () => getComposeElement(ADDON_ID.replace(/[^a-z0-9_-]/g, "_") + "-composeAction-toolbarbutton");

function addMessage(folder, headers) {
    const message = [
        "From - Tue Dec 22 12:00:00 2026",
        ...headers,
        "From: Sender <sender@example.org>",
        "Subject: Test",
        "Date: Tue, 22 Dec 2026 12:00:00 +0000",
        "Message-ID: <" + Date.now() + "@example.org>",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=UTF-8",
        "",
        "Hello",
        "",
    ];
    return folder.getUriForMsg(folder.addMessage(message.join("\n")));
}

/** Opens a new message, or a reply to a message with the headers. */
async function openCompose(type, headers, fullName) {
    const account = MailServices.accounts.defaultAccount;
    account.defaultIdentity.fullName = fullName;
    const root = account.incomingServer.rootFolder.QueryInterface(Ci.nsIMsgLocalMailFolder);
    const folder = root.createLocalSubfolder("test" + Date.now()).QueryInterface(Ci.nsIMsgLocalMailFolder);
    const uris = headers.length ? [addMessage(folder, headers)] : [];
    window.ComposeMessage(Ci.nsIMsgCompType[type], Ci.nsIMsgCompFormat.Default, folder, uris);
    await waitFor("compose window", () => getCompose()?.composeEditorReady && getSender() && getAddonButton());
}

async function closeCompose() {
    const compose = getCompose();
    if (compose) {
        compose.gContentChanged = false;
        compose.close();
        await waitFor("closed compose window", () => !getCompose());
    }
}

/** Puts the message into the outbox and returns its sender. */
async function sendLater() {
    const outbox = MailServices.accounts.localFoldersServer.rootFolder.getFolderWithFlags(Ci.nsMsgFolderFlags.Queue);
    const count = outbox.getTotalMessages(false);
    getCompose().goDoCommand("cmd_sendLater");
    await waitFor("message in outbox", () => outbox.getTotalMessages(false) > count);
    await waitFor("closed compose window", () => !getCompose());
    return [...outbox.messages].pop().mime2DecodedAuthor;
}

function getSender() {
    return getComposeElement("msgIdentity").value;
}

/** Returns the tooltip of the button if it is marked. */
function getMark() {
    const button = getAddonButton();
    return button.getAttribute("badge") ? button.getAttribute("tooltiptext") : null;
}

function enterSender(sender) {
    getCompose().MakeFromFieldEditable(true);
    getComposeElement("msgIdentity").value = sender;
}

function selectIdentity(address) {
    const items = [...getCompose().document.querySelectorAll("#msgIdentityPopup menuitem")];
    getComposeElement("msgIdentity").selectedItem = items.find((item) => item.getAttribute("value")?.includes(address));
    getCompose().LoadIdentity(false);
}

async function setRecipients(recipients) {
    const compose = getCompose();
    compose.document.querySelectorAll("#toAddrContainer mail-address-pill").forEach((pill) => pill.remove());
    compose.onRecipientsChanged();
    // Thunderbird only reports the removal if the new recipients do not follow immediately.
    await sleep(500);
    const input = getComposeElement("toAddrInput");
    input.value = recipients.join(", ");
    compose.recipientAddPills(input);
}

/** Enters the start of a contact with the keyboard and accepts the completion. */
async function typeRecipient(text) {
    const compose = getCompose();
    const processor = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
    processor.beginInputTransactionForTests(compose);
    const press = (key, keyCode = 0) => {
        const event = new compose.KeyboardEvent("", { key, keyCode });
        processor.keydown(event);
        processor.keyup(event);
    };
    const input = getComposeElement("toAddrInput");
    input.focus();
    for (const character of text) {
        press(character);
        await sleep(50);
    }
    await waitFor("completed address", () => input.value.length > text.length);
    await sleep(1000);
    press("Enter", 13);
}

// Pages of the add-on

const getTabs = () => window.document.getElementById("tabmail");
const getSettingsUrl = () => getExtension().manifest.options_ui.page;
const getSettingsTab = () => getTabs().tabInfo.find((tab) => tab.browser?.currentURI?.spec === getSettingsUrl());

const PAGES = {
    popup: () => getCompose()?.document.querySelector(".webextension-popup-browser:not([src='about:blank'])"),
    settings: () => getSettingsTab()?.browser,
};

/** Calls the function in the page, returns null if the page does not answer because it is still loading. */
function callInPage(page, pageFunction, ...args) {
    const manager = PAGES[page]()?.messageManager;
    if (!manager) {
        return null;
    }
    return new Promise((resolve) => {
        const listener = ({ data }) => {
            manager.removeMessageListener("test", listener);
            resolve(data);
        };
        manager.addMessageListener("test", listener);
        const script = `sendAsyncMessage("test", (${pageFunction})(content, ...${JSON.stringify(args)}));`;
        manager.loadFrameScript("data:;charset=utf-8," + encodeURIComponent(script), false);
        window.setTimeout(resolve, 1000, null);
    });
}

/** Waits until the element has the expected properties and returns all of them. */
function waitForElement(page, id, expected = {}) {
    const read = (content, elementId) => {
        const element = content.document.getElementById(elementId);
        return (
            element && {
                visible: element.getClientRects().length > 0,
                enabled: !element.disabled,
                value: element.value,
                checked: element.checked,
                text: element.textContent,
            }
        );
    };
    return waitFor(`${page} ${id} ${JSON.stringify(expected)}`, async () => {
        const element = await callInPage(page, read, id);
        return element && Object.entries(expected).every(([key, value]) => element[key] === value) && element;
    });
}

async function clickElement(page, id) {
    await waitForElement(page, id, { visible: true, enabled: true });
    await callInPage(
        page,
        (content, elementId) => {
            // Thunderbird only allows to request permissions while it handles a user input.
            const userInput = content.windowUtils.setHandlingUserInput(true);
            content.document.getElementById(elementId).click();
            userInput.destruct();
            return true;
        },
        id,
    );
}

async function fillElement(page, id, value) {
    await waitForElement(page, id, { visible: true });
    await callInPage(
        page,
        (content, elementId, newValue) => {
            const element = content.document.getElementById(elementId);
            element.value = newValue;
            element.dispatchEvent(new content.Event("input"));
            element.dispatchEvent(new content.Event("change"));
            return true;
        },
        id,
        value,
    );
}

async function openPopup() {
    getAddonButton().click();
    await waitFor("content of the popup", () =>
        callInPage("popup", (content) =>
            ["subaddress", "recipient-missing"].some(
                (id) => content.document.getElementById(id)?.getClientRects().length,
            ),
        ),
    );
}

async function waitForClosedPopup() {
    await waitFor("closed popup", () => !PAGES.popup());
}

async function openSettings() {
    const extension = getExtension();
    getTabs().openTab("contentTab", {
        url: getSettingsUrl(),
        linkHandler: "single-page",
        initialBrowsingContextGroupId: extension.policy.browsingContextGroupId,
        triggeringPrincipal: extension.principal,
    });
    await waitFor("settings", () =>
        callInPage("settings", (content) => Boolean(content.document.getElementById("separators")?.value)),
    );
    // The page shows the state of the permission a little later.
    await sleep(300);
}

async function closeSettings() {
    // Saving is asynchronous and has no visible result.
    await sleep(300);
    getTabs().closeTab(getSettingsTab());
}

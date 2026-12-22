/* exported reply */
async function reply(headers, fullName, action) {
    const { MailServices } = (() => {
        try {
            return ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
        } catch {
            return ChromeUtils.import("resource:///modules/MailServices.jsm");
        }
    })();
    const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));
    const waitFor = async (what, check, timeout = 20000) => {
        const end = Date.now() + timeout;
        while (Date.now() < end) {
            const result = check();
            if (result) {
                return result;
            }
            await sleep(100);
        }
        throw new Error("Timeout: " + what);
    };

    const account = MailServices.accounts.defaultAccount;
    account.defaultIdentity.fullName = fullName;

    const root = account.incomingServer.rootFolder.QueryInterface(Ci.nsIMsgLocalMailFolder);
    const folder = root.createLocalSubfolder("test" + Date.now()).QueryInterface(Ci.nsIMsgLocalMailFolder);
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
    ].join("\n");
    const header = folder.addMessage(message);
    const uri = folder.getUriForMsg(header);

    window.ComposeMessage(Ci.nsIMsgCompType[action], Ci.nsIMsgCompFormat.Default, folder, [uri]);
    const compose = await waitFor("compose window", () => {
        const candidate = Services.wm.getMostRecentWindow("msgcompose");
        return candidate?.gMsgCompose && candidate.document.readyState === "complete" && candidate;
    });
    const from = compose.document.getElementById("msgIdentity");
    await waitFor("identity", () => from.value);

    // There is no event for "the add-on decided to do nothing", so unchanged senders need a fixed wait.
    const initial = from.value;
    await waitFor("changed sender", () => from.value !== initial, 4000).catch(() => {});

    if (action === "ForwardInline") {
        const value = from.value;
        compose.gContentChanged = false;
        compose.close();
        return value;
    }

    const outbox = MailServices.accounts.localFoldersServer.rootFolder.getFolderWithFlags(Ci.nsMsgFolderFlags.Queue);
    const count = outbox.getTotalMessages(false);
    compose.goDoCommand("cmd_sendLater");
    await waitFor("message in outbox", () => outbox.getTotalMessages(false) > count);
    await waitFor("closed compose window", () => !Services.wm.getMostRecentWindow("msgcompose"));
    return [...outbox.messages].pop().mime2DecodedAuthor;
}

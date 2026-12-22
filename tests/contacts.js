/* exported replaceContacts */
/** Replaces all contacts of the personal address book. */
function replaceContacts(vCards) {
    const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
    const { VCardUtils } = ChromeUtils.importESModule("resource:///modules/VCardUtils.sys.mjs");
    const book = MailServices.ab.getDirectory("jsaddrbook://abook.sqlite");
    book.deleteCards(book.childCards);
    vCards.forEach((vCard) => book.addCard(VCardUtils.vCardToAbCard(vCard)));
}

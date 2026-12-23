# Subaddress Reply

This Thunderbird Add-on handles replying to messages that were sent to a
[subaddress](https://en.wikipedia.org/wiki/Email_address#Sub-addressing).

It requires Thunderbird 128 or newer.

An example:

1. Your primary mail address is tim@mymail.example
2. You receive a mail to the subaddress tim+mailinglists@mymail.example
3. When you reply to this mail the sender is set to tim+mailinglists@mymail.example by this Add-on

For new messages, enter a recipient and click "Subaddress" in the toolbar of the compose window. For
info@a-company.example the Add-on suggests tim+a-company@mymail.example as the sender. You can change the
suggestion before you use it.

The Add-on can also save the subaddress in the contact of the recipient. Activate this in the settings and click "Use and save
in contact". When you enter this contact as the first recipient of a new message, the Add-on sets the sender automatically. It
keeps a sender that you have chosen yourself. To change or remove the saved subaddress, click "Subaddress" again
and choose "Update" or "Remove". If the message uses the removed subaddress, the sender changes back to your main address.
Thunderbird keeps it in the field `X-SUBADDRESS` of the vCard, but does not show this field in the address book.

To remove all saved subaddresses, click "Remove from all contacts" in the settings. Do this before you deactivate the setting or
remove the Add-on, because they stay in the contacts otherwise.

A tick on the "Subaddress" button shows that the Add-on has changed the sender, the tooltip contains the address.

To move the button next to "Send", right-click the toolbar, choose "Customize…" and drag it there.

## Installation

Download the `.xpi` file from the [latest release](https://github.com/astehlik/thunderbird-addon-subaddress-reply/releases/latest).
In Thunderbird open the Add-ons Manager, click the gear icon and choose "Install Add-on From File…".

## What is a subaddress?

Mail software like [Postfix](https://www.postfix.org/postconf.5.html#recipient_delimiter)
or [qmail](http://cr.yp.to/qmail.html) or providers like
[Gmail](https://support.google.com/a/users/answer/9308648?hl=en) allow the usage of so-called subaddresses.

This means you can add suffixes to your primary mail address and get an unlimited number of mail addresses.

Postfix or Gmail use `+` as a separator by default, qmail uses `-`.

This means when your primary address is tim@mymail.example you will also receive mails that are sent
to tim+mailinglists@mymail.example or tim+shopping@mymail.example.

This allows you to filter emails depending on the recipient to which they are sent. It also allows you to
track if a company is giving your email address to third parties when you embed the company's name
in your mail address e.g. tim+a-company@mymail.example

## Catch-all domains

If you receive all mails sent to your own domain, you do not need this Add-on to reply from the matching address.
Thunderbird has a setting for it: open the Account Settings, enable "Reply from this identity when delivery headers match"
and enter `*@mymail.example`.

Add each subdomain separately: `*@mymail.example, *@shop.mymail.example`. Thunderbird does not support
`*@*.mymail.example`.

Thunderbird does not add your name to the sender in this case. If you use both, the Thunderbird setting takes precedence
for replies.

## Settings

You can change the separators in the settings of the Add-on. The default is `+-`.

The order matters: if several addresses match, the first separator wins. It is also used for
suggestions. With `+-` that is tim+shopping@mymail.example rather than
tim-shopping@mymail.example.

To use addresses like tim.shopping@mymail.example, add a dot at the end: `+-.`. Only do this if addresses like
tim.miller@mymail.example do not belong to someone else, otherwise you could reply with their address.

## Known limitations

When you send a message from one of your own accounts to a subaddress of another one and reply to it, the sender and the
recipient are the wrong way round. Thunderbird does not recognize the subaddress as yours and treats the reply as a
follow-up to your own message. The Add-on does not change this. Replies to messages from other people are not affected,
so use an address that is not set up in Thunderbird to test the Add-on.

Thunderbird does not tell the Add-on when you add more recipients, change their order or select another account. The sender is
not adjusted in these cases, so check the "From" field before you send the message.

## Permissions

These permissions are required by the Add-on for these reasons:

### `compose`

We fetch the Compose details to check if the created message is a reply to a message sent to a subaddress.

If it is a reply we set the From-Address to the subaddress if required.

For suggestions we read the first recipient and set the From-Address when you click "Use" or when a subaddress is saved in the
contact of the recipient.

### `messagesRead`

We fetch the message that the user replies to. The message is needed to get its recipients to check if it
was sent to a subaddress.

### `storage`

We save the separators from the settings.

### `addressBooks` (optional)

We read and save the subaddress in the contact of the recipient. Thunderbird only asks for this permission when you activate
it in the settings.

## Tests

The tests reply to messages in a real, headless Thunderbird inside a Docker container and check the sender
of the resulting message. The container has no network access, so no mail can be sent.

```
tests/run.sh                    # current Thunderbird ESR
tests/run.sh release 128.0esr   # current release and a specific version
ADDON=../other tests/run.sh     # another checkout or a built .xpi file
```

The first run for each version downloads that Thunderbird release and builds an image.

The "CI" workflow also runs every week to find problems with new Thunderbird versions.

To try out a pull request or the current state of `main` in your own Thunderbird, open the workflow run on GitHub and
download the `.xpi` file under "Artifacts" (requires a GitHub login).

## Linting

```
npm ci
npm run lint
npm run lint:addon
npm run format
```

`lint:addon` checks the built `.xpi` file with Mozilla's linter. It is made for Firefox, so it warns about permissions that only
exist in Thunderbird. Only errors make the check fail.

## Translations

The texts are in `_locales/<language>/messages.json`. To add a language, copy the `en` folder and translate the messages.

## Release

1. Run the "Prepare release" workflow on GitHub and enter the new version. It creates a pull request that raises the
   version in `manifest.json`.
2. Click "Approve workflows to run" in the pull request, GitHub requires this for pull requests created by a workflow.
3. Merge the pull request when all checks have passed.

After each push to `main` the "Main" workflow checks if the version in `manifest.json` already has a tag. If not, it
creates the tag and a GitHub release with the `.xpi` file and uploads the same file to
[addons.thunderbird.net](https://addons.thunderbird.net/thunderbird/addon/reply-with-subaddress/).

The text of the GitHub release consists of the subjects of all commits that changed files of the Add-on. The upload to
addons.thunderbird.net cannot set release notes, copy them from the summary of the workflow run to the new version there.

Required repository settings:

- Actions > General: "Allow GitHub Actions to create and approve pull requests"
- Environment `atn`, limited to the branch `main`, with the secrets `ATN_API_KEY` and `ATN_API_SECRET` for the
  [API credentials](https://addons.thunderbird.net/developers/addon/api/key/). Without them the upload is skipped.

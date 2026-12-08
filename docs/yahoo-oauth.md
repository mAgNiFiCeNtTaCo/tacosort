# Signing in on Yahoo's own page

**Status: built, switched off.** TacoSort has asked Yahoo for permission to sign people in this way.
Until Yahoo says yes, no download carries it and Yahoo accounts use an
[app password](providers.md#yahoo-mail), as before. This page says how it works and how it gets
switched on.

## Why it exists

Yahoo doesn't offer app passwords to every account, and its support can't turn them on. For those
accounts the only other way in is Yahoo's own sign-in page, which Yahoo opens only to mail programs it
has approved.

## What you see, once it is on

In **Accounts > Add an account**, a Yahoo address gets a **Sign in with Yahoo** button:

1. Your browser opens Yahoo's page. You type your Yahoo password there, never in TacoSort, and agree
   to let TacoSort read and move your mail.
2. Yahoo shows a short code. You paste it into TacoSort. (Depending on how Yahoo registers TacoSort,
   the browser may hand the code over by itself instead.)
3. TacoSort checks it can read the mailbox and saves the account.

**Use an app password instead** is still there, next to the button. An account that already uses an
app password can be switched: add the same email again and sign in.

To take the access away later, open your Yahoo account's Security page and remove TacoSort under the
apps that have access. Removing the account in TacoSort deletes its saved sign-in from your keychain.

## What it does with your mail

The same as with an app password, and nothing more:

- TacoSort connects from your computer straight to Yahoo's mail server. Nothing passes through the
  author or any server of TacoSort's.
- The lasting sign-in (a "refresh token") is kept in your computer's keychain, never in a file or a log.
- It asks Yahoo for permission to read mail and to change it (`mail-r mail-w`), because sorting moves
  messages between folders. It never deletes mail, never marks it read and never sends mail.
- **AI sorting is never used for an account signed in this way**, even when you turn AI on. Yahoo's
  rules for approved programs say mail data may not be passed on to anyone else, and the AI step sends
  a few details of an email to the AI service. Your other accounts are not affected.

## Only the official downloads have it

Yahoo's approval comes as an ID for TacoSort. That ID is not in this repository: GitHub adds it when
it builds a release. So a copy you build yourself or install with `pipx` has no Yahoo sign-in, and a
fork can't borrow TacoSort's.

The ID is not a password. Someone determined can dig it out of a downloaded app, so keeping it out of
the source stops accidental copying and nothing stronger. Three things limit what a copy could do:

- Each sign-in is tied to a one-time proof (PKCE) made on your computer, and when the browser hands
  the code back, only TacoSort's own one-off listener on `127.0.0.1` accepts it.
- You can tell an official build from a copy: every release has `SHA256SUMS.txt` and a GitHub build
  record (`gh attestation verify <file> -R mAgNiFiCeNtTaCo/tacosort`).
- If the ID is ever misused, it is replaced and a new version is released. Older versions then say
  "install the newest TacoSort, then sign in to Yahoo again".

Building your own mail program? Ask Yahoo for your own ID on its
[Developer Access page](https://senders.yahooinc.com/developer/developer-access/), then set
`TACOSORT_YAHOO_CLIENT_ID` (and `TACOSORT_YAHOO_REDIRECT` if your registration uses an address instead
of a pasted code) before starting TacoSort.

## For the maintainer

**Switching it on** (after Yahoo's approval):

1. In Yahoo's developer console, note the app's client ID and how the sign-in returns: `oob` (Yahoo
   shows a code) or a fixed address such as `http://127.0.0.1:8749`. TacoSort accepts only `oob` or
   `http://127.0.0.1:<port>`. Register it as a public client: TacoSort sends no client secret.
2. On GitHub: Settings > Secrets and variables > Actions. Add the secret `YAHOO_CLIENT_ID`. For a
   fixed address, also add the variable `YAHOO_REDIRECT`.
3. Run the **Build the app** workflow by hand. Each build prints `yahoo sign-in on` in its self-check
   and fails if the app inside doesn't match what was asked for.
4. Try a real Yahoo account with the Windows build, including one normal sort and an undo.
5. Release a new version, and change the status line at the top of this page.

**If Yahoo insists on a client secret**, this design doesn't fit: a secret inside a downloaded app is
no secret. It would need a small web service that finishes the sign-in, which means every user's
sign-in passes through that service. Decide that separately; nothing here builds it.

**Replacing the ID:** get a new one from Yahoo, change the `YAHOO_CLIENT_ID` secret, release. People
on older versions sign in again once after updating.

**Switching it off:** delete the secret and release. Accounts signed in this way stop working in that
version and are told to use an app password.

**Never tried against Yahoo:** everything here follows Yahoo's published documentation and is checked
by tests with a stand-in for Yahoo's servers. No real sign-in has been made, because that needs the
approved ID.

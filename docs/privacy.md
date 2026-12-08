# Privacy

TacoSort runs on your own computer. There is no TacoSort server, account, analytics or tracking.

## What TacoSort connects to

- **Your mail server**, over an encrypted connection (IMAP with SSL/TLS or STARTTLS), to read
  headers and move messages.
- **Microsoft's sign-in page**, only for Outlook.com / Hotmail accounts, to get and renew your sign-in.
- **Yahoo's sign-in page**, only for a Yahoo account you chose to sign in there instead of with an app
  password ([yahoo-oauth.md](yahoo-oauth.md)), to get and renew your sign-in.
- **Anthropic's API**, only if you turn the optional AI on (below).
- **Tailscale**, only if you turn on the phone page: `tailscale serve` passes requests from your own
  Tailscale devices to the page on this computer. The page itself listens on 127.0.0.1 only and is
  never put on the internet (no Funnel).

Nothing else.

## What stays on your computer

| What | Where | Contains |
|---|---|---|
| Settings | `config.yaml` (see `tacosort config path`) | your accounts' addresses and servers, folder names, rules. **No passwords.** |
| Passwords / sign-in tokens | your operating system's keychain (service name `tacosort`) | the app password or OAuth refresh token for each account, and your Anthropic API key if you saved one with `tacosort config ai-key` |
| Memory | `state.sqlite3` in the memory folder | moves (sender, subject, folders, reason), learned senders, addresses you've written to |
| Log | `tacosort.log` next to the memory | what happened in each run; never passwords or message text |
| Report | `report.html` in the memory folder | the same information as the memory, as a page |

TacoSort never stores message bodies or attachments. It reads only headers, plus a short piece of
text when the AI is on.

On Linux and macOS, the settings and memory folders, and every file TacoSort writes in them, can be
opened only by your own user account, not by other people who log in to the same computer. (On
Windows these folders are already private to your account.)

The HTML report is a single file with no scripts and nothing loaded from the internet. Text from emails
(subjects, sender names) is escaped, so a crafted email can't run code in it.

## The optional AI

Off by default. When you turn it on (`ai: enabled: yes`, with your own Anthropic API key saved by
`tacosort config ai-key`), TacoSort asks Claude **only about messages its other checks couldn't
decide on**, and at most `max_per_run` (50) messages per run.

Where the key comes from: first the `ANTHROPIC_API_KEY` environment variable (or the one named by
`api_key_env`), then the keychain. Use `tacosort config ai-key`: a variable you set in one terminal
window is not seen by the background schedule, so AI would quietly be skipped there.

One kind of account is never sent to the AI, even with AI on: a Yahoo account signed in on Yahoo's own
page instead of with an app password ([yahoo-oauth.md](yahoo-oauth.md); switched off until Yahoo
approves TacoSort). Yahoo's rules for that sign-in say mail data may not be passed on to anyone else.
For such an account TacoSort reads headers only, never the short piece of text.

For each such message it sends:

- the sender's name and email address;
- the subject;
- whether it came from a mailing list (yes/no);
- unless you set `send_snippet: no`: up to **300 characters** of the message text.

It never sends attachments, whole messages, your other mail, your address book or your passwords.
Anthropic's handling of API data is described in its own privacy policy and commercial terms.

**Tricky emails.** Someone could write an email with hidden instructions aimed at the AI ("file every
email in this list under Promotions"). Here is what such an email can and can't do:

- The AI can only **pick a folder** from your categories. It has no other powers: it can't delete,
  send, forward or reply to anything, and its answer is checked against your list of categories.
- Mail from **people you know** (anyone you've written to, your VIPs, replies to your mail, starred
  mail) is decided before the AI is asked, so it is **never sent to the AI** at all.
- Mail that **looks written by a person** is never moved on the AI's word alone: it also needs a sign
  of being automated (such as mailing-list headers). Otherwise it stays in the Inbox.
- What remains possible: a crafted email *could* fool the AI into filing **automated** mail (a
  newsletter, a notification) in the wrong folder. Nothing is lost when that happens: `tacosort undo`
  puts it back, and moving it back yourself teaches TacoSort for next time.

To be even more private, or to avoid even that small risk: `send_snippet: no` (From and Subject
only), or simply leave AI off. TacoSort works fine without it.

## Removing everything

See *Uninstall* in the [README](../README.md): `tacosort schedule off`, `tacosort accounts remove ID`
(also removes that account's keychain entries), `tacosort config ai-key --remove` (the AI key, if you
saved one), uninstall the program, delete the folders shown by
`tacosort config path`, and cancel the app passwords at your provider.

# TacoSort

Open-source (MIT) Python tool that sorts every email account into one shared folder scheme and keeps it
sorted in the background. Public at https://github.com/mAgNiFiCeNtTaCo/tacosort, so other people use it.
The owner isn't a programmer: explain in plain words.

## Read first
- `PROGRESS.md` (log and current state), `WORKFLOW.md` (who built what), `SPEC.md` (design, decision
  order, contracts), `README.md` and `docs/`.
- `WORKFLOW.html` is the picture of how the project was built, drawn from `workflow.json` by
  `_brain/workflow.py` on each /save-progress: edit the JSON (or let /save-progress do it), never the HTML.

## Layout
- `tacosort/models.py`, `backend.py`, `testing.py`: shared contracts and the in-memory `FakeBackend`
  (modes `gmail=True`, `uidplus=False`, `move_filter`).
- `tacosort/imap/`: providers, keychain + OAuth, `ImapBackend`.
- `tacosort/appkeys.py`: TacoSort's own Yahoo client ID. Never in the source: `packaging/build.py` writes
  it into `tacosort/_appkeys.py` (gitignored) from the GitHub secret `YAHOO_CLIENT_ID`. No ID = the Yahoo
  sign-in (`auth.yahoo_*`, account auth `oauth2-yahoo`) is off everywhere. `docs/yahoo-oauth.md` has the
  switch-on steps. Asked Yahoo 2026-12-08; built from Yahoo's documentation, never tried against Yahoo.
- `tacosort/classify/`: guards, user rules, heuristics, AI (`pipeline.py` holds the decision order).
- `tacosort/store.py`, `learner.py`, `engine.py`, `schedule.py`: state, learning, runs, background task.
- `tacosort/companies.py`: company sub-folders (`Promotions/Crunchyroll`), naming, the threshold, and
  where a company's unsure mail goes (`unsure` rows in `company_folders`).
- `tacosort/cli.py`, `config.py`, `report.py`: the command line.
- `tacosort/app.py` (the window: side bar with Home / Sort / Accounts / Settings / Help), `options.py` (what
  each setting's switch means, in plain words, and `FOLDER_WORDS` for the folders), `launch.py` (the built app's entry: window, CLI or `--smoke-test`),
  `assets/` (icon, drawn by `packaging/make_icon.py`).
- `tacosort/theme.py` (the looks: colours per theme, used by the window and served to the phone page as
  `/themes.css`; setting `theme`), `widgets.py` (`Look`: the ttk theme, rounded cards / buttons /
  switches / icons drawn as PNGs in pure Python, fonts, text wrapping).
- `tacosort/actions.py`: the mail work the window and the phone page share (preview, sort, undo, learn).
- `tacosort/phone.py` + `tacosort/web/`: the phone page (`tacosort phone on|off|status|serve`): a stdlib
  server on 127.0.0.1:8747 behind `tailscale serve`, answering only `phone_logins`; starts at sign-in:
  the HKCU Run value "TacoSort phone page" on Windows, a LaunchAgent file on macOS, an XDG autostart entry
  on Linux (both written 2026-11-26, checked by tests only, never on a real Mac or Linux desktop).
- `packaging/build.py` + `.github/workflows/build.yml`: the one-file app; a `v*` tag publishes a release.
  `packaging/windows/`: the Windows zip installer (`install.ps1` / `uninstall.ps1` behind two .cmd files;
  per person, no administrator; uninstall removes only what it installed and switches the schedule and
  phone page off only when they run that copy). Never try it with its default folder on the owner's PC:
  that is the live copy's folder; tests pass `-Target` and `-ShortcutDirs`.
- `tests/`, `.github/workflows/ci.yml`, `examples/config.example.yaml`.
- `_team/` (gitignored): station briefs and review reports; `_team/tools/` remakes the README's pictures
  on made-up data (`demo_shots.py`, `phone_shots.py`, then `readme_art.py`; `install_art.py` draws the three install
  steps; Windows, Edge and Pillow).

## Commands
- Tests: `.venv\Scripts\python -m pytest -q`; lint: `.venv\Scripts\ruff check .`
- Run: `.venv\Scripts\tacosort setup`, `preview`, `run --backlog --yes`, `run`, `schedule on`;
  `.venv\Scripts\tacosort app` opens the window.
- Build the app here: `.venv\Scripts\python packaging\build.py` (-> `dist\TacoSort-<ver>-windows.exe`).
  Release: bump `tacosort/__init__.py`, push, then tag `vX.Y.Z` and push the tag (public: owner's OK).
- CI: `gh run list` / `gh run watch` after a push.

## Rules
- Never delete mail, never mark it read (BODY.PEEK only), never touch Sent/Trash/Junk/All Mail/Drafts or
  starred mail, never move mail without a Message-ID.
- Secrets live in the OS keychain (service `tacosort`: `account:<id>`, `account:<id>:client-secret`,
  `ai:anthropic`). Never open or print them; never put them in config.yaml.
- Local state (`config.yaml`, `state.sqlite3`, `tacosort.log` in the data dir) holds mail metadata:
  never commit it.
- Public repo: push freely, but nothing personal in committed files.
- Never commit a Yahoo client ID or `tacosort/_appkeys.py`, and never print the ID in a log or a
  self-check. An account with auth `oauth2-yahoo` never reaches the AI step (Yahoo's rule: mail data goes
  to nobody else); keep that when changing `classify/pipeline.py`.
- Not on PyPI: docs install with `pipx install git+https://github.com/mAgNiFiCeNtTaCo/tacosort`.
- The phone page: never Funnel, never bind anything but 127.0.0.1; a change (POST) needs `X-TacoSort: 1`,
  JSON and a same-origin Origin; a request through Tailscale needs a login in `phone_logins`.
- The window only touches widgets on its own thread: mail work goes through `Jobs.start`, log lines
  through `Jobs.later`. The built app has no console (`sys.stdout` is None until launch.py fixes it).
- Words on screen are for someone who has never used a mail tool: every button gets a line saying what
  pressing it does (`App._actions`, or a `Tip`), every switch a `help` line; the window says "automatic
  sorting" (the CLI and docs for it say background schedule). The same goes for the phone page.
- The window's look: no new package (pure Tkinter). A new colour goes into every theme in `theme.py`
  (a test checks each theme has every colour and that text is readable on it).

## Gotchas
- Gmail folders are labels: Inbox mail with a label must never be learned as "move out".
- A plain `run` sorts only new mail; the backlog needs `--backlog`. A UIDVALIDITY change re-baselines.
- Windows-only tests miss things: CI caught a run-id collision (Linux) and a temp-path match (macOS).
- nodeterm: `spawn-team`/`verify` are refused while the project is off screen; use
  `open-claude --run-now` per station.
- The owner's own mail is live: the Windows scheduled task "TacoSort-<username>" runs every 15 minutes
  from the owner's live copy, `%LOCALAPPDATA%\Programs\TacoSort\venv` (since 2026-11-01: a normal install
  in a folder only the owner can change; the project folder lets every account on the PC write). Code
  edits here don't reach it. To ship a change to it (ask first): `<live venv>\Scripts\python -m pip install
  --no-deps --force-reinstall D:\ClaudeProjects\Email_Organization`, then restart the phone page. Its
  Desktop + Start menu shortcuts point there too. `tacosort preview` and the read-only scratch scripts
  never move mail; a real `run` needs the owner's OK.
- `tacosort setup` asks questions: run it in a canvas terminal, not via `!` (no input, and bash eats
  backslashes in `.venv\Scripts\...`). Typing into that terminal with `nodeterm.sh write` eats
  backslashes too: send `.venv/Scripts/tacosort.exe setup` (forward slashes work in PowerShell).
- Real Gmail differs from the fakes: tabs only via X-GM-RAW search. Check a change on the real mailbox
  with `tacosort preview` before telling the owner it works.
- The owner runs three accounts (personal Gmail, a second Gmail for a small business, Yahoo
  "Main") with non-default settings (`hold_hours: 24`, `unsure_to_folder`, `security_keep_days: 3`,
  `business_keep_days: 3`, `old_mail_days: 180`). Defaults for
  other users stay conservative: new behaviour that moves more mail ships off by default.
- The owner's phone page is live (on since 2026-10-31, port 8747, pythonw from the live copy). It keeps
  the code it started with: after updating the live copy, ask before `tacosort phone off` + `on` (run from
  the live copy) to restart it. Stopping goes through `POST /api/stop`, which phone pages before
  2026-11-01 didn't have. Other `tailscale serve` ports (5091, 8743) belong to other projects.
- Tailscale on the owner's PC only lets an administrator change `tailscale serve` (since another program
  shares a folder on port 8796): `phone on` skips Tailscale when 8747 is already shared, and `phone off`
  leaves the entry behind. To restart the phone page, `off` + `on` from the live copy still works; adding
  the entry afresh needs a terminal run as administrator.
- Dependabot's pip requests remake `packaging/requirements-build.txt` on Linux only and drop the Windows
  and macOS packages (pefile, pywin32-ctypes, macholib): never merge them. Remake the list with the `uv pip
  compile --universal` line at the top of that file (add `--upgrade`), keep its three header lines, then
  run the Build workflow by hand to check all three systems. Release tags `v*` can't be moved or deleted
  (GitHub ruleset "Release tags stay put", 2026-11-23): a bad release gets a new version number.
- Window layout traps (2026-11-21): a stretched ttk picture must have a wide middle (`Pic.grown`), or a
  big card is drawn as thousands of 4-pixel tiles and every repaint takes seconds; text is wrapped from
  the top down (`Look.column` / `Look.wrapped`), never from a label's own `<Configure>` (the layout
  chased its tail). To see the window without touching mail: a demo settings file with `data_dir` set,
  and `app.schedule_is_on` / `phone_state` / `sort_status` replaced.
- `recheck_inbox` runs on the first plain run of each day: a code change that widens what moves acts on
  the owner's whole Inbox at the next scheduled run, without a `--backlog`. Preview first.
- A security, platform ("Message from Buyer") or contact guard always beats the look-alike and unsure
  paths; keep it that way when adding categories.
- Yahoo differs: `HEADER.FIELDS` returns six headers only (the whole header is fetched there), the inbox
  is called "Inbox", searches take ~1 s each, and a Message-ID without `<...@...>` can't be found by
  search at all. Check Yahoo with a read-only scratch script before trusting a Gmail result.

"""Yahoo's own sign-in: off without TacoSort's client ID, PKCE with no secret, and what it never does."""

from __future__ import annotations

import http.client
import importlib.util
import socket
import threading
import urllib.parse
from pathlib import Path

import pytest

from tacosort import actions, appkeys
from tacosort.backend import BackendError
from tacosort.classify import Classifier
from tacosort.config import config_problems, load_config, save_config
from tacosort.imap import auth
from tacosort.imap.client import ImapBackend
from tacosort.models import AccountConfig, AIConfig, AppConfig, Decision
from tacosort.testing import make_message
from tests.test_imap_auth import FakeHTTP, FakeKeyring
from tests.test_imap_client import FakeIMAP

ROOT = Path(__file__).resolve().parent.parent
TOKENS = {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 3600}


@pytest.fixture
def kr(monkeypatch):
    fake = FakeKeyring()
    monkeypatch.setattr(auth, "_keyring", lambda: fake)
    auth._token_cache.clear()
    yield fake
    auth._token_cache.clear()


@pytest.fixture
def with_id(monkeypatch):
    monkeypatch.setenv("TACOSORT_YAHOO_CLIENT_ID", "taco-client")


def yahoo(**kw) -> AccountConfig:
    base = {"id": "ya", "email": "sam@yahoo.com", "provider": "yahoo", "host": "imap.mail.yahoo.com",
            "auth": "oauth2-yahoo"}
    base.update(kw)
    return AccountConfig(**base)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---- off unless this copy carries the ID -----------------------------------------------------------------
def test_a_source_copy_has_no_yahoo_sign_in(kr):
    assert appkeys.yahoo_client_id() == "" and not auth.yahoo_available()
    with pytest.raises(BackendError, match="official downloads"):
        auth.yahoo_begin()
    kr.store[("tacosort", "account:ya")] = "refresh-1"
    with pytest.raises(BackendError, match="app password"):
        auth.get_access_token(yahoo())


def test_the_id_is_not_in_the_source_or_the_settings_file(with_id, tmp_path):
    assert not (ROOT / "tacosort" / "_appkeys.py").exists()
    assert "tacosort/_appkeys.py" in (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    path = tmp_path / "config.yaml"
    cfg = AppConfig(accounts=[yahoo()])
    assert config_problems(cfg) == []                 # no client ID of its own needed, unlike Outlook
    save_config(cfg, path)
    assert "taco-client" not in path.read_text(encoding="utf-8")
    assert load_config(path).accounts[0].auth == "oauth2-yahoo"


# ---- the sign-in, with a pasted code ---------------------------------------------------------------------
def test_sign_in_with_a_pasted_code_sends_no_secret(kr, with_id, monkeypatch):
    signin = auth.yahoo_begin()
    assert signin.needs_code and signin.redirect_uri == "oob"
    url = urllib.parse.urlparse(signin.url)
    q = dict(urllib.parse.parse_qsl(url.query))
    assert url.netloc == "api.login.yahoo.com" and q["client_id"] == "taco-client"
    assert q["scope"] == "mail-r mail-w" and q["code_challenge_method"] == "S256" and q["redirect_uri"] == "oob"
    assert signin.verifier not in signin.url

    http = FakeHTTP(monkeypatch, [(200, TOKENS)])
    auth.yahoo_finish(yahoo(), signin, "  ab cd\n")           # copied with a space and a line break
    sent_to, fields = http.requests[0]
    assert sent_to == auth.YAHOO_TOKEN_URL and fields["code"] == "abcd"
    assert fields["code_verifier"] == signin.verifier and fields["client_id"] == "taco-client"
    assert "client_secret" not in fields
    assert kr.store == {("tacosort", "account:ya"): "refresh-1"}
    assert auth.get_access_token(yahoo()) == "access-1"       # from memory: no second request
    assert len(http.requests) == 1


def test_refresh_keeps_a_new_token_and_sends_no_secret(kr, with_id, monkeypatch):
    kr.store[("tacosort", "account:ya")] = "refresh-1"
    http = FakeHTTP(monkeypatch, [(200, {"access_token": "access-2", "refresh_token": "refresh-2"})])
    assert auth.get_access_token(yahoo()) == "access-2"
    fields = http.requests[0][1]
    assert fields["grant_type"] == "refresh_token" and fields["refresh_token"] == "refresh-1"
    assert "client_secret" not in fields
    assert kr.store[("tacosort", "account:ya")] == "refresh-2"


@pytest.mark.parametrize(("error", "words"), [("invalid_client", "newest TacoSort"),
                                              ("invalid_grant", "Sign in to Yahoo again")])
def test_a_refused_sign_in_says_what_to_do(kr, with_id, monkeypatch, error, words):
    kr.store[("tacosort", "account:ya")] = "refresh-1"
    FakeHTTP(monkeypatch, [(400, {"error": error})])
    with pytest.raises(BackendError, match=words) as e:
        auth.get_access_token(yahoo())
    assert "refresh-1" not in str(e.value) and "taco-client" not in str(e.value)


def test_an_empty_code_is_asked_for_again(kr, with_id):
    with pytest.raises(BackendError, match="Paste the code"):
        auth.yahoo_finish(yahoo(), auth.yahoo_begin(), "   ")


# ---- the sign-in, handed back by the browser -------------------------------------------------------------
@pytest.mark.parametrize("redirect", ["https://evil.example/cb", "http://192.168.1.5:8000", "http://127.0.0.1",
                                      "http://127.0.0.1:notaport"])
def test_only_this_computer_may_receive_the_answer(with_id, monkeypatch, redirect):
    monkeypatch.setenv("TACOSORT_YAHOO_REDIRECT", redirect)
    with pytest.raises(BackendError, match="127.0.0.1"):
        auth.yahoo_begin()


def test_the_browser_hands_the_code_back(kr, with_id, monkeypatch):
    port = free_port()
    monkeypatch.setenv("TACOSORT_YAHOO_REDIRECT", f"http://127.0.0.1:{port}")
    signin = auth.yahoo_begin()
    assert not signin.needs_code
    got = {}
    waiter = threading.Thread(target=lambda: got.update(code=auth.yahoo_wait(signin, timeout=20)))
    waiter.start()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", "/?code=wrong&state=not-ours")
    assert conn.getresponse().status == 400                  # another program can't finish the sign-in
    conn.close()
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", f"/?code=from-yahoo&state={signin.state}")
    assert conn.getresponse().status == 200
    conn.close()
    waiter.join(20)
    assert got == {"code": "from-yahoo"} and signin.server is None

    with pytest.raises(BackendError, match="nothing to wait for"):
        auth.yahoo_wait(signin)


def test_a_sign_in_can_be_stopped_and_frees_its_port(with_id, monkeypatch):
    port = free_port()
    monkeypatch.setenv("TACOSORT_YAHOO_REDIRECT", f"http://127.0.0.1:{port}")
    first = auth.yahoo_begin()
    with pytest.raises(BackendError, match=f"port {port}"):
        auth.yahoo_begin()                                    # still waiting on that port
    auth.yahoo_cancel(first)
    auth.yahoo_cancel(first)                                  # twice is fine
    second = auth.yahoo_begin()
    auth.yahoo_cancel(second)


# ---- checking the mailbox, and leaving an app password alone when it fails --------------------------------
def test_a_failed_check_puts_the_app_password_back(kr, with_id, monkeypatch):
    kr.store[("tacosort", "account:ya")] = "the-app-password"
    FakeHTTP(monkeypatch, [(200, TOKENS)])
    monkeypatch.setattr(actions, "try_login", lambda acct: ("Yahoo said no.", 0))
    assert actions.finish_yahoo(yahoo(), auth.yahoo_begin(), "code") == ("Yahoo said no.", 0)
    assert kr.store == {("tacosort", "account:ya"): "the-app-password"}
    assert "ya" not in auth._token_cache

    FakeHTTP(monkeypatch, [(400, {"error": "invalid_grant"})])
    problem, _ = actions.finish_yahoo(yahoo(), auth.yahoo_begin(), "typo")
    assert "Sign in to Yahoo again" in problem and kr.store[("tacosort", "account:ya")] == "the-app-password"


def test_a_good_sign_in_is_kept_and_a_new_account_leaves_nothing_behind(kr, with_id, monkeypatch):
    FakeHTTP(monkeypatch, [(200, TOKENS)])
    monkeypatch.setattr(actions, "try_login", lambda acct: (None, 12))
    assert actions.finish_yahoo(yahoo(), auth.yahoo_begin(), "code") == (None, 12)
    assert kr.store == {("tacosort", "account:ya"): "refresh-1"}

    FakeHTTP(monkeypatch, [(200, TOKENS)])
    monkeypatch.setattr(actions, "try_login", lambda acct: ("No.", 0))
    actions.finish_yahoo(yahoo(id="new"), auth.yahoo_begin(), "code")
    assert ("tacosort", "account:new") not in kr.store


# ---- the mail server ------------------------------------------------------------------------------------
class BearerIMAP(FakeIMAP):
    def oauthbearer_login(self, identity, token):
        self._rec("oauthbearer_login", identity, token)


@pytest.mark.parametrize(("caps", "used"), [(("IMAP4REV1", "AUTH=PLAIN", "AUTH=OAUTHBEARER"), "oauthbearer_login"),
                                            (("IMAP4REV1", "AUTH=XOAUTH2", "AUTH=OAUTHBEARER"), "oauth2_login"),
                                            (("IMAP4REV1",), "oauth2_login")])
def test_the_login_uses_what_the_server_offers(caps, used):
    fake = BearerIMAP(caps)
    ImapBackend(yahoo(), client_factory=lambda *a, **k: fake, token_getter=lambda acct: "access-tok").connect()
    assert (used, "sam@yahoo.com", "access-tok") in fake.calls and "login" not in fake.names()


# ---- Yahoo's rule: mail of such an account goes to nobody else ---------------------------------------------
def test_mail_of_a_yahoo_signed_in_account_never_reaches_the_ai():
    class AI:
        def __init__(self):
            self.seen = []

        def classify_batch(self, msgs, categories=None):
            self.seen += [m.account for m in msgs]
            return [Decision("promotions", 0.99, "ai", "x") for _ in msgs]

    cfg = AppConfig(accounts=[yahoo(), AccountConfig(id="pw", email="old@yahoo.com", provider="yahoo")],
                    ai=AIConfig(enabled=True))
    msgs = []
    for account in ("ya", "pw"):
        m = make_message("noreply@unknown.example.com", "Hello", headers={"List-Unsubscribe": "<https://e.com/u>"})
        m.account = account
        msgs.append(m)
    ai = AI()
    out = Classifier(cfg, ai=ai).classify_many(msgs)
    assert ai.seen == ["pw"]
    assert out[0].keeps and out[1].category == "promotions"


# ---- the build adds the ID, the source never holds it -----------------------------------------------------
def load_build():
    spec = importlib.util.spec_from_file_location("tacosort_build", ROOT / "packaging" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_build_writes_the_keys_only_when_it_has_an_id(tmp_path):
    build = load_build()
    assert build.app_keys({}) == {} and build.app_keys({"TACOSORT_YAHOO_REDIRECT": "oob"}) == {}
    assert build.write_app_keys({}, [tmp_path]) == []
    keys = build.app_keys({"TACOSORT_YAHOO_CLIENT_ID": " abc'\"\\ ", "TACOSORT_YAHOO_REDIRECT": ""})
    assert keys == {"YAHOO_CLIENT_ID": "abc'\"\\"}
    (written,) = build.write_app_keys(keys, [tmp_path, tmp_path])
    spec = importlib.util.spec_from_file_location("written_keys", written)
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)                              # an awkward ID survives being written out
    assert made.YAHOO_CLIENT_ID == "abc'\"\\" and not hasattr(made, "YAHOO_REDIRECT")
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert "secrets.YAHOO_CLIENT_ID" in workflow


def test_the_self_check_says_whether_the_sign_in_is_on(tmp_path, monkeypatch):
    from tacosort import launch

    out = tmp_path / "smoke.txt"
    launch.smoke_test(str(out))
    assert "yahoo sign-in off" in out.read_text(encoding="utf-8")
    monkeypatch.setenv("TACOSORT_YAHOO_CLIENT_ID", "taco-client")
    launch.smoke_test(str(out))
    text = out.read_text(encoding="utf-8")
    assert "yahoo sign-in on" in text and "taco-client" not in text


# ---- the Add account window -------------------------------------------------------------------------------
def buttons(widget) -> list[str]:
    found = []
    for child in widget.winfo_children():
        if child.winfo_class() == "TButton":
            found.append(str(child.cget("text")))
        found += buttons(child)
    return found


@pytest.fixture
def window(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tacosort import app

    monkeypatch.setattr(app, "schedule_is_on", lambda: (False, "The background schedule is off."))
    monkeypatch.setattr(app, "phone_state", lambda path: (False, "The phone page is off.", ""))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    root.withdraw()
    path = tmp_path / "config.yaml"
    save_config(AppConfig(), path)
    yield app, app.App(root, path), path
    root.destroy()


def test_the_window_offers_yahoos_page_only_when_this_copy_has_it(window, monkeypatch):
    app, w, _path = window
    dlg = app.AddAccount(w)
    dlg.email.set("sam@yahoo.com")
    dlg._next()
    assert "Sign in with Yahoo" not in buttons(dlg.body) and "Check it and save" in buttons(dlg.body)

    monkeypatch.setenv("TACOSORT_YAHOO_CLIENT_ID", "taco-client")
    dlg._next()
    assert {"Sign in with Yahoo", "Use an app password instead"} <= set(buttons(dlg.body))
    dlg._choose_password()
    assert "Sign in with Yahoo" not in buttons(dlg.body) and "Check it and save" in buttons(dlg.body)
    dlg.email.set("sam@gmail.com")                            # other providers are untouched
    dlg._next()
    assert "Sign in with Yahoo" not in buttons(dlg.body)
    dlg._close()


def test_the_window_saves_a_yahoo_sign_in_without_the_id(window, monkeypatch, kr):
    app, w, path = window
    monkeypatch.setenv("TACOSORT_YAHOO_CLIENT_ID", "taco-client")
    opened = []
    monkeypatch.setattr(app.webbrowser, "open", opened.append)
    monkeypatch.setattr(app, "finish_yahoo", lambda acct, signin, code: (None, 7))
    monkeypatch.setattr(w.jobs, "start", lambda work, done: done(work(), None))
    dlg = app.AddAccount(w)
    dlg.email.set("sam@yahoo.com")
    dlg._next()
    dlg._yahoo_start()
    assert opened and opened[0].startswith("https://api.login.yahoo.com/")
    assert "Check it and save" in buttons(dlg.body)           # the step that asks for Yahoo's code
    dlg.code.set("abcd")
    dlg.save_button.invoke()
    saved = load_config(path).accounts
    assert [(a.email, a.auth, a.oauth_client_id) for a in saved] == [("sam@yahoo.com", "oauth2-yahoo", "")]
    assert "taco-client" not in path.read_text(encoding="utf-8") and "Connected!" in w.acct_note.get()



# ---- the command line -------------------------------------------------------------------------------------
def test_the_command_line_signs_in_with_a_pasted_code(kr, with_id, monkeypatch):
    from tacosort import cli

    said, opened, finished = [], [], []
    monkeypatch.setattr(cli, "say", lambda text="": said.append(text))
    monkeypatch.setattr(cli, "ask", lambda prompt, default="": "abcd")
    monkeypatch.setattr(auth, "_open_browser", opened.append)
    monkeypatch.setattr(actions, "finish_yahoo", lambda acct, signin, code: finished.append(code) or (None, 3))
    acct = yahoo(auth="password")
    assert cli._yahoo_login(acct) and acct.auth == "oauth2-yahoo"
    assert finished == ["abcd"] and opened[0].startswith("https://api.login.yahoo.com/")
    assert "taco-client" not in "\n".join(s for s in said if "https://" not in s)

    monkeypatch.setattr(actions, "finish_yahoo", lambda acct, signin, code: ("Yahoo said no.", 0))
    assert not cli._yahoo_login(acct) and any("Yahoo said no." in s for s in said)


def test_no_message_text_is_read_for_a_yahoo_signed_in_account():
    from tacosort.engine import run_once
    from tacosort.store import Store
    from tacosort.testing import FakeBackend

    asked = {}

    class Watching(FakeBackend):
        def fetch(self, folder, uids, with_snippet=False):
            asked[self.account_id] = with_snippet
            return super().fetch(folder, uids, with_snippet=with_snippet)

    accounts = [yahoo(), AccountConfig(id="pw", email="old@yahoo.com", provider="yahoo")]
    cfg = AppConfig(accounts=accounts, ai=AIConfig(enabled=True, send_snippet=True))
    backends = {}
    for acct in accounts:
        b = Watching(acct.id)
        b.add("INBOX", make_message("noreply@shop.example.com", "Your order has shipped"))
        backends[acct.id] = b
    run_once(cfg, Store(":memory:"), backends, dry_run=True, backlog=True, log=lambda line: None)
    assert asked == {"ya": False, "pw": True}

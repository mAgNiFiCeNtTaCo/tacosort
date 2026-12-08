"""Keys that belong to the official TacoSort downloads, kept out of the public source code.

Yahoo lets a mail program sign people in only after Yahoo has approved that program, and the approval
comes as a "client ID". TacoSort's own ID is not in this repository: `packaging/build.py` writes it into
`tacosort/_appkeys.py` (a file git ignores) when GitHub builds a release, from a repository secret. So:

- an official download carries the ID and offers "Sign in with Yahoo";
- a copy built or installed from the source has no ID, and the Yahoo sign-in stays switched off
  (app passwords work as before);
- someone with a Yahoo-approved ID of their own can set TACOSORT_YAHOO_CLIENT_ID (and, when their
  registration uses one, TACOSORT_YAHOO_REDIRECT) in the environment.

The ID is not a password: anyone determined can read it out of a built app. Keeping it out of the source
only stops it being copied by accident, into a fork for example. See docs/yahoo-oauth.md.
"""

from __future__ import annotations

import os

OOB = "oob"     # Yahoo shows a code on its own page and the person pastes it into TacoSort


def _built(name: str) -> str:
    try:
        from . import _appkeys  # written by the build; missing in a source checkout
    except ImportError:
        return ""
    return str(getattr(_appkeys, name, "") or "")


def yahoo_client_id() -> str:
    """TacoSort's Yahoo client ID, or "" when this copy has none (Yahoo sign-in is then off)."""
    return (os.environ.get("TACOSORT_YAHOO_CLIENT_ID") or _built("YAHOO_CLIENT_ID")).strip()


def yahoo_redirect() -> str:
    """Where Yahoo hands the sign-in back: "oob", or the http://127.0.0.1:<port> address registered
    with Yahoo for this client ID."""
    return (os.environ.get("TACOSORT_YAHOO_REDIRECT") or _built("YAHOO_REDIRECT")).strip() or OOB

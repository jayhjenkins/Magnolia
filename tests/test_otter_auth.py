"""otter_auth.py must degrade gracefully when the optional Playwright extra is
absent - the Doctor can route users here, and a raw ModuleNotFoundError traceback
is a dead end. Mirrors otter_sync.py's guarded-import pattern."""
import pytest

import otter_auth


def test_otter_auth_imports_without_playwright():
    # The module must import on a machine without the transcript extras (the
    # common case - they're not in the core install). The guarded import leaves
    # sync_playwright defined (possibly None), never raising at import time.
    assert hasattr(otter_auth, "sync_playwright")


def test_otter_auth_exits_with_install_hint_when_playwright_missing(monkeypatch, capsys):
    monkeypatch.setattr(otter_auth, "sync_playwright", None)
    with pytest.raises(SystemExit) as exc:
        otter_auth.main(["--playwright"])
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "requirements-transcript.txt" in err
    assert "playwright install" in err


# --- real-browser sign-in (reads the session from the user's own browser) ---

import http.cookiejar
import json


def _cookie(name, value, domain=".otter.ai", expires=2000000000):
    return http.cookiejar.Cookie(
        0, name, value, None, False, domain, True, domain.startswith("."),
        "/", True, True, expires, False, None, None, {"HttpOnly": None})


def _jar(*cookies):
    jar = http.cookiejar.CookieJar()
    for c in cookies:
        jar.set_cookie(c)
    return jar


def test_jar_to_storage_state_matches_playwright_shape():
    state = otter_auth.jar_to_storage_state(_jar(_cookie("sessionid", "abc"), _cookie("csrftoken", "t", expires=None)))
    assert state["origins"] == []
    by_name = {c["name"]: c for c in state["cookies"]}
    assert by_name["sessionid"] == {
        "name": "sessionid", "value": "abc", "domain": ".otter.ai", "path": "/",
        "expires": 2000000000, "httpOnly": True, "secure": True, "sameSite": "Lax"}
    assert by_name["csrftoken"]["expires"] == -1  # session cookie, Playwright convention


def test_harvest_returns_first_valid_jar(monkeypatch):
    stale, good = _jar(_cookie("csrftoken", "t")), _jar(_cookie("sessionid", "ok"))
    monkeypatch.setattr(otter_auth, "candidate_jars", lambda: [stale, good])
    monkeypatch.setattr(otter_auth, "session_is_valid", lambda jar: jar is good)
    assert otter_auth.harvest_browser_session() is good


def test_harvest_returns_none_when_no_browser_is_signed_in(monkeypatch):
    monkeypatch.setattr(otter_auth, "candidate_jars", lambda: [_jar(_cookie("csrftoken", "t"))])
    monkeypatch.setattr(otter_auth, "session_is_valid", lambda jar: False)
    assert otter_auth.harvest_browser_session() is None


def test_browser_login_saves_existing_session_without_opening_browser(monkeypatch, tmp_path):
    good = _jar(_cookie("sessionid", "ok"))
    opened = []
    monkeypatch.setattr(otter_auth, "SESSION_FILE", tmp_path / "session.json")
    monkeypatch.setattr(otter_auth, "harvest_browser_session", lambda: good)
    monkeypatch.setattr(otter_auth.platform_lib, "open_url", opened.append)
    assert otter_auth.browser_login(timeout=1, interval=0) is True
    assert opened == []
    saved = json.loads((tmp_path / "session.json").read_text())
    assert saved["cookies"][0]["name"] == "sessionid"


def test_browser_login_opens_login_page_then_polls_until_signed_in(monkeypatch, tmp_path):
    good = _jar(_cookie("sessionid", "ok"))
    results = iter([None, None, good])
    opened = []
    monkeypatch.setattr(otter_auth, "SESSION_FILE", tmp_path / "session.json")
    monkeypatch.setattr(otter_auth, "harvest_browser_session", lambda: next(results))
    monkeypatch.setattr(otter_auth.platform_lib, "open_url", opened.append)
    monkeypatch.setattr(otter_auth.time, "sleep", lambda s: None)
    assert otter_auth.browser_login(timeout=60, interval=1) is True
    assert opened == [otter_auth.LOGIN_URL]
    assert (tmp_path / "session.json").exists()


def test_browser_login_gives_up_after_timeout(monkeypatch, tmp_path):
    clock = iter(range(0, 1000, 10))
    monkeypatch.setattr(otter_auth, "SESSION_FILE", tmp_path / "session.json")
    monkeypatch.setattr(otter_auth, "harvest_browser_session", lambda: None)
    monkeypatch.setattr(otter_auth.platform_lib, "open_url", lambda url: None)
    monkeypatch.setattr(otter_auth.time, "sleep", lambda s: None)
    monkeypatch.setattr(otter_auth.time, "monotonic", lambda: next(clock))
    assert otter_auth.browser_login(timeout=30, interval=1) is False
    assert not (tmp_path / "session.json").exists()


def test_main_prefers_real_browser_and_skips_playwright(monkeypatch):
    monkeypatch.setattr(otter_auth, "browser_cookie3", object())
    monkeypatch.setattr(otter_auth, "browser_login", lambda **kw: True)
    monkeypatch.setattr(otter_auth, "playwright_login",
                        lambda: (_ for _ in ()).throw(AssertionError("should not run")))
    otter_auth.main([])


def test_main_falls_back_to_playwright_when_browser_login_times_out(monkeypatch):
    calls = []
    monkeypatch.setattr(otter_auth, "browser_cookie3", object())
    monkeypatch.setattr(otter_auth, "browser_login", lambda **kw: False)
    monkeypatch.setattr(otter_auth, "playwright_login", lambda: calls.append("pw"))
    otter_auth.main([])
    assert calls == ["pw"]


def test_main_playwright_flag_forces_old_flow(monkeypatch):
    calls = []
    monkeypatch.setattr(otter_auth, "browser_cookie3", object())
    monkeypatch.setattr(otter_auth, "browser_login",
                        lambda **kw: (_ for _ in ()).throw(AssertionError("should not run")))
    monkeypatch.setattr(otter_auth, "playwright_login", lambda: calls.append("pw"))
    otter_auth.main(["--playwright"])
    assert calls == ["pw"]


def test_main_uses_playwright_when_browser_cookie3_missing(monkeypatch):
    calls = []
    monkeypatch.setattr(otter_auth, "browser_cookie3", None)
    monkeypatch.setattr(otter_auth, "playwright_login", lambda: calls.append("pw"))
    otter_auth.main([])
    assert calls == ["pw"]

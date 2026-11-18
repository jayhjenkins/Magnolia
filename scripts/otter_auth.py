#!/usr/bin/env python3
"""
One-time (or periodic re-auth) script for the Otter.ai transcript feed.
Saves an Otter session for otter_sync.py to use.

Default flow - your own browser:
  1. If you're already signed into Otter in your browser, the session is read
     from it and saved. No window opens.
  2. Otherwise the Otter login page opens in your default browser (with your
     saved passwords and SSO). Sign in as usual; the session is detected and
     saved automatically - nothing to press.
  On macOS the first run asks Keychain for "Chrome Safe Storage" access so the
  browser's cookies can be read - choose "Always Allow".

Fallback - Playwright window (a clean test browser with no saved passwords):
  used when browser_cookie3 isn't installed, when sign-in isn't detected in
  time, or when forced with --playwright.

Session state is written to the profile transcript state dir
(profile/transcript/session.json), created if missing.

Run this when:
  - First-time setup
  - otter_sync.log shows "Session expired"
"""

import argparse
import glob
import json
import os
import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # optional transcript extra; absent unless the Otter feed is set up
    sync_playwright = None

try:
    import browser_cookie3
except ImportError:  # optional transcript extra; enables the real-browser flow
    browser_cookie3 = None

# ── Engine wiring ────────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platform_lib  # noqa: E402
import profile_lib  # noqa: E402

STATE_DIR = Path(profile_lib.transcript_state_dir())
SESSION_FILE = STATE_DIR / "session.json"

LOGIN_URL = "https://otter.ai/login"
OTTER_USER_URL = "https://otter.ai/forward/api/v1/user"
OTTER_DOMAIN = "otter.ai"
LOGIN_TIMEOUT = 300  # seconds to wait for sign-in in the real browser
POLL_INTERVAL = 5    # Chrome flushes cookies to disk lazily; poll rather than read once
REQUEST_TIMEOUT = 15


# ── Real-browser flow ──────────────────────────────────────────────────────────

def candidate_jars():
    """Otter cookie jars from every place a signed-in browser might hold them:
    each Chrome profile first, then any other browser browser_cookie3 knows."""
    jars = []
    root = platform_lib.chrome_user_data_dir()
    for pattern in ("*/Network/Cookies", "*/Cookies"):
        for cookie_file in sorted(glob.glob(os.path.join(root, pattern))):
            try:
                jars.append(browser_cookie3.chrome(cookie_file=cookie_file, domain_name=OTTER_DOMAIN))
            except Exception:  # locked DB, keychain denied, unreadable profile
                continue
    try:
        jars.append(browser_cookie3.load(domain_name=OTTER_DOMAIN))
    except Exception:
        pass
    return jars


def session_is_valid(jar) -> bool:
    import requests
    if not any(c.name == "sessionid" for c in jar):
        return False
    try:
        resp = requests.get(OTTER_USER_URL, cookies=jar, timeout=REQUEST_TIMEOUT)
        return resp.status_code == 200 and bool(resp.json().get("userid"))
    except Exception:
        return False


def harvest_browser_session():
    """Return the first browser cookie jar holding a live Otter session, else None."""
    for jar in candidate_jars():
        if session_is_valid(jar):
            return jar
    return None


def jar_to_storage_state(jar) -> dict:
    """Convert a cookie jar to Playwright storage_state shape (what otter_sync reads)."""
    cookies = []
    for c in jar:
        cookies.append({
            "name": c.name,
            "value": c.value,
            "domain": c.domain,
            "path": c.path or "/",
            "expires": int(c.expires) if c.expires else -1,
            "httpOnly": c.has_nonstandard_attr("HttpOnly"),
            "secure": bool(c.secure),
            "sameSite": "Lax",
        })
    return {"cookies": cookies, "origins": []}


def save_session(state: dict) -> None:
    SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
    SESSION_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.chmod(SESSION_FILE, 0o600)


def browser_login(timeout: int = LOGIN_TIMEOUT, interval: int = POLL_INTERVAL) -> bool:
    """Save the Otter session from the user's own browser. Returns True on success."""
    jar = harvest_browser_session()
    if jar is None:
        print("Opening the Otter login page in your browser...")
        print("Sign in as usual - this finishes on its own once you're in.")
        platform_lib.open_url(LOGIN_URL)
        deadline = time.monotonic() + timeout
        while jar is None and time.monotonic() < deadline:
            time.sleep(interval)
            jar = harvest_browser_session()
    else:
        print("Found an active Otter session in your browser.")
    if jar is None:
        return False
    save_session(jar_to_storage_state(jar))
    return True


# ── Playwright fallback ────────────────────────────────────────────────────────

def playwright_login() -> None:
    if sync_playwright is None:
        sys.stderr.write(
            "Playwright not installed - Otter sign-in is unavailable on this machine.\n"
            "The Otter transcript feed needs extra dependencies. Install them first:\n"
            "  pip install -r requirements-transcript.txt\n"
            "  python3 -m playwright install chromium\n"
            "Then re-run: python3 scripts/otter_auth.py\n"
            "(Or switch your transcript feed to Granola, which needs none of this.)\n")
        sys.exit(1)

    STATE_DIR.mkdir(parents=True, exist_ok=True)

    print("A test browser window will open (it has no saved passwords).")
    print("Sign in with Microsoft as you normally would.")
    print()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        page.goto(LOGIN_URL)

        print("Complete the Microsoft sign-in in the browser window.")
        print("When you can see your Otter home screen, come back here and press Enter.")
        input("  >>> Press Enter to save session and close browser: ")

        print("Saving session...")
        context.storage_state(path=str(SESSION_FILE))
        browser.close()

    os.chmod(SESSION_FILE, 0o600)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Sign in to Otter.ai for the transcript feed.")
    parser.add_argument("--playwright", action="store_true",
                        help="use a Playwright test-browser window instead of your own browser")
    args = parser.parse_args(argv)

    print("=" * 60)
    print("Otter.ai - sign in")
    print("=" * 60)
    print()

    if not args.playwright and browser_cookie3 is not None:
        if browser_login():
            print(f"\nSession saved to: {SESSION_FILE}")
            print("You're all set.")
            return
        print("\nSign-in wasn't detected in your browser in time - "
              "falling back to a test browser window.\n")
    playwright_login()
    print(f"\nSession saved to: {SESSION_FILE}")
    print("You're all set. Run otter_sync.py to test:")
    print("  python3 scripts/otter_sync.py")


if __name__ == "__main__":
    main()

import sys
import types

import platform_lib


def test_os_kind_known(monkeypatch):
    monkeypatch.setattr(platform_lib.platform, "system", lambda: "Darwin")
    assert platform_lib.os_kind() == "darwin"
    monkeypatch.setattr(platform_lib.platform, "system", lambda: "Windows")
    assert platform_lib.os_kind() == "windows"
    monkeypatch.setattr(platform_lib.platform, "system", lambda: "Linux")
    assert platform_lib.os_kind() == "linux"


def test_open_url_cmd_per_os(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.open_url_cmd("http://x") == ["open", "http://x"]
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.open_url_cmd("http://x") == ["cmd", "/c", "start", "", "http://x"]
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "linux")
    assert platform_lib.open_url_cmd("http://x") == ["xdg-open", "http://x"]


def test_package_install_cmd_per_os(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.package_install_cmd("pandoc") == ["brew", "install", "pandoc"]
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "linux")
    assert platform_lib.package_install_cmd("pandoc") == ["brew", "install", "pandoc"]
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.package_install_cmd("pandoc") == ["winget", "install", "--id", "pandoc", "-e"]
    # documented no-equivalent package → None (unsupported-on-this-OS signal, not a broken command)
    assert platform_lib.package_install_cmd("fswatch") is None


def test_launch_agents_dir(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.launch_agents_dir().endswith("/Library/LaunchAgents")
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.launch_agents_dir() is None  # Task Scheduler has no dir


def test_headless_claude_env_strips_claude_vars():
    base = {"CLAUDE_CODE_X": "1", "CMUX_CLAUDE_Y": "1", "PATH": "/usr/bin", "HOME": "/h"}
    env = platform_lib.headless_claude_env(base=base)
    assert not any(k.startswith(("CLAUDE", "CMUX_CLAUDE")) for k in env)
    assert "HOME" in env


def test_headless_claude_env_keeps_windows_path_untouched(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    base = {"PATH": r"C:\Windows;C:\tools"}
    env = platform_lib.headless_claude_env(base=base)
    assert env["PATH"] == r"C:\Windows;C:\tools"


def test_resolve_claude_uses_which(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n, path=None: "/found/claude")
    assert platform_lib.resolve_claude() == "/found/claude"


def test_resolve_claude_falls_back_to_bare_name(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n, path=None: None)
    monkeypatch.setattr(platform_lib.os.path, "isfile", lambda p: False)
    assert platform_lib.resolve_claude() == "claude"


def test_process_group_kwargs_per_os(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert "creationflags" in platform_lib.process_group_kwargs()
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.process_group_kwargs() == {"start_new_session": True}


# ─── file-lock seam (cross-platform replacement for fcntl) ──────────────────

def test_lock_unlock_roundtrip(tmp_path):
    p = tmp_path / "counter"
    p.write_text("0")
    with open(p, "r+") as fd:
        assert platform_lib.lock(fd) is True
        platform_lib.unlock(fd)  # must not raise


def test_lock_nonblocking_returns_false_when_held(tmp_path):
    p = tmp_path / "lockfile"
    p.write_text("")
    fd1 = open(p, "w")
    fd2 = open(p, "w")
    try:
        assert platform_lib.lock(fd1, blocking=False) is True
        assert platform_lib.lock(fd2, blocking=False) is False
    finally:
        platform_lib.unlock(fd1)
        fd1.close()
        fd2.close()


def test_unlock_never_raises_when_nothing_held(tmp_path):
    p = tmp_path / "f"
    p.write_text("x")
    with open(p, "r+") as fd:
        platform_lib.unlock(fd)  # no lock held → silent


def _fake_msvcrt(locking):
    return types.SimpleNamespace(LK_LOCK=1, LK_NBLCK=2, LK_UNLCK=0, locking=locking)


def test_lock_windows_uses_msvcrt(monkeypatch, tmp_path):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    calls = []
    fake = _fake_msvcrt(lambda fileno, mode, n: calls.append((mode, n)))
    monkeypatch.setitem(sys.modules, "msvcrt", fake)
    p = tmp_path / "f"
    p.write_text("0")
    with open(p, "r+") as fd:
        assert platform_lib.lock(fd) is True
        assert calls[0] == (fake.LK_LOCK, 1)
        platform_lib.unlock(fd)
        assert calls[-1] == (fake.LK_UNLCK, 1)


def test_lock_windows_nonblocking_contention_returns_false(monkeypatch, tmp_path):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")

    def boom(fileno, mode, n):
        raise OSError("already locked")

    monkeypatch.setitem(sys.modules, "msvcrt", _fake_msvcrt(boom))
    p = tmp_path / "f"
    p.write_text("0")
    with open(p, "r+") as fd:
        assert platform_lib.lock(fd, blocking=False) is False


# ─── resolve_tool + open_file_cmd seams ─────────────────────────────────────

def test_resolve_tool_found(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n: "/usr/bin/qmd")
    assert platform_lib.resolve_tool("qmd") == "/usr/bin/qmd"


def test_resolve_tool_missing_returns_none(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n: None)
    monkeypatch.setattr(platform_lib.os.path, "isfile", lambda p: False)
    assert platform_lib.resolve_tool("qmd") is None


def test_open_file_cmd_darwin(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.open_file_cmd("/x/y.docx") == ["open", "/x/y.docx"]


def test_open_file_cmd_windows(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.open_file_cmd("C:/x/y.docx") == ["cmd", "/c", "start", "", "C:/x/y.docx"]


def test_open_file_cmd_linux(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "linux")
    assert platform_lib.open_file_cmd("/x/y.docx") == ["xdg-open", "/x/y.docx"]


# ─── file-move seam (cross-platform replacement for shutil.move) ──────────────

def test_move_file_renames_within_tree(tmp_path):
    src = tmp_path / "source.txt"
    dst = tmp_path / "destination.txt"
    src.write_text("content here")

    platform_lib.move_file(str(src), str(dst))

    assert not src.exists()
    assert dst.exists()
    assert dst.read_text() == "content here"


def test_move_file_creates_parent_dir(tmp_path):
    src = tmp_path / "src.txt"
    dst = tmp_path / "subdir1" / "subdir2" / "dst.txt"
    src.write_text("nested content")

    platform_lib.move_file(str(src), str(dst))

    assert not src.exists()
    assert dst.exists()
    assert dst.read_text() == "nested content"
    assert dst.parent.exists()


# ─── resolve_codex seam ───────────────────────────────────────────────────────

def test_resolve_codex_uses_which(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n, path=None: "/found/codex")
    assert platform_lib.resolve_codex() == "/found/codex"


def test_resolve_codex_returns_none_when_absent(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n, path=None: None)
    monkeypatch.setattr(platform_lib.os.path, "isfile", lambda p: False)
    assert platform_lib.resolve_codex() is None


# ─── headless_codex_env ───────────────────────────────────────────────────────

def test_headless_codex_env_strips_codex_vars():
    base = {"CODEX_SESSION": "x", "CODEX_THREAD": "y", "PATH": "/usr/bin", "HOME": "/h"}
    env = platform_lib.headless_codex_env(base=base)
    assert not any(k.startswith("CODEX") for k in env)
    assert "HOME" in env


def test_headless_codex_env_keeps_other_vars():
    base = {"FOO": "bar", "CLAUDE_X": "keep", "PATH": "/usr/bin"}
    env = platform_lib.headless_codex_env(base=base)
    assert env["FOO"] == "bar"
    # CLAUDE vars are NOT stripped by the codex env helper
    assert env["CLAUDE_X"] == "keep"


# ─── resolve_harness_binary ──────────────────────────────────────────────────

def test_resolve_harness_binary_claude(monkeypatch):
    monkeypatch.setattr(platform_lib, "resolve_claude", lambda path=None: "/bin/claude")
    result = platform_lib.resolve_harness_binary("claude")
    assert result == "/bin/claude"


def test_resolve_harness_binary_codex(monkeypatch):
    monkeypatch.setattr(platform_lib, "resolve_codex", lambda path=None: "/bin/codex")
    result = platform_lib.resolve_harness_binary("codex")
    assert result == "/bin/codex"


def test_resolve_harness_binary_codex_falls_back(monkeypatch):
    monkeypatch.setattr(platform_lib, "resolve_codex", lambda path=None: None)
    result = platform_lib.resolve_harness_binary("codex")
    assert result == "codex"


# ─── headless_harness_env ─────────────────────────────────────────────────────

def test_headless_harness_env_claude(monkeypatch):
    base = {"CLAUDE_X": "strip", "FOO": "keep", "PATH": "/usr/bin"}
    env = platform_lib.headless_harness_env("claude", base=base)
    # Delegates to headless_claude_env -> strips CLAUDE vars
    assert "CLAUDE_X" not in env
    assert env["FOO"] == "keep"


def test_headless_harness_env_codex(monkeypatch):
    base = {"CODEX_X": "strip", "FOO": "keep", "PATH": "/usr/bin"}
    env = platform_lib.headless_harness_env("codex", base=base)
    # Delegates to headless_codex_env -> strips CODEX vars
    assert "CODEX_X" not in env
    assert env["FOO"] == "keep"


# --- reveal_file_cmd: show a file selected in the OS file manager ---

def test_reveal_file_cmd_darwin(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.reveal_file_cmd("/x/y.html") == ["open", "-R", "/x/y.html"]


def test_reveal_file_cmd_windows(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.reveal_file_cmd("C:\\x\\y.html") == ["explorer", "/select,C:\\x\\y.html"]


def test_reveal_file_cmd_linux_opens_parent(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "linux")
    assert platform_lib.reveal_file_cmd("/x/y.html") == ["xdg-open", "/x"]


def test_detached_popen_kwargs_posix_unchanged(monkeypatch):
    # macOS/Linux behavior stays exactly as before: no extra Popen kwargs.
    for kind in ("darwin", "linux"):
        monkeypatch.setattr(platform_lib, "os_kind", lambda k=kind: k)
        assert platform_lib.detached_popen_kwargs() == {}
        assert platform_lib.detached_popen_kwargs(breakaway=True) == {}


def test_detached_popen_kwargs_windows_flags(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    flags = platform_lib.detached_popen_kwargs()["creationflags"]
    assert flags & 0x00000200          # CREATE_NEW_PROCESS_GROUP
    assert flags & 0x08000000          # CREATE_NO_WINDOW (own hidden console)
    assert not flags & 0x00000008      # not DETACHED_PROCESS (grandchildren would pop windows)
    assert not flags & 0x01000000
    assert platform_lib.detached_popen_kwargs(breakaway=True)["creationflags"] & 0x01000000


def test_popen_detached_windows_falls_back_without_breakaway(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    calls = []

    def fake_popen(cmd, **kw):
        calls.append(kw["creationflags"])
        if kw["creationflags"] & 0x01000000:
            raise PermissionError("[WinError 5] Access is denied")  # job forbids breakaway
        return "proc"

    monkeypatch.setattr(platform_lib.subprocess, "Popen", fake_popen)
    assert platform_lib.popen_detached(["x"], cwd="/") == "proc"
    assert len(calls) == 2 and not calls[1] & 0x01000000


def test_popen_detached_posix_is_plain_popen(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    seen = {}
    monkeypatch.setattr(platform_lib.subprocess, "Popen",
                        lambda cmd, **kw: seen.update(cmd=cmd, kw=kw) or "proc")
    assert platform_lib.popen_detached(["x"], cwd="/tmp") == "proc"
    assert seen["kw"] == {"cwd": "/tmp"}


# --- text_kwargs: decode child output as UTF-8, never the locale (cp1252) ---

def test_text_kwargs_decode_utf8_not_locale():
    assert platform_lib.text_kwargs() == {"text": True, "encoding": "utf-8",
                                          "errors": "replace"}


def test_text_kwargs_roundtrip_non_cp1252_text():
    # Curly quotes, an em dash, CJK and an emoji. Their UTF-8 bytes include
    # 0x81/0x8d/0x9d, which cp1252 cannot decode (UnicodeDecodeError on Windows).
    import subprocess
    s = "\u201ccurly\u201d \u2014 \u65e5\u672c \U0001f600"
    code = "import sys; sys.stdout.buffer.write(%r.encode('utf-8'))" % s
    out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                         **platform_lib.text_kwargs())
    assert out.stdout == s


def test_text_kwargs_replaces_invalid_bytes_instead_of_raising():
    import subprocess
    code = "import sys; sys.stdout.buffer.write(b'ok \\x81\\x8d\\xff end')"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                         **platform_lib.text_kwargs())
    assert out.stdout.startswith("ok ") and out.stdout.endswith(" end")


def test_is_cmd_shim():
    assert platform_lib.is_cmd_shim(r"C:\Users\x\AppData\Roaming\npm\claude.cmd")
    assert platform_lib.is_cmd_shim("C:/npm/CLAUDE.BAT")
    assert not platform_lib.is_cmd_shim(r"C:\Program Files\claude\claude.exe")
    assert not platform_lib.is_cmd_shim("/opt/homebrew/bin/claude")
    assert not platform_lib.is_cmd_shim(None)


# --- qmd resolution + foreground (stdio passthrough) launch seams ---

def test_resolve_qmd_darwin_plain_binary(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n: "/opt/homebrew/bin/" + n)
    assert platform_lib.resolve_qmd() == "/opt/homebrew/bin/qmd"


def test_resolve_qmd_windows_finds_npm_cmd_shim(monkeypatch):
    # shutil.which honors PATHEXT on Windows, so `qmd` resolves to npm's qmd.cmd.
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    shim = r"C:\Users\Pat Doe\AppData\Roaming\npm\qmd.CMD"
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n: shim)
    assert platform_lib.resolve_qmd() == shim
    assert platform_lib.is_cmd_shim(platform_lib.resolve_qmd())


def test_resolve_qmd_missing_returns_none(monkeypatch):
    monkeypatch.setattr(platform_lib.shutil, "which", lambda n: None)
    monkeypatch.setattr(platform_lib.os.path, "isfile", lambda p: False)
    assert platform_lib.resolve_qmd() is None


def test_foreground_cmd_posix_is_plain_argv(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.foreground_cmd("/opt/homebrew/bin/qmd", ["mcp"]) == [
        "/opt/homebrew/bin/qmd", "mcp"]


def test_foreground_cmd_windows_exe_is_plain_argv(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.foreground_cmd(r"C:\tools\qmd.exe", ["mcp"]) == [
        r"C:\tools\qmd.exe", "mcp"]


def test_foreground_cmd_windows_cmd_shim_goes_through_comspec(monkeypatch):
    # A .cmd can't be CreateProcess'd directly; it runs under cmd.exe. Built as an
    # explicit command line (cmd /d /s /c ""<shim>" args") - never shell=True and
    # never list2cmdline, whose \" escaping cmd.exe does not understand.
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    monkeypatch.setenv("COMSPEC", r"C:\Windows\system32\cmd.exe")
    shim = r"C:\Users\Pat Doe\AppData\Roaming\npm\qmd.cmd"
    cmd = platform_lib.foreground_cmd(shim, ["mcp", "--index", "my index"])
    assert cmd == ('"C:\\Windows\\system32\\cmd.exe" /d /s /c '
                   '""C:\\Users\\Pat Doe\\AppData\\Roaming\\npm\\qmd.cmd" mcp --index "my index""')


def test_foreground_cmd_windows_shim_default_comspec(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    monkeypatch.delenv("COMSPEC", raising=False)
    cmd = platform_lib.foreground_cmd(r"C:\npm\qmd.cmd", ["mcp"])
    assert cmd == '"cmd.exe" /d /s /c ""C:\\npm\\qmd.cmd" mcp"'


def test_foreground_cmd_windows_shim_rejects_cmd_expansion_chars(monkeypatch):
    import pytest
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    for bad in ['a"b', "%PATH%", "x!y", "a\nb"]:
        with pytest.raises(ValueError):
            platform_lib.foreground_cmd(r"C:\npm\qmd.cmd", ["mcp", bad])


def test_run_foreground_posix_execs_in_place(monkeypatch):
    # POSIX: exec replaces the launcher, so the client's signals, stdio and exit
    # code reach qmd directly with no relay in between.
    import pytest
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    seen = {}

    def fake_execv(path, argv):
        seen["path"], seen["argv"] = path, argv
        raise SystemExit(0)

    monkeypatch.setattr(platform_lib.os, "execv", fake_execv)
    with pytest.raises(SystemExit):
        platform_lib.run_foreground(["/opt/homebrew/bin/qmd", "mcp"])
    assert seen == {"path": "/opt/homebrew/bin/qmd",
                    "argv": ["/opt/homebrew/bin/qmd", "mcp"]}


def test_run_foreground_windows_inherits_stdio_and_returns_rc(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    jobbed = []
    monkeypatch.setattr(platform_lib, "_kill_children_with_parent", lambda: jobbed.append(1))
    seen = {}

    class FakeProc:
        def __init__(self, cmd, **kw):
            seen["cmd"], seen["kw"] = cmd, kw

        def wait(self):
            return 3

    monkeypatch.setattr(platform_lib.subprocess, "Popen", FakeProc)
    assert platform_lib.run_foreground("CMDLINE") == 3
    assert jobbed == [1]                  # child tree dies with the launcher
    assert seen["cmd"] == "CMDLINE"
    # stdio inherited (binary-safe: Python never touches the MCP stream), no shell
    for k in ("stdin", "stdout", "stderr", "shell", "text", "encoding"):
        assert not seen["kw"].get(k)


def test_kill_children_with_parent_is_noop_off_windows(monkeypatch):
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib._kill_children_with_parent() is False


def test_chrome_user_data_dir_per_os(monkeypatch):
    import os
    monkeypatch.setenv("LOCALAPPDATA", os.path.join("C:", "Users", "u", "AppData", "Local"))
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "darwin")
    assert platform_lib.chrome_user_data_dir().endswith(
        os.path.join("Library", "Application Support", "Google", "Chrome"))
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "windows")
    assert platform_lib.chrome_user_data_dir().endswith(
        os.path.join("Google", "Chrome", "User Data"))
    monkeypatch.setattr(platform_lib, "os_kind", lambda: "linux")
    assert platform_lib.chrome_user_data_dir().endswith(os.path.join(".config", "google-chrome"))

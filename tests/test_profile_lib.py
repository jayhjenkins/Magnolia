import os
import pytest
import profile_lib


def test_profile_dir_prefers_live_profile(profile_root):
    assert profile_lib.profile_dir(root=profile_root).endswith("/profile")


def test_profile_dir_falls_back_to_example(tmp_path):
    # No profile/ dir, but a profile.example/ exists
    (tmp_path / "profile.example").mkdir()
    assert profile_lib.profile_dir(root=str(tmp_path)).endswith("/profile.example")


def test_raw_loaders_return_dicts(profile_root):
    assert profile_lib.profile(root=profile_root)["display_name"] == "Test User"
    assert profile_lib.integrations(root=profile_root)["project_management"]["provider"] == "jira"
    assert profile_lib.config(root=profile_root)["models"]["judge"] == "opus"


def test_missing_file_returns_empty_dict(tmp_path):
    (tmp_path / "profile").mkdir()
    assert profile_lib.profile(root=str(tmp_path)) == {}


def test_identity_accessors(profile_root):
    assert profile_lib.display_name(root=profile_root) == "Test User"
    assert profile_lib.email(root=profile_root) == "test@example.com"
    assert profile_lib.company(root=profile_root) == "Acme"
    assert profile_lib.persona(root=profile_root) == "pm"


def test_eos_sheet_none_when_unconfigured(profile_root):
    # No eos block in the seeded profile -> sheet-watch sees no locator (blind).
    assert profile_lib.eos_sheet(root=profile_root) is None


def test_eos_sheet_returns_configured_locator(tmp_path):
    import textwrap
    prof = tmp_path / "profile"
    prof.mkdir()
    (prof / "integrations.yaml").write_text(textwrap.dedent("""\
        eos:
          sheet: "sharepoint:PM-OS/EOS/scorecard.xlsx"
    """))
    assert profile_lib.eos_sheet(root=str(tmp_path)) == "sharepoint:PM-OS/EOS/scorecard.xlsx"


def test_identity_fallbacks_when_absent(tmp_path):
    (tmp_path / "profile").mkdir()
    assert profile_lib.display_name(root=str(tmp_path)) == "Operator"
    assert profile_lib.persona(root=str(tmp_path)) == "pm"


def test_integration_and_provider(profile_root):
    assert profile_lib.provider("transcript", root=profile_root) == "granola"
    assert profile_lib.provider("calendar", root=profile_root) == "m365"
    assert profile_lib.provider("nonexistent", root=profile_root) == "none"


def test_jira_config_when_jira(profile_root):
    jc = profile_lib.jira_config(root=profile_root)
    assert jc["cloud_id"] == "acme.atlassian.net"
    assert jc["project_key"] == "ACM"
    assert jc["default_assignee"] == "acct-123"


def test_jira_config_empty_when_not_jira(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "project_management:\n  provider: asana\n"
    )
    assert profile_lib.jira_config(root=str(tmp_path)) == {}


def test_model_accessor(profile_root):
    assert profile_lib.model("judge", root=profile_root) == "opus"
    assert profile_lib.model("missing", default="x", root=profile_root) == "x"


def test_voice_text_concatenates_channels(profile_root):
    txt = profile_lib.voice_text(root=profile_root)
    assert "Teams voice" in txt
    assert "Email voice" in txt


def test_voice_text_single_channel(profile_root):
    assert "Teams voice" in profile_lib.voice_text("teams", root=profile_root)
    assert "Email voice" not in profile_lib.voice_text("teams", root=profile_root)


def test_voice_text_falls_back_to_example(tmp_path):
    # Only profile.example/ exists (no live profile/) -> voice still resolves.
    ex = tmp_path / "profile.example" / "voice"
    ex.mkdir(parents=True)
    (ex / "teams.md").write_text("# Example teams voice\n")
    (ex / "email.md").write_text("# Example email voice\n")
    txt = profile_lib.voice_text(root=str(tmp_path))
    assert "Example teams voice" in txt
    assert "Example email voice" in txt


def test_loader_handles_comments_only_file(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "profile.yaml").write_text("# only a comment, no keys\n")
    assert profile_lib.profile(root=str(tmp_path)) == {}
    assert profile_lib.display_name(root=str(tmp_path)) == "Operator"


def test_provider_handles_null_value(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("project_management:\n")
    assert profile_lib.provider("project_management", root=str(tmp_path)) == "none"
    assert profile_lib.jira_config(root=str(tmp_path)) == {}


def test_server_port_default(tmp_path):
    (tmp_path / "profile").mkdir()
    assert profile_lib.server_port(root=str(tmp_path)) == 8742


def test_server_port_from_config(profile_root):
    # profile_root fixture defines a server block with port 8755
    assert profile_lib.server_port(root=profile_root) == 8755


def test_configured_server_port_none_when_unset(tmp_path):
    # No server.port in config -> None (distinct from server_port()'s 8742 default)
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("models:\n  judge: x\n")
    assert profile_lib.configured_server_port(root=str(tmp_path)) is None


def test_configured_server_port_returns_int(profile_root):
    # fixture config has server.port: 8755
    assert profile_lib.configured_server_port(root=profile_root) == 8755
    assert isinstance(profile_lib.configured_server_port(root=profile_root), int)


def test_configured_server_port_ignores_example_fallback(tmp_path):
    # Regression: with NO live profile/, profile_dir() falls back to the shipped
    # profile.example/ (which ships server.port: 8742). configured_server_port
    # must NOT treat that template port as an explicit operator choice, or a fresh
    # install would skip the launcher's auto-free-port hunt and collide on 8742.
    (tmp_path / "profile.example").mkdir()
    (tmp_path / "profile.example" / "config.yaml").write_text("server:\n  port: 8742\n")
    # no live profile/ dir on purpose
    assert profile_lib.configured_server_port(root=str(tmp_path)) is None


def test_set_server_port_writes_config(profile_root):
    profile_lib.set_server_port(8761, root=profile_root)
    assert profile_lib.configured_server_port(root=profile_root) == 8761
    # sibling server keys / other top-level keys preserved
    assert profile_lib.config(root=profile_root)["active_skill_packs"] == ["core", "pm"]


def test_set_server_port_creates_live_profile_dir(tmp_path):
    # No live profile/ dir exists yet; set_server_port must create it and write
    # there, never falling back to profile.example.
    root = str(tmp_path)
    assert not (tmp_path / "profile").exists()
    profile_lib.set_server_port(8762, root=root)
    assert (tmp_path / "profile" / "config.yaml").exists()
    assert profile_lib.configured_server_port(root=root) == 8762


def test_set_server_port_does_not_touch_example(tmp_path):
    # A tracked profile.example/config.yaml must stay untouched (the footgun).
    root = str(tmp_path)
    ex = tmp_path / "profile.example"
    ex.mkdir()
    (ex / "config.yaml").write_text("server:\n  port: 8742\n")
    before = (ex / "config.yaml").read_text()
    profile_lib.set_server_port(8799, root=root)
    assert (ex / "config.yaml").read_text() == before
    # the write landed in the live profile/ instead
    assert profile_lib.configured_server_port(root=root) == 8799


def test_transcript_config_defaults(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: otter\n")
    tc = profile_lib.transcript_config(root=str(tmp_path))
    assert tc["provider"] == "otter"
    assert tc["target"] == "datasets/meetings/"  # default applied


def test_transcript_dir_under_profile(tmp_path):
    (tmp_path / "profile").mkdir()
    d = profile_lib.transcript_state_dir(root=str(tmp_path))
    assert d.endswith("/profile/transcript")


def test_doc_sync_config_from_integrations(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "doc_sync:\n"
        "  onedrive_root: \"~/Library/CloudStorage/OneDrive-Acme\"\n"
        "  sharepoint_site: \"PM-OS\"\n"
        "  enabled: true\n"
    )
    dc = profile_lib.doc_sync_config(root=str(tmp_path))
    assert dc["sharepoint_site"] == "PM-OS"
    assert dc["enabled"] is True


def test_doc_sync_config_defaults_disabled(tmp_path):
    (tmp_path / "profile").mkdir()
    assert profile_lib.doc_sync_config(root=str(tmp_path))["enabled"] is False


def test_pendo_config_reads_from_profile(profile_root):
    import profile_lib
    p = os.path.join(profile_root, "profile", "integrations.yaml")
    with open(p, "a") as f:
        f.write("analytics:\n  pendo:\n    provider: pendo\n"
                "    subscription_id: '123'\n    app_ids: {web: 'a1'}\n")
    cfg = profile_lib.pendo_config(root=profile_root)
    assert cfg["subscription_id"] == "123"
    assert cfg["app_ids"]["web"] == "a1"


def test_databricks_config_defaults_empty(profile_root):
    import profile_lib
    cfg = profile_lib.databricks_config(root=profile_root)
    assert cfg["catalog"] == ""
    assert cfg["sources"] == {}


# --- Write helpers (Phase 6, Task 4.1) ---


def test_write_identity_roundtrips(profile_root):
    profile_lib.write_identity({"display_name": "Jay", "email": "jay@v.com",
                                "company": "Vantaca", "timezone": "America/Chicago"},
                               root=profile_root)
    p = profile_lib.profile(root=profile_root)
    assert p["display_name"] == "Jay" and p["company"] == "Vantaca"
    assert p["timezone"] == "America/Chicago"
    assert p["persona"] == "pm"           # untouched field preserved


def test_write_voice_per_channel(profile_root):
    profile_lib.write_voice("teams", "tight and lowercase", root=profile_root)
    assert "tight and lowercase" in profile_lib.voice_text("teams", root=profile_root)
    assert "Warm" in profile_lib.voice_text("email", root=profile_root)   # other channel untouched


def test_set_integration_provider(profile_root):
    profile_lib.set_integration_provider("transcript", "otter", root=profile_root)
    assert profile_lib.provider("transcript", root=profile_root) == "otter"
    # other categories untouched
    assert profile_lib.provider("project_management", root=profile_root) == "jira"


def test_set_active_packs(profile_root):
    profile_lib.set_active_packs(["core", "exec"], root=profile_root)
    assert profile_lib.config(root=profile_root)["active_skill_packs"] == ["core", "exec"]


def test_set_cost_posture(profile_root):
    profile_lib.set_cost_posture("high", root=profile_root)
    assert profile_lib.config(root=profile_root)["models"]["cost_posture"] == "high"
    # sibling model keys preserved
    assert profile_lib.config(root=profile_root)["models"]["judge"] == "opus"


def test_write_preserves_yaml_comments(profile_root):
    # round-trip writer must keep the helpful comments in the file.
    # The fixture's config.yaml has no comment, so seed one first, then prove
    # it survives an unrelated write (set_cost_posture mutates a different key).
    cfg_path = os.path.join(profile_lib.profile_dir(root=profile_root), "config.yaml")
    with open(cfg_path) as f:
        original = f.read()
    with open(cfg_path, "w") as f:
        f.write("# cost_posture controls model spend\n" + original)

    profile_lib.set_cost_posture("low", root=profile_root)

    with open(cfg_path) as f:
        text = f.read()
    assert "# cost_posture controls model spend" in text  # comment survived the write
    assert "#" in text   # at least one comment survived the write


@pytest.mark.parametrize("tier,posture,expected", [
    ("light",    "low",      "haiku"),
    ("light",    "balanced", "haiku"),
    ("light",    "high",     "sonnet"),
    ("standard", "low",      "haiku"),
    ("standard", "balanced", "sonnet"),
    ("standard", "high",     "opus"),
    ("deep",     "low",      "sonnet"),
    ("deep",     "balanced", "opus"),
    ("deep",     "high",     "opus"),
])
def test_resolve_model_matrix(tier, posture, expected):
    assert profile_lib.resolve_model(tier, posture=posture) == expected


def test_resolve_model_override_by_model_id_wins():
    assert profile_lib.resolve_model("light", posture="low",
                                     task_override="opus") == "opus"


def test_resolve_model_override_by_tier_name_wins():
    assert profile_lib.resolve_model("light", posture="low", task_override="deep") == "opus"


def test_resolve_model_defaults_tier_standard_and_posture_balanced():
    # Pin posture explicitly — resolve_model(None) with posture=None reads the
    # LIVE profile/config.yaml cost_posture (gitignored, per-machine), so an
    # implicit call is env-coupled and fails wherever the operator set a non-
    # balanced posture. We assert the default-tier mapping, not the machine's
    # posture.
    assert profile_lib.resolve_model(None, posture="balanced") == "sonnet"
    assert profile_lib.resolve_model("bogus", posture="bogus") == "sonnet"


def test_resolve_model_reads_posture_from_config(profile_root):
    # profile_root config has cost_posture: balanced -> deep worker => opus
    assert profile_lib.resolve_model("deep", root=profile_root) == "opus"


def test_resolve_model_override_arbitrary_model_id_passthrough():
    # A non-tier override string is returned verbatim (raw model id wins).
    assert profile_lib.resolve_model("light", posture="low",
                                     task_override="some-future-model") == "some-future-model"


def test_cost_posture_reads_and_defaults(profile_root, tmp_path):
    assert profile_lib.cost_posture(root=profile_root) == "balanced"   # from fixture config
    # missing config -> default 'balanced'
    assert profile_lib.cost_posture(root=str(tmp_path)) == "balanced"


# --- Harness config (multi-harness support) ---


def test_harness_defaults_to_claude(tmp_path):
    # No harness key in config -> "claude"
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("models:\n  judge: opus\n")
    assert profile_lib.harness(root=str(tmp_path)) == "claude"


def test_harness_returns_configured_value(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: codex\n")
    assert profile_lib.harness(root=str(tmp_path)) == "codex"


def test_set_harness_round_trips(profile_root):
    profile_lib.set_harness("codex", root=profile_root)
    assert profile_lib.harness(root=profile_root) == "codex"
    # siblings preserved
    assert profile_lib.config(root=profile_root)["active_skill_packs"] == ["core", "pm"]


def test_resolve_model_uses_codex_map(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: codex\n")
    assert profile_lib.resolve_model("standard", posture="balanced",
                                     root=str(tmp_path)) == "gpt-5.6-terra"


def test_resolve_model_uses_codex_map_deep(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: codex\n")
    assert profile_lib.resolve_model("deep", posture="balanced",
                                     root=str(tmp_path)) == "gpt-5.6-sol"


def test_resolve_model_claude_unchanged(tmp_path):
    # Regression guard: claude harness still uses the original tier map
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: claude\n")
    assert profile_lib.resolve_model("standard", posture="balanced",
                                     root=str(tmp_path)) == "sonnet"


def test_resolve_model_tier_override_with_codex(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: codex\n")
    assert profile_lib.resolve_model("light", posture="low",
                                     task_override="deep",
                                     root=str(tmp_path)) == "gpt-5.6-sol"


def test_resolve_model_explicit_model_id_passthrough_with_codex(tmp_path):
    # An explicit model ID is returned verbatim regardless of harness
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("harness: codex\n")
    assert profile_lib.resolve_model("light", posture="low",
                                     task_override="claude-opus-4-8",
                                     root=str(tmp_path)) == "claude-opus-4-8"


# --- min_tier floor ---

def test_resolve_model_min_tier_prevents_downshift():
    # low posture shifts standard->light (haiku), but min_tier="standard" floors it
    assert profile_lib.resolve_model("standard", posture="low",
                                     min_tier="standard") == "sonnet"


def test_resolve_model_min_tier_no_effect_when_above():
    # balanced posture keeps standard->standard; min_tier="light" is below, no effect
    assert profile_lib.resolve_model("standard", posture="balanced",
                                     min_tier="light") == "sonnet"


def test_resolve_model_min_tier_with_high_posture():
    # high posture shifts standard->deep (opus); min_tier="standard" is below, no effect
    assert profile_lib.resolve_model("standard", posture="high",
                                     min_tier="standard") == "opus"


def test_resolve_model_min_tier_ignored_when_task_override():
    # task_override wins over everything, including min_tier
    assert profile_lib.resolve_model("standard", posture="low",
                                     task_override="haiku",
                                     min_tier="standard") == "haiku"


# --- bootstrap_profile: seed profile/ from profile.example/ (idempotent) ------

def _mk_example(tmp_path):
    ex = tmp_path / "profile.example"
    (ex / "voice").mkdir(parents=True)
    (ex / "README.md").write_text("template docs\n")
    (ex / "profile.yaml").write_text('display_name: "Your Name"\n')
    (ex / "integrations.yaml").write_text('transcript:\n  provider: "none"\n')
    (ex / "config.yaml").write_text('active_skill_packs: ["core"]\nharness: "claude"\n')
    (ex / "voice" / "teams.md").write_text("teams placeholder\n")
    (ex / "voice" / "html.md").write_text("html placeholder\n")
    return ex


def test_bootstrap_profile_seeds_fresh_profile(tmp_path):
    _mk_example(tmp_path)
    copied = profile_lib.bootstrap_profile(root=str(tmp_path))
    prof = tmp_path / "profile"
    assert set(copied) == {"profile.yaml", "integrations.yaml", "config.yaml",
                           "voice/teams.md", "voice/html.md"}
    assert (prof / "voice" / "html.md").read_text() == "html placeholder\n"
    assert not (prof / "README.md").exists()   # template docs stay in the template


def test_bootstrap_profile_never_overwrites_and_is_idempotent(tmp_path):
    _mk_example(tmp_path)
    prof = tmp_path / "profile"
    prof.mkdir()
    (prof / "config.yaml").write_text("server:\n  port: 8761\n")
    copied = profile_lib.bootstrap_profile(root=str(tmp_path))
    assert "config.yaml" not in copied
    assert (prof / "config.yaml").read_text() == "server:\n  port: 8761\n"
    assert (prof / "integrations.yaml").exists()
    assert profile_lib.bootstrap_profile(root=str(tmp_path)) == []


def test_set_server_port_bootstraps_missing_template_files(tmp_path):
    # Regression: the first launch's set_server_port used to create profile/
    # holding ONLY config.yaml, so onboarding's "copy if absent" never fired and
    # integrations/voice/packs/models/harness defaults were lost.
    ex = _mk_example(tmp_path)
    profile_lib.set_server_port(8770, root=str(tmp_path))
    prof = tmp_path / "profile"
    for rel in ("profile.yaml", "integrations.yaml", "voice/teams.md", "voice/html.md"):
        assert (prof / rel).exists(), rel
    cfg = profile_lib.config(root=str(tmp_path))
    assert cfg["server"]["port"] == 8770
    assert cfg["active_skill_packs"] == ["core"]
    assert cfg["harness"] == "claude"
    # the tracked template is untouched
    assert "server" not in (ex / "config.yaml").read_text()


def test_shipped_example_config_does_not_pin_a_port():
    # A seeded config must not look like a deliberate port choice, or the
    # launcher would skip its free-port hunt (configured_server_port).
    from ruamel.yaml import YAML
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "profile.example", "config.yaml"), encoding="utf-8") as f:
        cfg = YAML(typ="safe").load(f) or {}
    assert "port" not in (cfg.get("server") or {})


def test_shipped_example_seeds_role_team_products():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    from ruamel.yaml import YAML
    with open(os.path.join(root, "profile.example", "profile.yaml"), encoding="utf-8") as f:
        prof = YAML(typ="safe").load(f) or {}
    assert {"role", "team", "products"} <= set(prof)


# --- role / team / products identity fields -----------------------------------

def test_role_team_products_accessors(tmp_path):
    prof = tmp_path / "profile"
    prof.mkdir()
    (prof / "profile.yaml").write_text(
        'role: "Senior PM"\nteam: "Payments"\nproducts: ["Billing", "Mobile app"]\n')
    root = str(tmp_path)
    assert profile_lib.role(root=root) == "Senior PM"
    assert profile_lib.team(root=root) == "Payments"
    assert profile_lib.products(root=root) == ["Billing", "Mobile app"]


def test_role_team_products_defaults_and_string_products(tmp_path):
    prof = tmp_path / "profile"
    prof.mkdir()
    (prof / "profile.yaml").write_text('products: "Billing, Mobile app"\n')
    root = str(tmp_path)
    assert profile_lib.role(root=root) == ""
    assert profile_lib.team(root=root) == ""
    assert profile_lib.products(root=root) == ["Billing", "Mobile app"]


def test_write_identity_writes_role_team_products(profile_root):
    profile_lib.write_identity({"role": "PM", "team": "Core", "products": ["Search"]},
                               root=profile_root)
    assert profile_lib.role(root=profile_root) == "PM"
    assert profile_lib.team(root=profile_root) == "Core"
    assert profile_lib.products(root=profile_root) == ["Search"]
    assert profile_lib.persona(root=profile_root) == "pm"   # untouched


# --- Knowledge base (Notion) ---


def test_notion_config_empty_when_not_notion(profile_root):
    assert profile_lib.notion_config(root=profile_root) == {}


def test_notion_config_reads_block_with_defaults(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "knowledge_base:\n"
        "  provider: notion\n"
        "  notion:\n"
        "    hub_page: \"https://example.com/hub\"\n"
        "    packages_page: \"https://example.com/packages\"\n"
    )
    nc = profile_lib.notion_config(root=str(tmp_path))
    assert nc["hub_page"] == "https://example.com/hub"
    assert nc["packages_page"] == "https://example.com/packages"
    assert nc["guide_page"] == "" and nc["conventions"] == ""


def test_set_notion_config_sets_provider_and_preserves_siblings(profile_root):
    profile_lib.set_notion_config({"hub_page": "https://example.com/hub",
                                   "packages_page": "https://example.com/packages"},
                                  root=profile_root)
    profile_lib.set_notion_config({"guide_page": "https://example.com/guide"},
                                  root=profile_root)
    nc = profile_lib.notion_config(root=profile_root)
    assert profile_lib.provider("knowledge_base", root=profile_root) == "notion"
    assert nc["hub_page"] == "https://example.com/hub"        # earlier key kept
    assert nc["guide_page"] == "https://example.com/guide"
    assert profile_lib.jira_config(root=profile_root)["project_key"] == "ACM"  # sibling untouched


def test_set_notion_config_rejects_unknown_key(profile_root):
    with pytest.raises(ValueError):
        profile_lib.set_notion_config({"hub": "x"}, root=profile_root)

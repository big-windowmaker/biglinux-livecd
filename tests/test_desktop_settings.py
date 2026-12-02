from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[1]
LIBRARY = REPOSITORY / "biglinux-livecd/usr/share/biglinux/livecd"
sys.path.insert(0, str(LIBRARY))

from desktop_theme import (  # noqa: E402
    GNOME_LIGHT_STYLE_UUID,
    GNOME_USER_THEME_UUID,
    _desktop_changes,
    _selected_gnome_layout,
    apply_packaged_theme,
    apply_simple_theme,
    update_settings_text,
)
from user_config import update_ini_file, update_ini_text, write_text  # noqa: E402


class FakeThemeHost:
    def __init__(self, theme_list_script: Path) -> None:
        self.test_mode = False
        self.theme_list_script = str(theme_list_script)
        self.theme_apply_script = "/usr/bin/apply-theme"
        self.theme_state_file = "/tmp/big_desktop_theme"
        self.commands: list[list[str]] = []
        self.states: list[tuple[str, str]] = []
        self.gtk_settings: list[tuple[bool, str]] = []

    def _run_command(
        self,
        command: list[str],
        *,
        as_root: bool = False,
        read_only: bool = False,
        wait_for_completion: bool = False,
    ) -> tuple[bool, str]:
        del as_root, wait_for_completion
        self.commands.append(command)
        if read_only:
            return True, "breeze\nnight\n"
        return True, ""

    def _write_live_state_file(self, filepath: str, content: str) -> bool:
        self.states.append((filepath, content))
        return True

    def _write_user_config_file(self, filepath: str, content: str) -> bool:
        write_text(filepath, content)
        return True

    def _apply_gtk_settings_ini(self, dark: bool, icon_theme: str) -> None:
        self.gtk_settings.append((dark, icon_theme))

    def get_desktop_environment(self) -> str:
        return "XFCE"

    def _ensure_gnome_settings_file(self) -> None:
        raise AssertionError("GNOME setup must not run for XFCE")

    def _sync_gnome_settings_tmp(self) -> None:
        raise AssertionError("GNOME sync must not run for XFCE")

    def _stamp_gnome_input_sources(self, settings_file: str) -> None:
        raise AssertionError(
            f"GNOME input sources must not run for XFCE: {settings_file}"
        )


def test_settings_text_updates_keys_once_and_preserves_other_sections() -> None:
    original = "[one]\nkey=old\nkey=duplicate\nkeep=yes\n\n[two]\nvalue=2\n"
    updated = update_settings_text(
        original,
        {"one": {"key": "new", "added": "value"}, "three": {"last": "3"}},
    )
    assert updated.count("key=new") == 1
    assert "key=duplicate" not in updated
    assert "keep=yes" in updated
    assert "[two]\nvalue=2" in updated
    assert updated.endswith("[three]\nlast=3\n")


def test_packaged_theme_is_allowlisted_before_execution(tmp_path: Path) -> None:
    theme_list = tmp_path / "list-themes"
    theme_list.write_text("fixture", encoding="utf-8")
    host = FakeThemeHost(theme_list)
    assert not apply_packaged_theme(host, "../../evil")
    assert host.states == []
    assert host.commands == [[str(theme_list)]]

    assert apply_packaged_theme(host, "night")
    assert host.states == [(host.theme_state_file, "night")]
    assert host.commands[-1] == [host.theme_apply_script, "night"]


def test_simple_theme_rejects_unknown_value_and_applies_xfce(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    theme_list = tmp_path / "list-themes"
    theme_list.write_text("fixture", encoding="utf-8")
    settings = tmp_path / ".config/dconf/settings.xfce"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        "[org/gnome/desktop/interface]\ncolor-scheme='default'\n",
        encoding="utf-8",
    )
    host = FakeThemeHost(theme_list)
    assert not apply_simple_theme(host, "sepia")
    assert apply_simple_theme(host, "dark")
    assert "color-scheme='prefer-dark'" in settings.read_text(encoding="utf-8")
    assert host.gtk_settings == [(True, "bigicons-papient-dark")]
    assert any(command[0] == "xfconf-query" for command in host.commands)


def test_user_config_writes_atomically_inside_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))

    def reject_fsync(_descriptor: int) -> None:
        raise AssertionError("live user config must not call fsync")

    monkeypatch.setattr(os, "fsync", reject_fsync)
    target = home / ".config/app/settings.ini"
    write_text(str(target), "value\n")
    assert target.read_text(encoding="utf-8") == "value\n"
    assert list(target.parent.glob(".settings.ini.*")) == []

    outside = tmp_path / "outside"
    outside.mkdir()
    link = home / ".config/escape"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError, match="escapes"):
        write_text(str(link / "state"), "unsafe")


def test_ini_update_handles_missing_file_and_rejects_fifo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    target = tmp_path / ".config/gtk-4.0/settings.ini"
    update_ini_file(str(target), "Settings", {"theme": "dark"})
    assert target.read_text(encoding="utf-8") == "[Settings]\ntheme=dark\n"
    assert (
        update_ini_text(
            "[Settings]\ntheme=light\ntheme=duplicate\n",
            "Settings",
            {"theme": "dark"},
        )
        == "[Settings]\ntheme=dark\n"
    )

    fifo = tmp_path / ".config/fifo"
    os.mkfifo(fifo)
    with pytest.raises(OSError, match="regular file"):
        update_ini_file(str(fifo), "Settings", {"theme": "dark"})


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize(
    ("layout", "light_style"),
    [
        ("biggnome", False),
        ("desk-ux", False),
        ("hybrid", True),
        ("classic", True),
        ("g-unity", False),
        ("minimal", False),
    ],
)
def test_gnome_theme_matrix_respects_each_layout_shell_contract(
    tmp_path: Path,
    layout: str,
    light_style: bool,
    dark: bool,
) -> None:
    settings = tmp_path / "settings.gnome"
    settings.write_text(
        "[org/gnome/shell]\n"
        f"enabled-extensions={[GNOME_USER_THEME_UUID, GNOME_LIGHT_STYLE_UUID]!r}\n"
        "disabled-extensions=[]\n",
        encoding="utf-8",
    )
    changes = _desktop_changes(
        "GNOME",
        str(settings),
        dark=dark,
        gnome_layout=layout,
    )
    shell_changes = changes["org/gnome/shell"]
    enabled = ast.literal_eval(shell_changes["enabled-extensions"])
    disabled = ast.literal_eval(shell_changes["disabled-extensions"])
    expected_light_style = light_style and not dark

    assert GNOME_USER_THEME_UUID not in enabled
    assert GNOME_USER_THEME_UUID in disabled
    assert (GNOME_LIGHT_STYLE_UUID in enabled) is expected_light_style
    assert (GNOME_LIGHT_STYLE_UUID in disabled) is not expected_light_style
    assert changes["org/gnome/shell/extensions/user-theme"] == {"name": "''"}
    assert changes["org/gnome/desktop/interface"]["color-scheme"] == (
        "'prefer-dark'" if dark else "'default'"
    )


def test_selected_gnome_layout_uses_live_state(tmp_path: Path) -> None:
    state = tmp_path / "big_gnome_layout"
    state.write_text("hybrid\n", encoding="utf-8")
    host = type("Host", (), {"gnome_layout_state_file": str(state)})()

    assert _selected_gnome_layout(host) == "hybrid"

    state.write_text("../../invalid\n", encoding="utf-8")
    assert _selected_gnome_layout(host) == ""


def test_ini_update_removes_keys_set_to_none() -> None:
    assert (
        update_ini_text(
            "[Settings]\ngtk-application-prefer-dark-theme=true\ngtk-theme-name=old\n",
            "Settings",
            {"gtk-application-prefer-dark-theme": None, "gtk-theme-name": "new"},
        )
        == "[Settings]\ngtk-theme-name=new\n"
    )
    assert update_ini_text("", "Settings", {"gone": None}) == "[Settings]\n"


def test_gtk4_settings_never_get_the_dark_theme_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """libadwaita warns about gtk-application-prefer-dark-theme on every start."""
    import services

    monkeypatch.setenv("HOME", str(tmp_path))
    gtk4 = tmp_path / ".config/gtk-4.0/settings.ini"
    gtk4.parent.mkdir(parents=True)
    gtk4.write_text("[Settings]\ngtk-application-prefer-dark-theme=true\n", encoding="utf-8")

    services.SystemService()._apply_gtk_settings_ini(True, "bigicons-papient-dark")

    gtk3_text = (tmp_path / ".config/gtk-3.0/settings.ini").read_text(encoding="utf-8")
    gtk4_text = gtk4.read_text(encoding="utf-8")
    assert "gtk-application-prefer-dark-theme=true" in gtk3_text
    assert "prefer-dark-theme" not in gtk4_text
    assert "gtk-theme-name=adw-gtk3-dark" in gtk4_text
    assert "gtk-icon-theme-name=bigicons-papient-dark" in gtk4_text


def test_language_also_replaces_the_boot_language_for_new_logins(tmp_path, monkeypatch):
    """manjaro-live-base appends LANG=<boot lang> to /etc/environment; a new
    login in the live session (pam_env) used it instead of the chosen one."""
    import subprocess as sp

    import services

    service = services.SystemService(test_mode=True)
    calls = []
    monkeypatch.setattr(
        service,
        "_run_command",
        lambda command, **kwargs: calls.append((command, kwargs)) or (True, ""),
    )
    service.apply_language_settings("pt_BR", "America/Sao_Paulo")
    sed = [c for c, kw in calls if c[0] == "sed"]
    assert len(sed) == 1
    # synchronous: the wizard's single worker keeps quick changes in order
    assert [kw for c, kw in calls if c[0] == "sed"] == [
        {"as_root": True, "wait_for_completion": True}
    ]
    assert sed[0][-1] == "/etc/environment"

    environment = tmp_path / "environment"
    environment.write_text(
        "EDITOR=/usr/bin/nano\n#LANG=x\nLANG=en_US.UTF-8\n", encoding="utf-8"
    )
    sp.run(sed[0][:-1] + [str(environment)], check=True)
    assert environment.read_text(encoding="utf-8") == (
        "EDITOR=/usr/bin/nano\n#LANG=x\nLANG=pt_BR.UTF-8\n"
    )

    calls.clear()
    service.apply_language_settings("pt_BR/../x", "UTC")
    assert not [c for c, kw in calls if c[0] == "sed"]

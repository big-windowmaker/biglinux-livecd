"""The Calamares job that hands the automatic login to wdm."""

from __future__ import annotations

import importlib.util
import os
import stat
import sys
import types
from pathlib import Path

import pytest

MODULE = (
    Path(__file__).resolve().parents[1]
    / "biglinux-livecd/usr/lib/calamares/modules/wdm-autologin/main.py"
)
PASSWD = """root:x:0:0:root:/root:/bin/bash
wdm:x:975:975::/var/lib/wdm:/usr/bin/nologin
maria:x:1000:1000:Maria:/home/maria:/bin/bash
joana$:x:1001:1001:Joana:/home/joana$:/bin/bash
"""


@pytest.fixture
def target(tmp_path: Path) -> Path:
    (tmp_path / "etc/wdm").mkdir(parents=True)
    (tmp_path / "etc/passwd").write_text(PASSWD, encoding="utf-8")
    return tmp_path


@pytest.fixture
def run_job(monkeypatch: pytest.MonkeyPatch, target: Path):
    storage: dict[str, object] = {"rootMountPoint": str(target)}
    warnings: list[str] = []
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(value=storage.get)
    calamares.utils = types.SimpleNamespace(
        debug=lambda _message: None, warning=lambda message: warnings.append(message)
    )
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)
    spec = importlib.util.spec_from_file_location("wdm_autologin", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    owners: list[tuple[int, int]] = []
    monkeypatch.setattr(os, "fchown", lambda _fd, uid, gid: owners.append((uid, gid)))

    def run(user: object = None, **values: object):
        storage["autoLoginUser"] = user
        storage.update(values)
        return module.run()

    run.owners = owners
    run.warnings = warnings
    return run


def test_chosen_account_is_written(target: Path, run_job) -> None:
    assert run_job("maria") is None
    configuration = target / "etc/wdm/autologin"
    assert configuration.read_text(encoding="utf-8") == "maria\n"
    assert stat.S_IMODE(configuration.stat().st_mode) == 0o644
    assert run_job.owners == [(0, 0)]
    assert run_job("joana$") is None
    assert configuration.read_text(encoding="utf-8") == "joana$\n"
    assert os.listdir(target / "etc/wdm") == ["autologin"]


@pytest.mark.parametrize("unchecked", [None, ""])
def test_unchecked_removes_only_its_file(
    target: Path, run_job, unchecked: str | None
) -> None:
    other = target / "etc/wdm/wdm-config"
    other.write_text("kept", encoding="utf-8")
    run_job("maria")
    assert run_job(unchecked) is None
    assert os.listdir(target / "etc/wdm") == ["wdm-config"]
    assert run_job(unchecked) is None


@pytest.mark.parametrize(
    "account", ["root", "wdm", "joao", "../maria", "-maria", "maria\nroot", "Maria"]
)
def test_ineligible_account_gets_login_window(
    target: Path, run_job, account: str
) -> None:
    run_job("maria")
    assert run_job(account) is None
    assert len(run_job.warnings) == 1
    assert os.listdir(target / "etc/wdm") == []


@pytest.mark.parametrize("root", [None, "", "/", "/nonexistent"])
def test_unsafe_target_is_refused(run_job, root: str | None) -> None:
    assert run_job("maria", rootMountPoint=root) is not None


def test_links_never_lead_outside(target: Path, run_job, tmp_path_factory) -> None:
    outside = tmp_path_factory.mktemp("outside")
    victim = outside / "victim"
    victim.write_text("kept", encoding="utf-8")
    configuration = target / "etc/wdm/autologin"
    configuration.symlink_to(victim)
    assert run_job("maria") is None
    assert not configuration.is_symlink()
    assert victim.read_text(encoding="utf-8") == "kept"

    configuration.unlink()
    configuration.parent.rmdir()
    configuration.parent.symlink_to(outside, target_is_directory=True)
    assert run_job("maria") is not None
    assert os.listdir(outside) == ["victim"]

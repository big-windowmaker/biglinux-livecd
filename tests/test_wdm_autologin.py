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


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    path = tmp_path / "etc/wdm"
    path.mkdir(parents=True)
    return path


@pytest.fixture
def run_job(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    warnings: list[str] = []
    storage: dict[str, object] = {}
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(value=storage.get)
    calamares.utils = types.SimpleNamespace(warning=warnings.append)
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)
    spec = importlib.util.spec_from_file_location("wdm_autologin", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def run(account: str | None, root: object = str(tmp_path)):
        storage.update(rootMountPoint=root, autoLoginUser=account)
        return module.run()

    run.warnings = warnings
    return run


def test_chosen_account_is_written(directory: Path, run_job) -> None:
    previous = os.umask(0o077)
    try:
        assert run_job("maria") is None
    finally:
        os.umask(previous)
    configuration = directory / "autologin"
    assert configuration.read_text(encoding="utf-8") == "maria\n"
    assert stat.S_IMODE(configuration.stat().st_mode) == 0o644


@pytest.mark.parametrize("unchecked", [None, ""])
def test_unchecked_removes_only_its_file(
    directory: Path, run_job, unchecked: str | None
) -> None:
    (directory / "wdm-config").write_text("kept", encoding="utf-8")
    run_job("maria")
    assert run_job(unchecked) is None
    assert os.listdir(directory) == ["wdm-config"]
    assert run_job(unchecked) is None
    assert run_job.warnings == []


def test_failure_does_not_stop_the_installation(directory: Path, run_job) -> None:
    directory.rmdir()
    assert run_job("maria") is None
    assert len(run_job.warnings) == 1


@pytest.mark.parametrize("root", [None, "", "/"])
def test_running_system_is_refused(run_job, root: str | None) -> None:
    assert run_job("maria", root) is not None

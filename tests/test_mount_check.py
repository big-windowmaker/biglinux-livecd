"""An installation never goes on without one of its partitions."""

from __future__ import annotations

import importlib.util
import os
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent / "biglinux-livecd/usr"
PROFILES = sorted((ROOT / "share/biglinux/calamares-profiles").glob("*/settings.conf"))
PARTITIONS = [
    {"device": "/dev/vda1", "mountPoint": "/boot/efi"},
    {"device": "/dev/vda2", "mountPoint": ""},
    {"device": "/dev/vda3", "mountPoint": "/"},
]


@pytest.mark.parametrize(
    ("mounted", "missing"),
    [
        (["/target/", "/target/boot/efi"], None),
        (["/target/"], "/dev/vda1"),
        (["/target/boot/efi"], "/dev/vda3"),
    ],
)
def test_missing_mount_stops(
    monkeypatch: pytest.MonkeyPatch, mounted: list[str], missing: str | None
) -> None:
    storage = {"rootMountPoint": "/target", "partitions": PARTITIONS}
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(value=storage.get)
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)
    monkeypatch.setattr(os.path, "ismount", mounted.__contains__)
    spec = importlib.util.spec_from_file_location(
        "mount_check", ROOT / "lib/calamares/modules/mount-check/main.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    failure = module.run()
    if missing is None:
        assert failure is None
    else:
        assert missing in failure[1]


@pytest.mark.parametrize("settings_file", PROFILES, ids=lambda path: path.parent.name)
def test_mounts_are_checked_before_the_copy(settings_file: Path) -> None:
    settings = yaml.safe_load(settings_file.read_text(encoding="utf-8"))
    jobs = next(phase["exec"] for phase in settings["sequence"] if "exec" in phase)
    assert jobs[jobs.index("mount") : jobs.index("unpackfs")] == [
        "mount",
        "mount-check",
    ]

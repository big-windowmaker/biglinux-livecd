"""A finished installation survives a kernel that cannot rewrite Btrfs files uncompressed."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import types
from pathlib import Path

import pytest

MODULE = (
    Path(__file__).resolve().parent.parent
    / "biglinux-livecd/usr/lib/calamares/modules/btrfs-fix/main.py"
)


def test_unsupported_defragment_only_warns(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "usr/share/grub").mkdir(parents=True)
    (tmp_path / "boot").mkdir()
    warnings: list[str] = []
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(value=lambda _key: str(tmp_path))
    calamares.utils = types.SimpleNamespace(warning=warnings.append)
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)

    def refuse(argv: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        if argv[0] == "/usr/bin/findmnt":
            return subprocess.CompletedProcess(argv, 0, stdout="btrfs\n")
        raise subprocess.CalledProcessError(1, argv)

    monkeypatch.setattr(subprocess, "run", refuse)
    spec = importlib.util.spec_from_file_location("btrfs_fix", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.run() is None
    assert [
        str(tmp_path / name) in text
        for name, text in zip(("usr/share/grub", "boot"), warnings, strict=True)
    ] == [True, True]

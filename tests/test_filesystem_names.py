"""The filesystem names reaching the Calamares jobs that compare them."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent / "biglinux-livecd/usr"
PROFILES = sorted((ROOT / "share/biglinux/calamares-profiles").glob("*/settings.conf"))


@pytest.mark.parametrize(
    ("displayed", "compared"),
    [
        ("Btrfs", "btrfs"),
        ("Linux swap", "linuxswap"),
        ("FAT32", "fat32"),
        ("ext4", "ext4"),
        ("linuxswap", "linuxswap"),
    ],
)
def test_displayed_name_is_normalized(
    monkeypatch: pytest.MonkeyPatch, displayed: str, compared: str
) -> None:
    storage = {"partitions": [{"fs": displayed, "mountPoint": "/", "claimed": True}]}
    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(
        value=lambda key: [dict(entry) for entry in storage[key]],
        insert=storage.__setitem__,
    )
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)
    spec = importlib.util.spec_from_file_location(
        "filesystem_names", ROOT / "lib/calamares/modules/filesystem-names/main.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.run() is None
    assert storage["partitions"] == [
        {"fs": compared, "mountPoint": "/", "claimed": True}
    ]


@pytest.mark.parametrize("settings_file", PROFILES, ids=lambda path: path.parent.name)
def test_names_are_ready_before_the_mount(settings_file: Path) -> None:
    settings = yaml.safe_load(settings_file.read_text(encoding="utf-8"))
    jobs = next(phase["exec"] for phase in settings["sequence"] if "exec" in phase)
    assert (
        jobs.index("partition") < jobs.index("filesystem-names") < jobs.index("mount")
    )


def test_every_template_uses_the_kpmcore_spelling() -> None:
    # Calamares 3.4.2 turns a name in another case into ext4.
    templates = [path.parent / "modules/partition.conf" for path in PROFILES]
    templates.append(ROOT / "share/biglinux/calamares/data/partition.conf")
    for template in templates:
        configuration = yaml.safe_load(template.read_text(encoding="utf-8"))
        assert configuration["defaultFileSystemType"] == "Btrfs", template

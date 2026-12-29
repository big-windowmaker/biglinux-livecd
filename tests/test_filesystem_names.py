"""The filesystem names reaching the Calamares jobs that compare them."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent / "biglinux-livecd/usr"
PROFILES = sorted((ROOT / "share/biglinux/calamares-profiles").glob("*/settings.conf"))


@pytest.mark.parametrize(
    ("displayed", "formatter", "compared"),
    [
        ("Btrfs", ["mkfs.btrfs", "--quiet"], "btrfs"),
        ("Swap do Linux", ["mkswap"], "linuxswap"),
        ("ФАТ‑32", ["mkfs.vfat"], "fat32"),
        ("екст‑4", ["mkfs.ext4", "-q"], "ext4"),
        ("unformatted", ["true"], "unformatted"),
    ],
    ids=lambda value: value if isinstance(value, str) else value[0],
)
def test_name_comes_from_the_disk(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    displayed: str,
    formatter: list[str],
    compared: str,
) -> None:
    if not shutil.which(formatter[0]):
        pytest.skip(f"{formatter[0]} is not installed")
    device = tmp_path / "partition.img"
    with device.open("wb") as image:
        image.truncate(200 * 1024 * 1024)
    subprocess.run([*formatter, str(device)], capture_output=True, check=True)

    entry = {"device": str(device), "mountPoint": "/", "claimed": True}
    # What Windows sets on its recovery partitions: required, no drive letter.
    attributes = 0x8000000000000001
    storage = {"partitions": [{"fs": displayed, "partattrs": attributes, **entry}]}

    def insert(key: str, value: list[dict[str, object]]) -> None:
        # The real one converts every number to a signed 64-bit integer.
        for partition in value:
            for number in partition.values():
                if isinstance(number, int):
                    number.to_bytes(8, signed=True)
        storage[key] = value

    calamares = types.ModuleType("libcalamares")
    calamares.globalstorage = types.SimpleNamespace(
        value=lambda key: [dict(partition) for partition in storage[key]],
        insert=insert,
    )
    monkeypatch.setitem(sys.modules, "libcalamares", calamares)
    spec = importlib.util.spec_from_file_location(
        "filesystem_names", ROOT / "lib/calamares/modules/filesystem-names/main.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.run() is None
    assert storage["partitions"] == [{"fs": compared, **entry}]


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

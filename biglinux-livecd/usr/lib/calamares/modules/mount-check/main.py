#!/usr/bin/env python3
"""Stops the installation when a chosen partition was not mounted.

The mount job only warns. The files would then go to the directory under the
mount point: into memory for "/", and for "/boot/efi" the boot loader would
install without an error on a computer that no longer starts.
"""

from __future__ import annotations

import os

import libcalamares


def pretty_name() -> str:
    return "Checking the mounted partitions"


def run() -> tuple[str, str] | None:
    root = libcalamares.globalstorage.value("rootMountPoint")
    for partition in libcalamares.globalstorage.value("partitions") or []:
        mount_point = partition.get("mountPoint")
        if mount_point and not os.path.ismount(root + mount_point):
            return (
                "Could not mount a partition",
                f"{partition['device']} was not mounted at {mount_point}. "
                "The system was not copied to the disk.",
            )
    return None

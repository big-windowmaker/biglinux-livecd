#!/usr/bin/env python3
"""Gives the partitions' filesystems the names the later jobs compare with.

The partition job records the names kpmcore displays, translated and since
kpmcore 26.12 capitalized ("Btrfs", "Swap do Linux"), while mount, fstab,
initcpiocfg, grubcfg and bootloader look for "btrfs" and "linuxswap". Without
this job a Btrfs root gets no subvolume in fstab and in the kernel command line,
and a swap partition is left out of both. The disk itself says what each
partition holds, in any language.
"""

import subprocess

import libcalamares

# Where blkid and the jobs disagree on the name.
JOB_NAMES = {"swap": "linuxswap", "vfat": "fat32"}


def pretty_name():
    return "Checking the filesystem names"


def run():
    partitions = libcalamares.globalstorage.value("partitions") or []
    for partition in partitions:
        # The global storage takes signed 64-bit integers only, and bit 63 is set
        # on Windows recovery partitions. No later job reads the attributes.
        partition.pop("partattrs", None)
        device = partition["device"]
        if partition.get("luksMapperName"):
            device = "/dev/mapper/" + partition["luksMapperName"]
        try:
            probe = subprocess.run(
                [
                    "blkid",
                    "--probe",
                    "--match-tag",
                    "TYPE",
                    "--output",
                    "value",
                    device,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            libcalamares.utils.warning(f"{device} did not answer, its name is kept")
            continue
        # Nothing recognized: an unformatted partition keeps its name.
        if found := probe.stdout.strip().lower():
            partition["fs"] = JOB_NAMES.get(found, found)
    libcalamares.globalstorage.insert("partitions", partitions)
    return None

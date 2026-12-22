#!/usr/bin/env python3
"""Gives the partitions' filesystems the names the later jobs compare with.

The partition job records the names kpmcore displays, "Btrfs" and "Linux swap"
since kpmcore 26.12, while mount, fstab, initcpiocfg, grubcfg and bootloader
look for "btrfs" and "linuxswap". Without this job a Btrfs root gets no
subvolume in fstab and in the kernel command line.
"""

import libcalamares


def pretty_name():
    return "Checking the filesystem names"


def run():
    partitions = libcalamares.globalstorage.value("partitions") or []
    for partition in partitions:
        partition["fs"] = partition["fs"].lower().replace(" ", "")
    libcalamares.globalstorage.insert("partitions", partitions)
    return None

#!/usr/bin/env python3
"""Hands the automatic login chosen on the account page to wdm.

The displaymanager module of Calamares does not know wdm: it only wrote the
choice to the configuration of LightDM, which never runs on this edition. wdm
reads one account name from /etc/wdm/autologin and checks the account itself at
every boot; without the file it always asks for the password.
"""

from __future__ import annotations

import os
from pathlib import Path

import libcalamares


def run() -> tuple[str, str] | None:
    root = libcalamares.globalstorage.value("rootMountPoint")
    if not root or os.path.realpath(root) == "/":
        return (
            "Unsafe installation target",
            "The installation target is missing or resolves to the running system.",
        )

    configuration = Path(root) / "etc/wdm/autologin"
    account = libcalamares.globalstorage.value("autoLoginUser")
    try:
        if account:
            configuration.write_text(account + "\n", encoding="utf-8")
            configuration.chmod(0o644)
        else:
            configuration.unlink(missing_ok=True)
    except OSError as error:
        # The login window still opens: no reason to stop before the boot
        # loader is installed.
        libcalamares.utils.warning(f"No automatic login: {error}")
    return None

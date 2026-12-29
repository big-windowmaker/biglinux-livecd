#!/usr/bin/env python3
"""Hands the automatic login chosen on the account page to wdm.

The displaymanager module of Calamares does not know wdm: it only wrote the
choice to the configuration of LightDM, which never runs on this edition. wdm
reads one account name from /etc/wdm/autologin and checks the account itself at
every boot; without the file it always asks for the password.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import libcalamares

# The names Calamares and wdm accept, and the first UID of a person's account.
ACCOUNT_NAME = re.compile(r"[a-z_][a-z0-9_.-]{0,30}\$?")
FIRST_PERSON_UID = 1000


def target_root() -> Path | None:
    requested = libcalamares.globalstorage.value("rootMountPoint")
    if not isinstance(requested, str) or not requested:
        return None
    root = Path(os.path.realpath(requested))
    return root if root != Path("/") and root.is_dir() else None


def is_person_account(root: Path, name: str) -> bool:
    for line in (root / "etc/passwd").read_text(encoding="utf-8").splitlines():
        fields = line.split(":")
        if fields[0] == name and len(fields) == 7:
            return fields[2].isdigit() and int(fields[2]) >= FIRST_PERSON_UID
    return False


def write_account(configuration: Path, name: str) -> None:
    descriptor, temporary = tempfile.mkstemp(
        dir=configuration.parent, prefix=".autologin."
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(name + "\n")
            os.fchown(stream.fileno(), 0, 0)
            os.fchmod(stream.fileno(), 0o644)
        os.replace(temporary, configuration)
    except OSError:
        os.unlink(temporary)
        raise


def run() -> tuple[str, str] | None:
    root = target_root()
    if root is None:
        return (
            "Unsafe installation target",
            "The installation target is missing or resolves to the running system.",
        )

    directory = root / "etc/wdm"
    configuration = directory / "autologin"
    if directory.resolve() != directory:
        return (
            "Could not configure the automatic login",
            f"{directory} leads outside the installed system.",
        )

    account = libcalamares.globalstorage.value("autoLoginUser")
    try:
        eligible = bool(account) and (
            ACCOUNT_NAME.fullmatch(account) and is_person_account(root, account)
        )
        if not eligible:
            configuration.unlink(missing_ok=True)
            if account:
                # The login window still opens: no reason to stop before the
                # boot loader is installed.
                libcalamares.utils.warning(
                    "No automatic login: the chosen account cannot use it"
                )
            return None
        write_account(configuration, account)
    except OSError as error:
        return ("Could not configure the automatic login", str(error))

    libcalamares.utils.debug("wdm will log one account in when the computer starts")
    return None

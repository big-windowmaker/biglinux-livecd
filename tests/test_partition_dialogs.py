"""The manual partitioning dialogs fit a 768 pixel screen."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

STYLESHEET = (
    Path(__file__).resolve().parent.parent
    / "biglinux-livecd/usr/share/biglinux/calamares-profiles/bigwindowmaker"
    / "branding/bigwindowmaker/stylesheet.qss"
)

# What the Dock and the title bar with its border leave of 768 pixels.
FREE_HEIGHT = 654 - 28

# Calamares sets the stylesheet on its window and opens each dialog as a child,
# at the size and with the class name of its .ui file.
HARNESS = """
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QDialog, QListWidget, QVBoxLayout, QWidget

class CreatePartitionDialog(QDialog): pass
class EditExistingPartitionDialog(QDialog): pass

app = QApplication(sys.argv)
window = QWidget()
window.setStyleSheet(Path(sys.argv[1]).read_text(encoding="utf-8"))
for dialog in (CreatePartitionDialog(window), EditExistingPartitionDialog(window)):
    QVBoxLayout(dialog).addWidget(QListWidget())
    dialog.resize(763, 689)
    dialog.show()
    print(dialog.height())
"""


def test_partition_dialogs_fit() -> None:
    pytest.importorskip("PySide6.QtWidgets")
    result = subprocess.run(
        [sys.executable, "-c", HARNESS, str(STYLESHEET)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
    assert result.returncode == 0, result.stderr
    heights = [int(line) for line in result.stdout.split()]
    assert len(heights) == 2
    assert all(height <= FREE_HEIGHT for height in heights), heights

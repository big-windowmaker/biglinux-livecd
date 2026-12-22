"""The account and the automatic login on the rendered summary page."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

PAGE = (
    Path(__file__).resolve().parent.parent
    / "biglinux-livecd/usr/share/biglinux/calamares-profiles/bigwindowmaker"
    / "branding/bigwindowmaker/summaryq.qml"
)

# A process of its own: the page needs a QGuiApplication and the software
# renderer chosen before Qt starts. It stands in for what Calamares gives the
# page (Global, Branding and config) and shows it twice, as going back to the
# account page and forward again does.
HARNESS = """
import sys
from PySide6.QtCore import Property, QAbstractListModel, QObject, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import qmlRegisterSingletonInstance
from PySide6.QtQuick import QQuickView

TITLE, MESSAGE = 257, 258

class Storage(QObject):
    values = {}
    @Slot(str, result="QVariant")
    def value(self, key):
        return self.values.get(key)

class Branding(QObject):
    ProductName = Property(int, lambda self: 0, constant=True)
    @Slot(int, result=str)
    def string(self, key):
        return "Big WindowMaker"

class Summary(QAbstractListModel):
    titles = ()
    def roleNames(self):
        return {TITLE: b"title", MESSAGE: b"message"}
    def rowCount(self, parent=None):
        return len(self.titles)
    def data(self, index, role):
        return self.titles[index.row()] if role == TITLE else "done<br/>"
    def show(self):
        self.beginResetModel()
        self.titles = ("Location", "Keyboard", "Partitions")
        self.endResetModel()

class Config(QObject):
    message = Property(str, lambda self: "overview", constant=True)
    summaryModel = Property(QObject, lambda self: summary, constant=True)

def texts(item):
    own = item.property("text") if item.isVisible() else None
    return [str(own or "")] + [t for child in item.childItems() for t in texts(child)]

app = QGuiApplication(sys.argv)
storage, branding, summary, config = Storage(), Branding(), Summary(), Config()
qmlRegisterSingletonInstance(QObject, "io.calamares.core", 1, 0, "Global", storage)
qmlRegisterSingletonInstance(QObject, "io.calamares.ui", 1, 0, "Branding", branding)
view = QQuickView()
view.rootContext().setContextProperty("config", config)
view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
view.resize(800, 700)
view.setSource(QUrl.fromLocalFile(sys.argv[1]))
view.show()
for account in (
    {"fullname": "<b>Ana", "username": "ana", "autoLoginUser": "ana"},
    {"fullname": "<b>Ana", "username": "maria"},
):
    storage.values = account
    summary.show()
    view.grabWindow()
    print(" ".join(texts(view.rootObject())))
"""


def test_summary_follows_the_account_page() -> None:
    pytest.importorskip("PySide6.QtQuick")
    result = subprocess.run(
        [sys.executable, "-c", HARNESS, str(PAGE)],
        env=os.environ
        | {
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
            "LC_ALL": "C.UTF-8",
            "LANGUAGE": "en",
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    pages = result.stdout.splitlines()
    assert len(pages) == 2, result.stderr
    assert "&lt;b&gt;Ana (ana)" in pages[0] and "Automatic login is on:" in pages[0]
    assert "(maria)" in pages[1] and "Automatic login is off:" in pages[1]
    assert "Partitions" in pages[1]

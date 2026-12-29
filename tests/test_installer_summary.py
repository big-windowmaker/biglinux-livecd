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
from PySide6.QtCore import (
    Property, QAbstractListModel, QObject, QPointF, Qt, QUrl, Slot
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import qmlRegisterSingletonInstance
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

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
        return self.titles[index.row()] if role == TITLE else "done<br/>" * 5
    def show(self):
        self.beginResetModel()
        self.titles = ("Location", "Keyboard", "Partitions")
        self.endResetModel()

class Config(QObject):
    message = Property(str, lambda self: "overview", constant=True)
    summaryModel = Property(QObject, lambda self: summary, constant=True)

# Whole inside every item that clips it (the list).
def shown(item):
    top = item.mapToScene(QPointF(0, 0)).y()
    bottom = top + item.height()
    while item:
        if item.clip():
            start = item.mapToScene(QPointF(0, 0)).y()
            if top < start or bottom > start + item.height():
                return False
        item = item.parentItem()
    return True

def texts(item):
    own = item.property("text") if item.isVisible() and shown(item) else None
    return [str(own or "")] + [t for child in item.childItems() for t in texts(child)]

app = QGuiApplication(sys.argv)
storage, branding, summary, config = Storage(), Branding(), Summary(), Config()
qmlRegisterSingletonInstance(QObject, "io.calamares.core", 1, 0, "Global", storage)
qmlRegisterSingletonInstance(QObject, "io.calamares.ui", 1, 0, "Branding", branding)
view = QQuickView()
view.rootContext().setContextProperty("config", config)
view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
# The default installer window, without its side bar and buttons.
view.resize(810, 536)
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
view.requestActivate()
# The page, then the list.
QTest.keyClick(view, Qt.Key.Key_Tab)
QTest.keyClick(view, Qt.Key.Key_Tab)
for _step in range(20):
    QTest.keyClick(view, Qt.Key.Key_Down)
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
    assert len(pages) == 3, result.stderr
    assert "Automatic login is on:" in pages[0]
    assert "Automatic login" not in pages[1]
    # The end of the list, reached with the keyboard.
    assert "&lt;b&gt;Ana (maria)" in pages[2]
    assert "Automatic login is off:" in pages[2]

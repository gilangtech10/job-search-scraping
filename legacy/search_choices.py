"""Saran pencarian yang bisa disunting bebas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QCompleter
from desk_widgets import lead
from choices import CITIES, IT_ROLES, LOCATIONS, REGIONS  # noqa: F401


def editable_choices(name, symbol, choices, default="", placeholder=""):
    box = QComboBox()
    box.setEditable(True)
    box.setAccessibleName(name)
    box.setInsertPolicy(QComboBox.NoInsert)
    box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    box.setMaxVisibleItems(12)
    box.addItems(choices)
    box.setCurrentIndex(choices.index(default) if default in choices else -1)
    entry = box.lineEdit()
    entry.setAccessibleName(name)
    entry.setPlaceholderText(placeholder)
    entry.setClearButtonEnabled(True)
    lead(entry, symbol)
    box.completer().setCompletionMode(QCompleter.PopupCompletion)
    box.completer().setFilterMode(Qt.MatchContains)
    box.completer().setCaseSensitivity(Qt.CaseInsensitive)
    box.completer().setMaxVisibleItems(10)
    box.completer().popup().setObjectName("completer")
    return box

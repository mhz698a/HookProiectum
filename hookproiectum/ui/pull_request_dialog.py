"""Selector de Pull Requests abiertos de un repositorio."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from hookproiectum.services.pull_request_service import PullRequestInfo


class PullRequestDialog(QDialog):
    """Permite seleccionar un PR sin introducir su número manualmente."""

    def __init__(self, pull_requests: list[PullRequestInfo], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Obtener Pull Request")
        self.resize(680, 440)
        self.selected_pull_request: PullRequestInfo | None = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Pull Requests abiertos del repositorio:"))

        self.list_widget = QListWidget()
        for pull_request in pull_requests:
            draft_label = " · Draft" if pull_request.is_draft else ""
            label = (
                f"#{pull_request.number}  {pull_request.title}\n"
                f"{pull_request.head_branch}  →  {pull_request.base_branch}{draft_label}"
            )
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, pull_request)
            item.setToolTip(pull_request.url)
            self.list_widget.addItem(item)

        if pull_requests:
            self.list_widget.setCurrentRow(0)
        else:
            self.list_widget.setEnabled(False)

        layout.addWidget(self.list_widget)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
        )
        self.select_button = buttons.addButton(
            "Obtener Pull Request",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.select_button.setEnabled(bool(pull_requests))
        self.select_button.clicked.connect(self._accept_selection)
        buttons.rejected.connect(self.reject)
        self.list_widget.itemDoubleClicked.connect(
            lambda _item: self._accept_selection()
        )
        layout.addWidget(buttons)

    def _accept_selection(self) -> None:
        item = self.list_widget.currentItem()
        if item is None:
            return
        self.selected_pull_request = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

"""Diálogo para inspeccionar los commits pendientes de una rama Git."""

from __future__ import annotations

from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)


class GitBranchChangesDialog(QDialog):
    """Presenta commits y estadísticas de archivos por bajar o subir."""

    def __init__(
        self,
        *,
        branch_name: str,
        direction: str,
        upstream: str,
        commit_count: int,
        details: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        heading = (
            "Cambios por bajar"
            if direction == "incoming"
            else "Cambios por subir"
        )
        self.setWindowTitle(f"{heading} — {branch_name}")
        self.resize(900, 640)
        self.setMinimumSize(640, 420)

        layout = QVBoxLayout(self)
        metadata = QLabel(
            f"Rama local: {branch_name}\n"
            f"Upstream: {upstream}\n"
            f"Commits pendientes: {commit_count}",
            self,
        )
        layout.addWidget(metadata)

        self.details_edit = QPlainTextEdit(self)
        self.details_edit.setReadOnly(True)
        self.details_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.details_edit.setFont(
            QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        )
        self.details_edit.setPlainText(
            details
            or (
                "No hay commits pendientes por bajar."
                if direction == "incoming"
                else "No hay commits pendientes por subir."
            )
        )
        layout.addWidget(self.details_edit, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        copy_button = QPushButton("Copiar cambios", self)
        copy_button.clicked.connect(self.copy_changes)
        buttons.addWidget(copy_button)
        close_button = QPushButton("Cerrar", self)
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    def copy_changes(self) -> None:
        """Copia el listado completo al portapapeles."""
        QApplication.clipboard().setText(self.details_edit.toPlainText())

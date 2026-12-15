"""Diálogo para redactar un Issue de GitHub."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTextEdit,
    QVBoxLayout,
)


class CreateIssueDialog(QDialog):
    """Formulario local para crear un Issue mediante GitHub CLI."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Crear Issue")
        self.resize(620, 500)
        self.setMinimumSize(520, 420)

        layout = QVBoxLayout(self)
        description = QLabel(
            "El Issue se creará en el repositorio seleccionado. "
            "La etiqueta heredada jules se mantiene como valor inicial editable."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        form = QFormLayout()
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Título del Issue")
        self.title_edit.setClearButtonEnabled(True)
        form.addRow("Título:", self.title_edit)

        self.body_edit = QTextEdit()
        self.body_edit.setPlaceholderText("Descripción en Markdown (opcional)")
        self.body_edit.setMinimumHeight(190)
        form.addRow("Descripción:", self.body_edit)

        self.labels_edit = QLineEdit("jules")
        self.labels_edit.setPlaceholderText("bug, enhancement")
        form.addRow("Etiquetas:", self.labels_edit)

        self.assignees_edit = QLineEdit()
        self.assignees_edit.setPlaceholderText("@me, usuario")
        form.addRow("Asignados:", self.assignees_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox()
        self.create_button = buttons.addButton(
            "Crear Issue",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        cancel_button = buttons.addButton(
            "Cancelar",
            QDialogButtonBox.ButtonRole.RejectRole,
        )
        self.create_button.clicked.connect(self.accept)
        cancel_button.clicked.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def issue_title(self) -> str:
        return self.title_edit.text().strip()

    @property
    def issue_body(self) -> str:
        return self.body_edit.toPlainText().strip()

    @property
    def labels(self) -> list[str]:
        return self._parse_csv(self.labels_edit.text())

    @property
    def assignees(self) -> list[str]:
        return self._parse_csv(self.assignees_edit.text())

    @staticmethod
    def _parse_csv(value: str) -> list[str]:
        return [part.strip() for part in value.split(",") if part.strip()]

    def accept(self) -> None:
        if not self.issue_title:
            QMessageBox.warning(
                self,
                "Crear Issue",
                "Escribe un título para el Issue.",
            )
            self.title_edit.setFocus()
            return
        super().accept()

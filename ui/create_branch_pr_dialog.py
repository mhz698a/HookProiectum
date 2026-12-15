"""Formulario para crear una rama y su Pull Request."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTextEdit,
    QVBoxLayout,
)


class CreateBranchPullRequestDialog(QDialog):
    """Solicita los datos y el consentimiento explícito para incluir cambios."""

    def __init__(
        self,
        *,
        base_branch: str,
        has_local_changes: bool,
        change_summary: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Crear rama nueva y Pull Request")
        self.resize(620, 560)
        self.has_local_changes = has_local_changes

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.branch_edit = QLineEdit()
        self.branch_edit.setPlaceholderText("feature/nombre-de-la-rama")
        form.addRow("Nombre de la rama:", self.branch_edit)

        self.base_edit = QLineEdit(base_branch)
        form.addRow("Rama base:", self.base_edit)

        self.commit_message_edit = QLineEdit()
        self.commit_message_edit.setPlaceholderText("Descripción del commit")
        form.addRow("Mensaje del commit:", self.commit_message_edit)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Título del Pull Request")
        form.addRow("Título del PR:", self.title_edit)

        self.body_edit = QTextEdit()
        self.body_edit.setPlaceholderText("Descripción del Pull Request")
        self.body_edit.setMinimumHeight(150)
        form.addRow("Descripción:", self.body_edit)

        layout.addLayout(form)

        if has_local_changes:
            summary = change_summary.strip() or "Hay cambios locales sin confirmar."
            layout.addWidget(QLabel(summary))
            self.include_changes_checkbox = QCheckBox(
                "Incluir todos los cambios detectados (git add --all)"
            )
            self.include_changes_checkbox.setChecked(False)
            layout.addWidget(self.include_changes_checkbox)
            warning = QLabel(
                "La operación no incluirá archivos modificados ni nuevos "
                "hasta que marques explícitamente esta opción."
            )
            warning.setWordWrap(True)
            layout.addWidget(warning)
        else:
            self.include_changes_checkbox = QCheckBox(
                "Incluir todos los cambios detectados (git add --all)"
            )
            self.include_changes_checkbox.setEnabled(False)
            layout.addWidget(self.include_changes_checkbox)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.create_button = buttons.addButton(
            "Crear rama y PR",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.create_button.clicked.connect(self._accept_form)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _accept_form(self) -> None:
        branch = self.branch_edit.text().strip()
        base = self.base_edit.text().strip()
        title = self.title_edit.text().strip()
        commit_message = self.commit_message_edit.text().strip()

        if not branch:
            QMessageBox.warning(self, "Datos incompletos", "Indica el nombre de la rama.")
            return
        if not base:
            QMessageBox.warning(self, "Datos incompletos", "Indica la rama base.")
            return
        if not title:
            QMessageBox.warning(self, "Datos incompletos", "Indica el título del Pull Request.")
            return
        if self.has_local_changes:
            if not self.include_changes_checkbox.isChecked():
                QMessageBox.warning(
                    self,
                    "Cambios locales pendientes",
                    "Debes confirmar explícitamente si se incluirán todos los cambios detectados.",
                )
                return
            if not commit_message:
                QMessageBox.warning(
                    self,
                    "Datos incompletos",
                    "Indica el mensaje del commit que incluirá los cambios.",
                )
                return
        self.accept()

    @property
    def branch_name(self) -> str:
        return self.branch_edit.text().strip()

    @property
    def base_branch(self) -> str:
        return self.base_edit.text().strip()

    @property
    def commit_message(self) -> str:
        return self.commit_message_edit.text().strip()

    @property
    def pull_request_title(self) -> str:
        return self.title_edit.text().strip()

    @property
    def pull_request_body(self) -> str:
        return self.body_edit.toPlainText().strip()

    @property
    def include_local_changes(self) -> bool:
        return self.include_changes_checkbox.isChecked()

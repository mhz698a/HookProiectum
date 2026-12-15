"""Diálogo independiente para ejecutar scripts auxiliares."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)


class ScriptRunnerDialog(QDialog):
    """Conserva el ejecutor Python/Batch fuera de la ventana principal."""

    def __init__(self, repository_path: str, parent=None) -> None:
        super().__init__(parent)
        self.repository_path = os.path.normpath(repository_path)
        self.scripts_directory = Path(__file__).resolve().parents[1] / "scripts"

        self.setWindowTitle("Ejecutar script")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Repositorio: {self.repository_path}"))

        self.script_combo = QComboBox()
        layout.addWidget(QLabel("Script:"))
        layout.addWidget(self.script_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
        )
        self.run_button = buttons.addButton(
            "Ejecutar en CMD",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.run_button.clicked.connect(self._run_script)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._populate_scripts()

    def _populate_scripts(self) -> None:
        self.scripts_directory.mkdir(parents=True, exist_ok=True)
        scripts = sorted(
            path.name
            for path in self.scripts_directory.iterdir()
            if path.is_file() and path.suffix.lower() in {".py", ".bat"}
        )
        self.script_combo.addItems(scripts)
        if not scripts:
            self.script_combo.addItem("(Sin scripts en scripts/)")
            self.run_button.setEnabled(False)

    def _run_script(self) -> None:
        if not os.path.isdir(self.repository_path):
            QMessageBox.warning(
                self,
                "Repositorio no disponible",
                "La carpeta del repositorio ya no existe.",
            )
            return

        script_name = self.script_combo.currentText()
        if not script_name or script_name.startswith("("):
            return

        script_path = self.scripts_directory / script_name
        if not script_path.is_file():
            QMessageBox.warning(
                self,
                "Script no disponible",
                "El archivo seleccionado ya no existe.",
            )
            return

        if script_path.suffix.lower() == ".py":
            command = ["cmd.exe", "/c", sys.executable, str(script_path)]
        else:
            command = ["cmd.exe", "/c", "call", str(script_path)]

        try:
            subprocess.Popen(
                command,
                cwd=self.repository_path,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "No se pudo ejecutar el script",
                str(error),
            )
            return

        self.accept()

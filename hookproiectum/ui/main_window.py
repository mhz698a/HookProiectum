"""Ventana principal de HookProiectum."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QFileDialog,
    QHeaderView,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
)

from hookproiectum.config.repository_store import RepositoryStore
from hookproiectum.services.git_service import GitService
from hookproiectum.services.github_cli_service import GitHubCLIService
from hookproiectum.services.pylance_service import PylanceService
from hookproiectum.services.vscode_service import VSCodeService
from hookproiectum.ui.script_runner_dialog import ScriptRunnerDialog


class HookProiectumWindow(QMainWindow):
    """Interfaz central para administrar repositorios y sus operaciones."""

    WINDOW_TITLE = "HookProiectum"
    WINDOW_SIZE = (1500, 720)
    MINIMUM_SIZE = (1120, 560)
    PENDING_TOOLTIP = "Disponible en una etapa posterior de integración."

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(self.WINDOW_TITLE)
        self.resize(*self.WINDOW_SIZE)
        self.setMinimumSize(*self.MINIMUM_SIZE)

        self.repository_store = RepositoryStore()
        self.git_service = GitService()
        self.github_cli_service = GitHubCLIService()
        self.vscode_service = VSCodeService()
        self.pylance_service = PylanceService(self.vscode_service)
        self.repositories: list[dict[str, Any]] = []
        self._action_implemented: dict[str, bool] = {}
        self._action_requires_pr: dict[str, bool] = {}

        self._load_repositories()
        self._build_menu()
        self._build_table()
        self._build_top_toolbar()
        self._build_bottom_toolbar()
        self.refresh_table()

    # ------------------------------------------------------------------
    # Construcción de interfaz
    # ------------------------------------------------------------------

    def _build_menu(self) -> None:
        tools_menu = self.menuBar().addMenu("Herramientas")
        self.script_runner_action = QAction("Ejecutar script...", self)
        self.script_runner_action.setToolTip(
            "Abrir el ejecutor independiente de scripts Python y Batch."
        )
        self.script_runner_action.triggered.connect(self.open_script_runner)
        tools_menu.addAction(self.script_runner_action)

    def _build_table(self) -> None:
        self.repository_table = QTableWidget(0, 4, self)
        self.repository_table.setObjectName("repositoryTable")
        self.repository_table.setHorizontalHeaderLabels(
            ["Nombre", "Ruta", "Rama", "Pull Request"]
        )

        header = self.repository_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)

        self.repository_table.verticalHeader().setVisible(False)
        self.repository_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.repository_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.repository_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.repository_table.setAlternatingRowColors(True)
        self.repository_table.setShowGrid(True)
        self.repository_table.setSortingEnabled(False)
        self.repository_table.itemSelectionChanged.connect(
            self._update_selection_actions
        )
        self.setCentralWidget(self.repository_table)

    def _build_top_toolbar(self) -> None:
        toolbar = QToolBar("Repositorio")
        toolbar.setObjectName("repositoryToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        self.add_repository_action = QAction("Agregar Repositorio", self)
        self.add_repository_action.triggered.connect(self.add_repository)
        toolbar.addAction(self.add_repository_action)

        self.remove_repository_action = QAction("Eliminar Repositorio", self)
        self.remove_repository_action.setEnabled(False)
        self.remove_repository_action.setToolTip(
            "Elimina el registro seleccionado; no borra la carpeta del disco."
        )
        self.remove_repository_action.triggered.connect(self.remove_repository)
        toolbar.addAction(self.remove_repository_action)

        toolbar.addSeparator()

        self.github_status_action = QAction("GitHub CLI Status", self)
        self.github_status_action.setToolTip(
            "Consultar instalación, versión y cuenta autenticada de GitHub CLI."
        )
        self.github_status_action.triggered.connect(
            lambda: self.show_github_cli_status()
        )
        toolbar.addAction(self.github_status_action)

        self.pylance_action = QAction(
            "Activar/Desactivar Pylance en VS Code", self
        )
        self.pylance_action.setToolTip(
            "Cambiar el estado de Pylance en la configuración de usuario de VS Code."
        )
        self.pylance_action.triggered.connect(lambda: self.toggle_pylance())
        toolbar.addAction(self.pylance_action)

    def _build_bottom_toolbar(self) -> None:
        toolbar = QToolBar("Operaciones del repositorio")
        toolbar.setObjectName("repositoryActionsToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, toolbar)

        action_definitions = [
            (
                "get_refresh_pr",
                "Obtener/Actualizar Pull Request",
                "Obtener un Pull Request o actualizar la rama local.",
                True,
            ),
            (
                "create_branch_pr",
                "Crear rama nueva y PR",
                "Crear una rama, registrar los cambios y abrir un Pull Request.",
                False,
            ),
            (
                "merge_pr",
                "Fusionar Pull Request y volver a Main",
                "Fusionar el Pull Request y actualizar la rama Main local.",
                True,
            ),
            (
                "download_artifacts",
                "Descargar artefactos",
                "Consultar y descargar artefactos de GitHub Actions.",
                False,
            ),
            (
                "manage_artifacts",
                "Gestionar artefactos",
                "Administrar artefactos locales y publicar Releases.",
                False,
            ),
            (
                "create_issue",
                "Crear Issue",
                "Crear un Issue en el repositorio seleccionado.",
                False,
            ),
            (
                "open_explorer",
                "Abrir en el explorador",
                "Abrir la carpeta del repositorio en el Explorador de Windows.",
                False,
            ),
            (
                "tree_view",
                "Obtener vista de árbol",
                "Mostrar el árbol de directorios y los conteos de archivos.",
                False,
            ),
            (
                "pyqt_interfaces",
                "Obtener interfaces de PyQt",
                "Localizar y visualizar interfaces PyQt del repositorio.",
                False,
            ),
        ]

        self.repository_actions: dict[str, QAction] = {}
        for key, label, tooltip, requires_pr in action_definitions:
            action = QAction(label, self)
            action.setToolTip(f"{tooltip} {self.PENDING_TOOLTIP}")
            action.setEnabled(False)
            toolbar.addAction(action)
            self.repository_actions[key] = action
            self._action_implemented[key] = False
            self._action_requires_pr[key] = requires_pr

    # ------------------------------------------------------------------
    # Repositorios y persistencia
    # ------------------------------------------------------------------

    def _load_repositories(self) -> None:
        try:
            self.repositories = self.repository_store.load()
        except (OSError, ValueError) as error:
            self.repositories = []
            QMessageBox.critical(
                self,
                "Configuración de repositorios",
                "No se pudo cargar la lista de repositorios. "
                "El archivo original se ha conservado.\n\n"
                f"{error}",
            )

    def _save_repositories(self) -> bool:
        try:
            self.repository_store.save(self.repositories)
            return True
        except OSError as error:
            QMessageBox.critical(
                self,
                "Error al guardar",
                f"No se pudo guardar la configuración de repositorios.\n\n{error}",
            )
            return False

    def add_repository(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta del repositorio"
        )
        if not folder:
            return

        normalized_path = os.path.normpath(str(Path(folder).expanduser().resolve()))
        normalized_key = os.path.normcase(normalized_path)

        for repository in self.repositories:
            existing_path = os.path.normcase(
                os.path.normpath(str(repository.get("ruta", "")))
            )
            if existing_path == normalized_key:
                QMessageBox.information(
                    self,
                    "Repositorio existente",
                    "Esta carpeta ya está registrada.",
                )
                return

        self.repositories.append(
            {
                "nombre": Path(normalized_path).name,
                "ruta": normalized_path,
            }
        )
        if not self._save_repositories():
            self.repositories.pop()
            return

        self.refresh_table(select_path=normalized_path)

    def remove_repository(self) -> None:
        row = self._selected_row()
        if row is None or row >= len(self.repositories):
            return

        repository = self.repositories[row]
        answer = QMessageBox.question(
            self,
            "Eliminar repositorio",
            "Se eliminará el registro de HookProiectum. "
            "La carpeta y sus archivos no se modificarán.\n\n"
            f"{repository.get('nombre', 'Repositorio')}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        removed_repository = self.repositories.pop(row)
        if not self._save_repositories():
            self.repositories.insert(row, removed_repository)
            return

        self.refresh_table()

    def refresh_table(self, *, select_path: str | None = None) -> None:
        table = self.repository_table
        table.blockSignals(True)
        table.setRowCount(0)

        for row, repository in enumerate(self.repositories):
            name = str(repository.get("nombre") or "Repositorio")
            path = os.path.normpath(str(repository.get("ruta", "")))
            path_exists = bool(path) and os.path.isdir(path)

            if not path_exists:
                branch = "Ruta no disponible"
            elif not self.git_service.is_repository(path):
                branch = "No es Git"
            else:
                branch = self.git_service.current_branch(path) or "No disponible"

            # La identificación de PR se incorpora en la etapa 3.
            pull_request = "—"

            values = (name, path, branch, pull_request)
            table.insertRow(row)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (2, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 1:
                    item.setToolTip(path)
                item.setData(Qt.ItemDataRole.UserRole, path)
                table.setItem(row, column, item)

        table.blockSignals(False)

        if select_path:
            target = os.path.normcase(os.path.normpath(select_path))
            for row in range(table.rowCount()):
                item = table.item(row, 1)
                if item and os.path.normcase(os.path.normpath(item.text())) == target:
                    table.selectRow(row)
                    break

        self._update_selection_actions()

    # ------------------------------------------------------------------
    # Estado contextual de las toolbars
    # ------------------------------------------------------------------

    def _selected_row(self) -> int | None:
        selected_rows = self.repository_table.selectionModel().selectedRows()
        return selected_rows[0].row() if selected_rows else None

    def _selected_repository(self) -> dict[str, Any] | None:
        row = self._selected_row()
        if row is None or row >= len(self.repositories):
            return None
        return self.repositories[row]

    def _selected_pull_request(self) -> str | None:
        row = self._selected_row()
        if row is None:
            return None
        item = self.repository_table.item(row, 3)
        if item is None:
            return None
        value = item.text().strip()
        return value if value and value != "—" else None

    def _update_selection_actions(self) -> None:
        repository_selected = self._selected_repository() is not None
        pull_request_selected = self._selected_pull_request() is not None

        self.remove_repository_action.setEnabled(repository_selected)

        for key, action in self.repository_actions.items():
            enabled = repository_selected and self._action_implemented[key]
            if self._action_requires_pr[key]:
                enabled = enabled and pull_request_selected
            action.setEnabled(enabled)

        self.script_runner_action.setEnabled(repository_selected)


    def show_github_cli_status(self) -> None:
        """Presenta la instalación, versión y autenticación de GitHub CLI."""
        try:
            status = self.github_cli_service.get_status()
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "GitHub CLI Status",
                f"No se pudo consultar el estado de GitHub CLI.\\n\\n{error}",
            )
            return

        lines = [
            f"Instalada: {'Sí' if status.installed else 'No'}",
            f"Versión: {status.version or 'No disponible'}",
            f"Ejecutable: {status.executable or 'No encontrado'}",
            f"Autenticación: {'Activa' if status.authenticated else 'No activa'}",
            f"Cuenta: {status.account or 'No identificada'}",
        ]
        if status.details:
            lines.extend(["", "Detalles:", status.details])

        message = "\\n".join(lines)
        if not status.installed or not status.authenticated:
            QMessageBox.warning(self, "GitHub CLI Status", message)
        else:
            QMessageBox.information(self, "GitHub CLI Status", message)

    def toggle_pylance(self) -> None:
        """Alterna Pylance modificando únicamente python.languageServer."""
        try:
            previous = self.pylance_service.get_status()
            current = self.pylance_service.toggle()
        except FileNotFoundError as error:
            QMessageBox.warning(self, "Pylance en VS Code", str(error))
            return
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "Pylance en VS Code",
                f"No se pudo modificar settings.json.\\n\\n{error}",
            )
            return

        previous_label = "Activado" if previous.enabled else "Desactivado"
        current_label = "Activado" if current.enabled else "Desactivado"
        self.pylance_action.setToolTip(
            f"Estado actual de Pylance: {current_label}. Pulsa para cambiarlo."
        )

        QMessageBox.information(
            self,
            "Pylance en VS Code",
            f"Estado anterior: {previous_label}\\n"
            f"Estado actual: {current_label}\\n\\n"
            f"Configuración modificada: {current.settings_path}\\n\\n"
            "VS Code puede necesitar recargar su ventana para aplicar el cambio.",
        )

    # ------------------------------------------------------------------
    # Herramientas auxiliares
    # ------------------------------------------------------------------

    def open_script_runner(self) -> None:
        repository = self._selected_repository()
        if repository is None:
            return

        dialog = ScriptRunnerDialog(
            str(repository.get("ruta", "")),
            self,
        )
        dialog.exec()

"""Ventana principal de HookProiectum."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QEvent, QThreadPool, QTime, QTimer, Qt, QUrl, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
)

from config.repository_store import RepositoryStore
from config.theme_store import ThemeStore
from services.artifact_service import ArtifactService
from services.git_service import GitService
from services.github_cli_service import GitHubCLIService
from services.issue_service import GitHubIssueService
from services.repository_tree_service import RepositoryTreeService
from services.pull_request_service import PullRequestService
from services.pylance_service import PylanceService
from core.background_task import BackgroundTask
from services.vscode_service import VSCodeService
from ui.artifact_download_dialog import ArtifactDownloadDialog
from ui.artifact_manager_dialog import ArtifactManagerDialog
from ui.create_branch_pr_dialog import CreateBranchPullRequestDialog
from ui.create_issue_dialog import CreateIssueDialog
from ui.pull_request_dialog import PullRequestDialog
from ui.pyqt_interface_dialog import PyQtInterfaceDialog
from ui.repository_tree_dialog import RepositoryTreeDialog
from ui.script_runner_dialog import ScriptRunnerDialog


class HookProiectumWindow(QMainWindow):
    """Interfaz central para administrar repositorios y sus operaciones."""

    WINDOW_TITLE = "HookProiectum"
    WINDOW_SIZE = (1500, 720)
    MINIMUM_SIZE = (1120, 560)
    PENDING_TOOLTIP = "Disponible en una etapa posterior de integración."

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(self.WINDOW_TITLE)
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "icon.png"
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(*self.WINDOW_SIZE)
        self.setMinimumSize(*self.MINIMUM_SIZE)
        self.menuBar().hide()
        self._allow_close = False
        self._tray_service = None

        self.theme_store = ThemeStore()
        self.theme_mode = self.theme_store.load()
        self._effective_theme: str | None = None
        application = QApplication.instance()
        if application is not None:
            # Fusion evita que los controles hereden el aspecto nativo de Windows.
            application.setStyle("Fusion")
        self._apply_theme(force=True)
        self._theme_timer = QTimer(self)
        self._theme_timer.setInterval(60_000)
        self._theme_timer.timeout.connect(self._apply_theme)
        self._theme_timer.start()

        self.repository_store = RepositoryStore()
        self.git_service = GitService()
        self.github_cli_service = GitHubCLIService()
        self.issue_service = GitHubIssueService()
        self.repository_tree_service = RepositoryTreeService()
        self.pull_request_service = PullRequestService()
        self.artifact_service = ArtifactService()
        self.vscode_service = VSCodeService()
        self.pylance_service = PylanceService(self.vscode_service)
        self.repositories: list[dict[str, Any]] = []
        self._repository_branch_cache: dict[str, dict[str, Any]] = {}
        self._repository_refresh_worker: BackgroundTask | None = None
        self._branch_refresh_worker: BackgroundTask | None = None
        self._branch_refresh_context: dict[str, str] | None = None
        self._branch_switch_worker: BackgroundTask | None = None
        self._branch_switch_context: dict[str, str] | None = None
        self._refresh_active_paths: set[str] | None = None
        self._queued_refresh_paths: set[str] = set()
        self._queued_refresh_all = False
        self._queued_refresh_show_summary = False
        self._refresh_show_summary = False
        self._action_implemented: dict[str, bool] = {}
        self._action_requires_pr: dict[str, bool] = {}

        self._load_repositories()
        self._build_table()
        self._build_top_toolbar()
        self._build_bottom_toolbar()
        self.refresh_table()
        QTimer.singleShot(0, self._start_initial_repository_refresh)

    def changeEvent(self, event) -> None:
        """Revalida el PR de la rama activa al volver a la ventana desde otra app."""
        super().changeEvent(event)
        if (
            event.type() == QEvent.Type.ActivationChange
            and self.isActiveWindow()
            and hasattr(self, "repository_table")
            and self._repository_refresh_worker is None
            and self._branch_refresh_worker is None
            and self._branch_switch_worker is None
        ):
            self._sync_selected_repository_pull_request()

    def closeEvent(self, event) -> None:
        """Permite cerrar el servicio, ocultar la ventana o cancelar el cierre."""
        tray_service = self._tray_service
        if tray_service is None or not tray_service.available or self._allow_close:
            event.accept()
            return

        dialog = QMessageBox(self)
        dialog.setWindowTitle("Cerrar HookProiectum")
        dialog.setText("¿Qué deseas hacer con HookProiectum?")
        close_button = dialog.addButton(
            "Cerrar servicio",
            QMessageBox.ButtonRole.DestructiveRole,
        )
        tray_button = dialog.addButton(
            "Minimizar en el tray",
            QMessageBox.ButtonRole.ActionRole,
        )
        cancel_button = dialog.addButton(
            "Cancelar",
            QMessageBox.ButtonRole.RejectRole,
        )
        dialog.setDefaultButton(cancel_button)
        dialog.exec()

        clicked_button = dialog.clickedButton()
        if clicked_button is tray_button:
            event.ignore()
            self.hide()
            return

        if clicked_button is close_button:
            tray_service.icon.hide()
            self._allow_close = True
            event.accept()
            application = QApplication.instance()
            if application is not None:
                application.quit()
            return

        event.ignore()

    # ------------------------------------------------------------------
    # Construcción de interfaz
    # ------------------------------------------------------------------

    def _build_table(self) -> None:
        self.repository_table = QTableWidget(0, 6, self)
        self.repository_table.setObjectName("repositoryTable")
        self.repository_table.setHorizontalHeaderLabels(
            [
                "Nombre",
                "Ruta",
                "Rama",
                "Pendiente Push / Pull",
                "Pull Request",
                "Ejecutable asignado",
            ]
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
        self.repository_table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.repository_table.customContextMenuRequested.connect(
            self._show_repository_context_menu
        )
        self.repository_table.itemSelectionChanged.connect(
            self._on_repository_selection_changed
        )
        self.setCentralWidget(self.repository_table)

    def _show_repository_context_menu(self, position) -> None:
        """Muestra las mismas acciones de la toolbar inferior para la fila."""
        item = self.repository_table.itemAt(position)
        if item is None:
            return

        self.repository_table.selectRow(item.row())
        menu = QMenu(self)
        menu.addActions(list(self.repository_actions.values()))
        menu.exec(self.repository_table.viewport().mapToGlobal(position))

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

        self.refresh_repositories_action = QAction("Actualizar lista", self)
        self.refresh_repositories_action.setToolTip(
            "Volver a consultar el estado local y detectar o actualizar los Pull Requests asociados en GitHub."
        )
        self.refresh_repositories_action.triggered.connect(self.refresh_repositories)
        toolbar.addAction(self.refresh_repositories_action)

        self.restart_service_action = QAction("Reiniciar Servicio", self)
        self.restart_service_action.setToolTip(
            "Iniciar una nueva instancia de HookProiectum y cerrar la actual."
        )
        self.restart_service_action.triggered.connect(
            self.restart_service_with_confirmation
        )
        toolbar.addAction(self.restart_service_action)

        toolbar.addSeparator()

        toolbar.addWidget(QLabel("Tema:", toolbar))
        self.theme_selector = QComboBox(toolbar)
        self.theme_selector.setToolTip(
            "Tema propio de HookProiectum. Automático cambia entre claro y oscuro según la hora local."
        )
        self.theme_selector.addItem("Automático", "automatic")
        self.theme_selector.addItem("Claro", "light")
        self.theme_selector.addItem("Oscuro", "dark")
        theme_index = self.theme_selector.findData(self.theme_mode)
        self.theme_selector.setCurrentIndex(max(0, theme_index))
        self.theme_selector.currentIndexChanged.connect(self._on_theme_changed)
        toolbar.addWidget(self.theme_selector)
        toolbar.addSeparator()

        self.github_status_action = QAction("GitHub CLI Status", self)
        self.github_status_action.setToolTip(
            "Consultar instalación, versión y cuenta autenticada de GitHub CLI."
        )
        self.github_status_action.triggered.connect(self.show_github_cli_status)
        toolbar.addAction(self.github_status_action)

        self.pylance_action = QAction(
            "Activar/Desactivar Pylance en VS Code", self
        )
        self.pylance_action.setToolTip(
            "Cambiar el estado de Pylance en la configuración de usuario de VS Code."
        )
        self.pylance_action.triggered.connect(self.toggle_pylance)
        toolbar.addAction(self.pylance_action)

    def _on_theme_changed(self, index: int) -> None:
        """Persiste el modo elegido y aplica el tema de la aplicación."""
        mode = self.theme_selector.itemData(index)
        if mode not in {"automatic", "light", "dark"}:
            return

        previous_mode = self.theme_mode
        try:
            self.theme_store.save(str(mode))
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self,
                "Tema visual",
                f"No se pudo guardar la preferencia del tema.\n\n{error}",
            )
            self.theme_selector.blockSignals(True)
            self.theme_selector.setCurrentIndex(
                max(0, self.theme_selector.findData(previous_mode))
            )
            self.theme_selector.blockSignals(False)
            return

        self.theme_mode = str(mode)
        self._apply_theme(force=True)

    def _apply_theme(self, force: bool = False) -> None:
        """Aplica paletas propias; Automático usa la hora local, no Windows."""
        application = QApplication.instance()
        if application is None:
            return

        if self.theme_mode == "automatic":
            hour = QTime.currentTime().hour()
            effective_theme = "light" if 7 <= hour < 19 else "dark"
        else:
            effective_theme = self.theme_mode

        if not force and effective_theme == self._effective_theme:
            return

        if effective_theme == "light":
            window = "#F3F5F8"
            surface = "#FFFFFF"
            alternate = "#EEF2F6"
            text = "#202938"
            button = "#E7ECF2"
            border = "#CBD5E1"
            tooltip = "#FFFDF7"
            accent = "#2563EB"
            hover = "#DBEAFE"
        else:
            window = "#1E242D"
            surface = "#151A22"
            alternate = "#202833"
            text = "#E6EAF0"
            button = "#2A3340"
            border = "#3A4655"
            tooltip = "#2A3340"
            accent = "#3978D8"
            hover = "#334155"

        palette = QPalette()
        palette_colors = {
            QPalette.ColorRole.Window: window,
            QPalette.ColorRole.WindowText: text,
            QPalette.ColorRole.Base: surface,
            QPalette.ColorRole.AlternateBase: alternate,
            QPalette.ColorRole.ToolTipBase: tooltip,
            QPalette.ColorRole.ToolTipText: text,
            QPalette.ColorRole.Text: text,
            QPalette.ColorRole.Button: button,
            QPalette.ColorRole.ButtonText: text,
            QPalette.ColorRole.BrightText: "#FFFFFF",
            QPalette.ColorRole.Highlight: accent,
            QPalette.ColorRole.HighlightedText: "#FFFFFF",
            QPalette.ColorRole.Link: accent,
            QPalette.ColorRole.Mid: border,
            QPalette.ColorRole.Dark: border,
            QPalette.ColorRole.Shadow: "#000000",
        }
        for role, color in palette_colors.items():
            palette.setColor(role, QColor(color))
        application.setPalette(palette)
        application.setStyleSheet(
            f"""
            QToolTip {{
                color: {text};
                background-color: {tooltip};
                border: 1px solid {border};
                padding: 4px;
            }}
            QHeaderView::section {{
                color: {text};
                background-color: {button};
                border: 1px solid {border};
                padding: 6px;
            }}
            QTableWidget::item:selected,
            QTreeWidget::item:selected {{
                color: #FFFFFF;
                background-color: {accent};
            }}
            QMenu {{
                color: {text};
                background-color: {surface};
                border: 1px solid {border};
            }}
            QMenu::item:selected {{
                color: #FFFFFF;
                background-color: {accent};
            }}
            QLineEdit, QTextEdit, QPlainTextEdit, QComboBox,
            QSpinBox, QDoubleSpinBox {{
                color: {text};
                background-color: {surface};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px;
                selection-background-color: {accent};
                selection-color: #FFFFFF;
            }}
            QPushButton {{
                color: {text};
                background-color: {button};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 5px 10px;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
            QPushButton:disabled {{
                color: {border};
            }}
            """
        )
        self._effective_theme = effective_theme

    def restart_service_with_confirmation(self) -> None:
        """Pide confirmación antes de reiniciar el proceso residente."""
        answer = QMessageBox.question(
            self,
            "Reiniciar Servicio",
            "¿Deseas reiniciar HookProiectum?\n\n"
            "Se iniciará una nueva instancia y la actual se cerrará.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        tray_service = self._tray_service
        if tray_service is None:
            QMessageBox.critical(
                self,
                "Reiniciar Servicio",
                "El servicio de bandeja todavía no está inicializado.",
            )
            return

        tray_service.restart_service()

    def _build_bottom_toolbar(self) -> None:
        toolbar = QToolBar("Operaciones del repositorio")
        toolbar.setObjectName("repositoryActionsToolbar")
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.addToolBar(Qt.ToolBarArea.BottomToolBarArea, toolbar)

        action_definitions = [
            (
                "refresh_branch",
                "Refrescar rama",
                "Actualizar la rama activa del repositorio desde su upstream mediante fast-forward, sin sobrescribir commits locales.",
                False,
                self.refresh_selected_branch,
            ),
            (
                "switch_branch",
                "Cambiar de rama",
                "Cambiar el checkout del repositorio a otra rama local. Requiere que no haya cambios locales sin confirmar.",
                False,
                self.switch_selected_branch,
            ),
            (
                "view_changes_to_pull",
                "Ver cambios por bajar",
                "Abrir CMD y mostrar los commits y el diff pendientes por bajar en la rama activa.",
                False,
                self.view_branch_changes_to_pull,
            ),
            (
                "view_changes_to_push",
                "Ver cambios por subir",
                "Abrir CMD y mostrar los commits y el diff pendientes por subir en la rama activa.",
                False,
                self.view_branch_changes_to_push,
            ),
            (
                "commit_push",
                "Commit y Push",
                "Preparar los cambios, crear el commit y enviarlo a origin en una consola CMD visible.",
                False,
                self.commit_and_push,
            ),
            (
                "assign_execution",
                "Asignar Ejecución",
                "Seleccionar un archivo .py, .pyw o .bat para asociarlo al repositorio.",
                False,
                self.assign_execution_script,
            ),
            (
                "run_assigned_execution",
                "Ejecutar asignado",
                "Ejecutar el archivo asignado en una consola independiente, sin bloquear HookProiectum.",
                False,
                self.run_assigned_execution_script,
            ),
            (
                "get_refresh_pr",
                "Obtener Pull Request",
                "Seleccionar un PR abierto y obtener su rama local.",
                False,
                self.get_refresh_pull_request,
            ),
            (
                "create_branch_pr",
                "Crear rama nueva y PR",
                "Crear una rama, publicar sus cambios y abrir un Pull Request.",
                False,
                self.create_branch_and_pull_request,
            ),
            (
                "merge_pr",
                "Fusionar Pull Request y volver a rama base",
                "Abrir CMD y ejecutar el merge del PR y la actualización de su rama base.",
                True,
                self.merge_selected_pull_request,
            ),
            (
                "download_artifacts",
                "Descargar artefactos",
                "Consultar y descargar artefactos de GitHub Actions del commit exacto.",
                False,
                self.download_artifacts,
            ),
            (
                "manage_artifacts",
                "Gestionar artefactos",
                "Administrar archivos locales y publicar Releases en GitHub.",
                False,
                self.manage_artifacts,
            ),
            (
                "create_issue",
                "Crear Issue",
                "Crear un Issue en el repositorio seleccionado.",
                False,
                self.create_issue,
            ),
            (
                "open_explorer",
                "Abrir en el explorador",
                "Abrir la carpeta del repositorio en el Explorador de Windows.",
                False,
                self.open_repository_explorer,
            ),
            (
                "open_cmd",
                "Abrir CMD",
                "Abrir una consola CMD directamente en la carpeta del repositorio seleccionado.",
                False,
                self.open_command_prompt,
            ),
            (
                "tree_view",
                "Obtener vista de árbol",
                "Mostrar el árbol de directorios, archivos y conteos de líneas.",
                False,
                self.show_repository_tree,
            ),
            (
                "pyqt_interfaces",
                "Obtener interfaces de PyQt",
                "Seleccionar un archivo Python y visualizar las capturas de sus clases QWidget/QDialog.",
                False,
                self.show_pyqt_interfaces,
            ),
            (
                "run_script",
                "Ejecutar script",
                "Abrir el ejecutor independiente de scripts Python y Batch.",
                False,
                self.open_script_runner,
            ),
        ]

        self.repository_actions: dict[str, QAction] = {}
        for key, label, tooltip, requires_pr, callback in action_definitions:
            action = QAction(label, self)
            if callback is None:
                action.setToolTip(f"{tooltip} {self.PENDING_TOOLTIP}")
                action.setEnabled(False)
            else:
                action.setToolTip(tooltip)
                action.triggered.connect(callback)
            toolbar.addAction(action)
            self.repository_actions[key] = action
            self._action_implemented[key] = callback is not None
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

        new_repository = {
            "nombre": Path(normalized_path).name,
            "ruta": normalized_path,
        }
        self.repositories.append(new_repository)
        if not self._save_repositories():
            self.repositories.pop()
            return

        self.refresh_table(select_path=normalized_path)
        self.refresh_repositories(
            show_summary=False,
            repository_paths={normalized_key},
        )

    @staticmethod
    def _scan_repository_snapshots(
        repository_snapshots: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Consulta Git y GitHub fuera del hilo de la interfaz."""
        git_service = GitService()
        pull_request_service = PullRequestService()
        results: list[dict[str, Any]] = []

        for repository in repository_snapshots:
            path = os.path.normpath(str(repository.get("ruta", "")))
            path_key = os.path.normcase(path)
            exists = bool(path) and os.path.isdir(path)
            is_git = False
            branch = ""
            branch_sync_data = {"state": "not_available"}
            pull_request_data = None
            error_text = ""

            if exists:
                is_git = git_service.is_repository(path)
                if is_git:
                    branch = git_service.current_branch(path) or ""
                    branch_sync_data = git_service.branch_sync_status(path, branch)
                    pull_request = None
                    detection_error = None

                    if branch and not branch.startswith("(detached:"):
                        try:
                            pull_request = pull_request_service.find_for_branch(path, branch)
                        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
                            detection_error = error

                    if pull_request is not None:
                        pull_request_data = pull_request.to_dict()
                    elif detection_error is not None:
                        error_text = str(detection_error)

            results.append(
                {
                    "path": path,
                    "path_key": path_key,
                    "exists": exists,
                    "is_git": is_git,
                    "branch": branch,
                    "branch_sync": branch_sync_data,
                    "pull_request": pull_request_data,
                    "error": error_text,
                    "name": str(repository.get("nombre") or Path(path).name),
                }
            )

        return results

    def _start_initial_repository_refresh(self) -> None:
        """Detecta repositorios y PR al iniciar, sin bloquear ni mostrar diálogos."""
        self.refresh_repositories(show_summary=False)

    def refresh_repositories(
        self,
        checked: bool = False,
        *,
        show_summary: bool = True,
        repository_paths: set[str] | None = None,
    ) -> None:
        """Actualiza ramas y PR en un worker; la interfaz permanece receptiva."""
        if self._branch_switch_worker is not None:
            return

        requested_paths = (
            {os.path.normcase(os.path.normpath(path)) for path in repository_paths}
            if repository_paths is not None
            else None
        )

        if self._repository_refresh_worker is not None:
            active_paths = self._refresh_active_paths
            if active_paths is None:
                return
            if requested_paths is None:
                self._queued_refresh_all = True
                self._queued_refresh_paths.clear()
                self._queued_refresh_show_summary = (
                    self._queued_refresh_show_summary or show_summary
                )
            else:
                missing_paths = requested_paths - active_paths
                if missing_paths and not self._queued_refresh_all:
                    self._queued_refresh_paths.update(missing_paths)
                    self._queued_refresh_show_summary = (
                        self._queued_refresh_show_summary or show_summary
                    )
            return

        snapshots = [
            dict(repository)
            for repository in self.repositories
            if requested_paths is None
            or os.path.normcase(os.path.normpath(str(repository.get("ruta", ""))))
            in requested_paths
        ]
        self._refresh_active_paths = requested_paths
        self._refresh_show_summary = show_summary
        self.refresh_repositories_action.setEnabled(False)
        self.refresh_repositories_action.setText("Actualizando lista...")

        worker = BackgroundTask(
            lambda snapshots=snapshots: HookProiectumWindow._scan_repository_snapshots(
                snapshots
            )
        )
        worker.signals.finished.connect(self._on_repository_refresh_finished)
        worker.signals.failed.connect(self._on_repository_refresh_failed)
        self._repository_refresh_worker = worker
        self._update_selection_actions()
        QThreadPool.globalInstance().start(worker)

    def _finish_repository_refresh(self) -> None:
        self._repository_refresh_worker = None
        self._refresh_active_paths = None
        self.refresh_repositories_action.setText("Actualizar lista")
        self.refresh_repositories_action.setEnabled(True)
        self._update_selection_actions()

        if self._queued_refresh_all or self._queued_refresh_paths:
            run_all = self._queued_refresh_all
            next_paths = None if run_all else set(self._queued_refresh_paths)
            show_summary = self._queued_refresh_show_summary
            self._queued_refresh_all = False
            self._queued_refresh_paths.clear()
            self._queued_refresh_show_summary = False
            QTimer.singleShot(
                0,
                lambda paths=next_paths, summary=show_summary: self.refresh_repositories(
                    show_summary=summary,
                    repository_paths=paths,
                ),
            )

    @pyqtSlot(object)
    def _on_repository_refresh_finished(
        self,
        results: list[dict[str, Any]],
    ) -> None:
        checked = 0
        detected = 0
        updated = 0
        errors: list[str] = []
        selected = self._selected_repository()
        selected_path = (
            os.path.normpath(str(selected.get("ruta", "")))
            if selected is not None
            else None
        )
        modified = False

        for result in results:
            path_key = result["path_key"]
            self._repository_branch_cache[path_key] = result
            if result["is_git"]:
                checked += 1

            repository = next(
                (
                    item
                    for item in self.repositories
                    if os.path.normcase(os.path.normpath(str(item.get("ruta", ""))))
                    == path_key
                ),
                None,
            )
            if repository is None:
                continue

            previous = repository.get("pull_request")
            pull_request_data = result.get("pull_request")
            if isinstance(pull_request_data, dict):
                if (
                    not isinstance(previous, dict)
                    or previous.get("number") != pull_request_data.get("number")
                ):
                    detected += 1
                if previous != pull_request_data:
                    repository["pull_request"] = pull_request_data
                    updated += 1
                    modified = True
            elif result.get("is_git") and not result.get("error") and isinstance(previous, dict):
                # La rama activa ya no tiene un PR asociado. No conservar el PR
                # de una rama anterior (por ejemplo, al volver a main).
                repository.pop("pull_request", None)
                updated += 1
                modified = True

            if result.get("error"):
                errors.append(f"{result['name']}: {result['error']}")

            branch_sync = result.get("branch_sync")
            if isinstance(branch_sync, dict) and branch_sync.get("state") == "error":
                errors.append(
                    f"{result['name']} (sincronización): "
                    f"{branch_sync.get('message') or 'No se pudo comparar con upstream.'}"
                )

        if modified:
            self._save_repositories()

        self.refresh_table(select_path=selected_path)
        show_summary = self._refresh_show_summary
        self._finish_repository_refresh()

        if not show_summary:
            return

        lines = [
            f"Repositorios revisados: {checked}",
            f"Pull Requests detectados: {detected}",
            f"Asociaciones actualizadas: {updated}",
        ]
        if errors:
            lines.extend(["", "No se pudieron consultar algunos repositorios:"])
            lines.extend(errors[:5])
            if len(errors) > 5:
                lines.append(f"... y {len(errors) - 5} más.")
            QMessageBox.warning(
                self,
                "Actualización de repositorios",
                "\n".join(lines),
            )
        else:
            QMessageBox.information(
                self,
                "Actualización de repositorios",
                "\n".join(lines),
            )

    @pyqtSlot(str)
    def _on_repository_refresh_failed(self, error_text: str) -> None:
        show_summary = self._refresh_show_summary
        self._finish_repository_refresh()
        if show_summary:
            QMessageBox.warning(
                self,
                "Actualización de repositorios",
                f"No se pudo completar la actualización en segundo plano.\n\n{error_text}",
            )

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

            scan_data = self._repository_branch_cache.get(
                os.path.normcase(os.path.normpath(path))
            )
            if not path_exists:
                branch = "Ruta no disponible"
            elif scan_data is None:
                branch = "Consultando..."
            elif not scan_data.get("is_git"):
                branch = "No es Git"
            else:
                branch = str(scan_data.get("branch") or "No disponible")

            sync_data = scan_data.get("branch_sync") if scan_data else None
            if not path_exists or not scan_data:
                sync_text = "Consultando..." if path_exists else "—"
                sync_tooltip = "Consultando la rama upstream." if path_exists else ""
            elif not scan_data.get("is_git"):
                sync_text = "—"
                sync_tooltip = "La carpeta no contiene un repositorio Git."
            elif not isinstance(sync_data, dict):
                sync_text = "No disponible"
                sync_tooltip = "No se pudo consultar la sincronización de la rama."
            else:
                sync_state = sync_data.get("state")
                if sync_state == "available":
                    ahead = int(sync_data.get("ahead", 0))
                    behind = int(sync_data.get("behind", 0))
                    if ahead and behind:
                        sync_text = f"↑ {ahead} · ↓ {behind}"
                    elif ahead:
                        sync_text = f"↑ {ahead} por subir"
                    elif behind:
                        sync_text = f"↓ {behind} por bajar"
                    else:
                        sync_text = "Al día"
                    upstream = str(sync_data.get("upstream") or "upstream")
                    sync_tooltip = (
                        f"Rama de seguimiento: {upstream}\n"
                        f"Pendientes por subir: {ahead}\n"
                        f"Pendientes por bajar: {behind}\n"
                        "↑ indica commits locales que aún no están en el remoto.\n"
                        "↓ indica commits del remoto que aún no están en la rama local."
                    )
                elif sync_state == "no_upstream":
                    sync_text = "Sin upstream"
                    sync_tooltip = str(
                        sync_data.get("message")
                        or "La rama no tiene una rama remota de seguimiento configurada."
                    )
                elif sync_state == "not_applicable":
                    sync_text = "No aplica"
                    sync_tooltip = str(sync_data.get("message") or "")
                elif sync_state == "error":
                    sync_text = "No disponible"
                    sync_tooltip = str(sync_data.get("message") or "Error al consultar upstream.")
                else:
                    sync_text = "No disponible"
                    sync_tooltip = "No se pudo determinar la sincronización de la rama."

            pr_data = repository.get("pull_request")
            current_branch = str(scan_data.get("branch") or "") if scan_data else ""
            if (
                isinstance(pr_data, dict)
                and current_branch != str(pr_data.get("head_branch") or "")
            ):
                pr_data = None

            if isinstance(pr_data, dict) and pr_data.get("number"):
                pr_number = pr_data.get("number")
                pr_state = str(pr_data.get("state") or "OPEN").upper()
                pull_request = f"#{pr_number}"
                if pr_state == "MERGED":
                    pull_request += " (merged)"
                elif pr_state == "MERGE_PENDING":
                    pull_request += " (pending)"
                elif pr_state != "OPEN":
                    pull_request += f" ({pr_state.lower()})"
            else:
                pull_request = "—"

            assigned_script = str(repository.get("execution_script") or "").strip()
            values = (
                name,
                path,
                branch,
                sync_text,
                pull_request,
                assigned_script or "—",
            )
            table.insertRow(row)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (2, 3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 1:
                    item.setToolTip(path)
                elif column == 3:
                    item.setToolTip(sync_tooltip)
                elif column == 4 and isinstance(pr_data, dict):
                    item.setToolTip(
                        "\n".join(
                            part
                            for part in (
                                str(pr_data.get("title") or ""),
                                str(pr_data.get("url") or ""),
                                str(pr_data.get("head_branch") or ""),
                            )
                            if part
                        )
                    )
                elif column == 5 and assigned_script:
                    item.setToolTip(assigned_script)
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

    def _selected_pull_request(self) -> int | None:
        repository = self._selected_repository()
        if repository is None:
            return None
        pr_data = repository.get("pull_request")
        if not isinstance(pr_data, dict):
            return None

        repository_path = os.path.normcase(
            os.path.normpath(str(repository.get("ruta", "")))
        )
        scan_data = self._repository_branch_cache.get(repository_path)
        active_branch = str(scan_data.get("branch") or "") if scan_data else ""
        if not active_branch or active_branch != str(pr_data.get("head_branch") or ""):
            return None

        if str(pr_data.get("state") or "OPEN").upper() != "OPEN":
            return None
        try:
            return int(pr_data["number"])
        except (KeyError, TypeError, ValueError):
            return None

    def _on_repository_selection_changed(self) -> None:
        self._update_selection_actions()
        self._sync_selected_repository_pull_request()

    def _sync_selected_repository_pull_request(self) -> None:
        """Solicita en segundo plano la detección del PR del repositorio seleccionado."""
        if self._branch_switch_worker is not None:
            return

        repository = self._selected_repository()
        if repository is None:
            return
        repository_path = os.path.normcase(
            os.path.normpath(str(repository.get("ruta", "")))
        )
        if not repository_path:
            return
        self.refresh_repositories(
            show_summary=False,
            repository_paths={repository_path},
        )

    def _update_selection_actions(self) -> None:
        selected_repository = self._selected_repository()
        repository_selected = selected_repository is not None
        pull_request_selected = self._selected_pull_request() is not None

        self.remove_repository_action.setEnabled(repository_selected)
        assigned_action = self.repository_actions.get("run_assigned_execution")
        if assigned_action is not None:
            assigned_action.setEnabled(
                repository_selected
                and bool(str(selected_repository.get("execution_script") or "").strip())
            )

        for key, action in self.repository_actions.items():
            enabled = repository_selected and self._action_implemented[key]
            if self._action_requires_pr[key]:
                enabled = enabled and pull_request_selected
            action.setEnabled(enabled)

        branch_operations_busy = (
            self._repository_refresh_worker is not None
            or self._branch_refresh_worker is not None
            or self._branch_switch_worker is not None
        )
        for key in (
            "refresh_branch",
            "switch_branch",
            "view_changes_to_pull",
            "view_changes_to_push",
        ):
            action = self.repository_actions.get(key)
            if action is not None:
                action.setEnabled(repository_selected and not branch_operations_busy)

        pull_request_action = self.repository_actions.get("get_refresh_pr")
        if pull_request_action is not None:
            if (
                self._repository_refresh_worker is not None
                or self._branch_refresh_worker is not None
                or self._branch_switch_worker is not None
            ):
                pull_request_action.setEnabled(False)
            elif pull_request_selected:
                pull_request_action.setText("Refrescar Pull Request")
                pull_request_action.setToolTip(
                    "Actualizar directamente el Pull Request asociado usando Windows Terminal."
                )
            else:
                pull_request_action.setText("Obtener Pull Request")
                pull_request_action.setToolTip(
                    "Seleccionar un Pull Request abierto y asociarlo al repositorio."
                )


    def _selected_repository_path(self) -> str | None:
        repository = self._selected_repository()
        if repository is None:
            return None
        path = os.path.normpath(str(repository.get("ruta", "")))
        if not os.path.isdir(path):
            QMessageBox.warning(
                self,
                "Repositorio no disponible",
                f"La carpeta registrada ya no existe:\n{path}",
            )
            return None
        if not self.git_service.is_repository(path):
            QMessageBox.warning(
                self,
                "Repositorio Git no válido",
                "La carpeta seleccionada no contiene un repositorio Git.",
            )
            return None
        return path

    def _show_operation_error(self, title: str, error: Exception) -> None:
        QMessageBox.critical(self, title, str(error))

    def _selected_repository_folder(self) -> str | None:
        """Valida la carpeta registrada sin exigir que siga siendo un repo Git."""
        repository = self._selected_repository()
        if repository is None:
            return None

        path = Path(str(repository.get("ruta", ""))).expanduser()
        if not path.is_dir():
            QMessageBox.warning(
                self,
                "Carpeta no disponible",
                f"La carpeta registrada ya no existe o no es accesible:\n{path}",
            )
            return None
        return str(path.resolve())

    def switch_selected_branch(self) -> None:
        """Actualiza referencias remotas y permite cambiar a una rama local o remota."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        if (
            self._repository_refresh_worker is not None
            or self._branch_refresh_worker is not None
            or self._branch_switch_worker is not None
        ):
            QMessageBox.information(
                self,
                "Cambiar de rama",
                "Hay otra operación de Git en curso. Inténtalo cuando termine.",
            )
            return

        self._branch_switch_context = {"repository_path": repository_path}
        worker = BackgroundTask(
            lambda: self.git_service.available_branches(repository_path)
        )
        worker.signals.finished.connect(self._on_branch_switch_branches_ready)
        worker.signals.failed.connect(self._on_branch_switch_branches_failed)
        self._branch_switch_worker = worker
        self._update_selection_actions()
        QThreadPool.globalInstance().start(worker)

    def _finish_branch_switch(self) -> None:
        """Libera el bloqueo de la consulta/cambio de rama."""
        self._branch_switch_context = None
        self._branch_switch_worker = None
        self._update_selection_actions()

    @pyqtSlot(object)
    def _on_branch_switch_branches_ready(self, result: dict[str, Any]) -> None:
        """Muestra ramas locales y remotas después de actualizar los remotos."""
        context = self._branch_switch_context
        if context is None:
            self._finish_branch_switch()
            return

        repository_path = context["repository_path"]
        branches = result.get("branches", [])
        if not branches:
            self._finish_branch_switch()
            QMessageBox.information(
                self,
                "Cambiar de rama",
                "No se encontraron ramas locales ni remotas. Comprueba que el "
                "repositorio tenga un remoto configurado en GitHub.",
            )
            return

        options = [str(item["label"]) for item in branches]
        current_branch = str(result.get("current_branch") or "")
        current_index = next(
            (
                index
                for index, item in enumerate(branches)
                if item.get("remote") is None
                and item.get("branch") == current_branch
            ),
            0,
        )
        selected_label, accepted = QInputDialog.getItem(
            self,
            "Cambiar de rama",
            "Selecciona una rama local o remota:",
            options,
            current_index,
            False,
        )
        if not accepted or not selected_label:
            self._finish_branch_switch()
            return

        selected = next(
            (item for item in branches if item.get("label") == selected_label),
            None,
        )
        if selected is None:
            self._finish_branch_switch()
            return

        branch_name = str(selected["branch"])
        remote_name_value = selected.get("remote")
        remote_name = str(remote_name_value) if remote_name_value else None

        if current_branch == branch_name and remote_name is None:
            self._finish_branch_switch()
            QMessageBox.information(
                self,
                "Cambiar de rama",
                f"La rama '{branch_name}' ya está activa.",
            )
            return

        try:
            if self.git_service.has_uncommitted_changes(repository_path):
                self._finish_branch_switch()
                QMessageBox.warning(
                    self,
                    "Cambios locales pendientes",
                    "No se puede cambiar de rama mientras existan cambios locales "
                    "sin confirmar, incluidos archivos nuevos. Confirma los cambios "
                    "o guárdalos antes de continuar.",
                )
                return

            checkout_result = self.git_service.switch_to_remote_branch(
                repository_path,
                branch_name,
                remote_name=remote_name,
            )
            if not checkout_result.ok:
                target = (
                    f"{remote_name}/{branch_name}"
                    if remote_name
                    else branch_name
                )
                active_branch = self.git_service.current_branch(repository_path)
                if remote_name and active_branch == branch_name:
                    prefix = (
                        f"Se activó la rama local '{branch_name}' y se configuró "
                        f"'{target}' como upstream, pero no se pudo completar la "
                        "sincronización mediante fast-forward. No se descartaron "
                        "commits locales; se actualizará el estado Push/Pull."
                    )
                else:
                    prefix = f"No se pudo cambiar a la rama '{target}'."
                raise RuntimeError(
                    self.git_service._error_text(prefix, checkout_result)
                )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._finish_branch_switch()
            path_key = os.path.normcase(os.path.normpath(repository_path))
            self._repository_branch_cache.pop(path_key, None)
            self.refresh_table(select_path=repository_path)
            self.refresh_repositories(
                show_summary=False,
                repository_paths={path_key},
            )
            self._show_operation_error("Cambiar de rama", error)
            return

        self._finish_branch_switch()
        path_key = os.path.normcase(os.path.normpath(repository_path))
        self._repository_branch_cache.pop(path_key, None)
        self.refresh_table(select_path=repository_path)
        QMessageBox.information(
            self,
            "Cambiar de rama",
            f"El repositorio ahora está en la rama '{branch_name}'. "
            "La sincronización y el estado Push/Pull se están actualizando.",
        )
        self.refresh_repositories(
            show_summary=False,
            repository_paths={path_key},
        )

    @pyqtSlot(str)
    def _on_branch_switch_branches_failed(self, error_text: str) -> None:
        """Muestra errores de fetch o de consulta de ramas remotas."""
        context = self._branch_switch_context
        self._finish_branch_switch()
        if context is None:
            return

        QMessageBox.warning(
            self,
            "Cambiar de rama",
            "No se pudieron actualizar ni consultar las ramas remotas. "
            "No se cambió el checkout del repositorio.\n\n"
            f"{error_text}",
        )

    def refresh_selected_branch(self) -> None:
        """Actualiza la rama activa del repositorio sin solicitar otra rama."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        if (
            self._repository_refresh_worker is not None
            or self._branch_refresh_worker is not None
        ):
            QMessageBox.information(
                self,
                "Refrescar rama",
                "Hay otra operación de Git en curso. Inténtalo cuando termine.",
            )
            return

        try:
            branch_name = self.git_service.current_branch(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Refrescar rama", error)
            return

        if not branch_name or branch_name.startswith("(detached:"):
            QMessageBox.warning(
                self,
                "Refrescar rama",
                "El repositorio no tiene una rama activa porque HEAD está en "
                "estado detached. Cambia primero a una rama local.",
            )
            return

        self._branch_refresh_context = {
            "repository_path": repository_path,
            "branch_name": branch_name,
        }
        worker = BackgroundTask(
            lambda: self.git_service.refresh_branch(repository_path, branch_name)
        )
        worker.signals.finished.connect(self._on_branch_refresh_finished)
        worker.signals.failed.connect(self._on_branch_refresh_failed)
        self._branch_refresh_worker = worker
        self._update_selection_actions()
        QThreadPool.globalInstance().start(worker)

    @pyqtSlot(object)
    def _on_branch_refresh_finished(self, result: dict[str, Any]) -> None:
        """Procesa el resultado del refresco en el hilo de la interfaz."""
        context = self._branch_refresh_context
        self._branch_refresh_context = None
        self._branch_refresh_worker = None
        self._update_selection_actions()
        if context is None:
            return

        branch_name = context["branch_name"]
        if result.get("state") == "no_upstream":
            QMessageBox.warning(
                self,
                "Refrescar rama",
                str(
                    result.get("message")
                    or f"La rama '{branch_name}' no tiene upstream configurado."
                ),
            )
        else:
            QMessageBox.information(
                self,
                "Refrescar rama",
                str(
                    result.get("message")
                    or f"Se completó la consulta de la rama '{branch_name}'."
                ),
            )

        repository_path = context["repository_path"]
        path_key = os.path.normcase(os.path.normpath(repository_path))
        self.refresh_repositories(
            show_summary=False,
            repository_paths={path_key},
        )

    @pyqtSlot(str)
    def _on_branch_refresh_failed(self, error_text: str) -> None:
        """Muestra los errores del refresco sin cerrar la aplicación."""
        context = self._branch_refresh_context
        self._branch_refresh_context = None
        self._branch_refresh_worker = None
        self._update_selection_actions()
        if context is None:
            return

        QMessageBox.warning(
            self,
            "Refrescar rama",
            "No se pudo actualizar la rama. No se realizó un reset ni se "
            "sobrescribieron commits locales.\n\n"
            f"{error_text}",
        )
        repository_path = context["repository_path"]
        path_key = os.path.normcase(os.path.normpath(repository_path))
        self.refresh_repositories(
            show_summary=False,
            repository_paths={path_key},
        )

    def view_branch_changes_to_pull(self) -> None:
        """Abre CMD con los commits y cambios pendientes por bajar de la rama activa."""
        self._open_current_branch_sync_changes("incoming")

    def view_branch_changes_to_push(self) -> None:
        """Abre CMD con los commits y cambios pendientes por subir de la rama activa."""
        self._open_current_branch_sync_changes("outgoing")

    def _open_current_branch_sync_changes(self, direction: str) -> None:
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        title = (
            "Cambios por bajar"
            if direction == "incoming"
            else "Cambios por subir"
        )
        try:
            self.git_service.open_branch_sync_terminal(
                repository_path,
                direction,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error(title, error)

    # ------------------------------------------------------------------
    # Issues y herramientas de repositorio
    # ------------------------------------------------------------------

    def commit_and_push(self) -> None:
        """Abre CMD para confirmar y publicar los cambios del repositorio seleccionado."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        try:
            self.git_service.open_commit_push_terminal(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Commit y Push", error)

    def assign_execution_script(self) -> None:
        """Asocia al repositorio un archivo Python, Python windowed o Batch."""
        repository = self._selected_repository()
        if repository is None:
            return

        selected_file, _filter = QFileDialog.getOpenFileName(
            self,
            "Asignar archivo de ejecución",
            str(Path(str(repository.get("ruta", ""))).expanduser()),
            "Archivos ejecutables (*.py *.pyw *.bat)",
        )
        if not selected_file:
            return

        script_path = Path(selected_file).expanduser().resolve()
        if not script_path.is_file() or script_path.suffix.lower() not in {
            ".py", ".pyw", ".bat"
        }:
            QMessageBox.warning(
                self,
                "Archivo no válido",
                "Selecciona un archivo existente con extensión .py, .pyw o .bat.",
            )
            return

        previous_value = repository.get("execution_script")
        repository["execution_script"] = str(script_path)
        if not self._save_repositories():
            if previous_value is None:
                repository.pop("execution_script", None)
            else:
                repository["execution_script"] = previous_value
            return

        self.refresh_table(select_path=str(repository.get("ruta", "")))

    def run_assigned_execution_script(self) -> None:
        """Ejecuta el archivo asignado en una consola independiente."""
        repository = self._selected_repository()
        if repository is None:
            return

        repository_path = Path(str(repository.get("ruta", ""))).expanduser()
        script_path = Path(str(repository.get("execution_script") or "")).expanduser()
        if not repository_path.is_dir():
            QMessageBox.warning(
                self, "Repositorio no disponible",
                f"La carpeta del repositorio no existe:\n{repository_path}",
            )
            return
        if not script_path.is_file() or script_path.suffix.lower() not in {
            ".py", ".pyw", ".bat"
        }:
            QMessageBox.warning(
                self, "Ejecución no disponible",
                "El archivo asignado no existe o ya no tiene una extensión compatible. "
                "Vuelve a usar Asignar Ejecución.",
            )
            return

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        suffix = script_path.suffix.lower()
        if suffix in {".py", ".pyw"}:
            python_executable = Path(sys.executable)
            if python_executable.name.lower() == "pythonw.exe":
                python_executable = python_executable.with_name("python.exe")
            command = [
                command_shell, "/k", str(python_executable), str(script_path)
            ]
        else:
            command = [command_shell, "/k", "call", str(script_path)]

        try:
            subprocess.Popen(
                command,
                cwd=str(repository_path.resolve()),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            QMessageBox.critical(
                self, "No se pudo ejecutar el archivo", str(error)
            )

    def create_issue(self) -> None:
        """Redacta y crea un Issue en el repositorio seleccionado."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        try:
            status = self.github_cli_service.get_status()
        except (OSError, RuntimeError, ValueError) as error:
            self._show_operation_error("Crear Issue", error)
            return

        if not status.installed or not status.authenticated:
            detail = status.details or "GitHub CLI no está autenticada."
            QMessageBox.warning(
                self,
                "Crear Issue",
                "Se necesita GitHub CLI instalada y autenticada para crear un Issue.\n\n"
                f"{detail}",
            )
            return

        dialog = CreateIssueDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            issue_url = self.issue_service.create_issue(
                repository_path,
                title=dialog.issue_title,
                body=dialog.issue_body,
                labels=dialog.labels,
                assignees=dialog.assignees,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Crear Issue", error)
            return

        QMessageBox.information(
            self,
            "Issue creado",
            f"El Issue se creó correctamente.\n\n{issue_url}",
        )

    def open_repository_explorer(self) -> None:
        """Abre la carpeta registrada en el explorador del sistema."""
        repository_path = self._selected_repository_folder()
        if repository_path is None:
            return

        opened = QDesktopServices.openUrl(
            QUrl.fromLocalFile(repository_path)
        )
        if not opened:
            QMessageBox.warning(
                self,
                "Abrir en el explorador",
                "Windows no pudo abrir la carpeta seleccionada.\n\n"
                f"{repository_path}",
            )

    def open_command_prompt(self) -> None:
        """Abre CMD con el directorio de trabajo en el repositorio seleccionado."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        try:
            self.git_service.open_command_prompt(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Abrir CMD", error)

    def show_repository_tree(self) -> None:
        """Muestra el árbol, los conteos y la acción para copiar el resultado."""
        repository_path = self._selected_repository_folder()
        if repository_path is None:
            return

        try:
            dialog = RepositoryTreeDialog(
                repository_path,
                self.repository_tree_service,
                self,
            )
            dialog.exec()
        except (OSError, RuntimeError, ValueError) as error:
            self._show_operation_error("Vista de árbol", error)

    def show_pyqt_interfaces(self) -> None:
        """Selecciona un archivo Python del repositorio y abre sus interfaces."""
        repository_path = self._selected_repository_folder()
        if repository_path is None:
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo Python con interfaces PyQt",
            repository_path,
            "Archivos Python (*.py *.pyw)",
        )
        if not file_path:
            return

        repository_root = Path(repository_path).resolve()
        selected_file = Path(file_path).resolve()
        try:
            selected_file.relative_to(repository_root)
        except ValueError:
            QMessageBox.warning(
                self,
                "Archivo fuera del repositorio",
                "Selecciona un archivo que esté dentro de la carpeta del "
                "repositorio activo.",
            )
            return

        if selected_file.suffix.lower() not in {".py", ".pyw"}:
            QMessageBox.warning(
                self,
                "Archivo no válido",
                "La vista de interfaces solo admite archivos .py y .pyw.",
            )
            return

        try:
            dialog = PyQtInterfaceDialog(
                str(repository_root),
                str(selected_file),
                self,
            )
            dialog.exec()
        except (OSError, RuntimeError, ValueError) as error:
            self._show_operation_error("Interfaces PyQt", error)

    # ------------------------------------------------------------------
    # Pull Requests
    # ------------------------------------------------------------------

    def get_refresh_pull_request(self) -> None:
        """Obtiene un PR nuevo o refresca directamente el PR ya asociado."""
        repository_path = self._selected_repository_path()
        if repository_path is None:
            return

        repository = self._selected_repository()
        if repository is None:
            return
        if self._repository_refresh_worker is not None:
            QMessageBox.information(
                self,
                "Detección en curso",
                "La detección de Pull Requests sigue ejecutándose en segundo plano. "
                "Espera a que termine antes de obtener o refrescar un PR.",
            )
            return

        try:
            if self.git_service.has_uncommitted_changes(repository_path):
                QMessageBox.warning(
                    self,
                    "Cambios locales pendientes",
                    "No se puede cambiar a la rama de un Pull Request mientras "
                    "existan cambios locales sin confirmar. Guarda o confirma "
                    "esos cambios antes de continuar.",
                )
                return

            selected = None
            associated_number = self._selected_pull_request()
            if associated_number is not None:
                # Cuando ya existe una asociación, se refresca ese PR directamente.
                selected = self.pull_request_service.get(
                    repository_path,
                    associated_number,
                )
                if selected.state != "OPEN":
                    repository.pop("pull_request", None)
                    self._save_repositories()
                    self.refresh_table(select_path=repository_path)
                    selected = None

            if selected is None:
                pull_requests = self.pull_request_service.list_open(repository_path)
                if not pull_requests:
                    QMessageBox.information(
                        self,
                        "Pull Requests",
                        "No hay Pull Requests abiertos en este repositorio.",
                    )
                    return

                dialog = PullRequestDialog(pull_requests, self)
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                selected = dialog.selected_pull_request
                if selected is None:
                    return

            terminal_name = self.pull_request_service.open_update_terminal(
                repository_path,
                selected.number,
            )
            # La asociación se guarda cuando el escaneo confirme que el
            # checkout dejó activa la rama head del PR seleccionado.
            self.refresh_table(select_path=repository_path)

            QMessageBox.information(
                self,
                "Actualización iniciada",
                f"Se abrió {terminal_name} para refrescar el Pull Request "
                f"#{selected.number}.\n\n"
                "El proceso de Git y GitHub CLI se ejecuta en esa terminal; "
                "su salida y cualquier error permanecerán visibles.",
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Obtener Pull Request", error)

    def create_branch_and_pull_request(self) -> None:
        """Crea una rama, publica los cambios explícitamente seleccionados y el PR."""
        repository = self._selected_repository()
        repository_path = self._selected_repository_path()
        if repository is None or repository_path is None:
            return

        try:
            status_text = self.git_service.status_porcelain(repository_path)
            has_changes = bool(status_text.strip())
            base_branch = self.pull_request_service.default_branch(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Crear rama y Pull Request", error)
            return

        if has_changes:
            change_lines = status_text.splitlines()
            summary = (
                f"Git detectó {len(change_lines)} entrada(s) con cambios locales. "
                "Se incluirán únicamente si se marca la casilla."
            )
        else:
            summary = ""

        dialog = CreateBranchPullRequestDialog(
            base_branch=base_branch,
            has_local_changes=has_changes,
            change_summary=summary,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self.git_service.validate_branch_name(
                repository_path,
                dialog.branch_name,
            )
            if self.git_service.branch_exists(repository_path, dialog.branch_name):
                raise ValueError(
                    f"La rama local '{dialog.branch_name}' ya existe."
                )

            created_branch = self.git_service.create_branch(
                repository_path,
                dialog.branch_name,
            )
            if not created_branch.ok:
                raise RuntimeError(
                    self.git_service._error_text(
                        "No se pudo crear la rama local.",
                        created_branch,
                    )
                )

            if has_changes:
                staged = self.git_service.stage_all(repository_path)
                if not staged.ok:
                    raise RuntimeError(
                        self.git_service._error_text(
                            "La rama se creó, pero no se pudieron preparar los cambios.",
                            staged,
                        )
                    )

                committed = self.git_service.commit(
                    repository_path,
                    dialog.commit_message,
                )
                if not committed.ok:
                    raise RuntimeError(
                        self.git_service._error_text(
                            "La rama se creó, pero no se pudo crear el commit.",
                            committed,
                        )
                    )

            pushed = self.git_service.push_upstream(
                repository_path,
                dialog.branch_name,
            )
            if not pushed.ok:
                raise RuntimeError(
                    self.git_service._error_text(
                        "La rama se creó localmente, pero no se pudo publicar en origin.",
                        pushed,
                    )
                )

            pull_request = self.pull_request_service.create(
                repository_path,
                branch=dialog.branch_name,
                base_branch=dialog.base_branch,
                title=dialog.pull_request_title,
                body=dialog.pull_request_body,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self.refresh_table(select_path=repository_path)
            self._show_operation_error("Crear rama y Pull Request", error)
            return

        repository["pull_request"] = pull_request.to_dict()
        if not self._save_repositories():
            QMessageBox.warning(
                self,
                "Pull Request creado",
                f"El PR #{pull_request.number} se creó, pero no se pudo guardar "
                "su asociación en la configuración local.",
            )

        self.refresh_table(select_path=repository_path)
        QMessageBox.information(
            self,
            "Pull Request creado",
            f"Rama: {pull_request.head_branch}\n"
            f"Pull Request: #{pull_request.number}\n"
            f"Título: {pull_request.title}\n\n"
            f"{pull_request.url}",
        )

    def merge_selected_pull_request(self) -> None:
        """Abre CMD inmediatamente para fusionar el PR y actualizar la rama base."""
        repository = self._selected_repository()
        repository_path = self._selected_repository_path()
        number = self._selected_pull_request()
        if repository is None or repository_path is None or number is None:
            return

        try:
            has_local_changes = self.git_service.has_uncommitted_changes(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Fusionar Pull Request", error)
            return

        if has_local_changes:
            QMessageBox.warning(
                self,
                "Cambios locales pendientes",
                "No se puede fusionar el Pull Request mientras existan cambios "
                "locales sin confirmar. Guarda o confirma esos cambios antes "
                "de continuar.",
            )
            return

        pull_request = repository.get("pull_request")
        if not isinstance(pull_request, dict):
            QMessageBox.warning(
                self,
                "Pull Request no disponible",
                "No se encontró la asociación del Pull Request con la rama activa. "
                "Actualiza la lista de repositorios.",
            )
            return

        title = str(pull_request.get("title") or "(Sin título)")
        head_branch = str(pull_request.get("head_branch") or "")
        base_branch = str(pull_request.get("base_branch") or "rama base")
        draft_notice = (
            "El PR es Draft y CMD lo marcará como listo antes de fusionarlo.\n\n"
            if pull_request.get("is_draft")
            else ""
        )
        answer = QMessageBox.question(
            self,
            "Fusionar Pull Request",
            f"¿Fusionar el Pull Request #{number}?\n\n"
            f"{title}\n"
            f"{head_branch} → {base_branch}\n\n"
            f"{draft_notice}"
            "Después del merge, CMD actualizará la rama base mediante "
            "fetch, checkout y pull --ff-only.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            # La terminal se abre antes de iniciar cualquier operación de merge.
            # El script realiza allí el merge completo y mantiene CMD visible.
            self.pull_request_service.open_merge_terminal(repository_path, number)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Fusionar Pull Request", error)

    # ------------------------------------------------------------------
    # Artefactos y Releases
    # ------------------------------------------------------------------

    def _artifact_source_branch(self, repository_path: str) -> str:
        """Obtiene la rama local activa para consultar sus ejecuciones recientes."""
        branch = self.git_service.current_branch(repository_path)
        if not branch or branch.startswith("(detached:"):
            raise ValueError(
                "No se pudo determinar la rama activa. Selecciona un repositorio "
                "que tenga una rama local abierta."
            )
        return branch

    def download_artifacts(self) -> None:
        """Consulta los workflows recientes de la rama activa y descarga el artefacto elegido."""
        repository = self._selected_repository()
        repository_path = self._selected_repository_path()
        if repository is None or repository_path is None:
            return

        try:
            branch = self._artifact_source_branch(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self._show_operation_error("Localizar artefactos", error)
            return

        dialog = ArtifactDownloadDialog(
            self.artifact_service,
            repository_path,
            branch=branch,
            parent=self,
        )
        dialog.exec()

        downloaded_files: list[str] = []
        for downloaded_directory in dialog.downloaded_paths:
            directory = Path(downloaded_directory)
            if not directory.is_dir():
                continue
            for file_path in directory.rglob("*"):
                if file_path.is_file():
                    downloaded_files.append(str(file_path.resolve()))

        if downloaded_files:
            current_paths = repository.get("artifact_files", [])
            if not isinstance(current_paths, list):
                current_paths = []
            normalized = {
                os.path.normcase(os.path.normpath(str(item)))
                for item in current_paths
                if isinstance(item, str)
            }
            for file_path in downloaded_files:
                key = os.path.normcase(os.path.normpath(file_path))
                if key not in normalized:
                    current_paths.append(file_path)
                    normalized.add(key)
            repository["artifact_files"] = current_paths
            if self._save_repositories():
                QMessageBox.information(
                    self,
                    "Artefactos registrados",
                    f"Se incorporaron {len(downloaded_files)} archivo(s) "
                    "descargado(s) al gestor del repositorio.",
                )

    def manage_artifacts(self) -> None:
        """Abre el gestor de archivos locales y publicación de Releases."""
        repository = self._selected_repository()
        repository_path = self._selected_repository_path()
        if repository is None or repository_path is None:
            return

        try:
            target_branch = self.pull_request_service.default_branch(repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError):
            target_branch = self.git_service.current_branch(repository_path) or ""

        stored_assets = repository.get("artifact_files", [])
        if not isinstance(stored_assets, list):
            stored_assets = []

        dialog = ArtifactManagerDialog(
            self.artifact_service,
            repository_path,
            repository_name=str(repository.get("nombre") or Path(repository_path).name),
            asset_paths=[item for item in stored_assets if isinstance(item, str)],
            target_branch=target_branch,
            parent=self,
        )
        dialog.exec()

        repository["artifact_files"] = dialog.asset_paths
        self._save_repositories()

    # ------------------------------------------------------------------
    # Herramientas superiores
    # ------------------------------------------------------------------

    def show_github_cli_status(self) -> None:
        """Presenta la instalación, versión y autenticación de GitHub CLI."""
        try:
            status = self.github_cli_service.get_status()
        except (OSError, RuntimeError, ValueError) as error:
            QMessageBox.critical(
                self,
                "GitHub CLI Status",
                f"No se pudo consultar el estado de GitHub CLI.\n\n{error}",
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

        message = "\n".join(lines)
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
                f"No se pudo modificar settings.json.\n\n{error}",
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
            f"Estado anterior: {previous_label}\n"
            f"Estado actual: {current_label}\n\n"
            f"Configuración modificada: {current.settings_path}\n\n"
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

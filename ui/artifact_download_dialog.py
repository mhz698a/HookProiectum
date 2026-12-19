"""Diálogo para consultar workflows recientes y descargar sus artefactos."""

from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from services.artifact_service import (
    ArtifactService,
    WorkflowArtifactInfo,
    WorkflowRunInfo,
)


class ArtifactDownloadDialog(QDialog):
    """Permite elegir una ejecución reciente y su artefacto por run ID exacto."""

    def __init__(
        self,
        service: ArtifactService,
        repository_path: str,
        *,
        branch: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.repository_path = os.path.normpath(repository_path)
        self.branch = branch
        self.downloaded_paths: list[str] = []
        self.runs: list[WorkflowRunInfo] = []

        self.setWindowTitle("Descargar artefactos de GitHub Actions")
        self.resize(980, 640)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            f"Rama activa: {branch}    ·    Workflows recientes (hasta 100 ejecuciones)"
        ))

        run_row = QHBoxLayout()
        run_row.addWidget(QLabel("Ejecución de workflow:"))
        self.run_combo = QComboBox()
        self.run_combo.currentIndexChanged.connect(self._load_artifacts)
        run_row.addWidget(self.run_combo, 1)

        self.refresh_runs_button = QPushButton("Actualizar ejecuciones")
        self.refresh_runs_button.clicked.connect(self._load_runs)
        run_row.addWidget(self.refresh_runs_button)
        layout.addLayout(run_row)

        self.run_details_label = QLabel("Selecciona una ejecución.")
        self.run_details_label.setWordWrap(True)
        layout.addWidget(self.run_details_label)

        self.artifacts_table = QTableWidget(0, 5)
        self.artifacts_table.setHorizontalHeaderLabels(
            ["Artefacto", "Tamaño", "Creado", "Expira", "Estado"]
        )
        self.artifacts_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.artifacts_table.verticalHeader().setVisible(False)
        self.artifacts_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.artifacts_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self.artifacts_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        layout.addWidget(self.artifacts_table, 1)

        destination_row = QHBoxLayout()
        destination_row.addWidget(QLabel("Carpeta de descarga:"))
        default_destination = (
            Path.home()
            / "Downloads"
            / "HookProiectum"
            / Path(self.repository_path).name
        )
        self.destination_edit = QLineEdit(str(default_destination))
        destination_row.addWidget(self.destination_edit, 1)
        browse_button = QPushButton("Examinar...")
        browse_button.clicked.connect(self._choose_destination)
        destination_row.addWidget(browse_button)
        layout.addLayout(destination_row)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QDialogButtonBox()
        self.download_button = buttons.addButton(
            "Descargar seleccionado",
            QDialogButtonBox.ButtonRole.ActionRole,
        )
        self.download_button.setEnabled(False)
        self.download_button.clicked.connect(self._download_selected)
        close_button = buttons.addButton(
            "Cerrar",
            QDialogButtonBox.ButtonRole.RejectRole,
        )
        close_button.clicked.connect(self.reject)
        layout.addWidget(buttons)

        self._load_runs()

    def _load_runs(self) -> None:
        self.refresh_runs_button.setEnabled(False)
        self.run_combo.blockSignals(True)
        self.run_combo.clear()
        self.artifacts_table.setRowCount(0)
        self.download_button.setEnabled(False)
        self.status_label.setText(
            f"Consultando las ejecuciones recientes de la rama '{self.branch}'..."
        )

        try:
            self.runs = self.service.list_runs(
                self.repository_path,
                branch=self.branch,
                limit=100,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self.runs = []
            self.run_combo.blockSignals(False)
            self.refresh_runs_button.setEnabled(True)
            self.status_label.setText(str(error))
            QMessageBox.critical(self, "Consultar ejecuciones", str(error))
            return

        for run in self.runs:
            conclusion = run.conclusion or run.status
            commit_short = run.commit_sha[:10] if run.commit_sha else "SHA no disponible"
            run_number = run.run_number or run.run_id
            label = (
                f"{run.workflow_name}  ·  #{run_number}  ·  "
                f"{commit_short}  ·  {run.status} / {conclusion}  ·  {run.created_at}"
            )
            self.run_combo.addItem(label, run)

        if self.runs:
            self.run_combo.setCurrentIndex(0)
        self.run_combo.blockSignals(False)
        self.refresh_runs_button.setEnabled(True)

        if not self.runs:
            self.run_details_label.setText(
                f"No hay ejecuciones recientes para la rama '{self.branch}'."
            )
            self.status_label.setText(
                "GitHub CLI no devolvió workflows en las últimas 100 ejecuciones de esta rama."
            )
            return

        self._load_artifacts(self.run_combo.currentIndex())

    def _load_artifacts(self, index: int) -> None:
        self.artifacts_table.setRowCount(0)
        self.download_button.setEnabled(False)
        run = self.run_combo.currentData()
        if not isinstance(run, WorkflowRunInfo):
            return

        run_number = run.run_number or run.run_id
        self.run_details_label.setText(
            f"{run.display_title}\n"
            f"Workflow: {run.workflow_name} · Rama: {run.branch}\n"
            f"Ejecución: #{run_number} (ID {run.run_id})\n"
            f"Commit exacto de esta ejecución: {run.commit_sha or 'No disponible'}\n"
            f"Creado: {run.created_at}\n"
            f"Estado: {run.status} / {run.conclusion or 'sin conclusión'}"
        )
        self.status_label.setText(
            f"Consultando artefactos de la ejecución #{run_number}..."
        )

        try:
            artifacts = self.service.list_artifacts(
                self.repository_path,
                run.run_id,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self.status_label.setText(str(error))
            return

        for row, artifact in enumerate(artifacts):
            self.artifacts_table.insertRow(row)
            state = "Expirado" if artifact.expired else "Disponible"
            if not run.is_completed and not artifact.expired:
                state += " · workflow en curso"
            elif run.is_completed and run.conclusion and not run.is_successful and not artifact.expired:
                state += f" · ejecución {run.conclusion}"
            values = (
                artifact.name,
                artifact.size_label,
                artifact.created_at,
                artifact.expires_at,
                state,
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, artifact)
                if column == 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.artifacts_table.setItem(row, column, item)

        if not artifacts:
            self.status_label.setText(
                "Esta ejecución no tiene artefactos disponibles."
            )
            return

        downloadable_count = sum(not item.expired for item in artifacts)
        self.download_button.setEnabled(downloadable_count > 0)
        self.status_label.setText(
            f"{len(artifacts)} artefacto(s) encontrado(s); "
            f"{downloadable_count} disponible(s) para descargar."
        )

    def _choose_destination(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta de descarga",
            self.destination_edit.text(),
        )
        if selected:
            self.destination_edit.setText(os.path.normpath(selected))

    def _download_selected(self) -> None:
        row = self.artifacts_table.currentRow()
        if row < 0:
            QMessageBox.information(
                self,
                "Seleccionar artefacto",
                "Selecciona un artefacto de la tabla.",
            )
            return

        item = self.artifacts_table.item(row, 0)
        artifact = item.data(Qt.ItemDataRole.UserRole) if item else None
        run = self.run_combo.currentData()
        if not isinstance(artifact, WorkflowArtifactInfo) or not isinstance(run, WorkflowRunInfo):
            return

        destination = self.destination_edit.text().strip()
        if not destination:
            QMessageBox.warning(
                self,
                "Carpeta de descarga",
                "Selecciona una carpeta de destino.",
            )
            return

        try:
            path = self.service.download_artifact(
                self.repository_path,
                run=run,
                artifact=artifact,
                destination_root=destination,
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            QMessageBox.critical(self, "Descargar artefacto", str(error))
            return

        self.downloaded_paths.append(str(path))
        self.status_label.setText(f"Descarga completada: {path}")
        QMessageBox.information(
            self,
            "Artefacto descargado",
            f"El artefacto se descargó en:\n{path}",
        )

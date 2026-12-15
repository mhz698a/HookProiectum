"""Gestor de archivos locales y publicación de GitHub Releases."""

from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
)

from hookproiectum.services.artifact_service import ArtifactService, ReleaseInfo


class ArtifactManagerDialog(QDialog):
    """Administra la lista de archivos disponibles para publicar Releases."""

    def __init__(
        self,
        service: ArtifactService,
        repository_path: str,
        *,
        repository_name: str,
        asset_paths: list[str] | None = None,
        target_branch: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.repository_path = os.path.normpath(repository_path)
        self.repository_name = repository_name
        self.asset_paths = list(dict.fromkeys(
            os.path.normpath(str(Path(path).expanduser()))
            for path in (asset_paths or [])
            if str(path).strip()
        ))

        self.setWindowTitle(f"Gestionar artefactos — {repository_name}")
        self.resize(1080, 780)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Archivos locales disponibles para adjuntar a un Release:"))
        self.assets_table = QTableWidget(0, 3)
        self.assets_table.setHorizontalHeaderLabels(["Archivo", "Tamaño", "Ubicación"])
        self.assets_table.horizontalHeader().setSectionResizeMode(
            self.assets_table.horizontalHeader().ResizeMode.Stretch
        )
        self.assets_table.verticalHeader().setVisible(False)
        self.assets_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.assets_table.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )
        self.assets_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.assets_table, 2)

        asset_buttons = QHBoxLayout()
        self.add_assets_button = QPushButton("Agregar archivos...")
        self.add_assets_button.clicked.connect(self._add_assets)
        asset_buttons.addWidget(self.add_assets_button)

        self.remove_assets_button = QPushButton("Quitar de la lista")
        self.remove_assets_button.clicked.connect(self._remove_assets)
        asset_buttons.addWidget(self.remove_assets_button)
        asset_buttons.addStretch()
        layout.addLayout(asset_buttons)

        layout.addWidget(QLabel("Releases existentes en GitHub:"))
        self.releases_table = QTableWidget(0, 4)
        self.releases_table.setHorizontalHeaderLabels(
            ["Tag", "Nombre", "Estado", "Publicado"]
        )
        self.releases_table.horizontalHeader().setSectionResizeMode(
            self.releases_table.horizontalHeader().ResizeMode.Stretch
        )
        self.releases_table.verticalHeader().setVisible(False)
        self.releases_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.releases_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.releases_table, 1)

        releases_toolbar = QHBoxLayout()
        self.refresh_releases_button = QPushButton("Actualizar Releases")
        self.refresh_releases_button.clicked.connect(self._load_releases)
        releases_toolbar.addWidget(self.refresh_releases_button)
        releases_toolbar.addStretch()
        layout.addLayout(releases_toolbar)

        layout.addWidget(QLabel("Publicar Release:"))
        form = QFormLayout()

        self.tag_edit = QLineEdit()
        self.tag_edit.setPlaceholderText("v1.0.0")
        form.addRow("Tag / versión:", self.tag_edit)

        self.title_edit = QLineEdit()
        self.title_edit.setText(f"{repository_name} Release")
        form.addRow("Título:", self.title_edit)

        self.target_edit = QLineEdit(target_branch)
        self.target_edit.setPlaceholderText("Rama o SHA de destino (opcional)")
        form.addRow("Destino del tag:", self.target_edit)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Descripción del Release...")
        self.notes_edit.setMinimumHeight(110)
        form.addRow("Descripción:", self.notes_edit)
        layout.addLayout(form)

        options = QHBoxLayout()
        self.draft_checkbox = QCheckBox("Publicar como borrador")
        self.prerelease_checkbox = QCheckBox("Marcar como prerelease")
        self.generate_notes_checkbox = QCheckBox("Generar notas automáticamente")
        options.addWidget(self.draft_checkbox)
        options.addWidget(self.prerelease_checkbox)
        options.addWidget(self.generate_notes_checkbox)
        layout.addLayout(options)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.publish_button = buttons.addButton(
            "Publicar Release",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.publish_button.clicked.connect(self._publish_release)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Close).clicked.connect(self.accept)
        layout.addWidget(buttons)

        self._refresh_assets_table()
        self._load_releases()

    def _refresh_assets_table(self) -> None:
        self.assets_table.setRowCount(0)
        normalized: list[str] = []

        for path_string in self.asset_paths:
            path = Path(path_string).expanduser()
            if not path.is_file():
                continue
            normalized.append(str(path.resolve()))

        self.asset_paths = list(dict.fromkeys(normalized))
        for row, path_string in enumerate(self.asset_paths):
            path = Path(path_string)
            self.assets_table.insertRow(row)
            try:
                size = path.stat().st_size
                size_label = self._format_size(size)
            except OSError:
                size_label = "No disponible"

            values = (path.name, size_label, str(path))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, path_string)
                if column == 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.assets_table.setItem(row, column, item)

    @staticmethod
    def _format_size(size: int) -> str:
        value = float(size)
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.1f} {unit}"
            value /= 1024
        return f"{value:.1f} GB"

    def _add_assets(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleccionar archivos para el Release",
            self.repository_path,
            "Todos los archivos (*.*)",
        )
        if not files:
            return

        current = set(self.asset_paths)
        for file_path in files:
            resolved = str(Path(file_path).expanduser().resolve())
            if resolved not in current and Path(resolved).is_file():
                self.asset_paths.append(resolved)
                current.add(resolved)

        self._refresh_assets_table()

    def _remove_assets(self) -> None:
        rows = sorted(
            {index.row() for index in self.assets_table.selectionModel().selectedRows()},
            reverse=True,
        )
        if not rows:
            return

        remove_paths = {
            self.assets_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            for row in rows
            if self.assets_table.item(row, 0)
        }
        self.asset_paths = [
            path for path in self.asset_paths if path not in remove_paths
        ]
        # Esta acción solo retira la referencia; no elimina archivos del disco.
        self._refresh_assets_table()

    def _load_releases(self) -> None:
        self.refresh_releases_button.setEnabled(False)
        self.releases_table.setRowCount(0)
        try:
            releases = self.service.list_releases(self.repository_path)
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            self.status_label.setText(f"No se pudieron consultar los Releases: {error}")
            self.refresh_releases_button.setEnabled(True)
            return

        self._populate_releases(releases)
        self.refresh_releases_button.setEnabled(True)
        self.status_label.setText(f"{len(releases)} Release(s) registrados en GitHub.")

    def _populate_releases(self, releases: list[ReleaseInfo]) -> None:
        self.releases_table.setRowCount(0)
        for row, release in enumerate(releases):
            if release.is_draft:
                status = "Borrador"
            elif release.is_prerelease:
                status = "Prerelease"
            else:
                status = "Publicado"

            values = (
                release.tag_name,
                release.name,
                status,
                release.published_at,
            )
            self.releases_table.insertRow(row)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(release.url)
                self.releases_table.setItem(row, column, item)

    def _publish_release(self) -> None:
        tag = self.tag_edit.text().strip()
        title = self.title_edit.text().strip()
        assets = list(self.asset_paths)

        if not assets:
            QMessageBox.warning(
                self,
                "Archivos del Release",
                "Agrega al menos un archivo antes de publicar el Release.",
            )
            return
        if self.draft_checkbox.isChecked() and self.prerelease_checkbox.isChecked():
            QMessageBox.warning(
                self,
                "Opciones incompatibles",
                "Selecciona borrador o prerelease, no ambos.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Confirmar publicación",
            f"Se publicará el Release '{tag}' con {len(assets)} archivo(s).\n\n"
            "No se eliminarán tags ni Releases existentes. Si el tag ya está "
            "asociado a un Release, GitHub rechazará la creación.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.publish_button.setEnabled(False)
        try:
            release_url = self.service.publish_release(
                self.repository_path,
                tag=tag,
                title=title,
                notes=self.notes_edit.toPlainText().strip(),
                asset_paths=assets,
                target=self.target_edit.text().strip(),
                draft=self.draft_checkbox.isChecked(),
                prerelease=self.prerelease_checkbox.isChecked(),
                generate_notes=self.generate_notes_checkbox.isChecked(),
            )
        except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
            QMessageBox.critical(self, "Publicar Release", str(error))
            self.publish_button.setEnabled(True)
            return

        self.status_label.setText(f"Release creado: {release_url}")
        self._load_releases()
        QMessageBox.information(
            self,
            "Release creado",
            f"El Release '{tag}' se creó correctamente.\n\n{release_url}",
        )
        self.publish_button.setEnabled(True)

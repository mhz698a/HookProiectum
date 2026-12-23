"""Diálogo PyQt para visualizar y copiar el árbol de un repositorio."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QMenu,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from services.repository_tree_service import (
    RepositoryTreeService,
    TreeEntry,
    TreeSummary,
)


class RepositoryTreeDialog(QDialog):
    """Muestra carpetas, archivos, líneas y conteos totales."""

    def __init__(
        self,
        repository_path: str,
        service: RepositoryTreeService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.snapshot = service.scan(repository_path)
        self.tree_text = service.format_tree(self.snapshot)

        self.setWindowTitle("Vista de árbol del repositorio")
        self.resize(1040, 680)
        self.setMinimumSize(760, 480)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Ruta: {self.snapshot.root_path}"))

        self.summary_label = QLabel(self._summary_text(self.snapshot.summary))
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.tree_widget = QTreeWidget()
        self.tree_widget.setColumnCount(2)
        self.tree_widget.setHeaderLabels(["Elemento", "Líneas"])
        self.tree_widget.setUniformRowHeights(True)
        self.tree_widget.setAnimated(True)
        self.tree_widget.setIndentation(20)
        self.tree_widget.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.tree_widget.customContextMenuRequested.connect(
            self._show_item_context_menu
        )

        root_item = QTreeWidgetItem([f"{self.snapshot.root.name}/", ""])
        root_item.setToolTip(0, str(self.snapshot.root_path))
        root_item.setData(
            0, Qt.ItemDataRole.UserRole, str(self.snapshot.root_path)
        )
        self.tree_widget.addTopLevelItem(root_item)
        self._populate_children(root_item, self.snapshot.root.children)
        root_item.setExpanded(True)
        self.tree_widget.resizeColumnToContents(1)
        layout.addWidget(self.tree_widget, 1)

        footer = QHBoxLayout()
        expand_button = QPushButton("Expandir todo")
        expand_button.clicked.connect(self.tree_widget.expandAll)
        footer.addWidget(expand_button)

        collapse_button = QPushButton("Contraer todo")
        collapse_button.clicked.connect(self.tree_widget.collapseAll)
        footer.addWidget(collapse_button)

        footer.addStretch(1)

        copy_button = QPushButton("Copiar árbol")
        copy_button.clicked.connect(self._copy_tree)
        footer.addWidget(copy_button)

        close_button = QPushButton("Cerrar")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        layout.addLayout(footer)

    @staticmethod
    def _summary_text(summary: TreeSummary) -> str:
        return (
            f"Carpetas: {summary.directories}    "
            f"Archivos: {summary.files}    "
            f"Archivos con conteo de líneas: {summary.line_count_files}    "
            f"Líneas totales: {summary.total_lines}    "
            f"Errores de acceso/lectura: {summary.errors}"
        )

    def _populate_children(
        self,
        parent_item: QTreeWidgetItem,
        children: list[TreeEntry],
    ) -> None:
        for entry in children:
            name = f"{entry.name}/" if entry.is_directory else entry.name
            if entry.is_directory:
                line_text = ""
            elif entry.line_count is not None:
                line_text = str(entry.line_count)
            elif entry.read_error:
                line_text = "Error"
            else:
                line_text = "—"

            item = QTreeWidgetItem([name, line_text])
            item.setToolTip(0, str(entry.path))
            item.setData(0, Qt.ItemDataRole.UserRole, str(entry.path))
            if entry.read_error:
                item.setToolTip(1, "No se pudo leer el archivo.")
            parent_item.addChild(item)

            if entry.is_directory:
                self._populate_children(item, entry.children)

    def _show_item_context_menu(self, position) -> None:
        """Abre carpetas en el explorador y archivos con su aplicación asociada."""
        item = self.tree_widget.itemAt(position)
        if item is None:
            return

        item_path = item.data(0, Qt.ItemDataRole.UserRole)
        if not item_path:
            return
        path = Path(str(item_path))
        if not path.exists():
            QMessageBox.warning(
                self,
                "Elemento no disponible",
                f"El elemento ya no existe o no está accesible.\n\n{path}",
            )
            return

        is_directory = path.is_dir()
        action_text = (
            "Abrir en el explorador"
            if is_directory
            else "Abrir con el programa predeterminado"
        )
        menu = QMenu(self)
        open_action = menu.addAction(action_text)
        selected_action = menu.exec(
            self.tree_widget.viewport().mapToGlobal(position)
        )
        if selected_action is not open_action:
            return

        opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        if not opened:
            QMessageBox.warning(
                self,
                "No se pudo abrir el elemento",
                f"El sistema no pudo abrir el elemento seleccionado.\n\n{path}",
            )

    def _copy_tree(self) -> None:
        QApplication.clipboard().setText(self.tree_text)
        QMessageBox.information(
            self,
            "Vista de árbol",
            "El árbol y el conteo de líneas se copiaron al portapapeles.",
        )

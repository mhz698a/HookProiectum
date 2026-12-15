"""Visor de capturas para clases QWidget y QDialog de un archivo Python."""

from __future__ import annotations

import importlib.util
import inspect
import sys
from pathlib import Path
from types import ModuleType

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from PyQt6 import QtWidgets


class ScaledPixmapLabel(QLabel):
    """Etiqueta que escala una captura sin deformar su proporción."""

    def __init__(self, pixmap: QPixmap, parent=None) -> None:
        super().__init__(parent)
        self.original_pixmap = QPixmap(pixmap)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(100, 100)
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored,
        )
        self._update_pixmap()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_pixmap()

    def _update_pixmap(self) -> None:
        if self.original_pixmap.isNull():
            self.clear()
            return
        target_size = self.size()
        if target_size.width() <= 0 or target_size.height() <= 0:
            return
        self.setPixmap(
            self.original_pixmap.scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )


class PyQtInterfaceDialog(QDialog):
    """Importa un archivo elegido y captura sus clases de interfaz locales."""

    def __init__(
        self,
        repository_path: str,
        file_path: str,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.repository_path = Path(repository_path).resolve()
        self.file_path = Path(file_path).resolve()
        self._module_name = (
            f"_hookproiectum_preview_{self.file_path.stem}_{id(self)}"
        )
        self._module: ModuleType | None = None
        self._added_sys_paths: list[str] = []

        self.setWindowTitle(
            f"Interfaces PyQt — {self.file_path.name}"
        )
        self.resize(1000, 700)
        self.setMinimumSize(720, 480)

        layout = QVBoxLayout(self)

        path_label = QLabel(str(self.file_path))
        path_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        path_label.setWordWrap(True)
        layout.addWidget(path_label)

        notice = QLabel(
            "Para generar las capturas se importa el archivo seleccionado y "
            "se instancian sus clases QWidget/QDialog. Esto ejecuta el código "
            "del módulo y los constructores de esas clases."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        layout.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)

        reload_button = QPushButton("Recargar interfaces")
        reload_button.clicked.connect(self.load_interfaces)
        footer.addWidget(reload_button)

        close_button = QPushButton("Cerrar")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        layout.addLayout(footer)

        self.load_interfaces()

    def load_interfaces(self) -> None:
        """Vuelve a importar el archivo y genera una pestaña por clase."""
        self.tabs.clear()
        self._unload_module()

        if not self.file_path.is_file():
            self._add_message(
                "Archivo no disponible",
                "El archivo seleccionado ya no existe o no está accesible.",
            )
            return

        try:
            module = self._import_target_module()
        except Exception as error:
            self._add_message(
                "Error al importar",
                f"No se pudo importar el archivo seleccionado:\n\n{error}",
            )
            self._unload_module()
            return

        classes = []
        for name, candidate in inspect.getmembers(module, inspect.isclass):
            try:
                is_widget = issubclass(candidate, QtWidgets.QWidget)
            except TypeError:
                is_widget = False
            if (
                is_widget
                and candidate is not QtWidgets.QWidget
                and candidate.__module__ == self._module_name
            ):
                classes.append((name, candidate))

        if not classes:
            self._add_message(
                "Sin interfaces",
                "No se encontraron clases QWidget/QDialog definidas "
                "directamente en este archivo.",
            )
            return

        for class_name, widget_class in classes:
            self._capture_class(class_name, widget_class)

    def _import_target_module(self) -> ModuleType:
        """Importa el módulo con acceso temporal a la raíz y a su carpeta."""
        search_paths = [
            str(self.repository_path),
            str(self.file_path.parent),
        ]
        for search_path in reversed(search_paths):
            if search_path not in sys.path:
                sys.path.insert(0, search_path)
                self._added_sys_paths.append(search_path)

        specification = importlib.util.spec_from_file_location(
            self._module_name,
            self.file_path,
        )
        if specification is None or specification.loader is None:
            raise ImportError(
                f"No se pudo crear un cargador para {self.file_path.name}."
            )

        module = importlib.util.module_from_spec(specification)
        sys.modules[self._module_name] = module
        try:
            specification.loader.exec_module(module)
        except Exception:
            sys.modules.pop(self._module_name, None)
            raise

        self._module = module
        return module

    def _capture_class(self, class_name: str, widget_class: type) -> None:
        """Instancia y captura una clase sin guardar imágenes en disco."""
        try:
            widget = widget_class()
            if not isinstance(widget, QWidget):
                raise TypeError(
                    "La clase no devolvió una instancia QWidget válida."
                )

            widget.show()
            QApplication.processEvents()
            pixmap = widget.grab()
            widget.close()
            widget.deleteLater()
            QApplication.processEvents()

            if pixmap.isNull():
                raise RuntimeError(
                    "Qt devolvió una captura vacía para esta interfaz."
                )

            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
            scroll_area.setWidget(ScaledPixmapLabel(pixmap))
            self.tabs.addTab(scroll_area, class_name)
        except Exception as error:
            self._add_message(
                f"{class_name} — Error",
                f"No se pudo instanciar o capturar esta clase:\n\n{error}",
            )

    def _add_message(self, title: str, message: str) -> None:
        label = QLabel(message)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMargin(24)
        self.tabs.addTab(label, title)

    def _unload_module(self) -> None:
        if self._module_name in sys.modules:
            sys.modules.pop(self._module_name, None)
        self._module = None

        for search_path in self._added_sys_paths:
            try:
                sys.path.remove(search_path)
            except ValueError:
                pass
        self._added_sys_paths.clear()

    def closeEvent(self, event) -> None:
        self._unload_module()
        super().closeEvent(event)

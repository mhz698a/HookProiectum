"""Control del icono, menú y ciclo de vida de HookProiectum en la bandeja."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PyQt6.QtCore import QProcess
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)


class TrayService:
    """Mantiene la ventana disponible desde el área de notificación."""

    def __init__(self, window) -> None:
        self.window = window
        self.available = QSystemTrayIcon.isSystemTrayAvailable()

        self.icon = QSystemTrayIcon(window)
        icon_path = Path(__file__).resolve().parents[1] / "assets" / "icon.png"
        if icon_path.is_file():
            self.icon.setIcon(QIcon(str(icon_path)))
        else:
            self.icon.setIcon(QApplication.windowIcon())
        self.icon.setToolTip("HookProiectum")

        self.menu = QMenu(window)
        self.open_action = self.menu.addAction(
            "Abrir ventana",
            self.open_window,
        )
        self.menu.addSeparator()
        self.restart_action = self.menu.addAction(
            "Reiniciar",
            self.restart_service,
        )
        self.close_action = self.menu.addAction(
            "Cerrar",
            self.close_service,
        )
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._on_activated)

        self.window._tray_service = self
        if self.available:
            self.icon.show()

    def open_window(self) -> None:
        """Restaura y activa la ventana principal."""
        self.window.showMaximized()
        self.window.raise_()
        self.window.activateWindow()

    def restart_service(self) -> None:
        """Inicia otra instancia con los mismos argumentos antes de salir."""
        executable = Path(sys.executable)
        if os.name == "nt" and executable.name.lower() == "python.exe":
            windowed_executable = executable.with_name("pythonw.exe")
            if windowed_executable.is_file():
                executable = windowed_executable

        try:
            started, _process_id = QProcess.startDetached(
                str(executable),
                list(sys.argv),
                str(Path.cwd()),
            )
        except (OSError, RuntimeError) as error:
            QMessageBox.critical(
                self.window,
                "Reiniciar HookProiectum",
                f"No se pudo iniciar la nueva instancia.\n\n{error}",
            )
            return

        if not started:
            QMessageBox.critical(
                self.window,
                "Reiniciar HookProiectum",
                "Windows no pudo iniciar la nueva instancia. "
                "La instancia actual permanece activa.",
            )
            return

        self.close_service()

    def close_service(self) -> None:
        """Termina el proceso desde el menú de la bandeja."""
        self.icon.hide()
        self.window._allow_close = True
        self.window.close()

        application = QApplication.instance()
        if application is not None:
            application.quit()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_window()

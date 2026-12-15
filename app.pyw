"""Punto de entrada del servicio residente de HookProiectum."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from ui.main_window import HookProiectumWindow
from ui.tray_service import TrayService


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "HookProiectum.Desktop"
            )
        except (AttributeError, OSError):
            pass

    application = QApplication(sys.argv)
    icon_path = Path(__file__).resolve().parent / "assets" / "icon.png"
    if icon_path.is_file():
        application.setWindowIcon(QIcon(str(icon_path)))

    window = HookProiectumWindow()
    tray_service = TrayService(window)

    # Sin bandeja del sistema, la ventana permanece visible y puede cerrarse normalmente.
    application.setQuitOnLastWindowClosed(not tray_service.available)

    if not tray_service.available:
        window.showMaximized()
    # Con bandeja disponible, la ventana nunca se muestra durante el inicio.
    # Solo TrayService.open_window() la presenta, ya maximizada.

    return application.exec()


if __name__ == "__main__":
    sys.exit(main())

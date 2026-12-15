"""Punto de entrada del servicio residente de HookProiectum."""

from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from ui.main_window import HookProiectumWindow
from ui.tray_service import TrayService


def main() -> int:
    application = QApplication(sys.argv)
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

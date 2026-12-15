"""Punto de entrada de HookProiectum."""

import sys

from PyQt6.QtWidgets import QApplication

from hookproiectum.ui.main_window import HookProiectumWindow


def main() -> int:
    application = QApplication(sys.argv)
    window = HookProiectumWindow()
    window.showMaximized()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())

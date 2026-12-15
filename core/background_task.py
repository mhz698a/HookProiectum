"""Workers reutilizables para ejecutar operaciones fuera del hilo de Qt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal, pyqtSlot


class BackgroundTaskSignals(QObject):
    """Señales emitidas al terminar un trabajo en segundo plano."""

    finished = pyqtSignal(object)
    failed = pyqtSignal(str)


class BackgroundTask(QRunnable):
    """Ejecuta una función fuera del hilo de interfaz y devuelve su resultado."""

    def __init__(self, function: Callable[[], Any]) -> None:
        super().__init__()
        self.function = function
        self.signals = BackgroundTaskSignals()

    @pyqtSlot()
    def run(self) -> None:
        try:
            result = self.function()
        except Exception as error:
            self.signals.failed.emit(f"{type(error).__name__}: {error}")
        else:
            self.signals.finished.emit(result)

"""Ejecución centralizada de comandos externos.

Todos los servicios deben pasar por este módulo para mantener un manejo
uniforme de directorio de trabajo, codificación, errores y tiempos de espera.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

CommandPart = str | os.PathLike[str]


@dataclass(frozen=True)
class CommandResult:
    """Resultado normalizado de un proceso externo."""

    command: tuple[str, ...]
    cwd: str | None
    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run_command(
    command: Sequence[CommandPart],
    *,
    cwd: str | os.PathLike[str] | None = None,
    timeout: float | None = 60,
    input_text: str | None = None,
    env: Mapping[str, str] | None = None,
) -> CommandResult:
    """Ejecuta un comando sin shell y devuelve siempre un resultado normalizado.

    No muestra ventanas de consola adicionales en Windows. Las acciones que
    necesiten una consola interactiva deben seguir usando su mecanismo propio.
    """
    normalized_command = tuple(os.fspath(part) for part in command)
    if not normalized_command:
        raise ValueError("El comando no puede estar vacío.")

    working_directory = os.fspath(Path(cwd).resolve()) if cwd is not None else None
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

    try:
        completed = subprocess.run(
            normalized_command,
            cwd=working_directory,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=dict(env) if env is not None else None,
            shell=False,
            creationflags=creationflags,
            check=False,
        )
        return CommandResult(
            command=normalized_command,
            cwd=working_directory,
            returncode=completed.returncode,
            stdout=completed.stdout or "",
            stderr=completed.stderr or "",
        )
    except FileNotFoundError as exc:
        return CommandResult(
            command=normalized_command,
            cwd=working_directory,
            returncode=127,
            stderr=str(exc),
        )
    except subprocess.TimeoutExpired as exc:
        return CommandResult(
            command=normalized_command,
            cwd=working_directory,
            returncode=124,
            stdout=_as_text(exc.stdout),
            stderr=_as_text(exc.stderr) or "El comando excedió el tiempo de espera.",
            timed_out=True,
        )

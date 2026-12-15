"""Contexto normalizado de un repositorio local."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepositoryContext:
    """Identidad local del repositorio usado por las operaciones de la UI."""

    name: str
    path: str

    @classmethod
    def from_path(cls, path: str | os.PathLike[str]) -> "RepositoryContext":
        resolved = Path(path).expanduser().resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise ValueError(f"La ruta del repositorio no es una carpeta válida: {resolved}")
        return cls(name=resolved.name, path=os.path.normpath(str(resolved)))

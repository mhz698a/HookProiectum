"""Persistencia de repositorios registrados.

Conserva la ubicación y el formato JSON usados por las versiones anteriores.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

APPDATA_DIR = Path(os.getenv("APPDATA") or Path.home()) / "HookProiectum"
CONFIG_FILE = APPDATA_DIR / "repos_config.json"


class RepositoryStore:
    """Carga y guarda la lista de repositorios sin cambiar su esquema actual."""

    def __init__(self, config_file: str | os.PathLike[str] = CONFIG_FILE) -> None:
        self.config_file = Path(config_file)

    def load(self) -> list[dict[str, Any]]:
        if not self.config_file.exists():
            return []

        with self.config_file.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError(
                f"La configuración de repositorios debe contener una lista: {self.config_file}"
            )

        for index, repository in enumerate(data):
            if not isinstance(repository, dict):
                raise ValueError(
                    f"El registro {index + 1} de repositorios no es un objeto válido."
                )
            path = repository.get("ruta")
            if not isinstance(path, str) or not path.strip():
                raise ValueError(
                    f"El registro {index + 1} no contiene una ruta válida."
                )
        return data

    def save(self, repositories: list[dict[str, Any]]) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=self.config_file.parent,
                prefix=f"{self.config_file.name}.",
                suffix=".tmp",
                delete=False,
            ) as file:
                temporary_path = Path(file.name)
                json.dump(repositories, file, indent=4, ensure_ascii=False)
                file.write("\n")

            os.replace(temporary_path, self.config_file)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()


_default_store = RepositoryStore()


def cargar_repos() -> list[dict[str, Any]]:
    """Compatibilidad con la interfaz anterior."""
    return _default_store.load()


def guardar_repos(repositories: list[dict[str, Any]]) -> None:
    """Compatibilidad con la interfaz anterior."""
    _default_store.save(repositories)

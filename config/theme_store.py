"""Persistencia portable de las preferencias visuales de HookProiectum."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from config.repository_store import APPDATA_DIR

THEME_FILE = APPDATA_DIR / "preferences.json"
VALID_THEMES = {"automatic", "light", "dark"}


class ThemeStore:
    """Guarda el modo visual separado de la configuración de repositorios."""

    def __init__(self, config_file: str | os.PathLike[str] = THEME_FILE) -> None:
        self.config_file = Path(config_file)

    def load(self) -> str:
        if not self.config_file.is_file():
            return "automatic"
        try:
            with self.config_file.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, ValueError):
            return "automatic"

        if not isinstance(data, dict):
            return "automatic"
        mode = data.get("theme", "automatic")
        return (
            mode
            if isinstance(mode, str) and mode in VALID_THEMES
            else "automatic"
        )

    def save(self, mode: str) -> None:
        if mode not in VALID_THEMES:
            raise ValueError(f"Modo de tema no válido: {mode}")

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
                json.dump({"theme": mode}, file, indent=4, ensure_ascii=False)
                file.write("\n")
            os.replace(temporary_path, self.config_file)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()

"""Resolución de rutas de configuración de Visual Studio Code."""

from __future__ import annotations

import os
from pathlib import Path


class VSCodeService:
    """Localiza settings.json sin depender de una cuenta de Windows fija."""

    def settings_candidates(self) -> tuple[Path, ...]:
        candidates: list[Path] = []

        portable_root = os.getenv("VSCODE_PORTABLE")
        if portable_root:
            candidates.append(Path(portable_root) / "user-data" / "User" / "settings.json")
            candidates.append(Path(portable_root) / "data" / "user-data" / "User" / "settings.json")

        appdata = Path(os.getenv("APPDATA") or Path.home())
        candidates.extend(
            [
                appdata / "Code" / "User" / "settings.json",
                appdata / "Code - Insiders" / "User" / "settings.json",
            ]
        )
        return tuple(dict.fromkeys(path.expanduser() for path in candidates))

    def settings_path(self) -> Path | None:
        return next((path for path in self.settings_candidates() if path.is_file()), None)

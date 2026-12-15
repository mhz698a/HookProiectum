"""Resolución de rutas de configuración de Visual Studio Code."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


class VSCodeService:
    """Localiza settings.json para VS Code estable, Insiders o portable."""

    def settings_candidates(self) -> tuple[Path, ...]:
        candidates: list[Path] = []

        portable_root = os.getenv("VSCODE_PORTABLE")
        if portable_root:
            portable = Path(portable_root).expanduser()
            candidates.extend(
                [
                    portable / "user-data" / "User" / "settings.json",
                    portable / "data" / "user-data" / "User" / "settings.json",
                ]
            )

        appdata = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming")
        candidates.extend(
            [
                appdata / "Code" / "User" / "settings.json",
                appdata / "Code - Insiders" / "User" / "settings.json",
            ]
        )
        return tuple(dict.fromkeys(path.resolve() for path in candidates))

    def settings_path(self) -> Path | None:
        """Devuelve el perfil existente o la ubicación estándar que puede crearse."""
        candidates = self.settings_candidates()

        existing = next((path for path in candidates if path.is_file()), None)
        if existing is not None:
            return existing

        # Una carpeta User existente identifica el perfil aunque settings.json
        # todavía no se haya creado.
        profile_directory = next(
            (path for path in candidates if path.parent.is_dir()),
            None,
        )
        if profile_directory is not None:
            return profile_directory

        # VSCODE_PORTABLE identifica explícitamente una instalación portable.
        if os.getenv("VSCODE_PORTABLE") and candidates:
            return candidates[0]

        # Si el comando code está disponible, utilizar el perfil estable estándar.
        if shutil.which("code") and candidates:
            return candidates[-2]

        return None

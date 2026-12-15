"""Creación de Issues mediante GitHub CLI."""

from __future__ import annotations

import shutil
from pathlib import Path

from hookproiectum.core.command_runner import run_command


class GitHubIssueService:
    """Crea Issues en el repositorio local seleccionado."""

    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or shutil.which("gh")

    def create_issue(
        self,
        repository_path: str,
        *,
        title: str,
        body: str = "",
        labels: list[str] | None = None,
        assignees: list[str] | None = None,
    ) -> str:
        """Crea un Issue y devuelve la URL informada por GitHub CLI."""
        if not self.executable:
            raise FileNotFoundError(
                "GitHub CLI (gh) no está instalada o no está disponible en PATH."
            )

        normalized_title = title.strip()
        if not normalized_title:
            raise ValueError("El título del Issue no puede estar vacío.")

        command = [
            self.executable,
            "issue",
            "create",
            "--title",
            normalized_title,
            "--body",
            body.strip(),
        ]

        for label in labels or []:
            value = label.strip()
            if value:
                command.extend(["--label", value])

        for assignee in assignees or []:
            value = assignee.strip()
            if value:
                command.extend(["--assignee", value])

        result = run_command(
            command,
            cwd=Path(repository_path),
            timeout=120,
        )
        if not result.ok:
            detail = result.stderr.strip() or result.stdout.strip()
            if result.timed_out:
                detail = detail or "La creación del Issue excedió el tiempo de espera."
            raise RuntimeError(
                "No se pudo crear el Issue mediante GitHub CLI."
                + (f"\n\n{detail}" if detail else "")
            )

        output = result.stdout.strip()
        if not output:
            raise RuntimeError(
                "GitHub CLI terminó sin devolver la URL del Issue creado."
            )
        return output

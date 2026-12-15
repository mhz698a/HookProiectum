"""Operaciones informativas de Git sobre un repositorio local."""

from __future__ import annotations

import os
from pathlib import Path

from hookproiectum.core.command_runner import CommandResult, run_command


class GitService:
    """Encapsula las consultas Git comunes de la aplicación."""

    def is_repository(self, repository_path: str | os.PathLike[str]) -> bool:
        result = run_command(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=repository_path,
            timeout=10,
        )
        return result.ok and result.stdout.strip().lower() == "true"

    def current_branch(self, repository_path: str | os.PathLike[str]) -> str | None:
        result = run_command(
            ["git", "branch", "--show-current"],
            cwd=repository_path,
            timeout=10,
        )
        if not result.ok:
            return None

        branch = result.stdout.strip()
        if branch:
            return branch

        detached = run_command(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=repository_path,
            timeout=10,
        )
        return f"(detached: {detached.stdout.strip()})" if detached.ok else None

    def origin_url(self, repository_path: str | os.PathLike[str]) -> str | None:
        result = run_command(
            ["git", "remote", "get-url", "origin"],
            cwd=repository_path,
            timeout=10,
        )
        return result.stdout.strip() or None if result.ok else None

    def run(
        self,
        repository_path: str | os.PathLike[str],
        arguments: list[str],
        *,
        timeout: float | None = 60,
    ) -> CommandResult:
        """Punto de entrada común para operaciones Git posteriores."""
        return run_command(["git", *arguments], cwd=Path(repository_path), timeout=timeout)

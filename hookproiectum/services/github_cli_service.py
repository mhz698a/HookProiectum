"""Consultas de disponibilidad y autenticación de GitHub CLI."""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass

from hookproiectum.core.command_runner import run_command


@dataclass(frozen=True)
class GitHubCLIStatus:
    installed: bool
    executable: str | None
    version: str | None
    authenticated: bool
    account: str | None
    details: str


class GitHubCLIService:
    """Centraliza la detección de gh y la consulta de sesión."""

    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or shutil.which("gh")

    def get_status(self) -> GitHubCLIStatus:
        executable = self.executable or shutil.which("gh")
        if not executable:
            return GitHubCLIStatus(
                installed=False,
                executable=None,
                version=None,
                authenticated=False,
                account=None,
                details="GitHub CLI (gh) no está disponible en PATH.",
            )

        version_result = run_command([executable, "--version"], timeout=10)
        version_text = version_result.stdout.strip() or version_result.stderr.strip()
        version_match = re.search(r"gh version\s+([^\s]+)", version_text, re.IGNORECASE)
        version = version_match.group(1) if version_match else (version_text.splitlines()[0] if version_text else None)

        auth_result = run_command([executable, "auth", "status", "--active"], timeout=20)
        details = "\n".join(part for part in (auth_result.stdout.strip(), auth_result.stderr.strip()) if part)
        account_match = re.search(r"account\s+([A-Za-z0-9-]+)", details, re.IGNORECASE)

        return GitHubCLIStatus(
            installed=True,
            executable=executable,
            version=version,
            authenticated=auth_result.ok,
            account=account_match.group(1) if account_match else None,
            details=details or ("Autenticado." if auth_result.ok else "No se pudo obtener el estado de autenticación."),
        )

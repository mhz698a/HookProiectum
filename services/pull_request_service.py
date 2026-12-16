"""Operaciones de Pull Requests mediante GitHub CLI."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from dataclasses import asdict, dataclass
from typing import Any

from core.command_runner import CommandResult, run_command


@dataclass(frozen=True)
class PullRequestInfo:
    number: int
    title: str
    head_branch: str
    base_branch: str
    url: str
    state: str
    is_draft: bool = False
    updated_at: str = ""
    merged_at: str = ""
    head_sha: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PullRequestService:
    """Lista, consulta, obtiene, crea y fusiona Pull Requests de un repositorio."""

    PR_FIELDS = (
        "number,title,headRefName,headRefOid,baseRefName,url,state,isDraft,updatedAt,mergedAt"
    )

    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or shutil.which("gh")

    def _gh(
        self,
        repository_path: str,
        arguments: list[str],
        *,
        timeout: float | None = 180,
    ) -> CommandResult:
        executable = self.executable or shutil.which("gh")
        if not executable:
            raise FileNotFoundError(
                "GitHub CLI (gh) no está instalado o no está disponible en PATH."
            )
        return run_command(
            [executable, *arguments],
            cwd=repository_path,
            timeout=timeout,
        )

    @staticmethod
    def _require_success(
        description: str,
        result: CommandResult,
    ) -> str:
        if result.ok:
            return result.stdout.strip()
        detail = result.stderr.strip() or result.stdout.strip()
        if result.timed_out:
            detail = detail or "La operación excedió el tiempo de espera."
        raise RuntimeError(f"{description}\n{detail}" if detail else description)

    @staticmethod
    def _from_payload(payload: dict[str, Any]) -> PullRequestInfo:
        try:
            return PullRequestInfo(
                number=int(payload["number"]),
                title=str(payload.get("title") or "(Sin título)"),
                head_branch=str(payload.get("headRefName") or ""),
                base_branch=str(payload.get("baseRefName") or "main"),
                url=str(payload.get("url") or ""),
                state=(
                    "MERGED"
                    if payload.get("mergedAt")
                    else str(payload.get("state") or "OPEN").upper()
                ),
                is_draft=bool(payload.get("isDraft", False)),
                updated_at=str(payload.get("updatedAt") or ""),
                merged_at=str(payload.get("mergedAt") or ""),
                head_sha=str(payload.get("headRefOid") or ""),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("GitHub CLI devolvió información incompleta del Pull Request.") from error

    def list_open(self, repository_path: str) -> list[PullRequestInfo]:
        result = self._gh(
            repository_path,
            [
                "pr",
                "list",
                "--state",
                "open",
                "--limit",
                "100",
                "--json",
                self.PR_FIELDS,
            ],
            timeout=45,
        )
        output = self._require_success("No se pudieron obtener los Pull Requests abiertos.", result)
        try:
            payload = json.loads(output or "[]")
        except json.JSONDecodeError as error:
            raise ValueError("GitHub CLI devolvió una lista de Pull Requests inválida.") from error
        if not isinstance(payload, list):
            raise ValueError("La respuesta de GitHub CLI no contiene una lista de Pull Requests.")
        return [self._from_payload(item) for item in payload if isinstance(item, dict)]

    def get(self, repository_path: str, number: int) -> PullRequestInfo:
        result = self._gh(
            repository_path,
            ["pr", "view", str(number), "--json", self.PR_FIELDS],
            timeout=45,
        )
        output = self._require_success(f"No se pudo obtener el Pull Request #{number}.", result)
        try:
            payload = json.loads(output)
        except json.JSONDecodeError as error:
            raise ValueError(f"GitHub CLI devolvió información inválida para el PR #{number}.") from error
        return self._from_payload(payload)

    def default_branch(self, repository_path: str) -> str:
        result = self._gh(
            repository_path,
            ["repo", "view", "--json", "defaultBranchRef"],
            timeout=60,
        )
        output = self._require_success("No se pudo obtener la rama predeterminada del repositorio.", result)
        try:
            payload = json.loads(output)
            branch = payload["defaultBranchRef"]["name"]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ValueError("No se pudo interpretar la rama predeterminada del repositorio.") from error
        if not isinstance(branch, str) or not branch:
            raise ValueError("GitHub no informó una rama predeterminada.")
        return branch

    def find_for_branch(
        self,
        repository_path: str,
        branch_name: str,
    ) -> PullRequestInfo | None:
        """Devuelve un PR abierto cuyo headRefName coincide con la rama local."""
        if not branch_name or branch_name.startswith("(detached:"):
            return None

        result = self._gh(
            repository_path,
            [
                "pr",
                "list",
                "--state",
                "open",
                "--head",
                branch_name,
                "--limit",
                "100",
                "--json",
                self.PR_FIELDS,
            ],
            timeout=45,
        )
        output = self._require_success(
            f"No se pudieron detectar Pull Requests para la rama '{branch_name}'.",
            result,
        )
        try:
            payload = json.loads(output or "[]")
        except json.JSONDecodeError as error:
            raise ValueError(
                "GitHub CLI devolvió una lista de Pull Requests inválida."
            ) from error
        if not isinstance(payload, list):
            raise ValueError(
                "La respuesta de GitHub CLI no contiene una lista de Pull Requests."
            )

        matches = [
            self._from_payload(item)
            for item in payload
            if isinstance(item, dict)
            and str(item.get("headRefName") or "") == branch_name
            and str(item.get("state") or "OPEN").upper() == "OPEN"
        ]
        # Si una rama participa en más de un PR abierto, no elegir uno arbitrariamente:
        # la interfaz permitirá seleccionarlo desde la lista completa del repositorio.
        return matches[0] if len(matches) == 1 else None

    def open_update_terminal(
        self,
        repository_path: str,
        number: int,
    ) -> str:
        """Abre Windows Terminal o CMD y ejecuta allí la sincronización del PR."""
        if os.name != "nt":
            raise RuntimeError(
                "La actualización en terminal está disponible únicamente en Windows."
            )

        working_directory = str(Path(repository_path).resolve())
        script_path = Path(__file__).resolve().parents[1] / "scripts" / "git-refresh-pr.bat"
        if not script_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el script de actualización: {script_path}"
            )

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        terminal_executable = shutil.which("wt.exe") or shutil.which("wt")
        if terminal_executable:
            terminal_command = [
                terminal_executable,
                "-d",
                working_directory,
                command_shell,
                "/k",
                "call",
                str(script_path),
                str(number),
            ]
            try:
                subprocess.Popen(terminal_command, cwd=working_directory)
                return "Windows Terminal"
            except OSError:
                # Si Windows Terminal no puede abrirse, se conserva una consola CMD visible.
                pass

        command = [
            command_shell,
            "/k",
            "call",
            str(script_path),
            str(number),
        ]
        try:
            subprocess.Popen(
                command,
                cwd=working_directory,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            raise RuntimeError(
                f"No se pudo abrir una terminal de Windows para actualizar el PR: {error}"
            ) from error
        return "Símbolo del sistema"

    def open_merge_terminal(
        self,
        repository_path: str,
        number: int,
    ) -> str:
        """Abre CMD antes del merge y ejecuta el flujo completo en esa consola."""
        if os.name != "nt":
            raise RuntimeError("La fusión en CMD está disponible únicamente en Windows.")

        working_directory = str(Path(repository_path).resolve())
        script_path = Path(__file__).resolve().parents[1] / "scripts" / "git-merge-main.bat"
        if not script_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el script de merge: {script_path}"
            )

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        command = [
            command_shell,
            "/d",
            "/k",
            "call",
            str(script_path),
            str(number),
        ]
        try:
            subprocess.Popen(
                command,
                cwd=working_directory,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            raise RuntimeError(f"No se pudo abrir CMD para fusionar el PR: {error}") from error
        return "CMD"

    def checkout(self, repository_path: str, number: int) -> PullRequestInfo:
        result = self._gh(
            repository_path,
            ["pr", "checkout", str(number)],
            timeout=300,
        )
        self._require_success(f"No se pudo obtener la rama del Pull Request #{number}.", result)
        return self.get(repository_path, number)

    def create(
        self,
        repository_path: str,
        *,
        branch: str,
        base_branch: str,
        title: str,
        body: str,
    ) -> PullRequestInfo:
        result = self._gh(
            repository_path,
            [
                "pr",
                "create",
                "--base",
                base_branch,
                "--head",
                branch,
                "--title",
                title,
                "--body",
                body,
            ],
            timeout=300,
        )
        output = self._require_success("No se pudo crear el Pull Request.", result)
        # gh pr create imprime la URL canónica del PR creado.
        url = next(
            (line.strip() for line in reversed(output.splitlines()) if line.strip().startswith("https://")),
            "",
        )
        if url:
            tail = url.rstrip("/").split("/")[-1]
            if tail.isdigit():
                return self.get(repository_path, int(tail))
        # El listado posterior evita depender del formato de salida de una versión concreta de gh.
        candidates = self.list_open(repository_path)
        matches = [item for item in candidates if item.head_branch == branch]
        if len(matches) == 1:
            return matches[0]
        raise RuntimeError(
            "El comando de creación terminó, pero no se pudo identificar el Pull Request resultante."
        )

    def merge(
        self,
        repository_path: str,
        number: int,
    ) -> PullRequestInfo:
        before = self.get(repository_path, number)
        if before.state != "OPEN":
            raise RuntimeError(
                f"El Pull Request #{number} ya no está abierto (estado: {before.state})."
            )
        if before.is_draft:
            ready_result = self._gh(
                repository_path,
                ["pr", "ready", str(number)],
                timeout=60,
            )
            self._require_success(
                f"No se pudo marcar como listo el Pull Request Draft #{number}.",
                ready_result,
            )

        result = self._gh(
            repository_path,
            ["pr", "merge", str(number), "--merge", "--delete-branch"],
            timeout=300,
        )
        self._require_success(f"No se pudo fusionar el Pull Request #{number}.", result)
        # Releer el estado evita presentar como fusionada una PR que GitHub
        # haya enviado a una merge queue o a auto-merge.
        return self.get(repository_path, number)

    def raw_command(
        self,
        repository_path: str,
        arguments: list[str],
        *,
        timeout: float | None = 180,
    ) -> CommandResult:
        """Permite consultar comandos gh adicionales desde servicios internos."""
        return self._gh(repository_path, arguments, timeout=timeout)

"""Operaciones de Pull Requests mediante GitHub CLI."""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from typing import Any

from hookproiectum.core.command_runner import CommandResult, run_command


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

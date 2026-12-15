"""Consulta, descarga y publicación de artefactos y GitHub Releases."""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Sequence

from hookproiectum.core.command_runner import CommandResult, run_command


@dataclass(frozen=True)
class WorkflowRunInfo:
    run_id: int
    workflow_name: str
    display_title: str
    branch: str
    commit_sha: str
    status: str
    conclusion: str
    created_at: str
    url: str
    run_number: int = 0

    @property
    def is_completed(self) -> bool:
        return self.status.casefold() == "completed"

    @property
    def is_successful(self) -> bool:
        return self.is_completed and self.conclusion.casefold() == "success"


@dataclass(frozen=True)
class WorkflowArtifactInfo:
    artifact_id: int
    name: str
    size_in_bytes: int
    expired: bool
    created_at: str
    expires_at: str

    @property
    def size_label(self) -> str:
        size = float(self.size_in_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"


@dataclass(frozen=True)
class ReleaseInfo:
    tag_name: str
    name: str
    is_draft: bool
    is_prerelease: bool
    published_at: str
    url: str


class ArtifactService:
    """Encapsula GitHub Actions artifacts y publicación de Releases vía gh."""

    RUN_FIELDS = (
        "databaseId,workflowName,displayTitle,headBranch,headSha,"
        "status,conclusion,createdAt,url,number"
    )
    RELEASE_FIELDS = "tagName,name,isDraft,isPrerelease,publishedAt,url"

    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or shutil.which("gh")

    def _gh(
        self,
        repository_path: str | os.PathLike[str],
        arguments: Sequence[str],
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
    def _require_success(description: str, result: CommandResult) -> str:
        if result.ok:
            return result.stdout.strip()
        detail = result.stderr.strip() or result.stdout.strip()
        if result.timed_out:
            detail = detail or "La operación excedió el tiempo de espera."
        raise RuntimeError(f"{description}\n{detail}" if detail else description)

    @staticmethod
    def _parse_json(output: str, description: str) -> Any:
        try:
            return json.loads(output)
        except json.JSONDecodeError as error:
            raise ValueError(f"{description}: GitHub CLI devolvió JSON inválido.") from error

    @staticmethod
    def _run_from_payload(payload: dict[str, Any]) -> WorkflowRunInfo:
        try:
            return WorkflowRunInfo(
                run_id=int(payload["databaseId"]),
                workflow_name=str(payload.get("workflowName") or payload.get("name") or "Workflow"),
                display_title=str(payload.get("displayTitle") or "(Sin título)"),
                branch=str(payload.get("headBranch") or ""),
                commit_sha=str(payload.get("headSha") or ""),
                status=str(payload.get("status") or "unknown"),
                conclusion=str(payload.get("conclusion") or ""),
                created_at=str(payload.get("createdAt") or ""),
                url=str(payload.get("url") or ""),
                run_number=int(payload.get("number") or 0),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("GitHub CLI devolvió datos incompletos de una ejecución.") from error

    @staticmethod
    def _artifact_from_payload(payload: dict[str, Any]) -> WorkflowArtifactInfo:
        try:
            return WorkflowArtifactInfo(
                artifact_id=int(payload["id"]),
                name=str(payload["name"]),
                size_in_bytes=int(payload.get("size_in_bytes") or 0),
                expired=bool(payload.get("expired", False)),
                created_at=str(payload.get("created_at") or ""),
                expires_at=str(payload.get("expires_at") or ""),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("GitHub devolvió información incompleta de un artefacto.") from error

    def list_runs(
        self,
        repository_path: str | os.PathLike[str],
        *,
        branch: str,
        commit_sha: str,
        limit: int = 100,
    ) -> list[WorkflowRunInfo]:
        """Devuelve ejecuciones de la rama y commit exactos, nunca por proximidad."""
        branch = branch.strip()
        commit_sha = commit_sha.strip()
        if not branch:
            raise ValueError("No se pudo determinar la rama para localizar ejecuciones.")
        if not re.fullmatch(r"[0-9a-fA-F]{7,64}", commit_sha):
            raise ValueError("No se dispone de un SHA de commit válido para localizar artefactos.")

        result = self._gh(
            repository_path,
            [
                "run",
                "list",
                "--branch",
                branch,
                "--commit",
                commit_sha,
                "--limit",
                str(max(1, min(limit, 100))),
                "--json",
                self.RUN_FIELDS,
            ],
            timeout=120,
        )
        output = self._require_success(
            f"No se pudieron consultar las ejecuciones de '{branch}' para {commit_sha[:7]}.",
            result,
        )
        payload = self._parse_json(output or "[]", "Consulta de ejecuciones")
        if not isinstance(payload, list):
            raise ValueError("La respuesta de ejecuciones no contiene una lista.")

        expected_sha = commit_sha.casefold()
        return [
            run
            for item in payload
            if isinstance(item, dict)
            for run in [self._run_from_payload(item)]
            if run.branch == branch and run.commit_sha.casefold() == expected_sha
        ]

    def list_artifacts(
        self,
        repository_path: str | os.PathLike[str],
        run_id: int,
    ) -> list[WorkflowArtifactInfo]:
        if run_id <= 0:
            raise ValueError("El identificador de ejecución no es válido.")

        result = self._gh(
            repository_path,
            [
                "api",
                f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/artifacts?per_page=100",
            ],
            timeout=120,
        )
        output = self._require_success(
            f"No se pudieron consultar los artefactos de la ejecución #{run_id}.",
            result,
        )
        payload = self._parse_json(output, "Consulta de artefactos")
        if not isinstance(payload, dict) or not isinstance(payload.get("artifacts"), list):
            raise ValueError("La respuesta de GitHub no contiene una lista de artefactos.")

        return [
            self._artifact_from_payload(item)
            for item in payload["artifacts"]
            if isinstance(item, dict)
        ]

    @staticmethod
    def _safe_directory_name(value: str) -> str:
        cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", value).strip(" .")
        return cleaned or "artifact"

    def download_artifact(
        self,
        repository_path: str | os.PathLike[str],
        *,
        run: WorkflowRunInfo,
        artifact: WorkflowArtifactInfo,
        destination_root: str | os.PathLike[str],
    ) -> Path:
        if artifact.expired:
            raise ValueError(f"El artefacto '{artifact.name}' ya expiró en GitHub.")
        if not run.is_completed:
            raise ValueError(
                "La ejecución todavía no ha terminado. Actualiza la lista después de completarse."
            )
        if not run.is_successful:
            raise ValueError(
                f"La ejecución #{run.run_id} terminó con estado '{run.conclusion}', "
                "por lo que no se descargará su artefacto."
            )

        root = Path(destination_root).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        base_name = self._safe_directory_name(artifact.name)
        target = root / f"{base_name}-run-{run.run_id}"
        suffix = 2
        while target.exists():
            target = root / f"{base_name}-run-{run.run_id}-{suffix}"
            suffix += 1

        target.mkdir(parents=True, exist_ok=False)
        result = self._gh(
            repository_path,
            [
                "run",
                "download",
                str(run.run_id),
                "--name",
                artifact.name,
                "--dir",
                str(target),
            ],
            timeout=900,
        )
        if not result.ok:
            detail = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(
                f"No se pudo descargar '{artifact.name}' desde la ejecución #{run.run_id}.\n"
                f"{detail}\n\nLa carpeta de destino se conservó para revisar cualquier "
                "archivo parcial."
            )
        return target

    def list_releases(
        self,
        repository_path: str | os.PathLike[str],
        *,
        limit: int = 100,
    ) -> list[ReleaseInfo]:
        result = self._gh(
            repository_path,
            [
                "release",
                "list",
                "--limit",
                str(max(1, min(limit, 100))),
                "--json",
                self.RELEASE_FIELDS,
            ],
            timeout=120,
        )
        output = self._require_success("No se pudieron consultar los Releases.", result)
        payload = self._parse_json(output or "[]", "Consulta de Releases")
        if not isinstance(payload, list):
            raise ValueError("La respuesta de Releases no contiene una lista.")

        releases: list[ReleaseInfo] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            releases.append(
                ReleaseInfo(
                    tag_name=str(item.get("tagName") or ""),
                    name=str(item.get("name") or item.get("tagName") or ""),
                    is_draft=bool(item.get("isDraft", False)),
                    is_prerelease=bool(item.get("isPrerelease", False)),
                    published_at=str(item.get("publishedAt") or ""),
                    url=str(item.get("url") or ""),
                )
            )
        return releases

    def publish_release(
        self,
        repository_path: str | os.PathLike[str],
        *,
        tag: str,
        title: str,
        notes: str,
        asset_paths: Sequence[str | os.PathLike[str]],
        target: str = "",
        draft: bool = False,
        prerelease: bool = False,
        generate_notes: bool = False,
    ) -> str:
        """Crea un Release sin borrar tags ni Releases existentes."""
        tag = tag.strip()
        title = title.strip()
        if not tag:
            raise ValueError("El tag del Release no puede estar vacío.")
        if not title:
            raise ValueError("El título del Release no puede estar vacío.")
        if draft and prerelease:
            raise ValueError("Un Release no puede publicarse como borrador y prerelease a la vez.")

        tag_check = run_command(
            ["git", "check-ref-format", f"refs/tags/{tag}"],
            cwd=repository_path,
            timeout=10,
        )
        if not tag_check.ok:
            raise ValueError(
                tag_check.stderr.strip() or f"El tag '{tag}' no es válido."
            )

        assets: list[str] = []
        for path_value in asset_paths:
            path = Path(path_value).expanduser().resolve()
            if not path.is_file():
                raise FileNotFoundError(f"No se encontró el archivo adjunto: {path}")
            assets.append(str(path))

        if not assets:
            raise ValueError("Selecciona al menos un archivo para adjuntar al Release.")

        command = [
            "release",
            "create",
            tag,
            *assets,
            "--title",
            title,
            "--notes",
            notes,
        ]
        if target.strip():
            command.extend(["--target", target.strip()])
        if draft:
            command.append("--draft")
        if prerelease:
            command.append("--prerelease")
        if generate_notes:
            command.append("--generate-notes")

        result = self._gh(repository_path, command, timeout=900)
        output = self._require_success(f"No se pudo crear el Release '{tag}'.", result)
        url = next(
            (
                line.strip()
                for line in reversed(output.splitlines())
                if line.strip().startswith("https://")
            ),
            "",
        )
        return url or output or f"Release '{tag}' creado."

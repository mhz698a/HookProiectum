"""Operaciones Git locales sobre repositorios registrados."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from core.command_runner import CommandResult, run_command


class GitService:
    """Encapsula consultas y operaciones Git con un directorio explícito."""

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

    def head_commit_sha(self, repository_path: str | os.PathLike[str]) -> str | None:
        result = run_command(
            ["git", "rev-parse", "HEAD"],
            cwd=repository_path,
            timeout=10,
        )
        return result.stdout.strip() or None if result.ok else None

    def origin_url(self, repository_path: str | os.PathLike[str]) -> str | None:
        result = run_command(
            ["git", "remote", "get-url", "origin"],
            cwd=repository_path,
            timeout=10,
        )
        return result.stdout.strip() or None if result.ok else None

    def status_porcelain(self, repository_path: str | os.PathLike[str]) -> str:
        result = self.run(
            repository_path,
            ["status", "--porcelain", "--untracked-files=all"],
            timeout=20,
        )
        if not result.ok:
            raise RuntimeError(self._error_text("No se pudo consultar el estado de Git.", result))
        return result.stdout

    def has_uncommitted_changes(self, repository_path: str | os.PathLike[str]) -> bool:
        return bool(self.status_porcelain(repository_path).strip())

    def branch_sync_status(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> dict[str, object]:
        """Calcula commits por subir/bajar respecto al upstream de la rama actual."""
        if not branch_name or branch_name.startswith("(detached:"):
            return {
                "state": "not_applicable",
                "message": "HEAD no está asociado a una rama local.",
            }

        if self.current_branch(repository_path) != branch_name:
            return {
                "state": "error",
                "message": "La rama activa cambió mientras se consultaba su sincronización.",
            }

        upstream_result = self.run(
            repository_path,
            ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
            timeout=15,
        )
        if not upstream_result.ok:
            return {
                "state": "no_upstream",
                "message": f"La rama '{branch_name}' no tiene una rama upstream configurada.",
            }

        upstream = upstream_result.stdout.strip()
        remote_result = self.run(
            repository_path,
            ["config", "--get", f"branch.{branch_name}.remote"],
            timeout=15,
        )
        if not remote_result.ok or not remote_result.stdout.strip():
            return {
                "state": "error",
                "upstream": upstream,
                "message": "No se pudo identificar el remoto de la rama upstream.",
            }

        remote_name = remote_result.stdout.strip()
        if remote_name != ".":
            fetch_result = self.run(
                repository_path,
                ["fetch", "--quiet", remote_name],
                timeout=180,
            )
            if not fetch_result.ok:
                detail = fetch_result.stderr.strip() or fetch_result.stdout.strip()
                return {
                    "state": "error",
                    "upstream": upstream,
                    "message": f"No se pudo actualizar la referencia remota. {detail}".strip(),
                }

        if self.current_branch(repository_path) != branch_name:
            return {
                "state": "error",
                "upstream": upstream,
                "message": "La rama activa cambió durante la consulta de sincronización.",
            }

        count_result = self.run(
            repository_path,
            ["rev-list", "--left-right", "--count", f"HEAD...{upstream}"],
            timeout=30,
        )
        if not count_result.ok:
            detail = count_result.stderr.strip() or count_result.stdout.strip()
            return {
                "state": "error",
                "upstream": upstream,
                "message": f"No se pudo comparar con '{upstream}'. {detail}".strip(),
            }

        try:
            ahead_text, behind_text = count_result.stdout.strip().split()
            ahead = int(ahead_text)
            behind = int(behind_text)
        except (ValueError, TypeError):
            return {
                "state": "error",
                "upstream": upstream,
                "message": "Git devolvió un conteo de divergencia inválido.",
            }

        return {
            "state": "available",
            "upstream": upstream,
            "ahead": ahead,
            "behind": behind,
        }

    def validate_branch_name(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> None:
        result = self.run(
            repository_path,
            ["check-ref-format", "--branch", branch_name],
            timeout=10,
        )
        if not result.ok:
            raise ValueError(
                result.stderr.strip()
                or f"El nombre de rama no es válido: {branch_name}"
            )

    def branch_exists(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> bool:
        result = self.run(
            repository_path,
            ["show-ref", "--verify", "--quiet", f"refs/heads/{branch_name}"],
            timeout=10,
        )
        return result.ok

    def create_branch(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> CommandResult:
        return self.run(
            repository_path,
            ["checkout", "-b", branch_name],
            timeout=30,
        )

    def open_commit_push_terminal(
        self,
        repository_path: str | os.PathLike[str],
    ) -> str:
        """Abre una ventana independiente de CMD para ejecutar Commit y Push."""
        if os.name != "nt":
            raise RuntimeError("Commit y Push en consola CMD está disponible solo en Windows.")

        working_directory = Path(repository_path).expanduser().resolve()
        if not self.is_repository(working_directory):
            raise ValueError(
                f"La carpeta seleccionada no contiene un repositorio Git: {working_directory}"
            )

        script_path = Path(__file__).resolve().parents[1] / "scripts" / "git-commit.bat"
        if not script_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el script de Commit y Push: {script_path}"
            )

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        # cmd.exe recibe CALL y la ruta como argumentos separados. Pasar
        # "call \"ruta\"" como un único argumento añade comillas anidadas
        # y CMD intenta ejecutar la propia ruta entrecomillada como comando.
        command = [command_shell, "/d", "/k", "call", str(script_path)]
        try:
            subprocess.Popen(
                command,
                cwd=working_directory,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            raise RuntimeError(f"No se pudo abrir CMD: {error}") from error
        return "CMD"

    def open_command_prompt(
        self,
        repository_path: str | os.PathLike[str],
    ) -> str:
        """Abre CMD con el directorio actual en la carpeta del repositorio."""
        if os.name != "nt":
            raise RuntimeError("Abrir CMD está disponible únicamente en Windows.")

        working_directory = Path(repository_path).expanduser().resolve()
        if not working_directory.is_dir():
            raise ValueError(f"La carpeta del repositorio no existe: {working_directory}")

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        try:
            subprocess.Popen(
                [command_shell, "/d", "/k"],
                cwd=working_directory,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            raise RuntimeError(f"No se pudo abrir CMD: {error}") from error
        return "CMD"

    def open_return_to_base_terminal(
        self,
        repository_path: str | os.PathLike[str],
        base_branch: str,
    ) -> str:
        """Abre CMD para actualizar la rama base después de fusionar un PR."""
        if os.name != "nt":
            raise RuntimeError("La actualización de la rama base en CMD está disponible solo en Windows.")

        working_directory = Path(repository_path).expanduser().resolve()
        if not self.is_repository(working_directory):
            raise ValueError(
                f"La carpeta seleccionada no contiene un repositorio Git: {working_directory}"
            )

        script_path = Path(__file__).resolve().parents[1] / "scripts" / "git-back-to-main.bat"
        if not script_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el script de regreso a la rama base: {script_path}"
            )

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        command = [command_shell, "/k", "call", str(script_path), base_branch]
        try:
            subprocess.Popen(
                command,
                cwd=working_directory,
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        except OSError as error:
            raise RuntimeError(f"No se pudo abrir CMD: {error}") from error
        return "CMD"

    def stage_all(self, repository_path: str | os.PathLike[str]) -> CommandResult:
        return self.run(repository_path, ["add", "--all"], timeout=60)

    def commit(
        self,
        repository_path: str | os.PathLike[str],
        message: str,
    ) -> CommandResult:
        return self.run(
            repository_path,
            ["commit", "-m", message],
            timeout=120,
        )

    def push_upstream(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> CommandResult:
        return self.run(
            repository_path,
            ["push", "--set-upstream", "origin", branch_name],
            timeout=300,
        )

    def update_from_pull_request(
        self,
        repository_path: str | os.PathLike[str],
        pull_request_number: int,
    ) -> list[CommandResult]:
        """Actualiza la rama actual desde la referencia de PR con fast-forward."""
        fetch_result = self.run(
            repository_path,
            ["fetch", "origin", f"refs/pull/{pull_request_number}/head"],
            timeout=300,
        )
        if not fetch_result.ok:
            return [fetch_result]

        merge_result = self.run(
            repository_path,
            ["merge", "--ff-only", "FETCH_HEAD"],
            timeout=120,
        )
        return [fetch_result, merge_result]

    def fetch_origin(
        self,
        repository_path: str | os.PathLike[str],
        *,
        prune: bool = True,
    ) -> CommandResult:
        arguments = ["fetch", "origin"]
        if prune:
            arguments.append("--prune")
        return self.run(repository_path, arguments, timeout=300)

    def pull_ff_only(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str | None = None,
    ) -> CommandResult:
        if branch_name:
            arguments = ["pull", "--ff-only", "origin", branch_name]
        else:
            # Usa el upstream configurado por gh pr checkout. Es importante
            # para PR procedentes de forks, cuyo remoto puede no ser origin.
            arguments = ["pull", "--ff-only"]
        return self.run(repository_path, arguments, timeout=300)

    def switch_to_remote_branch(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> CommandResult:
        if self.branch_exists(repository_path, branch_name):
            return self.run(
                repository_path,
                ["checkout", branch_name],
                timeout=30,
            )
        return self.run(
            repository_path,
            ["checkout", "--track", "-b", branch_name, f"origin/{branch_name}"],
            timeout=30,
        )

    def return_to_base_branch(
        self,
        repository_path: str | os.PathLike[str],
        base_branch: str,
    ) -> list[CommandResult]:
        """Actualiza la rama base mediante fast-forward, sin resetear cambios."""
        fetch_result = self.fetch_origin(repository_path, prune=True)
        if not fetch_result.ok:
            return [fetch_result]

        checkout_result = self.switch_to_remote_branch(repository_path, base_branch)
        if not checkout_result.ok:
            return [fetch_result, checkout_result]

        pull_result = self.pull_ff_only(repository_path, base_branch)
        return [fetch_result, checkout_result, pull_result]

    def delete_merged_local_branch(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> CommandResult:
        current = self.current_branch(repository_path)
        if current == branch_name:
            return CommandResult(
                command=("git", "branch", "-d", branch_name),
                cwd=os.fspath(Path(repository_path).resolve()),
                returncode=1,
                stderr="No se puede eliminar la rama que sigue activa.",
            )
        return self.run(
            repository_path,
            ["branch", "-d", branch_name],
            timeout=30,
        )

    def run(
        self,
        repository_path: str | os.PathLike[str],
        arguments: list[str],
        *,
        timeout: float | None = 60,
    ) -> CommandResult:
        """Punto de entrada común para operaciones Git."""
        return run_command(["git", *arguments], cwd=Path(repository_path), timeout=timeout)

    @staticmethod
    def _error_text(prefix: str, result: CommandResult) -> str:
        detail = result.stderr.strip() or result.stdout.strip()
        if result.timed_out:
            detail = detail or "El comando excedió el tiempo de espera."
        return f"{prefix}\n{detail}" if detail else prefix

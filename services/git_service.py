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

    def local_branches(
        self,
        repository_path: str | os.PathLike[str],
    ) -> list[str]:
        """Devuelve las ramas locales disponibles para las acciones de rama."""
        result = self.run(
            repository_path,
            ["for-each-ref", "--format=%(refname:short)", "refs/heads"],
            timeout=15,
        )
        if not result.ok:
            raise RuntimeError(
                self._error_text("No se pudieron consultar las ramas locales.", result)
            )
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]

    def available_branches(
        self,
        repository_path: str | os.PathLike[str],
    ) -> dict[str, object]:
        """Actualiza referencias remotas y combina ramas locales y remotas."""
        fetch_result = self.run(
            repository_path,
            ["fetch", "--all", "--prune"],
            timeout=300,
        )
        if not fetch_result.ok:
            raise RuntimeError(
                self._error_text(
                    "No se pudieron actualizar las ramas remotas de GitHub.",
                    fetch_result,
                )
            )

        local = self.local_branches(repository_path)
        remote_result = self.run(
            repository_path,
            [
                "for-each-ref",
                "--format=%(refname:short)%09%(symref)",
                "refs/remotes",
            ],
            timeout=15,
        )
        if not remote_result.ok:
            raise RuntimeError(
                self._error_text(
                    "No se pudieron consultar las ramas remotas.",
                    remote_result,
                )
            )

        branches: list[dict[str, str | None]] = [
            {
                "branch": branch_name,
                "remote": None,
                "label": f"{branch_name} (local)",
            }
            for branch_name in local
        ]

        remote_branches: list[dict[str, str | None]] = []
        for line in remote_result.stdout.splitlines():
            reference, separator, symbolic_target = line.partition("\t")
            if not reference or symbolic_target:
                # Omite referencias simbólicas como origin/HEAD.
                continue

            remote_name, slash, branch_name = reference.partition("/")
            if not slash or not branch_name or branch_name == "HEAD":
                continue

            remote_branches.append(
                {
                    "branch": branch_name,
                    "remote": remote_name,
                    "label": f"{branch_name} ({remote_name})",
                }
            )

        remote_branches.sort(
            key=lambda item: (
                str(item["branch"]).casefold(),
                str(item["remote"]).casefold(),
            )
        )
        branches.extend(remote_branches)

        return {
            "current_branch": self.current_branch(repository_path),
            "branches": branches,
        }

    def _branch_upstream(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> tuple[str, str] | None:
        """Resuelve la referencia upstream y el remoto configurados para una rama."""
        upstream_result = self.run(
            repository_path,
            ["rev-parse", "--symbolic-full-name", f"{branch_name}@{{upstream}}"],
            timeout=15,
        )
        if not upstream_result.ok or not upstream_result.stdout.strip():
            return None

        remote_result = self.run(
            repository_path,
            ["config", "--get", f"branch.{branch_name}.remote"],
            timeout=15,
        )
        if not remote_result.ok or not remote_result.stdout.strip():
            return None

        return upstream_result.stdout.strip(), remote_result.stdout.strip()

    def _fetch_branch_upstream(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> tuple[str, str] | None:
        tracking = self._branch_upstream(repository_path, branch_name)
        if tracking is None:
            return None

        upstream, remote_name = tracking
        if remote_name != ".":
            fetch_result = self.run(
                repository_path,
                ["fetch", "--quiet", remote_name],
                timeout=300,
            )
            if not fetch_result.ok:
                raise RuntimeError(
                    self._error_text(
                        f"No se pudo actualizar el remoto '{remote_name}'.",
                        fetch_result,
                    )
                )

        verify_result = self.run(
            repository_path,
            ["rev-parse", "--verify", upstream],
            timeout=15,
        )
        if not verify_result.ok:
            raise RuntimeError(
                self._error_text(
                    f"No se encontró la referencia upstream '{upstream}'.",
                    verify_result,
                )
            )
        return upstream, remote_name

    def branch_changes(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
        direction: str,
    ) -> dict[str, object]:
        """Lista commits y archivos pendientes de bajar o subir para una rama."""
        if direction not in {"incoming", "outgoing"}:
            raise ValueError("La dirección debe ser 'incoming' o 'outgoing'.")

        if branch_name not in self.local_branches(repository_path):
            raise ValueError(f"La rama local '{branch_name}' ya no existe.")

        tracking = self._fetch_branch_upstream(repository_path, branch_name)
        if tracking is None:
            return {
                "state": "no_upstream",
                "branch": branch_name,
                "message": (
                    f"La rama '{branch_name}' no tiene una rama upstream configurada."
                ),
            }

        upstream, _remote_name = tracking
        local_ref = f"refs/heads/{branch_name}"
        revision_range = (
            f"{local_ref}..{upstream}"
            if direction == "incoming"
            else f"{upstream}..{local_ref}"
        )

        count_result = self.run(
            repository_path,
            ["rev-list", "--count", revision_range],
            timeout=30,
        )
        if not count_result.ok:
            raise RuntimeError(
                self._error_text("No se pudo contar los commits pendientes.", count_result)
            )

        try:
            commit_count = int(count_result.stdout.strip() or "0")
        except ValueError as error:
            raise RuntimeError("Git devolvió un conteo de commits inválido.") from error

        details = ""
        if commit_count:
            log_result = self.run(
                repository_path,
                [
                    "log",
                    "--date=short",
                    "--format=%h%x09%ad%x09%s",
                    "--stat",
                    "--no-renames",
                    revision_range,
                ],
                timeout=60,
            )
            if not log_result.ok:
                raise RuntimeError(
                    self._error_text(
                        "No se pudieron consultar los cambios de los commits.",
                        log_result,
                    )
                )
            diff_result = self.run(
                repository_path,
                [
                    "diff",
                    "--no-ext-diff",
                    "--no-color",
                    "--no-renames",
                    revision_range,
                ],
                timeout=120,
            )
            if not diff_result.ok:
                raise RuntimeError(
                    self._error_text(
                        "No se pudo generar la comparación de archivos.",
                        diff_result,
                    )
                )
            details = (
                "COMMITS Y ARCHIVOS\n"
                f"{log_result.stdout.strip()}\n\n"
                "DIFF COMPLETO\n"
                f"{diff_result.stdout.strip()}"
            )

        return {
            "state": "available",
            "branch": branch_name,
            "upstream": upstream,
            "direction": direction,
            "count": commit_count,
            "details": details,
        }

    def refresh_branch(
        self,
        repository_path: str | os.PathLike[str],
        branch_name: str,
    ) -> dict[str, object]:
        """Avanza una rama local hasta su upstream sin cambiar el checkout."""
        if branch_name not in self.local_branches(repository_path):
            raise ValueError(f"La rama local '{branch_name}' ya no existe.")

        tracking = self._fetch_branch_upstream(repository_path, branch_name)
        if tracking is None:
            return {
                "state": "no_upstream",
                "branch": branch_name,
                "message": (
                    f"La rama '{branch_name}' no tiene una rama upstream configurada."
                ),
            }

        upstream, _remote_name = tracking
        local_ref = f"refs/heads/{branch_name}"
        local_sha_result = self.run(
            repository_path,
            ["rev-parse", "--verify", local_ref],
            timeout=15,
        )
        upstream_sha_result = self.run(
            repository_path,
            ["rev-parse", "--verify", upstream],
            timeout=15,
        )
        if not local_sha_result.ok or not upstream_sha_result.ok:
            failed = local_sha_result if not local_sha_result.ok else upstream_sha_result
            raise RuntimeError(
                self._error_text("No se pudieron resolver las revisiones de la rama.", failed)
            )

        local_sha = local_sha_result.stdout.strip()
        upstream_sha = upstream_sha_result.stdout.strip()
        if self.current_branch(repository_path) == branch_name:
            if self.status_porcelain(repository_path).strip():
                raise RuntimeError(
                    "La rama activa contiene cambios locales sin confirmar. "
                    "Confírmalos o guárdalos antes de refrescarla."
                )

            merge_result = self.run(
                repository_path,
                ["merge", "--ff-only", upstream],
                timeout=180,
            )
            if not merge_result.ok:
                raise RuntimeError(
                    self._error_text(
                        f"No se pudo avanzar '{branch_name}' sin crear un merge.",
                        merge_result,
                    )
                )
            updated_sha_result = self.run(
                repository_path,
                ["rev-parse", "--verify", local_ref],
                timeout=15,
            )
            if not updated_sha_result.ok:
                raise RuntimeError(
                    self._error_text(
                        f"No se pudo verificar la rama '{branch_name}' después del refresco.",
                        updated_sha_result,
                    )
                )
            updated_sha = updated_sha_result.stdout.strip()
            updated = updated_sha != local_sha
        else:
            can_fast_forward = self.run(
                repository_path,
                ["merge-base", "--is-ancestor", local_ref, upstream],
                timeout=30,
            )
            if can_fast_forward.ok:
                if local_sha != upstream_sha:
                    update_result = self.run(
                        repository_path,
                        ["update-ref", local_ref, upstream_sha, local_sha],
                        timeout=30,
                    )
                    if not update_result.ok:
                        raise RuntimeError(
                            self._error_text(
                                f"No se pudo avanzar la rama local '{branch_name}'.",
                                update_result,
                            )
                        )
                    updated = True
                else:
                    updated = False
            else:
                upstream_is_ancestor = self.run(
                    repository_path,
                    ["merge-base", "--is-ancestor", upstream, local_ref],
                    timeout=30,
                )
                if not upstream_is_ancestor.ok:
                    raise RuntimeError(
                        f"La rama '{branch_name}' y su upstream '{upstream}' "
                        "han divergido. No se modificó ninguna referencia."
                    )
                updated = False

        if updated:
            message = (
                f"La rama '{branch_name}' se actualizó mediante fast-forward "
                f"desde '{upstream}'."
            )
        else:
            message = (
                f"La rama '{branch_name}' ya está al día con '{upstream}', "
                "o conserva commits locales pendientes por subir. No se reescribió."
            )

        return {
            "state": "available",
            "branch": branch_name,
            "upstream": upstream,
            "updated": updated,
            "message": message,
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

    def open_branch_sync_terminal(
        self,
        repository_path: str | os.PathLike[str],
        direction: str,
    ) -> str:
        """Abre CMD y muestra las diferencias de la rama activa contra su upstream."""
        if direction not in {"incoming", "outgoing"}:
            raise ValueError("La dirección debe ser 'incoming' o 'outgoing'.")
        if os.name != "nt":
            raise RuntimeError("La comparación de sincronización en CMD está disponible solo en Windows.")

        working_directory = Path(repository_path).expanduser().resolve()
        if not self.is_repository(working_directory):
            raise ValueError(
                f"La carpeta seleccionada no contiene un repositorio Git: {working_directory}"
            )

        script_path = (
            Path(__file__).resolve().parents[1]
            / "scripts"
            / "git-show-branch-sync-changes.bat"
        )
        if not script_path.is_file():
            raise FileNotFoundError(
                f"No se encontró el script para mostrar los cambios de sincronización: {script_path}"
            )

        command_shell = os.environ.get("COMSPEC", "cmd.exe")
        command = [command_shell, "/d", "/k", "call", str(script_path), direction]
        try:
            subprocess.Popen(
                command,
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
        remote_name: str | None = None,
    ) -> CommandResult:
        if not remote_name:
            if self.branch_exists(repository_path, branch_name):
                return self.run(
                    repository_path,
                    ["checkout", branch_name],
                    timeout=30,
                )
            remote_name = "origin"

        remote_branch = f"{remote_name}/{branch_name}"
        if not self.branch_exists(repository_path, branch_name):
            checkout_result = self.run(
                repository_path,
                ["checkout", "--track", "-b", branch_name, remote_branch],
                timeout=30,
            )
        else:
            checkout_result = self.run(
                repository_path,
                ["checkout", branch_name],
                timeout=30,
            )
        if not checkout_result.ok:
            return checkout_result

        # Configura explícitamente el upstream también en ramas recién creadas.
        # Así branch_sync_status puede calcular siempre los commits Push/Pull.
        upstream_result = self.run(
            repository_path,
            ["branch", f"--set-upstream-to={remote_branch}", branch_name],
            timeout=30,
        )
        if not upstream_result.ok:
            return upstream_result

        # Descarga los commits remotos a la rama local solo mediante fast-forward.
        # Si las ramas divergieron, se conservan ambos historiales y el upstream
        # queda configurado para que la columna Push/Pull muestre la divergencia.
        return self.run(
            repository_path,
            ["merge", "--ff-only", remote_branch],
            timeout=120,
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

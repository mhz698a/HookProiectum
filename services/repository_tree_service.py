"""Inspección de directorios y conteo de líneas de un repositorio."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


IGNORED_DIRECTORY_NAMES = {
    ".git",
    "__pycache__",
    "node_modules",
    ".vscode",
    ".venv",
    "env",
    "dist",
    "build",
    "__docs__",
    ".github",
    "extern",
}

LINE_COUNT_EXTENSIONS = {
    ".py", ".pyw", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".json",
    ".cpp", ".h", ".hpp", ".c", ".rc", ".cs", ".java", ".go", ".rs", ".php",
    ".rb", ".sh", ".bat", ".ps1", ".sql", ".md", ".yml", ".yaml", ".txt",
}


@dataclass
class TreeEntry:
    """Elemento visible del árbol."""

    name: str
    path: Path
    is_directory: bool
    line_count: int | None = None
    read_error: bool = False
    children: list["TreeEntry"] = field(default_factory=list)


@dataclass(frozen=True)
class TreeSummary:
    """Conteos acumulados del directorio inspeccionado."""

    directories: int
    files: int
    line_count_files: int
    total_lines: int
    errors: int


@dataclass
class RepositoryTreeSnapshot:
    """Árbol y resumen de una inspección."""

    root_path: Path
    root: TreeEntry
    summary: TreeSummary


class RepositoryTreeService:
    """Construye el árbol sin seguir enlaces simbólicos."""

    def scan(self, repository_path: str | Path) -> RepositoryTreeSnapshot:
        root_path = Path(repository_path).expanduser()
        if not root_path.exists() or not root_path.is_dir():
            raise NotADirectoryError(
                f"La carpeta seleccionada no está disponible:\n{root_path}"
            )

        root_path = root_path.resolve()
        self._directories = 0
        self._files = 0
        self._line_count_files = 0
        self._total_lines = 0
        self._errors = 0

        root = TreeEntry(
            name=root_path.name or str(root_path),
            path=root_path,
            is_directory=True,
        )
        root.children = self._scan_directory(root_path)

        return RepositoryTreeSnapshot(
            root_path=root_path,
            root=root,
            summary=TreeSummary(
                directories=self._directories,
                files=self._files,
                line_count_files=self._line_count_files,
                total_lines=self._total_lines,
                errors=self._errors,
            ),
        )

    def _scan_directory(self, directory: Path) -> list[TreeEntry]:
        try:
            entries = list(directory.iterdir())
        except OSError:
            self._errors += 1
            return []

        entries.sort(
            key=lambda item: (
                not (item.is_dir() and not item.is_symlink()),
                item.name.casefold(),
            )
        )

        result: list[TreeEntry] = []
        for entry in entries:
            if entry.name in IGNORED_DIRECTORY_NAMES:
                continue

            if entry.is_symlink():
                self._files += 1
                result.append(
                    TreeEntry(
                        name=entry.name,
                        path=entry,
                        is_directory=False,
                    )
                )
                continue

            try:
                is_directory = entry.is_dir()
            except OSError:
                is_directory = False
                self._errors += 1

            if is_directory:
                self._directories += 1
                node = TreeEntry(
                    name=entry.name,
                    path=entry,
                    is_directory=True,
                )
                node.children = self._scan_directory(entry)
                result.append(node)
                continue

            self._files += 1
            node = TreeEntry(
                name=entry.name,
                path=entry,
                is_directory=False,
            )
            if entry.suffix.lower() in LINE_COUNT_EXTENSIONS:
                try:
                    node.line_count = self._count_lines(entry)
                    self._line_count_files += 1
                    self._total_lines += node.line_count
                except OSError:
                    node.read_error = True
                    self._errors += 1
            result.append(node)

        return result

    @staticmethod
    def _count_lines(file_path: Path) -> int:
        with file_path.open("r", encoding="utf-8", errors="ignore") as file:
            return sum(1 for _ in file)

    @staticmethod
    def format_tree(snapshot: RepositoryTreeSnapshot) -> str:
        """Devuelve el árbol en texto, con el formato del visor heredado."""
        lines = [
            "[ Árbol de directorio con Conteo de Líneas para: "
            f"{snapshot.root_path.name} ]",
            f"Ruta completa: {snapshot.root_path}\n",
            ".",
        ]

        def append_children(children: list[TreeEntry], prefix: str = "") -> None:
            for index, entry in enumerate(children):
                is_last = index == len(children) - 1
                connector = "└── " if is_last else "├── "
                suffix = "/" if entry.is_directory else ""
                detail = ""
                if not entry.is_directory:
                    if entry.line_count is not None:
                        detail = f" ({entry.line_count} líneas)"
                    elif entry.read_error:
                        detail = " (error al leer)"

                lines.append(
                    f"{prefix}{connector}{entry.name}{suffix}{detail}"
                )
                if entry.is_directory:
                    next_prefix = prefix + ("    " if is_last else "│   ")
                    append_children(entry.children, next_prefix)

        append_children(snapshot.root.children)
        return "\n".join(lines)

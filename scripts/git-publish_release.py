"""Publica un GitHub Release sin eliminar versiones anteriores."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from hookproiectum.services.artifact_service import ArtifactService


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publica un Release de GitHub con archivos adjuntos explícitos."
    )
    parser.add_argument(
        "repository",
        nargs="?",
        type=Path,
        default=Path.cwd(),
        help="Ruta del repositorio local.",
    )
    parser.add_argument("--tag", help="Tag o versión del Release.")
    parser.add_argument("--title", help="Título del Release.")
    parser.add_argument("--notes", default="", help="Descripción del Release.")
    parser.add_argument("--target", default="", help="Rama o SHA para crear el tag.")
    parser.add_argument("--draft", action="store_true", help="Crear como borrador.")
    parser.add_argument("--prerelease", action="store_true", help="Marcar como prerelease.")
    parser.add_argument(
        "--generate-notes",
        action="store_true",
        help="Solicitar notas automáticas a GitHub.",
    )
    parser.add_argument(
        "assets",
        nargs="*",
        type=Path,
        help="Archivos que se adjuntarán al Release.",
    )
    args = parser.parse_intermixed_args()

    repository_path = args.repository.expanduser().resolve()
    if not repository_path.is_dir():
        print(f"[ERROR] La ruta del repositorio no existe: {repository_path}")
        return 1

    tag = (args.tag or input("Tag o versión del Release: ")).strip()
    title = (args.title or input("Título del Release: ")).strip()
    notes = args.notes
    if not notes and not args.generate_notes:
        notes = input("Descripción del Release: ").strip()

    assets = [path.expanduser().resolve() for path in args.assets]
    if not assets:
        print("Indica al menos un archivo mediante argumentos.")
        print("Ejemplo: python scripts/git-publish_release.py . --tag v1.2.0 --title v1.2.0 Output/app.exe")
        return 1

    service = ArtifactService()
    try:
        url = service.publish_release(
            repository_path,
            tag=tag,
            title=title,
            notes=notes,
            asset_paths=assets,
            target=args.target,
            draft=args.draft,
            prerelease=args.prerelease,
            generate_notes=args.generate_notes,
        )
    except (OSError, RuntimeError, ValueError, FileNotFoundError) as error:
        print(f"[ERROR] No se pudo publicar el Release: {error}")
        return 1

    print("[OK] Release creado.")
    print(url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

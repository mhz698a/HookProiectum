"""Obtiene una rama de Pull Request sin crear estado global por repositorio."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def run(command: list[str], cwd: Path) -> int:
    result = subprocess.run(command, cwd=cwd, check=False)
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lista Pull Requests abiertos y obtiene la rama seleccionada."
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=Path.cwd(),
        help="Ruta local del repositorio.",
    )
    parser.add_argument(
        "--pr",
        type=int,
        help="Número del Pull Request. Si se omite, se solicita interactivamente.",
    )
    args = parser.parse_args()

    repository_path = args.path.expanduser().resolve()
    if not repository_path.is_dir():
        print(f"[ERROR] La ruta no existe: {repository_path}")
        return 1

    if shutil.which("gh") is None:
        print("[ERROR] GitHub CLI no está instalado o no está en PATH.")
        return 1

    if args.pr is None:
        print("[>] Pull Requests abiertos:")
        if run(["gh", "pr", "list"], repository_path) != 0:
            return 1
        try:
            number = int(input("Número del Pull Request que deseas obtener: ").strip())
        except (ValueError, EOFError):
            print("[ERROR] Debes indicar un número de Pull Request válido.")
            return 1
    else:
        number = args.pr

    if number <= 0:
        print("[ERROR] El número del Pull Request debe ser positivo.")
        return 1

    result = run(["gh", "pr", "checkout", str(number)], repository_path)
    if result != 0:
        print(f"[ERROR] No se pudo obtener el Pull Request #{number}.")
        return result

    print(f"[OK] Pull Request #{number} obtenido en {repository_path}.")
    print("[INFO] La asociación del PR se administra en la configuración de HookProiectum.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

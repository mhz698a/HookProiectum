import argparse
import os
import shutil
import subprocess
import sys


def run_command(command, shell=True):
    """Ejecuta un comando en la terminal y devuelve su código de salida."""
    result = subprocess.run(command, shell=shell)
    return result.returncode


def main():
  # Configurar argumentos de línea de comandos para aceptar rutas desde tasks.json
  parser = argparse.ArgumentParser(
      description=(
          "Lista los Pull Requests disponibles y configura el entorno de"
          " trabajo."
      )
  )
  parser.add_argument(
      "-p",
      "--path",
      type=str,
      default=None,
      help="Ruta del repositorio de Git donde se ejecutará el script.",
  )
  args = parser.parse_args()

  # Si se proporciona una ruta, cambiarse a ella
  if args.path:
    target_path = os.path.abspath(args.path)
    if os.path.isdir(target_path):
      os.chdir(target_path)
      print(f"[>] Cambiando al directorio: {target_path}")
    else:
        print(f"[ERROR] La ruta especificada no existe: {target_path}")
        input("Presiona Enter para salir...")
        sys.exit(1)

  print("=" * 51)
  print("    OBTENER RAMA DE PULL REQUEST (GITHUB CLI / GIT)")
  print("=" * 51)
  print()

  # 1. Verificar si 'gh' (GitHub CLI) está disponible
  has_gh = shutil.which("gh") is not None

  # 2. Si hay gh, mostrar la lista de PRs abiertos automáticamente
  if has_gh:
    print("[>] Pull Requests abiertos en el repositorio:\n")
    run_command("gh pr list")
    print("-" * 51)
    print()

  # 3. Solicitar número del PR
  pr_number = input(
      "Introduce el NÚMERO del Pull Request que deseas cargar: "
  ).strip()

  if not pr_number:
    print("[ERROR] No especificaste ningún número de PR.")
    input("Presiona Enter para salir...")
    sys.exit(1)

  print(f"\n[✓] Procesando PR #{pr_number}...\n")

  # 4. Descargar y cambiar a la rama real del PR
  if has_gh:
    print("[Sincronizando con GitHub CLI...]")
    code = run_command(f"gh pr checkout {pr_number}")
    if code != 0:
      print(
          f"[ERROR] No se pudo hacer checkout del PR #{pr_number}. Verifica el"
          " número."
      )
      input("Presiona Enter para salir...")
      sys.exit(1)
  else:
    print("[Sincronizando referencias de Git...]")
    run_command("git fetch origin --prune")

    print("\nBuscando ramas remotas disponibles...")
    run_command("git branch -r")
    print()

    branch_name = input(
        "Copia y pega el nombre de la rama remota a la que quieres ir (ej."
        " origin/feature-abc): "
    ).strip()

    if not branch_name:
      print("[ERROR] No ingresaste ninguna rama.")
      input("Presiona Enter para salir...")
      sys.exit(1)

    code = run_command(f"git checkout --track {branch_name}")
    if code != 0:
      run_command(f"git checkout {branch_name}")

  # 5. Guardar PR actual en el archivo .current_pr.tmp
  folder_path = args.path if args.path else "."
  file_path = os.path.join(folder_path, ".current_pr.tmp")
  
  with open(file_path, "w", encoding="utf-8") as f:
    f.write(pr_number)
  print(f"[✓] Archivo '.current_pr.tmp' generado con el PR #{pr_number}.")

  print()
  print("=" * 51)
  print(" [✓] ENTORNO LISTO EN VS CODE")
  print(" Haz tus cambios en el código. Los commits que hagas")
  print(" aquí se vincularán directamente al PR original.")
  print("=" * 51)
  input("Presiona Enter para salir...")


if __name__ == "__main__":
  main()
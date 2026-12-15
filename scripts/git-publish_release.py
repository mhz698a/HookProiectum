import glob
import os
import subprocess
import sys

TAG_VERSION = "v1.0.0"


def get_exe_file(repo_root, output_dir):
    target_path = os.path.abspath(os.path.join(repo_root, output_dir))
    search_pattern = os.path.join(target_path, "*.exe")
    exe_files = glob.glob(search_pattern)

    if not exe_files:
        print(f"Error: No se encontró ningún archivo .exe en la ruta: '{target_path}'")
        sys.exit(1)

    if len(exe_files) > 1:
        print(f"Alerta: Se encontraron múltiples archivos .exe. Se usará el más reciente.")
        exe_files.sort(key=os.path.getmtime, reverse=True)

    return exe_files[0]


def publish_to_github():
    print("\n")
    if len(sys.argv) < 2:
        print("Error: No se recibió el nombre de la carpeta desde la tarea de VS Code.")
        sys.exit(1)

    repo_root = sys.argv[1]
    output_installer = os.path.join(repo_root, "Output")
    exe_path = get_exe_file(sys.argv[1], "Output")
    repo_name = os.path.basename(os.path.normpath(repo_root))
    
    release_title = f"[{repo_name}] Release {TAG_VERSION}"
    release_notes = f"Publicación automática del instalador para el proyecto {repo_name} desde Visual Studio Code."

    print("-" * 50)
    print(f"Proyecto detectado: {repo_name}")
    print(f"Raíz del Repositorio: {repo_root}")
    print(f"Archivo detectado para subir: {exe_path}")
    print(f"Título del Release: {release_title}")
    print("-"*50 + "\n")

    print(f"Verificando y limpiando lanzamientos previos para {TAG_VERSION}...")
    delete_release_cmd = ["gh", "release", "delete", TAG_VERSION, "--yes"]
    delete_tag_cmd = ["git", "push", "--delete", "origin", TAG_VERSION]

    subprocess.run(
        delete_release_cmd, capture_output=True, text=True, cwd=repo_root
    )
    subprocess.run(
        delete_tag_cmd, capture_output=True, text=True, cwd=repo_root
    )

    print(f"Iniciando publicación en GitHub...")
    command = [
        "gh",
        "release",
        "create",
        TAG_VERSION,
        exe_path,
        "--title",
        release_title,
        "--notes",
        release_notes,
    ]

    try:
        result = subprocess.run(
            command, check=True, text=True, capture_output=True, cwd=output_installer
        )
        print("[GITHUB] ¡Publicación exitosa!")
        print(result.stdout)

    except subprocess.CalledProcessError as e:
        print("[GITHUB] Error al ejecutar GitHub CLI (gh):")
        print(e.stderr)
        sys.exit(e.returncode)


if __name__ == "__main__":
    publish_to_github()

import sys
import subprocess

def crear_issue():
    if len(sys.argv) < 3:
        print("Error: Se requiere al menos un título para el issue.")
        return
    
    cwd = sys.argv[1]
    titulo = sys.argv[2]
    cuerpo = sys.argv[3] if len(sys.argv) > 3 else ""

    comando = [
        "gh", "issue", "create", 
        "-t", titulo, 
        "-l", "jules"
    ]
    
    if cuerpo:
        comando.extend(["-b", cuerpo])

    try:
        resultado = subprocess.run(comando, capture_output=True, text=True, check=True, cwd=cwd)
        print("¡Issue creado con éxito e indexado para Jules!")
        print(resultado.stdout)
    except subprocess.CalledProcessError as e:
        print(f"Error al crear el issue: {e.stderr}")
    except FileNotFoundError:
        print("Error: GitHub CLI ('gh') no está instalada o no está en el PATH.")

if __name__ == "__main__":
    crear_issue()

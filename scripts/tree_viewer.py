import sys
import os
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer

# Configuración del servidor local
PUERTO = 8080
IGNORE_DIRS = {
    '.git', '__pycache__', 'node_modules', '.vscode', 
    '.venv', 'env', 'dist', 'build', '__docs__', '.github', 
    '.vscode', 'extern'
}

# Extensiones reconocibles como código o scripts para contar sus líneas
EXTENSIONES_CODIGO = {
    '.py', '.pyw', '.js', '.jsx', '.ts', '.tsx', '.html', '.css', '.json', 
    '.cpp', '.h', '.hpp', '.c', '.rc', '.cs', '.java', '.go', '.rs', '.php', 
    '.rb', '.sh', '.bat', '.ps1', '.sql', '.md', '.yml', '.yaml', '.txt'
}

def count_lines(file_path: Path) -> str:
    """Cuenta las líneas de código de un archivo de texto de forma segura."""
    if file_path.suffix.lower() not in EXTENSIONES_CODIGO:
        return "" # No es un archivo de código rastreable
    
    try:
        # Abre el archivo ignorando errores de codificación para evitar bloqueos
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            return f" ({len(lines)} líneas)"
    except Exception:
        return " (error al leer)"

def build_tree_string(path: Path, prefix: str = "") -> list:
    """Genera las líneas del árbol de carpetas con el conteo de líneas."""
    lines = []
    try:
        entries = sorted(
            [e for e in path.iterdir() if e.name not in IGNORE_DIRS],
            key=lambda e: (not e.is_dir(), e.name.lower())
        )
    except PermissionError:
        return lines

    count = len(entries)
    for i, entry in enumerate(entries):
        is_last = (i == count - 1)
        connector = "└── " if is_last else "├── "
        
        if entry.is_dir():
            lines.append(f"{prefix}{connector}{entry.name}/")
            next_prefix = prefix + ("    " if is_last else "│   ")
            lines.extend(build_tree_string(entry, next_prefix))
        else:
            # Si es un archivo, calcula las líneas si corresponde
            info_lineas = count_lines(entry)
            lines.append(f"{prefix}{connector}{entry.name}{info_lineas}")
            
    return lines

def generate_tree_output(target_path: Path) -> str:
    """Une todo el contenido en una sola cadena de texto estructurada."""
    output = []
    output.append(f"[ Árbol de directorio con Conteo de Líneas para: {target_path.name} ]")
    output.append(f"Ruta completa: {target_path}\n")
    output.append(".")
    output.extend(build_tree_string(target_path))
    return "\n".join(output)

class TreeHandler(BaseHTTPRequestHandler):
    """Servidor web minimalista que responde con texto plano."""
    target_path = Path.cwd()

    def do_GET(self):
        contenido_tree = generate_tree_output(TreeHandler.target_path)
        
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        
        self.wfile.write(contenido_tree.encode('utf-8'))
        sys.exit(0) # Termina el proceso limpiamente tras responder

def iniciar_servidor(ruta_objetivo: Path):
    TreeHandler.target_path = ruta_objetivo
    server_address = ('', PUERTO)
    
    try:
        httpd = HTTPServer(server_address, TreeHandler)
    except OSError:
        httpd = HTTPServer(('', PUERTO + 1), TreeHandler)
        
    url = f"http://localhost:{httpd.server_port}"
    webbrowser.open(url)
    httpd.handle_request()

if __name__ == "__main__":
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    iniciar_servidor(ruta)

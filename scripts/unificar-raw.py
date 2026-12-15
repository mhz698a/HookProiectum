import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

# Configuración
PUERTO = 8080

# Capturamos el archivo enviado por VS Code como argumento
# Si no se envía ninguno por consola, por defecto buscará el mismo script
RUTA_ARCHIVO_OBJETIVO = sys.argv[1] if len(sys.argv) > 1 else __file__

def leer_codigo_plano():
    """Lee el archivo objetivo y lo prepara en formato texto plano."""
    codigo_completo = []
    
    if not os.path.exists(RUTA_ARCHIVO_OBJETIVO):
        return f"Error: El archivo '{RUTA_ARCHIVO_OBJETIVO}' no existe."
        
    try:
        with open(RUTA_ARCHIVO_OBJETIVO, 'r', encoding='utf-8', errors='ignore') as f:
            contenido = f.read()
        
        # Estructura visual limpia en texto plano
        codigo_completo.append(f"{'='*80}\n")
        codigo_completo.append(f"ARCHIVO: {RUTA_ARCHIVO_OBJETIVO}\n")
        codigo_completo.append(f"{'='*80}\n\n")
        codigo_completo.append(contenido)
        codigo_completo.append("\n\n")
    except Exception as e:
        codigo_completo.append(f"// Error al leer {RUTA_ARCHIVO_OBJETIVO}: {str(e)}\n\n")
                
    return "".join(codigo_completo)

class RawCodeHandler(BaseHTTPRequestHandler):
    """Servidor web que responde con el archivo seleccionado en formato RAW (TXT)."""
    def do_GET(self):
        contenido_raw = leer_codigo_plano()
        self.send_response(200)
        
        # Forzar al navegador a mostrarlo como texto plano (no renderizar HTML)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        
        self.wfile.write(contenido_raw.encode('utf-8'))

def iniciar_servidor():
    # Permitir reutilizar el puerto inmediatamente si se reinicia el comando
    class ReusableHTTPServer(HTTPServer):
        def server_bind(self):
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            super().server_bind()

    server_address = ('', PUERTO)
    httpd = ReusableHTTPServer(server_address, RawCodeHandler)
    url = f"http://localhost:{PUERTO}"
    
    print(f"Abriendo archivo en formato Raw: {RUTA_ARCHIVO_OBJETIVO}")
    
    # Abre tu navegador predeterminado apuntando al servidor local
    webbrowser.open(url)
    
    # Atiende solo una petición (la carga del navegador) y luego el script se cierra solo
    # Esto evita que el puerto se quede bloqueado en VS Code para la próxima vez
    httpd.handle_request()

if __name__ == '__main__':
    iniciar_servidor()

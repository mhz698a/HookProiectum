import os
import re

# Ruta exacta a tu archivo de configuración de VS Code
SETTINGS_PATH = r"C:\Users\miche\AppData\Roaming\Code\User\settings.json"

def toggle_pylance_text_only():
    if not os.path.exists(SETTINGS_PATH):
        print(f"Error: No se encontró el archivo en {SETTINGS_PATH}")
        return

    # 1. Leer el archivo como texto puro para no alterar nada
    try:
        with open(SETTINGS_PATH, 'r', encoding='utf-8') as file:
            content = file.read()
    except Exception as e:
        print(f"Ocurrió un error al leer el archivo: {e}")
        return

    # 2. Buscar la clave "python.languageServer" usando Regex
    # Esta expresión busca la clave ignorando espacios y detecta su valor entre comillas
    pattern = r'"python\.languageServer"\s*:\s*"([^"]+)"'
    match = re.search(pattern, content)

    if match:
        current_value = match.group(1)
    else:
        # Si la clave no existe en tu archivo, VS Code asume por defecto que está activo
        current_value = "Default"

    # 3. Determinar estados
    if current_value in ["Default", "Pylance"]:
        estado_actual = "ENCENDIDO"
        proximo_estado = "APAGADO"
        nuevo_valor = "None"
    else:
        estado_actual = "APAGADO"
        proximo_estado = "ENCENDIDO"
        nuevo_valor = "Default"

    # 4. Interfaz de usuario
    print(f"----------------------------------------")
    print(f" Estado actual de Pylance: [{estado_actual}]")
    print(f"----------------------------------------")
    
    opcion = input(f"¿Deseas invertir el estado a {proximo_estado}? (s/n): ").strip().lower()

    if opcion != 's':
        print("\nOperación cancelada. No se realizaron cambios.")
        return

    # 5. Modificar el texto sin romper el resto del archivo
    if match:
        # Si la clave ya existía, reemplazamos SOLO su valor conservando espacios originales
        new_content = re.sub(
            r'("python\.languageServer"\s*:\s*")[^"]+(")',
            f'\\1{nuevo_valor}\\2',
            content
        )
    else:
        # Si la clave no existía, la inyectamos justo después de la llave de apertura '{'
        # Añadimos una coma al final para respetar la estructura del JSON
        insertion = f'\n    "python.languageServer": "{nuevo_valor}",'
        new_content = re.sub(r'\{\s*', f'{{\\{insertion}', content, count=1)

    # 6. Guardar el archivo modificado
    try:
        with open(SETTINGS_PATH, 'w', encoding='utf-8') as file:
            file.write(new_content)
        print(f"\n¡Éxito! Pylance ahora está {proximo_estado}.")
    except Exception as e:
        print(f"No se pudieron guardar los cambios: {e}")

if __name__ == "__main__":
    toggle_pylance_text_only()

# HookProiectum

HookProiectum es una aplicacion de escritorio para Windows que permite registrar
repositorios locales y ejecutar scripts auxiliares desde una ventana grafica.

## Caracteristicas

- Gestion de una lista de repositorios locales.
- Seleccion de scripts Python (`.py`) o archivos batch (`.bat`) desde la carpeta
  `scripts/`.
- Ejecucion de cada script con el repositorio seleccionado como directorio de
  trabajo.
- Apertura de los scripts en una consola CMD independiente.
- Configuracion persistente en
  `%APPDATA%\HookProiectum\repos_config.json`.
- Utilidades para Git y GitHub:
  - Crear, obtener y actualizar Pull Requests.
  - Crear ramas, confirmar cambios y ejecutar `push`.
  - Fusionar Pull Requests y volver a la rama `main`.
  - Descargar artefactos de GitHub Actions.
  - Crear issues etiquetados con GitHub CLI.
  - Publicar releases con instaladores `.exe`.
  - Generar una vista de arbol del directorio y contar las lineas de los archivos.
  - Mostrar interfaces PyQt como capturas.
  - Activar o desactivar Pylance en VS Code.

Este programa esta desarrollado con Python, PyQt6 y GitHub CLI (`gh`).

## Requisitos

- Windows
- Python 3
- PyQt6

## Instalacion

1. Clona este repositorio:

   ```bat
   git clone https://github.com/mhz698a/HookProiectum.git
   cd HookProiectum
   ```

2. Instala las dependencias:

   ```bat
   pip install -r requirements.txt
   ```

## Uso

1. Ejecuta la aplicacion:

   ```bat
   python app.py
   ```

2. Pulsa **Agregar Repositorio** y selecciona una carpeta local.
3. Coloca los scripts que quieras ejecutar dentro de `scripts/`.
4. Selecciona el repositorio y el script, y pulsa **Ejecutar en CMD**.

Los archivos `.py` se ejecutan con el interprete de Python que ejecuta la
aplicacion. Los archivos `.bat` se ejecutan mediante `cmd.exe`.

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
3. Selecciona el repositorio en la tabla central.
4. Para ejecutar un script auxiliar, abre **Herramientas → Ejecutar script...**.

Los archivos `.py` se ejecutan con el interprete de Python que ejecuta la
aplicacion. Los archivos `.bat` se ejecutan mediante `cmd.exe`.

## Arquitectura interna

La lógica compartida de la aplicación se organiza dentro del paquete `hookproiectum/`:

```text
hookproiectum/
├── core/
│   ├── command_runner.py       # Ejecución común de procesos externos
│   └── repository_context.py   # Contexto normalizado del repositorio
├── config/
│   └── repository_store.py     # Persistencia de repositorios
├── services/
│   ├── git_service.py          # Consultas y operaciones Git
│   ├── github_cli_service.py   # Estado y autenticación de gh
│   ├── pull_request_service.py # Operaciones de Pull Requests
│   ├── artifact_service.py     # Ejecuciones, artefactos y Releases
│   ├── pylance_service.py      # Control de Pylance
│   └── vscode_service.py       # Localización de settings.json de VS Code
└── ui/
    ├── main_window.py                  # Ventana principal
    ├── script_runner_dialog.py         # Ejecutor independiente de scripts
    ├── pull_request_dialog.py          # Selector de PR abiertos
    ├── create_branch_pr_dialog.py      # Formulario de rama y PR
    ├── artifact_download_dialog.py     # Descarga de artefactos
    └── artifact_manager_dialog.py      # Archivos locales y publicación de Releases
```

La ventana principal conserva `app.py` como punto de entrada. Los scripts de
`scripts/` siguen disponibles durante la migración y se integrarán
progresivamente con estos servicios.

El almacenamiento mantiene el formato anterior de
`%APPDATA%\HookProiectum\repos_config.json`, con los campos `nombre` y
`ruta`. Las escrituras del archivo de configuración se realizan mediante un
archivo temporal y sustitución atómica para reducir el riesgo de perder datos.

## Interfaz principal

La ventana principal se organiza en tres áreas:

- **Toolbar superior:** agregar repositorios, eliminar el registro seleccionado, consultar el estado de GitHub CLI y activar/desactivar Pylance.
- **Tabla central:** Nombre, Ruta, Rama y Pull Request. Las cuatro columnas distribuyen el ancho disponible por igual.
- **Toolbar inferior:** acciones contextuales para Pull Requests, artefactos, Issues, explorador de archivos, vista de árbol e interfaces PyQt.

Las acciones de Pull Request, descarga de artefactos y gestión de Releases están conectadas. Las acciones restantes aparecen deshabilitadas hasta su etapa de integración. La fusión de PR depende de que el repositorio seleccionado tenga un Pull Request abierto asociado.

El ejecutor general de scripts se conserva como diálogo independiente en **Herramientas → Ejecutar script...**, utilizando la carpeta scripts/ y el repositorio seleccionado como directorio de trabajo.

## Herramientas superiores

- **GitHub CLI Status:** consulta la disponibilidad de `gh`, su versión, la autenticación activa y la cuenta cuando GitHub CLI la reporta.
- **Activar/Desactivar Pylance en VS Code:** alterna el valor de `python.languageServer` entre `Default` y `None` en la configuración de usuario localizada por HookProiectum.
- La localización de VS Code contempla perfiles estables, Insiders y portables. No utiliza rutas de usuario codificadas.
- El editor de Pylance conserva el resto de `settings.json`, incluidos comentarios JSONC y el BOM UTF-8 cuando existe. La escritura se realiza mediante sustitución atómica.
- Si el perfil identificado todavía no contiene `settings.json`, HookProiectum lo crea al aplicar el cambio.
- La carga de repositorios valida la estructura de cada registro. La eliminación desde la interfaz solo elimina el registro local y nunca borra la carpeta del proyecto.

## Ramas y Pull Requests

La gestión de Pull Requests se realiza desde la selección de la tabla:

- **Obtener/Actualizar Pull Request:** lista los PR abiertos del repositorio, permite seleccionar uno y obtiene su rama mediante `gh pr checkout`. Después descarga la referencia `refs/pull/{número}/head` y aplica únicamente un fast-forward. La operación se bloquea cuando existen cambios locales sin confirmar y no utiliza `--force`.
- **Crear rama nueva y PR:** solicita rama, rama base, título y descripción. Si existen cambios locales, exige marcar expresamente la inclusión de todos ellos mediante `git add --all` y proporcionar un mensaje de commit. Después publica la rama y crea el PR.
- **Fusionar Pull Request y volver a Main:** trabaja con el PR asociado al repositorio seleccionado, solicita confirmación, realiza el merge y actualiza la rama principal predeterminada con fast-forward. Los PR Draft se marcan como listos antes del merge. Si GitHub deja el PR pendiente en una merge queue o auto-merge, HookProiectum no lo marca como fusionado hasta que la API confirme ese estado. No ejecuta reset ni fuerza cambios locales.

La asociación se guarda dentro del registro individual del repositorio en
`repos_config.json`, bajo la propiedad opcional `pull_request`. Los registros
anteriores que solo contienen `nombre` y `ruta` siguen siendo válidos. El PR
asociado a un repositorio no se comparte con otros repositorios.

Los scripts auxiliares de PR ya no utilizan `.current_pr.tmp`. Cuando se
ejecutan independientemente, los scripts que necesitan un número de PR lo
reciben como argumento o lo solicitan explícitamente.

## Artefactos de GitHub Actions y Releases

**Descargar artefactos**

- Si el repositorio seleccionado tiene un Pull Request asociado, se utiliza la rama y el SHA actual de su revisión. De lo contrario, se utiliza la rama y el SHA de `HEAD` local.
- La consulta de ejecuciones filtra simultáneamente por rama y SHA exactos. No se selecciona automáticamente una ejecución anterior por similitud de rama.
- El diálogo muestra workflow, ejecución, estado, commit y los artefactos publicados en esa ejecución.
- Solo habilita la descarga de artefactos no expirados pertenecientes a ejecuciones completadas correctamente.
- Cada descarga se coloca en una carpeta propia bajo el destino elegido. Por defecto se utiliza la carpeta Downloads/HookProiectum/nombre-del-repositorio. No se limpia ni elimina el contenido existente de la carpeta de destino.
- Los archivos descargados se registran en la propiedad opcional `artifact_files` del repositorio en `repos_config.json`.

**Gestionar artefactos y publicar Releases**

- El diálogo administra la lista local de archivos que pueden adjuntarse a un Release.
- Permite agregar archivos desde el disco y quitar referencias de la lista sin borrar los archivos originales.
- Muestra los Releases existentes, su tag, nombre, estado y fecha.
- La publicación solicita tag, título, destino, descripción y archivos adjuntos.
- Admite borrador, prerelease y generación automática de notas.
- No elimina tags ni Releases existentes. Si GitHub rechaza un tag o Release ya existente, el error se presenta sin intentar sustituir la versión anterior.
- Los archivos registrados permanecen vinculados al repositorio seleccionado, no se comparten entre repositorios.

Los scripts independientes también usan los nuevos criterios: `git-get_artifact.bat` recibe un ID de ejecución, un nombre de artefacto opcional y un destino; `git-publish_release.py` recibe un tag, título y archivos explícitos. La publicación ya no elimina tags ni Releases previos.

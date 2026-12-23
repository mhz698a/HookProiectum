# 🪝 HookProiectum

```text
  ╭─────╮   _   _             _    ____            _           _
  │ { } │  | | | | ___   ___ | | _|  _ \ _ __ ___ (_) ___  ___| |_ _   _ _ __ ___
  │  │  │  | |_| |/ _ \ / _ \| |/ / |_) | '__/ _ \| |/ _ \/ __| __| | | | '_ ` _ \
  │ ╭╯  │  |  _  | (_) | (_) |   <|  __/| | | (_) | |  __/ (__| |_| |_| | | | | | |
  ╰─┴───╯  |_| |_|\___/ \___/|_|\_\_|   |_|  \___// |\___|\___|\__|\__,_|_| |_| |_|
                                                |__/
```

HookProiectum es una aplicación residente para Windows que administra repositorios locales y permanece disponible desde el área de notificación. Su ventana principal permanece oculta al iniciar; se abre maximizada desde el menú o el doble clic del icono de bandeja.

## Caracteristicas

- Gestion de una lista de repositorios locales.
- Tema propio claro, oscuro y automático, independiente del tema visual de Windows.
- Ejecutor general de scripts Python (`.py`), Python Windowed (`.pyw`) y
  Batch (`.bat`) desde la carpeta `scripts/`.
- Asignación persistente de un ejecutable independiente por repositorio.
- Ejecución del archivo asignado en una consola CMD independiente, sin bloquear
  la interfaz.
- Configuracion persistente en
  `%APPDATA%\HookProiectum\repos_config.json`.
- Utilidades para Git y GitHub:
  - Crear, obtener y actualizar Pull Requests.
  - Crear ramas, confirmar cambios y ejecutar `push`.
  - Fusionar Pull Requests y volver a la rama `main`.
  - Descargar artefactos de GitHub Actions.
  - Crear Issues con título, descripción, etiquetas y asignados mediante GitHub CLI.
  - Publicar releases con instaladores `.exe`.
  - Mostrar el árbol de directorios con conteos de carpetas, archivos y líneas, y copiarlo al portapapeles.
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

1. Ejecuta el servicio residente:

   ```bat
   python app.py
   ```

2. HookProiectum inicia oculto y presenta su icono en la bandeja del sistema. No muestra ni minimiza la ventana durante el inicio.
3. Usa **Abrir ventana** en el menú de bandeja para mostrar la interfaz.
4. Pulsa **Agregar Repositorio** y selecciona una carpeta local; después selecciona el repositorio en la tabla.
5. Ejecuta scripts auxiliares desde **Ejecutar script** en la toolbar inferior.

El doble clic en el icono de bandeja también abre la ventana. El botón de cierre de la ventana la oculta y mantiene HookProiectum residente. El comando **Cerrar** del menú de bandeja termina la aplicación; **Reiniciar** inicia una nueva instancia y cierra la actual.

Los archivos `.py` se ejecutan con el interprete de Python que ejecuta la
aplicacion. Los archivos `.bat` se ejecutan mediante `cmd.exe`.

## Arquitectura interna

La estructura de código está organizada directamente en la raíz del repositorio:

```text
├── core/
│   ├── command_runner.py       # Ejecución común de procesos externos
│   └── repository_context.py   # Contexto normalizado del repositorio
├── config/
│   ├── repository_store.py     # Persistencia de repositorios
│   └── theme_store.py          # Preferencia visual portable
├── services/
│   ├── git_service.py          # Consultas y operaciones Git
│   ├── github_cli_service.py   # Estado y autenticación de gh
│   ├── pull_request_service.py # Operaciones de Pull Requests
│   ├── artifact_service.py     # Ejecuciones, artefactos y Releases
│   ├── issue_service.py        # Creación de Issues mediante GitHub CLI
│   ├── repository_tree_service.py # Árbol local y conteo de líneas
│   ├── pylance_service.py      # Control de Pylance
│   └── vscode_service.py       # Localización de settings.json de VS Code
└── ui/
    ├── main_window.py                  # Ventana principal
    ├── script_runner_dialog.py         # Ejecutor independiente de scripts
    ├── pull_request_dialog.py          # Selector de PR abiertos
    ├── create_branch_pr_dialog.py      # Formulario de rama y PR
    ├── artifact_download_dialog.py     # Descarga de artefactos
    ├── artifact_manager_dialog.py      # Archivos locales y publicación de Releases
    ├── create_issue_dialog.py          # Formulario para Issues
    ├── repository_tree_dialog.py       # Árbol, conteos y copia al portapapeles
    ├── pyqt_interface_dialog.py        # Capturas de QWidget/QDialog
    └── tray_service.py                  # Bandeja, menú y ciclo de vida residente
```

app.py es el punto de entrada. Las carpetas config/, core/, services/ y ui/ son paquetes de primer nivel; ya no existe el contenedor hookproiectum/. Los scripts de scripts/ siguen disponibles para ejecución independiente.

El almacenamiento mantiene el formato anterior de
`%APPDATA%\HookProiectum\repos_config.json`, con los campos `nombre` y
`ruta`. Los repositorios también pueden guardar la propiedad opcional
`execution_script`, con la ruta absoluta del ejecutable asignado. Las escrituras
del archivo de configuración se realizan mediante un archivo temporal y
sustitución atómica para reducir el riesgo de perder datos.

## Interfaz principal

La ventana principal se organiza en tres áreas:

- **Toolbar superior:** agregar y eliminar repositorios, actualizar ramas y asociaciones de PR, **Reiniciar Servicio** (con confirmación), seleccionar tema **Automático / Claro / Oscuro**, consultar el estado de GitHub CLI y activar/desactivar Pylance.
- **Tabla central:** Nombre, Ruta, Rama, Pull Request y Ejecutable asignado. Las columnas distribuyen el ancho disponible; la selección utiliza un acento azul claro.
- **Toolbar inferior:** comienza con **Commit y Push**, seguido de **Asignar Ejecución** y **Ejecutar asignado**, y después las acciones de Pull Requests, artefactos, Issues, explorador de archivos, vista de árbol, interfaces PyQt y **Ejecutar script**.

Todas las acciones de la toolbar inferior están conectadas: Pull Requests, artefactos y Releases, Issues, explorador, vista de árbol e interfaces PyQt. La fusión de PR depende de que el repositorio seleccionado tenga un Pull Request abierto asociado.

**Commit y Push** abre una consola CMD independiente en la carpeta del repositorio seleccionado. Invoca `cmd.exe /d /k call` con la ruta del archivo BAT como argumento independiente, evitando comillas anidadas. Antes de solicitar el mensaje comprueba los cambios con `git status --porcelain` y `findstr`, incluidos archivos eliminados, nuevos, modificados y renombrados; después prepara los cambios, ejecuta el commit y el push a `origin`. La consola permanece abierta. Si falla el commit, no intenta el push, y solo muestra éxito cuando ambas operaciones terminan correctamente.

El ejecutor general de scripts se abre desde **Ejecutar script** en la toolbar inferior, utilizando la carpeta scripts/ y el repositorio seleccionado como directorio de trabajo. La barra de menús de la ventana principal fue eliminada.

## Tema visual

- HookProiectum utiliza el estilo Qt Fusion y una paleta propia, por lo que sus colores y controles no dependen del tema de Windows.
- El selector de la toolbar superior ofrece **Automático**, **Claro** y **Oscuro**. La preferencia se conserva entre ejecuciones en `preferences.json`, separada del registro de repositorios.
- **Automático** usa la hora local del equipo: claro de 07:00 a 18:59 y oscuro de 19:00 a 06:59. No consulta el tema del sistema operativo y cambia mientras la aplicación permanece abierta.

## Herramientas superiores

- **GitHub CLI Status:** consulta la disponibilidad de `gh`, su versión, la autenticación activa y la cuenta cuando GitHub CLI la reporta.
- **Activar/Desactivar Pylance en VS Code:** alterna el valor de `python.languageServer` entre `Default` y `None` en la configuración de usuario localizada por HookProiectum.
- La localización de VS Code contempla perfiles estables, Insiders y portables. No utiliza rutas de usuario codificadas.
- El editor de Pylance conserva el resto de `settings.json`, incluidos comentarios JSONC y el BOM UTF-8 cuando existe. La escritura se realiza mediante sustitución atómica.
- Si el perfil identificado todavía no contiene `settings.json`, HookProiectum lo crea al aplicar el cambio.
- La carga de repositorios valida la estructura de cada registro. La eliminación desde la interfaz solo elimina el registro local y nunca borra la carpeta del proyecto.

## Ramas y Pull Requests

La gestión de Pull Requests se realiza desde la selección de la tabla:

- **Obtener Pull Request:** cuando el repositorio no tiene un PR abierto asociado, lista los PR abiertos y permite seleccionar uno para obtenerlo.
- **Refrescar Pull Request:** cuando hay un PR abierto asociado, actualiza directamente ese PR, sin volver a mostrar el selector. La operación ejecuta `gh pr checkout`, `git fetch` y `git merge --ff-only` en Windows Terminal (CMD si Windows Terminal no está disponible); la terminal permanece abierta para mostrar el log y los errores. Se bloquea cuando existen cambios locales sin confirmar y no utiliza `--force`.
- **Crear rama nueva y PR:** solicita rama, rama base, título y descripción. Si existen cambios locales, exige marcar expresamente la inclusión de todos ellos mediante `git add --all` y proporcionar un mensaje de commit. Después publica la rama y crea el PR.
- **Fusionar Pull Request y volver a Main:** trabaja con el PR asociado al repositorio seleccionado, solicita confirmación y realiza el merge. Después abre una ventana CMD visible que ejecuta fetch, checkout y pull --ff-only de la rama principal predeterminada; la consola permanece abierta para revisar cada resultado. Los PR Draft se marcan como listos antes del merge. Si GitHub deja el PR pendiente en una merge queue o auto-merge, HookProiectum no lo marca como fusionado hasta que la API confirme ese estado. No ejecuta reset ni fuerza cambios locales.

Al iniciar la aplicación se programa una detección inicial de todos los repositorios en un worker de fondo; el proceso es silencioso y la interfaz permanece receptiva. **Actualizar lista** ejecuta el mismo análisis en segundo plano y muestra el resumen solo cuando termina. La selección de repositorios y la reactivación de la ventana también solicitan la detección del repositorio correspondiente sin bloquear la interfaz. Las consultas Git/GitHub y la obtención de las ramas se realizan fuera del hilo de Qt; la tabla muestra `Consultando...` mientras llegan los resultados. Al detectar un PR vinculado a la rama activa, la asociación se guarda automáticamente y el botón alterna entre **Obtener Pull Request** y **Refrescar Pull Request**. Si la rama activa no coincide con ningún PR y el repositorio tiene exactamente un PR abierto, se asocia ese único PR; si hay varios, evita elegir uno arbitrariamente.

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


## Issues

- **Crear Issue** abre un formulario con título, descripción Markdown, etiquetas y asignados opcionales.
- La etiqueta jules del script heredado se conserva como valor inicial, pero puede editarse o eliminarse.
- La creación se ejecuta con el comando gh issue create desde el directorio del repositorio seleccionado. Se requiere GitHub CLI instalada y autenticada.
- El formulario evita el modo interactivo de la CLI y presenta la URL devuelta por GitHub al finalizar.

## Explorador y vista de árbol

- **Abrir en el explorador** abre la carpeta registrada en el Explorador de Windows. No ejecuta operaciones Git ni modifica archivos.
- **Obtener vista de árbol** presenta la estructura del repositorio en un diálogo PyQt6. El resumen incluye carpetas, archivos, archivos con conteo de líneas, líneas totales y errores de acceso/lectura.
- El menú contextual de cada carpeta permite **Abrir en el explorador**; el de cada archivo permite **Abrir con el programa predeterminado** asociado en el sistema. La carpeta raíz también tiene la acción de explorador.
- Se mantienen las exclusiones del visor anterior: .git, __pycache__, node_modules, .vscode, .venv, env, dist, build, __docs__, .github y extern.
- El conteo de líneas conserva la lista de extensiones del visor heredado. Los enlaces simbólicos se muestran como elementos y no se recorren.
- **Copiar árbol** coloca la representación textual completa y la ruta inspeccionada en el portapapeles. Expandir y contraer solo afecta la visualización.
- scripts/tree_viewer.py y scripts/git-crear_issue.py permanecen disponibles para su ejecución independiente desde el ejecutor de scripts.


## Visor de interfaces PyQt

- Obtener interfaces de PyQt abre un selector de archivos limitado a la carpeta del repositorio activo y a extensiones .py / .pyw.
- El archivo seleccionado se importa y se buscan las clases QWidget y QDialog definidas en ese módulo.
- Se genera una captura en memoria por cada clase y se muestra en una pestaña independiente. Las capturas se escalan conservando la proporción, sin crear PNG temporales en disco.
- Las clases que no puedan instanciarse muestran su error en una pestaña individual. Los módulos sin interfaces muestran un aviso dentro del visor.
- Recargar interfaces vuelve a importar el archivo y actualiza las capturas. Cerrar el visor retira el módulo temporal de sys.modules y las rutas temporales añadidas a sys.path.
- La importación ejecuta el código del archivo seleccionado y los constructores de las clases capturadas. Solo debe seleccionarse código de confianza. El visor no ejecuta automáticamente todos los archivos Python del repositorio.


## Servicio residente y bandeja del sistema

- Al iniciar, HookProiectum permanece oculto y crea un icono en el área de notificación de Windows. No muestra la ventana ni siquiera de forma minimizada.
- `assets/icon.png` se utiliza como icono de la aplicación, la ventana y la bandeja. En Windows se establece además el AppUserModelID mediante ctypes para que el sistema identifique la aplicación con su icono.
- El menú del icono contiene **Abrir ventana**, **Reiniciar** y **Cerrar**. El doble clic sobre el icono abre la ventana maximizada.
- La ventana no se muestra al iniciar. Se presenta maximizada al elegir Abrir ventana o hacer doble clic en el icono.
- Al cerrar la ventana con X se muestran tres opciones: **Cerrar servicio**, **Minimizar en el tray** y **Cancelar**.
- **Reiniciar** desde la bandeja o **Reiniciar Servicio** desde la toolbar superior inicia una instancia nueva con el mismo intérprete y argumentos y después cierra la actual. El botón de la toolbar solicita confirmación.
- **Cerrar** desde el menú de bandeja termina la aplicación directamente.
- Si Windows no ofrece un área de notificación disponible, HookProiectum abre la ventana maximizada y permite cerrarla normalmente.
- El servicio es un proceso de escritorio residente en la sesión del usuario; no instala un servicio de Windows en segundo plano sin interfaz interactiva.

## Estructura de carpetas

Los paquetes config/, core/, services/ y ui/ están directamente en la raíz del proyecto. Los imports usan esos paquetes de primer nivel, por ejemplo: from services.git_service import GitService.

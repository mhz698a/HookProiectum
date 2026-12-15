import sys
import os
import json
import subprocess

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QLabel
)
from PyQt6.QtCore import Qt

# --- RUTAS Y CONFIGURACIÓN ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")

APPDATA_DIR = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "HookProiectum")
os.makedirs(APPDATA_DIR, exist_ok=True)
CONFIG_FILE = os.path.join(APPDATA_DIR, "repos_config.json")


def cargar_repos():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
    return []


def guardar_repos(lista_repos):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(lista_repos, f, indent=4, ensure_ascii=False)


class HookProiectumWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HookProiectum - Ejecutor de Scripts")
        self.resize(740, 440)
        self.repos = cargar_repos()

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)

        # --- 1. PANEL DE EJECUCIÓN ---
        exec_layout = QHBoxLayout()

        exec_layout.addWidget(QLabel("Repositorio:"))
        self.combo_repos = QComboBox()
        exec_layout.addWidget(self.combo_repos, 2)

        exec_layout.addWidget(QLabel("Script:"))
        self.combo_scripts = QComboBox()
        exec_layout.addWidget(self.combo_scripts, 2)

        self.btn_refresh = QPushButton("↻")
        self.btn_refresh.setToolTip("Recargar lista de scripts")
        self.btn_refresh.setMaximumWidth(38)
        self.btn_refresh.clicked.connect(self.cargar_scripts)
        exec_layout.addWidget(self.btn_refresh)

        self.btn_ejecutar = QPushButton("▶ Ejecutar en CMD")
        self.btn_ejecutar.clicked.connect(self.ejecutar_script)
        exec_layout.addWidget(self.btn_ejecutar)

        layout.addLayout(exec_layout)

        # --- 2. BARRA PARA AGREGAR REPOSITORIOS ---
        add_layout = QHBoxLayout()
        lbl_lista = QLabel("Repositorios guardados:")
        add_layout.addWidget(lbl_lista)
        add_layout.addStretch()

        self.btn_agregar = QPushButton("+ Agregar Repositorio")
        self.btn_agregar.clicked.connect(self.agregar_repositorio)
        add_layout.addWidget(self.btn_agregar)

        layout.addLayout(add_layout)

        # --- 3. TABLA DE REPOSITORIOS ---
        self.tabla = QTableWidget(0, 3)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "Ruta Local", ""])
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.itemSelectionChanged.connect(self.sincronizar_combo_desde_tabla)
        layout.addWidget(self.tabla)

        # Ruta del archivo de ajustes al pie
        lbl_cfg = QLabel(f"Ajustes: {CONFIG_FILE}")
        layout.addWidget(lbl_cfg)

        self.cargar_scripts()
        self.refrescar_vista()

    def cargar_scripts(self):
        seleccion_previa = self.combo_scripts.currentText()
        self.combo_scripts.clear()
        os.makedirs(SCRIPTS_DIR, exist_ok=True)

        archivos = sorted(
            f for f in os.listdir(SCRIPTS_DIR)
            if os.path.isfile(os.path.join(SCRIPTS_DIR, f)) and f.lower().endswith((".py", ".bat"))
        )

        if archivos:
            self.combo_scripts.addItems(archivos)
            if seleccion_previa in archivos:
                self.combo_scripts.setCurrentText(seleccion_previa)
        else:
            self.combo_scripts.addItem("(Sin scripts en scripts/)")

    def agregar_repositorio(self):
        carpeta = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta del repositorio")
        if not carpeta:
            return

        carpeta = os.path.normpath(carpeta)
        if any(os.path.normpath(r["ruta"]) == carpeta for r in self.repos):
            return

        self.repos.append({
            "nombre": os.path.basename(carpeta),
            "ruta": carpeta
        })
        guardar_repos(self.repos)
        self.refrescar_vista()
        self.combo_repos.setCurrentIndex(len(self.repos) - 1)

    def eliminar_repositorio(self, idx):
        if 0 <= idx < len(self.repos):
            self.repos.pop(idx)
            guardar_repos(self.repos)
            self.refrescar_vista()

    def refrescar_vista(self):
        self.tabla.setRowCount(0)
        self.combo_repos.clear()

        for idx, repo in enumerate(self.repos):
            self.combo_repos.addItem(f"{repo['nombre']}  ({repo['ruta']})", repo["ruta"])

            self.tabla.insertRow(idx)
            self.tabla.setItem(idx, 0, QTableWidgetItem(repo["nombre"]))
            self.tabla.setItem(idx, 1, QTableWidgetItem(repo["ruta"]))

            btn_del = QPushButton("Quitar")
            btn_del.clicked.connect(lambda _, i=idx: self.eliminar_repositorio(i))
            self.tabla.setCellWidget(idx, 2, btn_del)

    def sincronizar_combo_desde_tabla(self):
        fila = self.tabla.currentRow()
        if 0 <= fila < self.combo_repos.count():
            self.combo_repos.setCurrentIndex(fila)

    def ejecutar_script(self):
        ruta_repo = self.combo_repos.currentData()
        script_nombre = self.combo_scripts.currentText()

        if not ruta_repo or not os.path.isdir(ruta_repo):
            return
        if not script_nombre or script_nombre.startswith("("):
            return

        ruta_script = os.path.join(SCRIPTS_DIR, script_nombre)
        if not os.path.exists(ruta_script):
            return

        ext = os.path.splitext(ruta_script)[1].lower()
        if ext == ".py":
            cmd_args = ["cmd.exe", "/c", sys.executable, ruta_script]
        else:
            cmd_args = ["cmd.exe", "/c", "call", ruta_script]

        subprocess.Popen(
            cmd_args,
            cwd=ruta_repo,
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = HookProiectumWindow()
    ventana.show()
    sys.exit(app.exec())
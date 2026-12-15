import sys
import os
import importlib.util
import inspect
import tempfile
from PyQt6.QtWidgets import QApplication, QWidget, QTabWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
from PyQt6 import QtWidgets

# --- Etiqueta personalizada que escala la imagen automáticamente sin desbordarse ---
class LabelImagenEscalable(QLabel):
    def __init__(self, ruta_imagen, parent=None):
        super().__init__(parent)
        self.pixmap_original = QPixmap(ruta_imagen)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(100, 100) # Evita que colapse a 0

    def resizeEvent(self, event):
        if not self.pixmap_original.isNull():
            # Escala la imagen manteniendo la proporción para que quepa en el espacio actual
            pixmap_escalado = self.pixmap_original.scaled(
                self.size(), 
                Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation
            )
            self.setPixmap(pixmap_escalado)
        super().resizeEvent(event)

# --- Visor Principal ---
class VisorInterfaces(QWidget):
    def __init__(self, archivo_objetivo):
        super().__init__()
        self.archivo_objetivo = archivo_objetivo
        self.rutas_temporales = []
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle(f"Visor de Interfaces - {os.path.basename(self.archivo_objetivo)}")
        self.resize(700, 500)
        
        # Layout Principal
        self.layout_principal = QVBoxLayout(self)
        
        # Barra de Herramientas Superior (Botón Recargar)
        barra_herramientas = QHBoxLayout()
        self.btn_recargar = QPushButton("🔄 Recargar Interfaz")
        self.btn_recargar.clicked.connect(self.cargar_interfaces)
        barra_herramientas.addWidget(self.btn_recargar)
        barra_herramientas.addStretch()
        self.layout_principal.addLayout(barra_herramientas)
        
        # Contenedor de Pestañas
        self.pestanas = QTabWidget()
        self.layout_principal.addWidget(self.pestanas)
        
        # Primera carga de datos
        self.cargar_interfaces()

    def limpiar_imagenes_temporales(self):
        """Elimina los archivos .png generados anteriormente."""
        for ruta in self.rutas_temporales:
            if os.path.exists(ruta):
                try:
                    os.remove(ruta)
                except Exception:
                    pass
        self.rutas_temporales.clear()

    def obtener_clases_pyqt(self):
        """Importa o vuelve a importar dinámicamente el archivo objetivo."""
        nombre_modulo = os.path.splitext(os.path.basename(self.archivo_objetivo))[0]
        
        # Forzar recarga en sys.modules si ya fue importado antes
        if nombre_modulo in sys.modules:
            del sys.modules[nombre_modulo]
            
        sys.path.insert(0, os.path.dirname(self.archivo_objetivo))
        
        especificacion = importlib.util.spec_from_file_location(nombre_modulo, self.archivo_objetivo)
        modulo = importlib.util.module_from_spec(especificacion)
        especificacion.loader.exec_module(modulo)
        
        clases_interfaz = []
        for nombre, objeto in inspect.getmembers(modulo, inspect.isclass):
            if objeto.__module__ == nombre_modulo and issubclass(objeto, QtWidgets.QWidget):
                clases_interfaz.append((nombre, objeto))
        return clases_interfaz

    def cargar_interfaces(self):
        """Genera capturas y actualiza las pestañas visuales."""
        self.limpiar_imagenes_temporales()
        self.pestanas.clear()
        
        try:
            clases = self.obtener_clases_pyqt()
        except Exception as e:
            self.pestanas.addTab(QLabel(f"Error al recargar archivo:\n{e}"), "⚠️ Error")
            return

        if not clases:
            self.pestanas.addTab(QLabel("No se encontraron clases heredadas de QWidget/QDialog."), "⚠️ Sin Interfaces")
            return

        # Procesar y renderizar cada clase encontrada
        for nombre_clase, ClaseUI in clases:
            try:
                # Instanciar el widget temporalmente para la foto
                instancia_ui = ClaseUI()
                instancia_ui.show()
                
                # Procesar eventos para asegurar que la geometría interna calcule su tamaño real
                QApplication.processEvents()
                
                captura = instancia_ui.grab()
                instancia_ui.close()
                
                # Guardar en archivo temporal
                dir_temp = tempfile.gettempdir()
                ruta_img = os.path.join(dir_temp, f"temp_{nombre_clase}.png")
                captura.save(ruta_img, "PNG")
                self.rutas_temporales.append(ruta_img)
                
                # Construir pestaña con el componente auto-escalable
                pestaña = QWidget()
                layout_pestana = QVBoxLayout(pestaña)
                
                # Label con escalado inteligente incorporado
                widget_imagen = LabelImagenEscalable(ruta_img)
                layout_pestana.addWidget(widget_imagen)
                
                self.pestanas.addTab(pestaña, nombre_clase)
                
            except Exception as e:
                error_label = QLabel(f"No se pudo renderizar {nombre_clase}:\n{e}")
                self.pestanas.addTab(error_label, f"❌ {nombre_clase}")

    def closeEvent(self, event):
        """Garantiza la eliminación de archivos al cerrar la ventana principal."""
        self.limpiar_imagenes_temporales()
        print("🔥 Todas las imágenes temporales de la interfaz han sido eliminadas.")
        super().closeEvent(event)

def generar_preview():
    if len(sys.argv) < 2:
        print("Error: No se proporcionó ningún archivo de interfaz.")
        return

    archivo_objetivo = sys.argv[1]
    app = QApplication(sys.argv)
    
    visor = VisorInterfaces(archivo_objetivo)
    visor.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    generar_preview()

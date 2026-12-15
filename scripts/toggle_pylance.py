"""Control manual de Pylance usando el servicio compartido de HookProiectum."""

from __future__ import annotations

import sys
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from hookproiectum.services.pylance_service import PylanceService


def main() -> int:
    service = PylanceService()
    try:
        status = service.get_status()
        current = "ACTIVADO" if status.enabled else "DESACTIVADO"
        target = "DESACTIVADO" if status.enabled else "ACTIVADO"

        print(f"Estado actual de Pylance: {current}")
        print(f"Configuración: {status.settings_path}")
        answer = input(f"¿Cambiar el estado a {target}? (s/n): ").strip().lower()
        if answer != "s":
            print("Operación cancelada. No se realizaron cambios.")
            return 0

        updated = service.toggle()
        final_state = "ACTIVADO" if updated.enabled else "DESACTIVADO"
        print(f"Pylance ahora está {final_state}.")
        print(f"Configuración actualizada: {updated.settings_path}")
        print("VS Code puede necesitar recargar su ventana para aplicar el cambio.")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"No se pudo modificar la configuración de Pylance: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

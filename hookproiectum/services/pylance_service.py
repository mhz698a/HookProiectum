"""Control de Pylance mediante la configuración de usuario de VS Code.

La edición conserva el formato y el resto del contenido JSONC de settings.json.
Solo se modifica la propiedad de nivel raíz python.languageServer.
"""

from __future__ import annotations

import json
import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path

from hookproiectum.services.vscode_service import VSCodeService

SETTING_NAME = "python.languageServer"
ENABLED_VALUES = {"default", "pylance"}
VALUE_ENABLED = "Default"
VALUE_DISABLED = "None"


@dataclass(frozen=True)
class PylanceStatus:
    enabled: bool
    configured: bool
    value: str
    settings_path: Path


def _skip_trivia(content: str, index: int) -> int:
    """Salta espacios, comentarios // y comentarios /* */ de JSONC."""
    length = len(content)
    while index < length:
        if content[index].isspace():
            index += 1
        elif content.startswith("//", index):
            newline = content.find("\n", index + 2)
            index = length if newline < 0 else newline + 1
        elif content.startswith("/*", index):
            closing = content.find("*/", index + 2)
            if closing < 0:
                raise ValueError("Hay un comentario JSONC sin cerrar.")
            index = closing + 2
        else:
            break
    return index


def _string_end(content: str, index: int) -> int:
    """Devuelve el índice posterior a una cadena JSON."""
    if index >= len(content) or content[index] != '"':
        raise ValueError("Se esperaba una cadena JSON.")
    index += 1
    while index < len(content):
        character = content[index]
        if character == "\\":
            index += 2
            continue
        if character == '"':
            return index + 1
        index += 1
    raise ValueError("Hay una cadena JSON sin cerrar.")


def _value_end(content: str, index: int) -> int:
    """Localiza el final de un valor JSON, incluyendo objetos y arreglos."""
    if index >= len(content):
        raise ValueError("Falta el valor de una propiedad.")

    if content[index] == '"':
        return _string_end(content, index)

    if content[index] in "{[":
        stack = ["}" if content[index] == "{" else "]"]
        cursor = index + 1
        while cursor < len(content):
            if content[cursor] == '"':
                cursor = _string_end(content, cursor)
                continue
            if content.startswith("//", cursor):
                cursor = _skip_trivia(content, cursor)
                continue
            if content.startswith("/*", cursor):
                cursor = _skip_trivia(content, cursor)
                continue
            character = content[cursor]
            if character == "{":
                stack.append("}")
            elif character == "[":
                stack.append("]")
            elif character in "}]":
                if not stack or character != stack.pop():
                    raise ValueError("Estructura JSONC con delimitadores inválidos.")
                if not stack:
                    return cursor + 1
            cursor += 1
        raise ValueError("Hay un objeto o arreglo JSONC sin cerrar.")

    cursor = index
    while cursor < len(content):
        if content[cursor] in ",}]":
            break
        if content.startswith("//", cursor) or content.startswith("/*", cursor):
            break
        cursor += 1

    while cursor > index and content[cursor - 1].isspace():
        cursor -= 1
    if cursor == index:
        raise ValueError("No se pudo interpretar el valor JSON.")
    return cursor


def _find_root_setting(content: str) -> tuple[
    tuple[int, int] | None, int, int, str | None, int, int, bool
]:
    """Encuentra la propiedad y conserva el separador de la última propiedad raíz."""
    index = _skip_trivia(content, 0)
    if index >= len(content) or content[index] != "{":
        raise ValueError("El archivo settings.json no contiene un objeto JSONC raíz.")

    open_index = index
    index += 1
    property_count = 0
    first_indent: str | None = None
    last_value_end = index
    last_has_comma = False

    while True:
        index = _skip_trivia(content, index)
        if index >= len(content):
            raise ValueError("El objeto raíz de settings.json no está cerrado.")
        if content[index] == "}":
            return None, open_index, index, first_indent, property_count, last_value_end, last_has_comma
        if content[index] != '"':
            raise ValueError("Se encontró una propiedad inválida en settings.json.")

        key_start = index
        key_end = _string_end(content, key_start)
        key = json.loads(content[key_start:key_end])

        line_start = content.rfind("\n", 0, key_start) + 1
        indentation = content[line_start:key_start]
        if first_indent is None and not indentation.strip():
            first_indent = indentation

        index = _skip_trivia(content, key_end)
        if index >= len(content) or content[index] != ":":
            raise ValueError("Falta ':' después de una propiedad de settings.json.")

        value_start = _skip_trivia(content, index + 1)
        value_end = _value_end(content, value_start)
        property_count += 1

        if key == SETTING_NAME:
            return (value_start, value_end), open_index, -1, first_indent, property_count, last_value_end, last_has_comma

        last_value_end = value_end
        index = _skip_trivia(content, value_end)
        last_has_comma = index < len(content) and content[index] == ","
        if last_has_comma:
            index += 1
            continue
        if index < len(content) and content[index] == "}":
            return None, open_index, index, first_indent, property_count, last_value_end, last_has_comma
        raise ValueError("Se esperaba ',' o '}' en settings.json.")


def _insert_setting(
    content: str,
    close_index: int,
    indentation: str | None,
    property_count: int,
    last_value_end: int,
    last_has_comma: bool,
) -> str:
    """Inserta la clave conservando comentarios y formato del objeto JSONC."""
    newline = "\r\n" if "\r\n" in content else "\n"
    indent = indentation if indentation is not None else "    "
    property_text = f'{json.dumps(SETTING_NAME)}: {json.dumps(VALUE_DISABLED)}'

    if property_count:
        # La coma se coloca inmediatamente después del último valor, antes de
        # cualquier comentario final, para no dejarla dentro de un comentario.
        if not last_has_comma:
            content = content[:last_value_end] + "," + content[last_value_end:]
            close_index += 1

    before_close = content[:close_index]
    trailing_match = re.search(r"\s*$", before_close)
    trailing = trailing_match.group(0) if trailing_match else ""
    body = before_close[:len(before_close) - len(trailing)] if trailing else before_close

    if not property_count and body.rstrip().endswith("{"):
        closing_indent = trailing[trailing.rfind("\n") + 1:] if "\n" in trailing else trailing
        replacement = newline + indent + property_text + newline + closing_indent
        return body + replacement + content[close_index:]

    insertion = newline + indent + property_text
    return body + insertion + trailing + content[close_index:]


def _atomic_write(path: Path, content: str, *, has_bom: bool = False) -> None:
    """Guarda settings.json reemplazándolo atómicamente."""
    path.parent.mkdir(parents=True, exist_ok=True)
    original_mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else None
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f"{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as file:
            temporary_path = Path(file.name)
            file.write(("\ufeff" if has_bom else "") + content)

        if original_mode is not None:
            os.chmod(temporary_path, original_mode)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


class PylanceService:
    """Consulta y alterna el estado configurado de Pylance."""

    def __init__(self, vscode_service: VSCodeService | None = None) -> None:
        self.vscode_service = vscode_service or VSCodeService()

    def _settings_path(self) -> Path:
        path = self.vscode_service.settings_path()
        if path is None:
            raise FileNotFoundError(
                "No se encontró settings.json de Visual Studio Code "
                "en las ubicaciones de usuario conocidas."
            )
        return path

    def get_status(self) -> PylanceStatus:
        path = self._settings_path()
        content = path.read_text(encoding="utf-8-sig") if path.is_file() else "{}"
        setting, _, _, _, _, _, _ = _find_root_setting(content)

        if setting is None:
            value = VALUE_ENABLED
            configured = False
        else:
            start, end = setting
            raw_value = content[start:end]
            try:
                parsed_value = json.loads(raw_value)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"El valor de {SETTING_NAME} no es válido."
                ) from error
            value = str(parsed_value)
            configured = True

        enabled = value.strip().casefold() in ENABLED_VALUES
        return PylanceStatus(
            enabled=enabled,
            configured=configured,
            value=value,
            settings_path=path,
        )

    def toggle(self) -> PylanceStatus:
        status = self.get_status()
        content = (
            status.settings_path.read_text(encoding="utf-8-sig")
            if status.settings_path.is_file()
            else "{}"
        )
        (
            setting,
            _,
            close_index,
            indentation,
            property_count,
            last_value_end,
            last_has_comma,
        ) = _find_root_setting(content)
        new_value = VALUE_DISABLED if status.enabled else VALUE_ENABLED

        if setting is not None:
            start, end = setting
            updated = content[:start] + json.dumps(new_value) + content[end:]
        else:
            updated = _insert_setting(
                content,
                close_index,
                indentation,
                property_count,
                last_value_end,
                last_has_comma,
            )
            # _insert_setting añade el valor desactivado; si el estado inicial
            # estaba activo por ausencia de clave, ese es el cambio solicitado.
            if new_value != VALUE_DISABLED:
                raise ValueError("Estado de Pylance inconsistente al actualizar.")

        has_bom = (
            status.settings_path.is_file()
            and status.settings_path.read_bytes().startswith(b"\xef\xbb\xbf")
        )
        _atomic_write(status.settings_path, updated, has_bom=has_bom)
        return self.get_status()

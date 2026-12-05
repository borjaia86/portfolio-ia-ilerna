"""Validación de los datos del portfolio contra su JSON Schema (OE1).

Cada archivo de `app/data/` tiene su esquema en `app/data/schema/`
(`experience.json` ↔ `experience.schema.json`). Las piezas comunes viven en
`_common.schema.json` y se referencian con `$ref`, así que se cargan todas
en un registro antes de validar.

Se usa en dos sitios:
- al arrancar la API (`app/main.py`): si algún dato no cumple su esquema, el
  servidor no arranca. Es un guardarraíl: el agente nunca llega a consultar
  datos mal formados.
- en los tests (`tests/test_schema_validation.py`), para que el fallo se vea
  antes de desplegar.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from app.utils.json_loader import DATA_DIR

SCHEMA_DIR = DATA_DIR / "schema"

# Archivo de datos → archivo de esquema. Explícito para que añadir una
# colección nueva obligue a declarar su esquema.
DATA_SCHEMAS: dict[str, str] = {
    "experience.json": "experience.schema.json",
    "projects.json": "projects.schema.json",
    "skills.json": "skills.schema.json",
    "softskills.json": "softskills.schema.json",
    "education.json": "education.schema.json",
    "certifications.json": "certifications.schema.json",
    "languages.json": "languages.schema.json",
    "timeline.json": "timeline.schema.json",
    "contact.json": "contact.schema.json",
}


@dataclass(frozen=True)
class SchemaError:
    """Un incumplimiento concreto: archivo, ruta dentro del JSON y motivo."""

    data_file: str
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.data_file} → {self.path or '(raíz)'}: {self.message}"


def _read_json(path: Path) -> object:
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def _build_registry() -> Registry:
    resources = []
    for schema_path in SCHEMA_DIR.glob("*.schema.json"):
        schema = _read_json(schema_path)
        resource = Resource.from_contents(schema)
        # Registrado por su $id y por su nombre de archivo, que es como lo
        # nombran los $ref relativos ("_common.schema.json#/$defs/id").
        resources.append((schema["$id"], resource))
        resources.append((schema_path.name, resource))
    return Registry().with_resources(resources)


def validate_portfolio_data() -> list[SchemaError]:
    """Valida todas las colecciones y devuelve la lista de errores (vacía = OK)."""

    registry = _build_registry()
    errors: list[SchemaError] = []

    for data_file, schema_file in DATA_SCHEMAS.items():
        schema = _read_json(SCHEMA_DIR / schema_file)
        validator = Draft202012Validator(schema, registry=registry)
        data = _read_json(DATA_DIR / data_file)
        for error in validator.iter_errors(data):
            path = "/".join(str(part) for part in error.absolute_path)
            errors.append(SchemaError(data_file, path, error.message))

    return errors

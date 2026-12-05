import json

from app.utils import schema_validation
from app.utils.schema_validation import DATA_SCHEMAS, validate_portfolio_data


def test_portfolio_data_matches_schemas():
    errors = validate_portfolio_data()
    assert errors == [], "\n".join(str(error) for error in errors)


def test_every_data_file_has_a_schema():
    data_files = {path.name for path in schema_validation.DATA_DIR.glob("*.json")}
    assert data_files == set(DATA_SCHEMAS)


def test_invalid_data_is_reported(tmp_path, monkeypatch):
    # Copia de los datos reales con un error introducido a propósito.
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    for name in DATA_SCHEMAS:
        (data_dir / name).write_text(
            (schema_validation.DATA_DIR / name).read_text(encoding="utf-8"), encoding="utf-8"
        )
    contact = json.loads((data_dir / "contact.json").read_text(encoding="utf-8"))
    contact["availability"] = "a-veces"
    (data_dir / "contact.json").write_text(json.dumps(contact), encoding="utf-8")

    monkeypatch.setattr(schema_validation, "DATA_DIR", data_dir)

    errors = validate_portfolio_data()
    assert len(errors) == 1
    assert errors[0].data_file == "contact.json"
    assert errors[0].path == "availability"

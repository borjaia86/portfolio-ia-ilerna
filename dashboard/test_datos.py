import json

import pandas as pd

import datos


def registro(**cambios):
    base = {
        "timestamp": "2026-11-24T10:00:00+00:00",
        "question": "¿Dónde ha trabajado?",
        "language": "es",
        "status": "ok",
        "latency_ms": 3000,
        "tools": ["get_experience"],
        "empty_tools": [],
        "widget_types": ["experience"],
        "answered": True,
    }
    return base | cambios


def test_cargar_jsonl_ignora_lineas_corruptas(tmp_path):
    archivo = tmp_path / "interactions.jsonl"
    archivo.write_text(json.dumps(registro()) + "\n{roto\n\n" + json.dumps(registro()) + "\n", encoding="utf-8")
    assert len(datos.cargar_jsonl(archivo)) == 2


def test_cargar_jsonl_sin_archivo_devuelve_vacio(tmp_path):
    assert datos.cargar_jsonl(tmp_path / "no-existe.jsonl") == []


def test_limpiar_elimina_vacias_y_duplicados():
    registros = [
        registro(),
        registro(),  # duplicado exacto
        registro(question="   "),
        registro(timestamp="2026-11-24T11:00:00+00:00", question="Hola", status="error", language=None, answered=False),
    ]
    df, calidad = datos.limpiar(registros)

    assert calidad.filas_originales == 4
    assert calidad.preguntas_vacias == 1
    assert calidad.duplicados == 1
    assert calidad.sin_idioma == 1
    assert len(df) == 2
    assert df.loc[df["status"] == "error", "language"].item() == "desconocido"


def test_limpiar_tolera_campos_ausentes():
    df, _ = datos.limpiar([{"question": "¿Qué ha estudiado?", "timestamp": "2026-11-24T10:00:00+00:00"}])
    assert df["tools"].item() == []
    assert df["answered"].item() is False


def test_uso_herramientas_cuenta_usos_y_vacias():
    df, _ = datos.limpiar([
        registro(tools=["get_skills", "get_languages"], empty_tools=["get_languages"]),
        registro(timestamp="2026-11-24T10:05:00+00:00", tools=["get_skills"]),
    ])
    uso = datos.uso_herramientas(df).set_index("herramienta")
    assert uso.loc["get_skills", "usos"] == 2
    assert uso.loc["get_languages", "vacias"] == 1


def test_tiempos_respuesta_solo_cuenta_respuestas_correctas():
    df, _ = datos.limpiar([
        registro(latency_ms=2000),
        registro(timestamp="2026-11-24T10:01:00+00:00", latency_ms=12000),
        registro(timestamp="2026-11-24T10:02:00+00:00", latency_ms=90000, status="error"),
    ])
    tiempos = datos.tiempos_respuesta(df)
    assert tiempos["max"] == 12.0
    assert tiempos["bajo_objetivo"] == 0.5


def test_sin_respuesta_y_temas():
    df, _ = datos.limpiar([registro(), registro(timestamp="2026-11-24T10:01:00+00:00", answered=False)])
    tasa, pendientes = datos.sin_respuesta(df)
    assert tasa == 0.5 and len(pendientes) == 1

    conteo = datos.temas(pd.Series(["Contacto", "Contacto", "Formación"]))
    assert conteo.iloc[0].to_dict() == {"intencion": "Contacto", "preguntas": 2, "porcentaje": 0.6667}

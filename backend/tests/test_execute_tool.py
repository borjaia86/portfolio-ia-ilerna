from app.ai import gemini_agent


def test_argumento_inventado_devuelve_error_en_vez_de_romper():
    resultado = gemini_agent._execute_tool("get_education", {"order": "desc"})
    assert "error" in resultado
    assert "order" in resultado["error"]


def test_argumentos_validos_ejecutan_la_herramienta():
    resultado = gemini_agent._execute_tool("get_education", {})
    assert isinstance(resultado, list) and resultado


def test_herramienta_desconocida():
    assert gemini_agent._execute_tool("get_salary", {}) == {"error": "Unknown tool: get_salary"}
